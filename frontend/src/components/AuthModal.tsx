import { useState } from "react";
import { X } from "lucide-react";
import { api } from "../lib/api";
import { useAppStore } from "../lib/store";

export function AuthModal() {
  const { authModalOpen, setAuthModalOpen, setAuth, addToast } = useAppStore();
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [favoriteTeam, setFavoriteTeam] = useState("IND");
  const [loading, setLoading] = useState(false);

  if (!authModalOpen) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      if (mode === "signup") {
        const res = await api.signup({
          username,
          email,
          password,
          favorite_team: favoriteTeam,
        });
        setAuth(res.access_token, res.user);
        addToast(`Welcome to Krikbuzz Live, ${res.user.username}!`, "success");
      } else {
        const res = await api.login({
          username_or_email: username,
          password,
        });
        setAuth(res.access_token, res.user);
        addToast(`Signed in as ${res.user.username}`, "success");
      }
      setAuthModalOpen(false);
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Authentication failed", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Authentication"
    >
      <div className="glass-panel relative w-full max-w-md rounded-2xl p-6 shadow-2xl">
        <button
          type="button"
          onClick={() => setAuthModalOpen(false)}
          aria-label="Close modal"
          className="absolute right-4 top-4 rounded-lg p-1 text-slate-400 hover:bg-white/10 hover:text-white"
        >
          <X className="h-4 w-4" />
        </button>

        <h2 className="font-display text-xl font-bold text-white">
          {mode === "login" ? "Sign in to Krikbuzz Live" : "Create Fan Account"}
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Predict overs, join live fan chat, and compete on the leaderboard.
        </p>

        <div className="mt-4 flex rounded-xl border border-white/10 bg-white/5 p-1 text-xs">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`flex-1 rounded-lg py-1.5 font-medium transition ${
              mode === "login" ? "bg-emerald-500 text-slate-950" : "text-slate-300"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode("signup")}
            className={`flex-1 rounded-lg py-1.5 font-medium transition ${
              mode === "signup" ? "bg-emerald-500 text-slate-950" : "text-slate-300"
            }`}
          >
            Sign Up
          </button>
        </div>

        <form onSubmit={submit} className="mt-4 space-y-3 text-xs">
          <div>
            <label className="mb-1 block text-slate-300">
              {mode === "login" ? "Username or Email" : "Username"}
            </label>
            <input
              type="text"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder={mode === "login" ? "CricketOracle or email" : "Choose a username"}
              className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-white outline-none focus:border-emerald-400/50"
            />
          </div>

          {mode === "signup" && (
            <>
              <div>
                <label className="mb-1 block text-slate-300">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="fan@example.com"
                  className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-white outline-none focus:border-emerald-400/50"
                />
              </div>
              <div>
                <label className="mb-1 block text-slate-300">Favorite Team</label>
                <select
                  value={favoriteTeam}
                  onChange={(e) => setFavoriteTeam(e.target.value)}
                  className="w-full rounded-xl border border-white/10 bg-[#0d1424] px-3 py-2 text-white outline-none focus:border-emerald-400/50"
                >
                  <option value="IND">India (IND)</option>
                  <option value="AUS">Australia (AUS)</option>
                </select>
              </div>
            </>
          )}

          <div>
            <label className="mb-1 block text-slate-300">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-white outline-none focus:border-emerald-400/50"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="mt-2 w-full rounded-xl bg-emerald-500 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-lime-400 disabled:opacity-50"
          >
            {loading ? "Please wait…" : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>
      </div>
    </div>
  );
}
