import { Sparkles } from "lucide-react";
import { useAppStore } from "../lib/store";
import type { BallEvent } from "../types/match";

function ballBadge(b: BallEvent): { label: string; cls: string } {
  if (b.is_wicket) return { label: "W", cls: "bg-red-500 text-white" };
  if (b.is_six) return { label: "6", cls: "bg-lime-400 text-slate-950 font-bold" };
  if (b.is_four) return { label: "4", cls: "bg-emerald-500 text-slate-950 font-bold" };
  if (b.extra_type === "wide") return { label: "WD", cls: "bg-amber-500/20 text-amber-300 border border-amber-400/40" };
  if (b.extra_type === "noball") return { label: "NB", cls: "bg-amber-500/20 text-amber-300 border border-amber-400/40" };
  if (b.runs_batter === 0) return { label: "•", cls: "bg-white/10 text-slate-300" };
  return { label: String(b.runs_batter), cls: "bg-sky-500/20 text-sky-200 border border-sky-400/30" };
}

export function CommentaryFeed() {
  const liveBalls = useAppStore((s) => s.liveBalls);
  const recentStrip = liveBalls.slice(-18);
  const feed = [...liveBalls].reverse();

  return (
    <div className="glass-panel rounded-2xl p-5">
      <div className="flex items-center justify-between border-b border-white/10 pb-3">
        <h2 className="font-display text-base font-bold text-white">Ball-by-Ball Commentary</h2>
        <span className="flex items-center gap-1 text-xs text-lime-300">
          <Sparkles className="h-3.5 w-3.5" /> AI Broadcast Feed
        </span>
      </div>

      {/* Horizontal recent balls strip */}
      <div className="scrollbar-thin mt-3 flex items-center gap-2 overflow-x-auto pb-2">
        {recentStrip.map((b) => {
          const badge = ballBadge(b);
          return (
            <div key={b.seq} className="flex shrink-0 flex-col items-center gap-1">
              <span
                className={`flex h-8 w-8 items-center justify-center rounded-full text-xs ${badge.cls}`}
              >
                {badge.label}
              </span>
              <span className="text-[10px] text-slate-500">{b.overs_display}</span>
            </div>
          );
        })}
      </div>

      {/* Chronological feed */}
      <div className="scrollbar-thin mt-3 max-h-[340px] space-y-2.5 overflow-y-auto pr-1">
        {feed.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-400">
            Waiting for the next delivery…
          </div>
        ) : (
          feed.map((b) => {
            const badge = ballBadge(b);
            return (
              <div
                key={b.seq}
                className="rounded-xl border border-white/5 bg-white/[0.02] p-3 transition hover:border-white/15"
              >
                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span
                      className={`flex h-6 w-6 items-center justify-center rounded-full text-[11px] ${badge.cls}`}
                    >
                      {badge.label}
                    </span>
                    <span className="font-semibold text-white">Ov {b.overs_display}</span>
                    <span className="text-slate-400">
                      {b.bowler} to {b.batsman}
                    </span>
                  </div>
                  <span className="font-mono text-slate-400">
                    {b.total_runs}/{b.total_wickets}
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-200">
                  {b.ai_commentary || b.commentary}
                </p>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
