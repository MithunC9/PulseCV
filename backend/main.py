"""
main.py
=======

FastAPI server for PulseCV.

Responsibilities:
    * WebSocket `/ws/heartrate`: the live pipe. The browser sends webcam frames
      (base64-encoded JPEG); for each frame we run face tracking + rPPG and push
      back { bpm, signal_quality, state, waveform, roi boxes, ... }.
    * REST `/sessions` (GET): reading history.
    * REST `/session`  (POST): save a completed session.

All processing is local. Nothing is sent to any external service.

The browser is responsible for capturing the webcam (getUserMedia) because the
camera lives on the user's machine; MediaPipe + SciPy live here on the backend
because that's where the heavy DSP and the Python ML stack are. Frames flow
browser -> backend, results flow backend -> browser, all over one WebSocket.
"""

from __future__ import annotations

import base64
import binascii

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from face_tracker import FaceTracker
from signal_processor import SignalProcessor
import session_logger

app = FastAPI(title="PulseCV", version="1.0.0")

# The Vite dev server runs on a different port, so allow cross-origin from local
# dev hosts. Everything is localhost-only.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    session_logger.init_db()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "pulsecv"}


# ---------------------------------------------------------------------------
# REST: session history
# ---------------------------------------------------------------------------

class SessionIn(BaseModel):
    avg_bpm: float
    min_bpm: float
    max_bpm: float
    duration_seconds: float
    signal_quality_avg: float


@app.get("/sessions")
def list_sessions(limit: int = 100) -> list[dict]:
    return [s.__dict__ for s in session_logger.get_sessions(limit)]


@app.post("/session")
def create_session(payload: SessionIn) -> dict:
    saved = session_logger.save_session(
        avg_bpm=payload.avg_bpm,
        min_bpm=payload.min_bpm,
        max_bpm=payload.max_bpm,
        duration_seconds=payload.duration_seconds,
        signal_quality_avg=payload.signal_quality_avg,
    )
    return saved.__dict__


# ---------------------------------------------------------------------------
# WebSocket: live heart-rate stream
# ---------------------------------------------------------------------------

def _decode_frame(data_url: str) -> np.ndarray | None:
    """Decode a base64 (optionally data-URL-prefixed) JPEG into a BGR frame."""
    try:
        if "," in data_url:
            data_url = data_url.split(",", 1)[1]
        raw = base64.b64decode(data_url)
    except (binascii.Error, ValueError):
        return None
    arr = np.frombuffer(raw, dtype=np.uint8)
    if arr.size == 0:
        return None
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return frame


@app.websocket("/ws/heartrate")
async def ws_heartrate(websocket: WebSocket) -> None:
    await websocket.accept()
    # Per-connection state so multiple tabs don't share buffers.
    tracker = FaceTracker()
    processor = SignalProcessor()
    prev_center: tuple[int, int] | None = None

    try:
        while True:
            message = await websocket.receive_json()

            # A "reset" control message lets the frontend restart calibration
            # (e.g. when the user clicks Start again).
            if message.get("type") == "reset":
                processor.reset()
                prev_center = None
                continue

            frame = _decode_frame(message.get("frame", ""))
            if frame is None:
                await websocket.send_json({
                    "state": "error",
                    "message": "Could not decode frame.",
                    "bpm": None,
                    "signal_quality": 0.0,
                    "waveform": [],
                    "rois": [],
                    "progress": 0.0,
                })
                continue

            face = tracker.process(frame)

            rois_payload: list[dict] = []
            if face.found:
                # Per-frame motion metric: how far the face centre moved since
                # the last frame (in pixels). Feeds the quality penalty.
                motion = 0.0
                if prev_center is not None and face.center is not None:
                    motion = float(
                        np.hypot(
                            face.center[0] - prev_center[0],
                            face.center[1] - prev_center[1],
                        )
                    )
                prev_center = face.center
                processor.add_sample(face.green_mean, motion=motion)

                # Send ROI boxes as fractions of frame size so the frontend can
                # overlay them regardless of its display resolution.
                for r in face.rois:
                    rois_payload.append({
                        "name": r.name,
                        "x": r.x / face.frame_w,
                        "y": r.y / face.frame_h,
                        "w": r.w / face.frame_w,
                        "h": r.h / face.frame_h,
                    })
            else:
                processor.mark_no_face()
                prev_center = None

            result = processor.compute()

            await websocket.send_json({
                "bpm": result.bpm,
                "instantaneous_bpm": result.instantaneous_bpm,
                "signal_quality": result.signal_quality,
                "state": result.state,
                "progress": result.progress,
                "fps": result.fps,
                "waveform": result.waveform,
                "rois": rois_payload,
                "face_found": face.found,
                "message": result.message,
            })

    except WebSocketDisconnect:
        pass
    finally:
        tracker.close()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
