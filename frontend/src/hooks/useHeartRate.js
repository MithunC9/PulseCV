import { useCallback, useEffect, useRef, useState } from "react";

const WS_URL = "ws://127.0.0.1:8000/ws/heartrate";

// We send frames at a deliberately modest rate. The signal processor only needs
// the green-channel average per frame; ~15 fps is plenty to resolve heart rates
// up to 240 BPM (4 Hz) and keeps CPU + bandwidth low. A smaller capture
// resolution further reduces JPEG encode/decode cost without hurting the signal
// (we average many pixels anyway).
const SEND_FPS = 15;
const CAPTURE_W = 320;
const CAPTURE_H = 240;
const JPEG_QUALITY = 0.6;

const EMPTY = {
  bpm: null,
  instantaneous_bpm: null,
  signal_quality: 0,
  state: "idle",
  progress: 0,
  fps: 0,
  waveform: [],
  rois: [],
  face_found: false,
  message: "Press Start to begin.",
};

/**
 * useHeartRate wires together:
 *   - getUserMedia webcam stream (attached to a <video> the caller renders)
 *   - an offscreen <canvas> to grab + JPEG-encode frames
 *   - a WebSocket to the backend that returns live rPPG results
 *
 * The caller supplies a ref to a <video> element. We return the latest result,
 * a running flag, control functions, and a rolling history of BPM samples for
 * session statistics.
 */
export function useHeartRate(videoRef) {
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(EMPTY);
  const [error, setError] = useState(null);

  const wsRef = useRef(null);
  const streamRef = useRef(null);
  const canvasRef = useRef(null);
  const sendTimerRef = useRef(null);
  // Accumulates per-update stats for the session summary.
  const statsRef = useRef({ bpms: [], qualities: [], startedAt: null });

  const cleanup = useCallback(() => {
    if (sendTimerRef.current) {
      clearInterval(sendTimerRef.current);
      sendTimerRef.current = null;
    }
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch (_) {}
      wsRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  }, []);

  const start = useCallback(async () => {
    setError(null);
    statsRef.current = { bpms: [], qualities: [], startedAt: Date.now() };
    try {
      // 1) Webcam.
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 640, height: 480, facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      // 2) Offscreen canvas for frame capture.
      const canvas = document.createElement("canvas");
      canvas.width = CAPTURE_W;
      canvas.height = CAPTURE_H;
      canvasRef.current = canvas;

      // 3) WebSocket.
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        ws.send(JSON.stringify({ type: "reset" }));
        setRunning(true);
        // 4) Start the frame pump.
        sendTimerRef.current = setInterval(() => {
          sendFrame();
        }, 1000 / SEND_FPS);
      };

      ws.onmessage = (evt) => {
        const data = JSON.parse(evt.data);
        setResult(data);
        if (data.state === "measuring" && data.bpm != null) {
          statsRef.current.bpms.push(data.bpm);
          statsRef.current.qualities.push(data.signal_quality);
        }
      };

      ws.onerror = () => {
        setError("WebSocket error — is the backend running on port 8000?");
      };

      ws.onclose = () => {
        setRunning(false);
      };
    } catch (err) {
      setError(
        err?.name === "NotAllowedError"
          ? "Camera permission denied. Allow camera access and try again."
          : `Could not start camera: ${err?.message || err}`
      );
      cleanup();
    }
  }, [videoRef, cleanup]);

  const sendFrame = useCallback(() => {
    const ws = wsRef.current;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN || !video || !canvas) return;
    if (video.readyState < 2) return; // not enough data yet
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", JPEG_QUALITY);
    ws.send(JSON.stringify({ frame: dataUrl }));
  }, [videoRef]);

  const stop = useCallback(() => {
    cleanup();
    setRunning(false);
    setResult((r) => ({ ...EMPTY, state: "idle" }));
  }, [cleanup]);

  // Returns the session summary (used when saving to history).
  const getSessionSummary = useCallback(() => {
    const { bpms, qualities, startedAt } = statsRef.current;
    if (!bpms.length) return null;
    const duration = (Date.now() - startedAt) / 1000;
    return {
      avg_bpm: +(bpms.reduce((a, b) => a + b, 0) / bpms.length).toFixed(1),
      min_bpm: +Math.min(...bpms).toFixed(1),
      max_bpm: +Math.max(...bpms).toFixed(1),
      duration_seconds: +duration.toFixed(1),
      signal_quality_avg: +(
        qualities.reduce((a, b) => a + b, 0) / qualities.length
      ).toFixed(3),
    };
  }, []);

  useEffect(() => cleanup, [cleanup]);

  return { running, result, error, start, stop, getSessionSummary };
}
