/**
 * Calibration progress ring shown during the cold-start period (~first 6-10s)
 * while the rolling buffer fills up enough to produce a trustworthy estimate.
 */
export default function CalibrationRing({ progress = 0 }) {
  const size = 132;
  const stroke = 8;
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - Math.max(0, Math.min(1, progress)));

  return (
    <div className="flex flex-col items-center justify-center">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke="rgba(148,163,184,0.15)"
            strokeWidth={stroke}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke="#22d3ee"
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={circ}
            strokeDashoffset={offset}
            style={{ transition: "stroke-dashoffset 0.4s ease" }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-mono text-2xl font-bold text-pulse">
            {Math.round(progress * 100)}%
          </span>
          <span className="mt-1 text-[10px] font-mono uppercase tracking-widest text-slate-400 animate-shimmer">
            Calibrating
          </span>
        </div>
      </div>
      <p className="mt-4 max-w-xs text-center text-sm text-slate-400">
        Hold still and keep your face evenly lit while we lock onto your pulse…
      </p>
    </div>
  );
}
