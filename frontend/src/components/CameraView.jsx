import { forwardRef } from "react";

/**
 * Live camera view with ROI overlay rectangles.
 *
 * The backend returns ROI boxes as fractions of the frame (0..1), so we can
 * position them as percentages over the mirrored video regardless of display
 * size. The video is mirrored (scale-x -1) so it feels like a mirror; the ROI
 * boxes are mirrored to match.
 */
const CameraView = forwardRef(function CameraView({ rois = [], faceFound }, ref) {
  return (
    <div className="relative w-full overflow-hidden rounded-2xl border border-ink-500/60 bg-black shadow-2xl">
      <video
        ref={ref}
        playsInline
        muted
        className="w-full -scale-x-100 object-cover"
        style={{ aspectRatio: "4 / 3" }}
      />

      {/* ROI overlay layer (also mirrored to align with the video) */}
      <div className="pointer-events-none absolute inset-0 -scale-x-100">
        {rois.map((r, i) => (
          <div
            key={r.name + i}
            className="absolute rounded border-2 border-pulse/80 shadow-[0_0_12px_rgba(34,211,238,0.5)]"
            style={{
              left: `${r.x * 100}%`,
              top: `${r.y * 100}%`,
              width: `${r.w * 100}%`,
              height: `${r.h * 100}%`,
            }}
          >
            <span className="absolute -top-5 left-0 -scale-x-100 text-[10px] font-mono uppercase tracking-wider text-pulse/90">
              {r.name.replace("_", " ")}
            </span>
          </div>
        ))}
      </div>

      {/* No-face banner */}
      {!faceFound && (
        <div className="absolute inset-x-0 bottom-0 bg-rose-900/70 px-4 py-2 text-center text-sm font-medium text-rose-100 backdrop-blur">
          No face detected — center your face in the frame
        </div>
      )}

      {/* Corner framing marks for the instrument aesthetic */}
      <Corner className="left-3 top-3 border-l-2 border-t-2" />
      <Corner className="right-3 top-3 border-r-2 border-t-2" />
      <Corner className="left-3 bottom-3 border-l-2 border-b-2" />
      <Corner className="right-3 bottom-3 border-r-2 border-b-2" />
    </div>
  );
});

function Corner({ className }) {
  return (
    <div
      className={`pointer-events-none absolute h-5 w-5 border-pulse/40 ${className}`}
    />
  );
}

export default CameraView;
