# PulseCV — Contactless Heart Rate Monitor

> Point a webcam at your face and watch your live heart rate appear — no
> wearable, no wires, no cloud. Just a camera, a little signal processing, and
> the physics of light bouncing off your skin.

PulseCV is a **local-first, fully offline** full-stack app that estimates your
heart rate (BPM) from a plain webcam using **remote photoplethysmography
(rPPG)**. Everything runs on your machine: no external APIs, no sign-up, no data
ever leaves your computer.

![demo placeholder](docs/demo.gif)
<!-- Replace docs/demo.gif with a screen recording of a live session. -->

---

## ✨ What it does

- **Live ROI tracking** — MediaPipe Face Mesh locks onto your forehead and both
  cheeks and draws the sampled regions as overlay boxes so you can see exactly
  what's being measured.
- **Real rPPG signal processing** — detrend → Butterworth bandpass → FFT peak
  detection → temporal smoothing, all on real pixel data (no fakery).
- **Live waveform** — watch the extracted pulse signal scroll by in real time.
  Those little bumps are your actual heartbeats.
- **Honest confidence** — a signal-quality indicator (red/yellow/green) and
  status messages tell you when a reading is trustworthy and when it isn't.
- **Graceful cold-start** — a calibration ring fills for the first ~6–10 seconds
  while the signal buffer fills, instead of flashing a fake number.
- **Session history** — optional local SQLite logging with a BPM-over-time chart.

---

## 🚀 Quick start (two commands)

**Requirements:** Python 3.10+, Node 18+, and a webcam.

```bash
# 1. clone, then from the repo root:
./run.sh
```

That single script creates a Python virtual environment, installs backend and
frontend dependencies on first run, and launches **both** servers.

```bash
# 2. open the app
# -> http://127.0.0.1:5173   (allow camera access when prompted)
```

Click **Start Monitoring**, hold still in good lighting, and after a short
calibration you'll see your live BPM and pulse waveform.

> Prefer to run the two servers yourself?
>
> **macOS / Linux:**
> ```bash
> # backend
> cd backend && python3 -m venv .venv && ./.venv/bin/python -m pip install -r requirements.txt
> ./.venv/bin/python -m uvicorn main:app --port 8000
> # frontend (second terminal)
> cd frontend && npm install && npm run dev
> ```
>
> **Windows (use Git Bash):**
> ```bash
> # backend
> cd backend && python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt
> .venv/Scripts/python -m uvicorn main:app --port 8000
> # frontend (second terminal)
> cd frontend && npm install && npm run dev
> ```
> On Windows, `./run.sh` also works as long as you launch it from **Git Bash**
> (not CMD or PowerShell).

---

## 🧠 How it works — rPPG in plain language

Your heart beats, and with every beat a pulse of blood surges through the tiny
capillaries just beneath your skin. That changing volume of blood subtly changes
how your skin absorbs and reflects light — by an amount **far too small for your
eyes to see**, but well within reach of a camera that can average thousands of
pixels and watch them over time.

### Why the green channel?

Blood is red because **haemoglobin** absorbs green and blue light while
reflecting red. It turns out the *green* part of the spectrum is where the
absorption changes most strongly as blood volume rises and falls. So the green
channel of the camera carries the **strongest pulse signal** — that's why we
average only the green pixels inside the skin ROI, frame after frame, to build
our raw signal.

### Why pick the forehead and cheeks?

We need the **same patch of skin** sampled every frame, and we want flat,
well-perfused skin without movement. The forehead and cheeks are ideal; the eyes
and mouth move constantly and would inject noise. MediaPipe Face Mesh gives us
468 stable facial landmarks, so we can carve out those exact regions even as the
head shifts a little.

### What the bandpass filter is doing

The raw green signal is dominated by things that are **not** your heartbeat:
slow drifts from changing light or posture (well below 1 Hz) and high-frequency
camera sensor noise. A human pulse lives between **0.7 Hz and 4 Hz**
(**42–240 BPM**). A **Butterworth bandpass filter** keeps only that band and
throws everything else away — like tuning a radio to the one station you care
about. We run it forwards *and* backwards (`filtfilt`) so the peaks in the
waveform stay aligned with the real beats.

### Why FFT finds the heart rate

A heartbeat is **periodic** — it repeats at a steady frequency. The **Fast
Fourier Transform (FFT)** decomposes the filtered signal into the frequencies it
contains and tells us how much energy sits at each one. A clean pulse shows up as
a single tall **spike** at one frequency. We find that dominant peak inside the
valid band and convert it to BPM:

```
BPM = peak_frequency_in_Hz × 60
```

### Smoothing and honesty

Each FFT estimate jitters by a few BPM frame to frame, so we average the last
several estimates for a stable readout and reject implausible jumps. We also
compute a **signal-quality score** from how *peaky* the spectrum is: if one
frequency clearly dominates, the reading is trustworthy (green); if energy is
smeared across the band (motion, bad light), we say so honestly instead of
showing a confident-looking but bogus number.

---

## 🏗️ Architecture

```
┌─────────────┐   webcam frames (JPEG over WebSocket)   ┌──────────────────┐
│   Browser   │ ───────────────────────────────────────▶│  FastAPI backend │
│ React + Vite│                                          │                  │
│  getUserMedia│◀─────────────────────────────────────── │  face_tracker.py │
│  canvas grab │   { bpm, signal_quality, waveform,      │  (MediaPipe)     │
│  WebSocket   │     rois, state, progress, ... }        │  signal_processor│
└─────────────┘                                          │  (NumPy/SciPy)   │
                                                         │  session_logger  │
                                                         │  (SQLite)        │
                                                         └──────────────────┘
```

The **camera lives in the browser** (via `getUserMedia`), so the browser
captures frames and streams them to the backend. The **heavy lifting lives in
Python** (MediaPipe for face tracking, SciPy for the DSP), so the backend does
the rPPG math and streams results back. One WebSocket carries both directions.

### Backend (`/backend`)

| File | Responsibility |
|------|----------------|
| `main.py` | FastAPI app: WebSocket `/ws/heartrate`, REST `/sessions`, `/session`, `/health`. |
| `face_tracker.py` | MediaPipe Face Mesh wrapper → stable forehead/cheek ROIs + green means. |
| `signal_processor.py` | **The technical core.** Rolling buffer, detrend, bandpass, FFT peak, smoothing, quality scoring. |
| `session_logger.py` | Local SQLite logging of completed sessions. |
| `test_signal_processor.py` | Validates the pipeline against synthetic pulses at known BPMs. |

### Frontend (`/frontend`)

| Area | Responsibility |
|------|----------------|
| `hooks/useHeartRate.js` | Webcam capture, frame pump, WebSocket plumbing, session stats. |
| `components/CameraView.jsx` | Mirrored camera feed with live ROI overlay boxes. |
| `components/BpmDisplay.jsx` | Large BPM readout that pulses in sync with the beat. |
| `components/WaveformChart.jsx` | Canvas rendering of the live rPPG waveform. |
| `components/SignalQuality.jsx` | Red/yellow/green confidence indicator. |
| `components/CalibrationRing.jsx` | Cold-start progress ring. |
| `pages/Monitor.jsx` | The main live monitoring screen. |
| `pages/History.jsx` | Session history table + BPM-over-time chart. |

---

## 🔬 Validating the algorithm

The signal pipeline is tested against synthetic signals (a sinusoid at a known
heart rate plus realistic drift, breathing, and noise):

```bash
cd backend && ./.venv/bin/python test_signal_processor.py
```

It confirms the FFT peak finder recovers the true BPM across 48–150 BPM within
the FFT's frequency resolution.

---

## ⚠️ Accuracy & caveats — please read

- **Not a medical device.** PulseCV is an educational / portfolio project. Do
  **not** use it for any medical decision. For clinical needs, use an approved
  pulse oximeter or ECG.
- **Lighting sensitivity.** rPPG depends on stable, reasonably bright, even
  lighting on the face. Flickering lights, backlighting, or very dim rooms
  degrade the signal — the quality indicator will go yellow/red.
- **Motion sensitivity.** Talking, smiling, or moving your head introduces
  artefacts that can swamp the pulse. Hold still for the best reading; the app
  pauses/warns instead of showing garbage when motion is high or the face is
  lost.
- **Skin tone & makeup.** Signal strength varies; heavy makeup can attenuate it.
- **It takes a few seconds.** The FFT needs several seconds of buffered signal,
  hence the calibration period.

---

## 🔒 Privacy

Everything is local. Webcam frames are processed in memory and never stored or
transmitted off your machine. The only thing written to disk is the optional
session **summary** (timestamp + BPM stats) in a local SQLite file
(`backend/pulsecv.db`), which is git-ignored.

---

## 🛠️ Tech stack

**Backend:** Python · FastAPI · OpenCV · MediaPipe Face Mesh · NumPy · SciPy · SQLite
**Frontend:** React · Vite · TailwindCSS · Recharts · WebSocket (`getUserMedia`)

No paid APIs · no cloud · no GPU required.
