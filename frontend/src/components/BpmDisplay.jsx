import { useEffect, useState } from "react";

/**
 * Large animated BPM readout. The number pulses in sync with the detected
 * heart rate: we re-trigger a "beat" CSS animation on an interval derived from
 * the current BPM, giving the satisfying "I can see my heartbeat" feedback.
 */
export default function BpmDisplay({ bpm, state, instantaneous }) {
  const [beat, setBeat] = useState(false);

  useEffect(() => {
    if (state !== "measuring" || !bpm) return;
    const periodMs = (60 / bpm) * 1000;
    const id = setInterval(() => {
      setBeat(true);
      setTimeout(() => setBeat(false), Math.min(periodMs * 0.4, 350));
    }, periodMs);
    return () => clearInterval(id);
  }, [bpm, state]);

  const measuring = state === "measuring" && bpm != null;

  return (
    <div className="flex flex-col items-center justify-center">
      <div className="mb-1 text-xs font-mono uppercase tracking-[0.25em] text-slate-400">
        Heart Rate
      </div>
      <div className="flex items-baseline gap-2">
        <span
          className={`tabular-nums font-mono text-7xl font-bold leading-none transition-transform duration-150 ${
            measuring ? "text-pulse" : "text-slate-600"
          } ${beat ? "animate-beat" : ""}`}
          style={
            measuring
              ? { textShadow: "0 0 24px rgba(34,211,238,0.45)" }
              : undefined
          }
        >
          {measuring ? Math.round(bpm) : "––"}
        </span>
        <span className="text-lg font-medium text-slate-500">BPM</span>
      </div>

      {/* Heart icon that beats with the pulse */}
      <svg
        viewBox="0 0 24 24"
        className={`mt-3 h-7 w-7 ${
          measuring ? "fill-rose-500" : "fill-slate-700"
        } ${beat ? "animate-beat" : ""}`}
      >
        <path d="M12 21s-6.7-4.35-9.33-8.07C.9 10.27 1.4 6.6 4.2 5.2c2.05-1.02 4.2-.2 5.3 1.3L12 9l2.5-2.5c1.1-1.5 3.25-2.32 5.3-1.3 2.8 1.4 3.3 5.07 1.53 7.73C18.7 16.65 12 21 12 21z" />
      </svg>

      {measuring && instantaneous != null && (
        <div className="mt-2 text-[11px] font-mono text-slate-500">
          instant: {Math.round(instantaneous)} bpm
        </div>
      )}
    </div>
  );
}
