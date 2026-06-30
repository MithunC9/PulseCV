import { useRef, useState } from "react";
import { useHeartRate } from "../hooks/useHeartRate";
import CameraView from "../components/CameraView";
import BpmDisplay from "../components/BpmDisplay";
import WaveformChart from "../components/WaveformChart";
import SignalQuality from "../components/SignalQuality";
import CalibrationRing from "../components/CalibrationRing";

const API = "http://127.0.0.1:8000";

export default function Monitor() {
  const videoRef = useRef(null);
  const { running, result, error, start, stop, getSessionSummary } =
    useHeartRate(videoRef);
  const [saveState, setSaveState] = useState("");

  const handleStop = async () => {
    const summary = getSessionSummary();
    stop();
    if (summary) {
      try {
        setSaveState("saving");
        const res = await fetch(`${API}/session`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(summary),
        });
        if (!res.ok) throw new Error("save failed");
        setSaveState("saved");
        setTimeout(() => setSaveState(""), 2500);
      } catch {
        setSaveState("error");
      }
    }
  };

  const isCalibrating =
    running && (result.state === "calibrating" || result.state === "idle");
  const isMeasuring = running && result.state === "measuring";

  return (
    <div className="mx-auto grid max-w-6xl gap-6 px-4 py-6 lg:grid-cols-[1.2fr_1fr]">
      {/* Left: camera + waveform */}
      <div className="space-y-4">
        <CameraView
          ref={videoRef}
          rois={running ? result.rois : []}
          faceFound={!running || result.face_found}
        />
        <WaveformChart waveform={result.waveform} active={isMeasuring} />
      </div>

      {/* Right: readout panel */}
      <div className="flex flex-col gap-5 rounded-2xl border border-ink-500/60 bg-ink-800/50 p-6 backdrop-blur">
        <div className="flex min-h-[180px] items-center justify-center">
          {isCalibrating ? (
            <CalibrationRing progress={result.progress} />
          ) : (
            <BpmDisplay
              bpm={result.bpm}
              state={running ? result.state : "idle"}
              instantaneous={result.instantaneous_bpm}
            />
          )}
        </div>

        <SignalQuality
          quality={result.signal_quality}
          state={running ? result.state : "idle"}
          message={running ? result.message : "Press Start to begin."}
        />

        {running && (
          <div className="grid grid-cols-2 gap-3 text-center">
            <Stat label="Sample rate" value={`${result.fps || 0} fps`} />
            <Stat
              label="Face"
              value={result.face_found ? "Tracked" : "Lost"}
              warn={!result.face_found}
            />
          </div>
        )}

        <div className="mt-auto flex flex-col gap-3">
          {error && (
            <div className="rounded-lg border border-rose-700/50 bg-rose-950/40 px-3 py-2 text-sm text-rose-200">
              {error}
            </div>
          )}
          {!running ? (
            <button
              onClick={start}
              className="w-full rounded-xl bg-pulse px-4 py-3 font-semibold text-ink-900 transition hover:bg-cyan-300"
            >
              Start Monitoring
            </button>
          ) : (
            <button
              onClick={handleStop}
              className="w-full rounded-xl border border-rose-600/60 bg-rose-950/40 px-4 py-3 font-semibold text-rose-200 transition hover:bg-rose-900/50"
            >
              Stop &amp; Save Session
            </button>
          )}
          {saveState === "saving" && (
            <p className="text-center text-xs text-slate-400">Saving session…</p>
          )}
          {saveState === "saved" && (
            <p className="text-center text-xs text-emerald-300">
              Session saved to history ✓
            </p>
          )}
          {saveState === "error" && (
            <p className="text-center text-xs text-rose-300">
              Could not save session.
            </p>
          )}
        </div>

        <p className="text-center text-[11px] leading-relaxed text-slate-500">
          Not a medical device. Estimates are sensitive to lighting and motion.
        </p>
      </div>
    </div>
  );
}

function Stat({ label, value, warn }) {
  return (
    <div className="rounded-lg border border-ink-500/50 bg-ink-700/40 px-3 py-2">
      <div className="text-[10px] font-mono uppercase tracking-widest text-slate-500">
        {label}
      </div>
      <div
        className={`font-mono text-sm font-semibold ${
          warn ? "text-rose-300" : "text-slate-200"
        }`}
      >
        {value}
      </div>
    </div>
  );
}
