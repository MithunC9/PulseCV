import { NavLink, Route, Routes } from "react-router-dom";
import Monitor from "./pages/Monitor";
import History from "./pages/History";

export default function App() {
  return (
    <div className="min-h-full">
      <header className="sticky top-0 z-10 border-b border-ink-500/50 bg-ink-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2">
            <PulseLogo />
            <div>
              <h1 className="text-lg font-bold tracking-tight text-slate-100">
                Pulse<span className="text-pulse">CV</span>
              </h1>
              <p className="-mt-1 text-[10px] font-mono uppercase tracking-widest text-slate-500">
                Contactless heart rate
              </p>
            </div>
          </div>
          <nav className="flex gap-1">
            <Tab to="/">Monitor</Tab>
            <Tab to="/history">History</Tab>
          </nav>
        </div>
      </header>

      <main>
        <Routes>
          <Route path="/" element={<Monitor />} />
          <Route path="/history" element={<History />} />
        </Routes>
      </main>
    </div>
  );
}

function Tab({ to, children }) {
  return (
    <NavLink
      to={to}
      end
      className={({ isActive }) =>
        `rounded-lg px-4 py-2 text-sm font-medium transition ${
          isActive
            ? "bg-pulse/15 text-pulse"
            : "text-slate-400 hover:bg-ink-700/50 hover:text-slate-200"
        }`
      }
    >
      {children}
    </NavLink>
  );
}

function PulseLogo() {
  return (
    <svg viewBox="0 0 24 24" className="h-7 w-7" fill="none">
      <path
        d="M2 12h4l2-6 4 12 2-6h8"
        stroke="#22d3ee"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
