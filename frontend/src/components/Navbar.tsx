import { Activity, LogIn, LogOut, Radio, Sparkles, Trophy, Tv, User as UserIcon } from "lucide-react";
import { useAppStore, type NavSection } from "../lib/store";

const NAV_ITEMS: Array<{ id: NavSection; label: string }> = [
  { id: "home", label: "Home" },
  { id: "ipl-live", label: "IPL Live" },
  { id: "live", label: "Live Matches" },
  { id: "predictions", label: "Predictions" },
  { id: "leaderboard", label: "Leaderboard" },
  { id: "intelligence", label: "Match Intelligence" },
];

export function Navbar({ onNavigate }: { onNavigate: (section: NavSection) => void }) {
  const { user, setAuth, setAuthModalOpen, activeNav, wsStatus, onlineFans } = useAppStore();

  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#070b14]/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-[1440px] items-center justify-between px-4 py-3 sm:px-6">
        <div className="flex items-center gap-6">
          <button
            type="button"
            onClick={() => onNavigate("home")}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-500 to-lime-400 text-slate-950 shadow-lg shadow-emerald-500/20">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <div className="font-display text-base font-bold tracking-tight text-white">
                KRIKBUZZ <span className="text-lime-400">LIVE</span>
              </div>
              <div className="text-[10px] font-medium uppercase tracking-widest text-slate-400">
                AI Match Centre
              </div>
            </div>
          </button>

          <nav className="hidden items-center gap-1 lg:flex" aria-label="Primary Navigation">
            {NAV_ITEMS.map((item) => {
              const active = activeNav === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onNavigate(item.id)}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                    active
                      ? "bg-emerald-500/15 text-lime-300 border border-emerald-500/30"
                      : "text-slate-300 hover:bg-white/5 hover:text-white"
                  }`}
                >
                  {item.label === "IPL Live" && (
                    <Tv className="mr-1.5 inline h-3.5 w-3.5 text-cyan-400" />
                  )}
                  {item.label === "Match Intelligence" && (
                    <Sparkles className="mr-1.5 inline h-3.5 w-3.5 text-lime-400" />
                  )}
                  {item.label === "Leaderboard" && (
                    <Trophy className="mr-1.5 inline h-3.5 w-3.5 text-amber-400" />
                  )}
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          {/* Prominent LIVE indicator */}
          <div className="flex items-center gap-2 rounded-full border border-lime-400/30 bg-lime-400/10 px-3 py-1 text-xs font-semibold text-lime-300">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-lime-400 opacity-75" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-lime-400" />
            </span>
            <span>LIVE</span>
            <span className="hidden text-slate-400 sm:inline">• {onlineFans} watching</span>
          </div>

          <div
            className="hidden items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-slate-300 sm:flex"
            title={`WebSocket: ${wsStatus}`}
          >
            <Radio
              className={`h-3.5 w-3.5 ${
                wsStatus === "connected"
                  ? "text-emerald-400"
                  : wsStatus === "reconnecting"
                    ? "text-amber-400"
                    : "text-slate-400"
              }`}
            />
            <span className="capitalize">{wsStatus}</span>
          </div>

          {user ? (
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-2.5 py-1.5 text-xs">
                <span
                  className="flex h-6 w-6 items-center justify-center rounded-full font-bold text-slate-950"
                  style={{ backgroundColor: user.avatar_color }}
                >
                  {user.username.slice(0, 1).toUpperCase()}
                </span>
                <span className="hidden font-medium text-white sm:inline">{user.username}</span>
                <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                  {user.favorite_team}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setAuth(null, null)}
                aria-label="Sign out"
                className="rounded-lg border border-white/10 p-2 text-slate-400 transition hover:border-red-400/40 hover:text-red-300"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setAuthModalOpen(true)}
              className="flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-lime-400"
            >
              <LogIn className="h-3.5 w-3.5" />
              <span>Sign In</span>
            </button>
          )}
        </div>
      </div>

      {/* Mobile quick nav */}
      <div className="flex gap-1 overflow-x-auto border-t border-white/5 px-4 py-2 lg:hidden">
        {NAV_ITEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => onNavigate(item.id)}
            className={`whitespace-nowrap rounded-lg px-2.5 py-1 text-xs font-medium ${
              activeNav === item.id
                ? "bg-emerald-500/20 text-lime-300"
                : "text-slate-400 hover:text-white"
            }`}
          >
            {item.label}
          </button>
        ))}
        {!user && (
          <button
            type="button"
            onClick={() => setAuthModalOpen(true)}
            className="ml-auto flex items-center gap-1 whitespace-nowrap rounded-lg bg-white/5 px-2.5 py-1 text-xs text-slate-200"
          >
            <UserIcon className="h-3 w-3" /> Account
          </button>
        )}
      </div>
    </header>
  );
}
