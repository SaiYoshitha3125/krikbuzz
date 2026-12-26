import { Flame, ShieldAlert, Trophy } from "lucide-react";
import { useAppStore } from "../lib/store";

export function MatchTimeline() {
  const liveBalls = useAppStore((s) => s.liveBalls);

  const milestones = [...liveBalls]
    .filter(
      (b) =>
        b.is_wicket ||
        b.is_six ||
        b.is_four ||
        (b.is_legal && b.legal_ball_number > 0 && b.legal_ball_number % 6 === 0)
    )
    .reverse()
    .slice(0, 14);

  return (
    <div className="glass-panel rounded-2xl p-5">
      <div className="flex items-center justify-between border-b border-white/10 pb-3">
        <h2 className="font-display text-base font-bold text-white">Match Timeline</h2>
        <span className="text-xs text-slate-400">Key Moments</span>
      </div>

      <div className="scrollbar-thin mt-3 max-h-[290px] space-y-2.5 overflow-y-auto pr-1">
        {milestones.length === 0 ? (
          <div className="py-6 text-center text-xs text-slate-400">
            No key events recorded yet.
          </div>
        ) : (
          milestones.map((b) => {
            const isOverEnd = b.is_legal && b.legal_ball_number % 6 === 0;
            return (
              <div
                key={b.seq}
                className="flex items-start gap-3 rounded-xl border border-white/5 bg-white/[0.02] p-2.5 text-xs"
              >
                <div className="mt-0.5">
                  {b.is_wicket ? (
                    <ShieldAlert className="h-4 w-4 text-red-400" />
                  ) : b.is_six || b.is_four ? (
                    <Flame className="h-4 w-4 text-lime-400" />
                  ) : (
                    <Trophy className="h-4 w-4 text-emerald-400" />
                  )}
                </div>
                <div className="flex-1">
                  <div className="flex items-center justify-between font-medium text-white">
                    <span>
                      {b.is_wicket
                        ? `Wicket — ${b.dismissed_player}`
                        : b.is_six
                          ? `SIX by ${b.batsman}`
                          : b.is_four
                            ? `FOUR by ${b.batsman}`
                            : isOverEnd
                              ? `End of Over ${b.over_number}`
                              : "Milestone"}
                    </span>
                    <span className="text-slate-400">Ov {b.overs_display}</span>
                  </div>
                  <p className="mt-0.5 text-slate-400">
                    Score: {b.total_runs}/{b.total_wickets}
                  </p>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
