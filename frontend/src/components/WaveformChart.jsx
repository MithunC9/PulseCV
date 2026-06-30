import { useEffect, useRef } from "react";

/**
 * Live rPPG waveform — the "wow, I can see my pulse" visual.
 *
 * We draw the filtered, normalised signal the backend sends on each update onto
 * a canvas. A lightweight canvas (rather than a heavier chart lib re-render per
 * frame) keeps this buttery smooth at 15 fps. The trace is the band-passed
 * green-channel signal: the bumps you see ARE individual heartbeats.
 */
export default function WaveformChart({ waveform = [], active }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    // Midline.
    ctx.strokeStyle = "rgba(148,163,184,0.15)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, h / 2);
    ctx.lineTo(w, h / 2);
    ctx.stroke();

    if (!waveform.length || !active) return;

    // Map samples across the width; values are normalised to roughly [-3, 3].
    const n = waveform.length;
    const amp = h * 0.42;
    const scale = 1 / 3; // compress the normalised range into the canvas

    // Glow underlay.
    ctx.lineJoin = "round";
    ctx.strokeStyle = "rgba(34,211,238,0.25)";
    ctx.lineWidth = 6;
    drawTrace(ctx, waveform, w, h, n, amp, scale);

    // Crisp line.
    ctx.strokeStyle = "#22d3ee";
    ctx.lineWidth = 2;
    drawTrace(ctx, waveform, w, h, n, amp, scale);

    // Leading dot.
    const lastX = w;
    const lastY = h / 2 - waveform[n - 1] * amp * scale;
    ctx.fillStyle = "#67e8f9";
    ctx.beginPath();
    ctx.arc(lastX - 2, lastY, 3, 0, Math.PI * 2);
    ctx.fill();
  }, [waveform, active]);

  return (
    <div className="grid-bg relative h-40 w-full overflow-hidden rounded-xl border border-ink-500/60 bg-ink-800/60">
      <canvas ref={canvasRef} className="absolute inset-0 h-full w-full" />
      {!active && (
        <div className="absolute inset-0 flex items-center justify-center text-xs font-mono uppercase tracking-widest text-slate-600">
          waveform idle
        </div>
      )}
      <div className="absolute left-3 top-2 text-[10px] font-mono uppercase tracking-widest text-slate-500">
        rPPG signal
      </div>
    </div>
  );
}

function drawTrace(ctx, data, w, h, n, amp, scale) {
  ctx.beginPath();
  for (let i = 0; i < n; i++) {
    const x = (i / (n - 1)) * w;
    const y = h / 2 - data[i] * amp * scale;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
}
