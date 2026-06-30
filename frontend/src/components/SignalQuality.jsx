/**
 * Signal-quality indicator: a colored bar + badge.
 *   red    = poor signal (don't trust the number)
 *   yellow = calibrating / stabilising
 *   green  = stable, trustworthy reading
 *
 * Honesty matters here: we surface the backend's quality score directly rather
 * than hiding it, so the user knows when a reading is reliable.
 */
export default function SignalQuality({ quality = 0, state, message }) {
  let color, label, barColor;
  if (state === "calibrating" || state === "idle") {
    color = "text-amber-300";
    barColor = "bg-amber-400";
    label = "Calibrating";
  } else if (state === "lost" || quality < 0.25) {
    color = "text-rose-300";
    barColor = "bg-rose-500";
    label = "Poor signal";
  } else if (quality < 0.5) {
    color = "text-amber-300";
    barColor = "bg-amber-400";
    label = "Stabilising";
  } else {
    color = "text-emerald-300";
    barColor = "bg-emerald-400";
    label = "Stable";
  }

  const pct = Math.round(Math.max(0, Math.min(1, quality)) * 100);

  return (
    <div className="w-full">
      <div className="mb-2 flex items-center justify-between">
        <span className="text-xs font-mono uppercase tracking-widest text-slate-400">
          Signal Quality
        </span>
        <span className={`text-xs font-semibold ${color}`}>{label}</span>
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-ink-600">
        <div
          className={`h-full rounded-full transition-all duration-500 ${barColor}`}
          style={{ width: `${state === "measuring" ? pct : 15}%` }}
        />
      </div>
      {message && (
        <p className="mt-2 text-xs text-slate-400">{message}</p>
      )}
    </div>
  );
}
