"""
face_tracker.py
===============

Wraps MediaPipe Face Mesh to give the rest of the app a stable skin Region of
Interest (ROI) to sample for rPPG.

Why MediaPipe Face Mesh (and not a plain face detector / Haar cascade)?
    rPPG needs the SAME patch of skin sampled frame after frame. A bounding-box
    detector jitters and includes hair, eyes, and background. Face Mesh gives
    468 stable 3D landmarks, so we can carve out anatomically-defined patches —
    the forehead and both cheeks — that are mostly flat, well-perfused skin and
    avoid the eyes and mouth (which move and inject motion noise).

We sample three ROIs and let the signal processor average their green channel:
    * forehead  (between the brows, below the hairline)
    * left cheek
    * right cheek

Each ROI is returned as a pixel-space box plus the mean green value inside it.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import mediapipe as mp
import numpy as np


# Face Mesh landmark indices (from MediaPipe's canonical 468-point topology).
# These were chosen to bracket flat skin regions away from eyes/brows/mouth.
#
# Forehead: a patch centred above the eyebrows and below the hairline.
FOREHEAD_LANDMARKS = [10, 67, 69, 109, 108, 151, 337, 338, 297, 299]
# Left cheek (subject's left = image right).
LEFT_CHEEK_LANDMARKS = [50, 101, 118, 117, 123, 147, 192, 205]
# Right cheek (subject's right = image left).
RIGHT_CHEEK_LANDMARKS = [280, 330, 347, 346, 352, 376, 416, 425]


@dataclass
class ROI:
    name: str
    x: int
    y: int
    w: int
    h: int
    green_mean: float


@dataclass
class FaceResult:
    found: bool
    rois: list[ROI]
    green_mean: float          # combined, area-weighted green mean across ROIs
    center: tuple[int, int] | None   # face centre (for motion tracking)
    frame_w: int
    frame_h: int


class FaceTracker:
    """Stateful wrapper around MediaPipe Face Mesh (one face, video mode)."""

    def __init__(self, min_detection_confidence: float = 0.5):
        self._mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,        # video mode -> uses tracking, smoother
            max_num_faces=1,
            refine_landmarks=False,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=0.5,
        )

    def close(self) -> None:
        self._mesh.close()

    # ------------------------------------------------------------------
    def _landmark_box(
        self,
        landmarks,
        indices: list[int],
        w: int,
        h: int,
        shrink: float = 0.6,
    ) -> tuple[int, int, int, int]:
        """Compute a tight box around a set of landmarks, then shrink it toward
        its centre by `shrink` so we stay safely on skin and away from edges."""
        xs = np.array([landmarks[i].x for i in indices]) * w
        ys = np.array([landmarks[i].y for i in indices]) * h
        cx, cy = xs.mean(), ys.mean()
        bw = (xs.max() - xs.min()) * shrink
        bh = (ys.max() - ys.min()) * shrink
        x = int(cx - bw / 2)
        y = int(cy - bh / 2)
        return x, y, int(bw), int(bh)

    def _green_mean(self, frame_rgb: np.ndarray, box: tuple[int, int, int, int]) -> float:
        """Mean of the GREEN channel inside the box (frame is RGB)."""
        x, y, w, h = box
        H, W = frame_rgb.shape[:2]
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, W), min(y + h, H)
        if x1 <= x0 or y1 <= y0:
            return float("nan")
        patch = frame_rgb[y0:y1, x0:x1, 1]   # channel 1 = green in RGB
        if patch.size == 0:
            return float("nan")
        return float(np.mean(patch))

    # ------------------------------------------------------------------
    def process(self, frame_bgr: np.ndarray) -> FaceResult:
        """Run Face Mesh on a BGR frame (OpenCV default) and extract ROIs."""
        h, w = frame_bgr.shape[:2]
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        # MediaPipe wants a non-writeable RGB image for a small speedup.
        frame_rgb.flags.writeable = False
        results = self._mesh.process(frame_rgb)
        frame_rgb.flags.writeable = True

        if not results.multi_face_landmarks:
            return FaceResult(False, [], float("nan"), None, w, h)

        landmarks = results.multi_face_landmarks[0].landmark

        roi_specs = [
            ("forehead", FOREHEAD_LANDMARKS, 0.7),
            ("left_cheek", LEFT_CHEEK_LANDMARKS, 0.8),
            ("right_cheek", RIGHT_CHEEK_LANDMARKS, 0.8),
        ]

        rois: list[ROI] = []
        weighted_sum = 0.0
        weight_total = 0.0
        for name, idxs, shrink in roi_specs:
            box = self._landmark_box(landmarks, idxs, w, h, shrink)
            gmean = self._green_mean(frame_rgb, box)
            if np.isnan(gmean):
                continue
            bx, by, bw, bh = box
            area = max(bw * bh, 1)
            rois.append(ROI(name, bx, by, bw, bh, round(gmean, 3)))
            weighted_sum += gmean * area
            weight_total += area

        if not rois or weight_total == 0:
            return FaceResult(False, [], float("nan"), None, w, h)

        combined_green = weighted_sum / weight_total

        # Face centre from all landmarks — used by the caller for a motion
        # metric (how much the face shifts between frames).
        cx = int(np.mean([lm.x for lm in landmarks]) * w)
        cy = int(np.mean([lm.y for lm in landmarks]) * h)

        return FaceResult(True, rois, combined_green, (cx, cy), w, h)
