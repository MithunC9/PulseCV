import { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";

const API = "http://127.0.0.1:8000";

export default function History() {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetch(`${API}/sessions`)
      .then((r) => {
        if (!r.ok) throw new Error("failed");
        return r.json();
      })
      .then((data) => setSessions(data))
      .catch(() => setError("Could not load history — is the backend running?"))
      .finally(() => setLoading(false));
  }, []);

  // Oldest -> newest for the trend chart.
  const chartData = [...sessions]
    .reverse()
    .map((s, i) => ({
      idx: i + 1,
      avg: s.avg_bpm,
      label: new Date(s.timestamp).toLocaleDateString(),
    }));

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <h2 className="mb-1 text-2xl font-bold text-slate-100">Reading History</h2>
      <p className="mb-6 text-sm text-slate-400">
        Past measurement sessions, stored locally on your machine.
      </p>

      {loading && <p className="text-slate-400">Loading…</p>}
      {error && (
        <div className="rounded-lg border border-rose-700/50 bg-rose-950/40 px-4 py-3 text-rose-200">
          {error}
        </div>
      )}

      {!loading && !error && sessions.length === 0 && (
        <div className="rounded-xl border border-ink-500/60 bg-ink-800/50 px-6 py-12 text-center text-slate-400">
          No sessions yet. Record one from the Monitor tab.
        </div>
      )}

      {chartData.length > 1 && (
        <div className="mb-8 h-64 rounded-2xl border border-ink-500/60 bg-ink-800/50 p-4">
          <div className="mb-2 text-xs font-mono uppercase tracking-widest text-slate-400">
            Average BPM over time
          </div>
          <ResponsiveContainer width="100%" height="85%">
            <LineChart data={chartData}>
              <CartesianGrid stroke="rgba(148,163,184,0.1)" />
              <XAxis dataKey="idx" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} domain={["dataMin - 10", "dataMax + 10"]} />
              <Tooltip
                contentStyle={{
                  background: "#0b1018",
                  border: "1px solid #26334a",
                  borderRadius: 8,
                  color: "#e2e8f0",
                }}
              />
              <Line
                type="monotone"
                dataKey="avg"
                stroke="#22d3ee"
                strokeWidth={2}
                dot={{ r: 3, fill: "#22d3ee" }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {sessions.length > 0 && (
        <div className="overflow-hidden rounded-2xl border border-ink-500/60">
          <table className="w-full text-left text-sm">
            <thead className="bg-ink-700/60 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Avg</th>
                <th className="px-4 py-3">Min</th>
                <th className="px-4 py-3">Max</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Quality</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-600/50">
              {sessions.map((s) => (
                <tr key={s.id} className="bg-ink-800/30 hover:bg-ink-700/30">
                  <td className="px-4 py-3 text-slate-300">
                    {new Date(s.timestamp).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 font-mono font-semibold text-pulse">
                    {s.avg_bpm}
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-400">{s.min_bpm}</td>
                  <td className="px-4 py-3 font-mono text-slate-400">{s.max_bpm}</td>
                  <td className="px-4 py-3 text-slate-400">
                    {Math.round(s.duration_seconds)}s
                  </td>
                  <td className="px-4 py-3">
                    <QualityBadge q={s.signal_quality_avg} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function QualityBadge({ q }) {
  let cls = "bg-rose-900/50 text-rose-200";
  if (q >= 0.5) cls = "bg-emerald-900/50 text-emerald-200";
  else if (q >= 0.25) cls = "bg-amber-900/50 text-amber-200";
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${cls}`}>
      {Math.round(q * 100)}%
    </span>
  );
}
