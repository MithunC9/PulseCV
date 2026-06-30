"""
signal_processor.py
===================

The technical heart of PulseCV.

This module turns a stream of *green-channel average pixel values* (one number
per camera frame, sampled from the skin ROI) into a live heart-rate estimate in
beats per minute (BPM).

The technique is **remote photoplethysmography (rPPG)**:

    Every time the heart beats, a pulse of blood is pushed through the
    capillaries just under the skin. Oxygenated haemoglobin absorbs *green*
    light more strongly than red or blue light, so as blood volume in the skin
    rises and falls with each beat, the average green colour of the skin
    fluctuates by a tiny, invisible amount (well under 1%). If we average a lot
    of skin pixels together (to beat down camera noise) and watch that average
    over time, we get a noisy-but-real waveform whose dominant frequency *is*
    the heart rate.

The pipeline implemented here:

    raw green signal
        -> detrend (remove slow lighting / motion drift)
        -> bandpass filter 0.7-4 Hz (keep only plausible heart rates)
        -> FFT -> find dominant frequency peak in band
        -> BPM = peak_freq_hz * 60
        -> temporal smoothing across recent estimates
        -> signal-quality score (how peaky / trustworthy is this estimate?)

Everything is plain NumPy / SciPy. No machine learning, no magic — just classic
DSP applied to a physiological signal.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, detrend, filtfilt, windows


# ---------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------

# Heart-rate band we care about. 0.7 Hz = 42 BPM, 4.0 Hz = 240 BPM.
# Anything outside this is, by definition, not a human resting/active pulse, so
# we throw it away before it can fool the FFT peak finder.
MIN_HZ = 0.7
MAX_HZ = 4.0
MIN_BPM = MIN_HZ * 60.0   # 42
MAX_BPM = MAX_HZ * 60.0   # 240

# Rolling window length. ~10 s of signal gives the FFT enough cycles to resolve
# frequency well (frequency resolution ~= 1 / window_seconds), while staying
# responsive to real changes in heart rate.
WINDOW_SECONDS = 10.0

# We need at least this much buffered signal before we trust *any* estimate.
# Below this we report a "calibrating" state instead of a fake-confident number.
MIN_SECONDS_FOR_ESTIMATE = 6.0

# How many recent BPM estimates to average over for the displayed value. This
# smooths out frame-to-frame jitter without lagging too far behind reality.
BPM_SMOOTHING_WINDOW = 8

# Assumed fallback sampling rate before we have enough timestamps to measure the
# real one. Most webcams deliver ~30 fps.
DEFAULT_FPS = 30.0


@dataclass
class HeartRateResult:
    """Everything the processor knows on a given update, ready to be serialised
    and pushed to the frontend over the WebSocket."""

    bpm: float | None              # smoothed BPM, or None while calibrating
    instantaneous_bpm: float | None  # this-instant FFT peak, pre-smoothing
    signal_quality: float          # 0.0 (garbage) .. 1.0 (clean peak)
    state: str                     # "calibrating" | "measuring" | "lost"
    progress: float                # 0..1 calibration progress
    fps: float                     # measured sampling rate
    waveform: list[float]          # recent filtered rPPG waveform for plotting
    message: str                   # human-friendly status / guidance


class SignalProcessor:
    """Maintains the rolling green-channel buffer and runs the rPPG pipeline.

    Usage:
        sp = SignalProcessor()
        # every frame:
        sp.add_sample(green_mean, motion=motion_metric)   # face found
        # or:
        sp.mark_no_face()                                 # face lost
        result = sp.compute()
    """

    def __init__(self, window_seconds: float = WINDOW_SECONDS):
        self.window_seconds = window_seconds
        # We size buffers generously for the worst case (high fps) and trim by
        # time, not by count, so we behave correctly at any frame rate.
        max_samples = int(window_seconds * 120) + 10
        self._values: deque[float] = deque(maxlen=max_samples)
        self._timestamps: deque[float] = deque(maxlen=max_samples)
        self._motion: deque[float] = deque(maxlen=max_samples)

        # History of recent instantaneous BPM estimates, for temporal smoothing.
        self._bpm_history: deque[float] = deque(maxlen=BPM_SMOOTHING_WINDOW)

        # Frames since we last saw a face. Used to detect "lost" state.
        self._frames_since_face = 0
        self._last_filtered_waveform: list[float] = []

    # -- ingestion ---------------------------------------------------------

    def add_sample(self, green_mean: float, motion: float = 0.0) -> None:
        """Record one green-channel average from the current frame.

        `motion` is an optional per-frame motion metric (e.g. how far the ROI
        moved since the last frame). High motion corrupts the signal, so we let
        it pull the quality score down later.
        """
        now = time.time()
        self._values.append(float(green_mean))
        self._timestamps.append(now)
        self._motion.append(float(motion))
        self._frames_since_face = 0
        self._trim_old()

    def mark_no_face(self) -> None:
        """Call when no face was detected this frame. We do NOT append a sample
        (that would inject a discontinuity into the waveform); we just note the
        gap so `compute()` can report a "lost" state if it persists."""
        self._frames_since_face += 1

    def reset(self) -> None:
        self._values.clear()
        self._timestamps.clear()
        self._motion.clear()
        self._bpm_history.clear()
        self._frames_since_face = 0
        self._last_filtered_waveform = []

    def _trim_old(self) -> None:
        """Drop samples older than the rolling window."""
        if not self._timestamps:
            return
        cutoff = self._timestamps[-1] - self.window_seconds
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()
            self._values.popleft()
            self._motion.popleft()

    # -- helpers -----------------------------------------------------------

    def _measured_fps(self) -> float:
        """Estimate the true sampling rate from timestamps. Webcams are not
        perfectly periodic, and the exact rate matters because it sets the
        frequency axis of the FFT — guess the rate wrong and you read the BPM
        wrong."""
        if len(self._timestamps) < 2:
            return DEFAULT_FPS
        span = self._timestamps[-1] - self._timestamps[0]
        if span <= 0:
            return DEFAULT_FPS
        return (len(self._timestamps) - 1) / span

    def _buffered_seconds(self) -> float:
        if len(self._timestamps) < 2:
            return 0.0
        return self._timestamps[-1] - self._timestamps[0]

    # -- the DSP pipeline --------------------------------------------------

    def _bandpass(self, sig: np.ndarray, fs: float) -> np.ndarray:
        """4th-order Butterworth bandpass, zero-phase (filtfilt).

        Why bandpass? The raw signal is dominated by things that are NOT the
        heartbeat: slow lighting drift and breathing (below ~0.7 Hz) and
        high-frequency camera/sensor noise (above ~4 Hz). By keeping only
        0.7-4 Hz we isolate the frequency band where a human pulse can live, so
        the FFT peak we find afterwards is far more likely to be the real one.

        filtfilt runs the filter forwards then backwards, which cancels the
        phase distortion — important because we plot this waveform and want the
        peaks to line up with the actual beats.
        """
        nyquist = 0.5 * fs
        low = MIN_HZ / nyquist
        high = MAX_HZ / nyquist
        # Clamp to a valid (0, 1) range in case of weird fps.
        low = max(low, 1e-4)
        high = min(high, 0.99)
        if high <= low:
            return sig
        b, a = butter(4, [low, high], btype="band")
        # filtfilt needs the signal to be a few times longer than the filter's
        # transient. Guard against short buffers.
        padlen = 3 * max(len(a), len(b))
        if len(sig) <= padlen:
            return sig
        return filtfilt(b, a, sig)

    def _estimate_bpm(
        self, filtered: np.ndarray, fs: float
    ) -> tuple[float | None, float]:
        """FFT the filtered signal, find the dominant peak inside the HR band,
        and return (bpm, quality).

        quality is the fraction of in-band spectral power concentrated in the
        peak (plus its immediate neighbours). A clean pulse shows up as a single
        sharp spike -> high quality. Noise spreads power across the whole band
        -> low quality. This is what lets us be honest in the UI.
        """
        n = len(filtered)
        if n < 16:
            return None, 0.0

        # A Hann window tapers the buffer edges to zero, which suppresses
        # spectral leakage (the smearing you get from FFT-ing a finite chunk of
        # a continuous signal) and makes the heart-rate peak cleaner.
        windowed = filtered * windows.hann(n)

        # Real FFT — input is real-valued, so we only need the positive half.
        spectrum = np.abs(np.fft.rfft(windowed))
        freqs = np.fft.rfftfreq(n, d=1.0 / fs)

        # Restrict attention to the valid heart-rate band.
        band = (freqs >= MIN_HZ) & (freqs <= MAX_HZ)
        if not np.any(band):
            return None, 0.0

        band_power = spectrum[band] ** 2
        band_freqs = freqs[band]

        peak_idx = int(np.argmax(band_power))
        peak_freq = band_freqs[peak_idx]
        bpm = peak_freq * 60.0

        # --- quality: how dominant is the peak within the band? ---
        total = float(np.sum(band_power)) + 1e-12
        # Sum the peak bin and its two neighbours to be robust to the peak
        # falling between FFT bins.
        lo = max(peak_idx - 1, 0)
        hi = min(peak_idx + 2, len(band_power))
        peak_energy = float(np.sum(band_power[lo:hi]))
        quality = peak_energy / total
        # Empirically a clean pulse concentrates ~15-40% of band energy in the
        # peak; rescale so that range maps toward 1.0 for a friendlier metric.
        quality = float(np.clip(quality * 3.0, 0.0, 1.0))

        return bpm, quality

    def _smooth_bpm(self, instantaneous: float) -> float:
        """Temporal smoothing. Each FFT estimate jitters a few BPM frame to
        frame; a moving average over recent estimates gives a stable number
        without lagging too far behind genuine changes. We also reject estimates
        that jump implausibly far from the current trend (likely a noise spike).
        """
        if self._bpm_history:
            median = float(np.median(self._bpm_history))
            # Reject a wild outlier (>25 BPM jump) unless history is tiny.
            if len(self._bpm_history) >= 4 and abs(instantaneous - median) > 25:
                instantaneous = median + np.sign(instantaneous - median) * 25
        self._bpm_history.append(instantaneous)
        return float(np.mean(self._bpm_history))

    # -- public compute ----------------------------------------------------

    def compute(self) -> HeartRateResult:
        """Run the full pipeline on the current buffer and return a result."""
        fps = self._measured_fps()
        buffered = self._buffered_seconds()
        progress = float(np.clip(buffered / MIN_SECONDS_FOR_ESTIMATE, 0.0, 1.0))

        # Face lost for a sustained stretch -> tell the user, don't show a stale
        # number as if it were live.
        if self._frames_since_face > 15:
            self._bpm_history.clear()
            return HeartRateResult(
                bpm=None,
                instantaneous_bpm=None,
                signal_quality=0.0,
                state="lost",
                progress=progress,
                fps=fps,
                waveform=self._last_filtered_waveform[-150:],
                message="No face detected — center your face in the frame.",
            )

        # Not enough signal yet -> calibrating.
        if buffered < MIN_SECONDS_FOR_ESTIMATE or len(self._values) < 32:
            return HeartRateResult(
                bpm=None,
                instantaneous_bpm=None,
                signal_quality=0.0,
                state="calibrating",
                progress=progress,
                fps=fps,
                waveform=self._last_filtered_waveform[-150:],
                message="Calibrating… hold still and keep your face well-lit.",
            )

        # --- run the pipeline ---
        raw = np.asarray(self._values, dtype=np.float64)

        # 1) Detrend: remove the slow baseline wander caused by gradual lighting
        #    or posture changes. Linear detrend subtracts the best-fit straight
        #    line; this keeps the FFT from being swamped by a huge DC / low-freq
        #    component.
        detrended = detrend(raw, type="linear")

        # 2) Bandpass to the heart-rate band.
        filtered = self._bandpass(detrended, fps)

        # Normalise for display (so the waveform chart auto-scales nicely).
        std = float(np.std(filtered)) + 1e-9
        normalised = (filtered - float(np.mean(filtered))) / std
        self._last_filtered_waveform = normalised.tolist()

        # 3) FFT peak -> instantaneous BPM + quality.
        instantaneous_bpm, quality = self._estimate_bpm(filtered, fps)

        if instantaneous_bpm is None:
            return HeartRateResult(
                bpm=None,
                instantaneous_bpm=None,
                signal_quality=0.0,
                state="calibrating",
                progress=progress,
                fps=fps,
                waveform=normalised[-150:].tolist(),
                message="Calibrating… searching for your pulse.",
            )

        # 4) Penalise quality when the ROI has been moving a lot — motion
        #    artefacts are the #1 source of bogus rPPG readings.
        if self._motion:
            recent_motion = float(np.mean(list(self._motion)[-30:]))
            motion_penalty = float(np.clip(1.0 - recent_motion / 25.0, 0.3, 1.0))
            quality *= motion_penalty

        # 5) Temporal smoothing of the BPM.
        smoothed_bpm = self._smooth_bpm(instantaneous_bpm)

        # Honest messaging based on quality.
        if quality < 0.25:
            message = "Low signal — reduce motion and improve lighting."
        elif quality < 0.5:
            message = "Stabilising reading…"
        else:
            message = "Good signal — live reading."

        return HeartRateResult(
            bpm=round(smoothed_bpm, 1),
            instantaneous_bpm=round(instantaneous_bpm, 1),
            signal_quality=round(quality, 3),
            state="measuring",
            progress=1.0,
            fps=round(fps, 1),
            waveform=normalised[-150:].tolist(),
            message=message,
        )
