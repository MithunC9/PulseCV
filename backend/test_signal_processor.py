"""
Validation for signal_processor.py.

We synthesise a realistic rPPG-like signal: a sinusoid at a known heart rate,
sitting on a slow lighting drift, plus white noise — exactly the mix the real
pipeline has to cope with — and check the FFT peak finder recovers the true BPM.

Run:  python test_signal_processor.py
"""

import time

import numpy as np

from signal_processor import SignalProcessor


def synth(true_bpm: float, fps: float = 30.0, seconds: float = 12.0, noise: float = 0.4):
    n = int(fps * seconds)
    t = np.arange(n) / fps
    hr_hz = true_bpm / 60.0
    pulse = np.sin(2 * np.pi * hr_hz * t)            # the heartbeat
    drift = 3.0 * np.sin(2 * np.pi * 0.15 * t)       # slow lighting wander
    breathing = 0.8 * np.sin(2 * np.pi * 0.3 * t)    # respiration band
    rng = np.random.default_rng(0)
    noise_sig = noise * rng.standard_normal(n)
    # Center it around a DC value like a real green-channel average (~128).
    return 128.0 + pulse + drift + breathing + noise_sig, t


def run_case(true_bpm: float) -> float:
    sp = SignalProcessor()
    sig, t = synth(true_bpm)
    base = time.time()
    # Inject samples with timestamps matching the synthetic fps.
    for i, v in enumerate(sig):
        sp._values.append(float(v))
        sp._timestamps.append(base + t[i])
        sp._motion.append(0.0)
    sp._frames_since_face = 0
    result = sp.compute()
    print(
        f"true={true_bpm:6.1f}  est={result.instantaneous_bpm}  "
        f"smoothed={result.bpm}  quality={result.signal_quality:.2f}  "
        f"state={result.state}  fps={result.fps}"
    )
    return result.instantaneous_bpm


def main():
    print("=== rPPG signal_processor validation ===")
    errors = []
    for bpm in [48, 60, 72, 90, 120, 150]:
        est = run_case(bpm)
        assert est is not None, f"no estimate for {bpm}"
        err = abs(est - bpm)
        errors.append(err)
        # FFT frequency resolution at 12 s is ~ 5 BPM; allow a tolerance.
        assert err <= 6, f"BPM error too high: true={bpm} est={est} (err={err})"
    print(f"\nMax error: {max(errors):.1f} BPM, mean: {np.mean(errors):.1f} BPM")
    print("ALL CASES PASSED ✅")


if __name__ == "__main__":
    main()
