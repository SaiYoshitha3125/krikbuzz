import { useQuery } from "@tanstack/react-query";
import { Crown, Flame, Trophy } from "lucide-react";
import { api } from "../lib/api";

export function LeaderboardPanel({ matchId }: { matchId: string }) {
  const { data: entries = [], isLoading } = useQuery({
    queryKey: ["leaderboard", matchId],
    queryFn: () => api.getLeaderboard(matchId),
    refetchInterval: 10000,
  });

  const top3 = entries.slice(0, 3);
  const podiumOrder = [top3[1], top3[0], top3[2]].filter(Boolean);

  return (
    <div className="glass-panel rounded-2xl p-5">
      <div className="flex items-center justify-between border-b border-white/10 pb-3">
        <div className="flex items-center gap-2">
          <Trophy className="h-4 w-4 text-amber-400" />
          <h2 className="font-display text-base font-bold text-white">Live Leaderboard</h2>
        </div>
        <span className="text-xs text-slate-400">Top Predictors</span>
      </div>

      {isLoading ? (
        <div className="mt-4 space-y-2">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-10 animate-pulse rounded-xl bg-white/5" />
          ))}
        </div>
      ) : entries.length === 0 ? (
        <div className="py-8 text-center text-xs text-slate-400">No leaderboard entries yet.</div>
      ) : (
        <>
          {/* Top 3 Podium */}
          <div className="mt-4 grid grid-cols-3 items-end gap-2">
            {podiumOrder.map((entry) => {
              const isFirst = entry.rank === 1;
              return (
                <div
                  key={entry.user_id}
                  className={`flex flex-col items-center rounded-xl border p-2.5 text-center ${
                    isFirst
                      ? "border-amber-400/40 bg-amber-400/10 py-4"
                      : "border-white/10 bg-white/[0.03]"
                  }`}
                >
                  {isFirst && <Crown className="mb-1 h-4 w-4 text-amber-400" />}
                  <span className="text-[11px] font-bold text-slate-400">#{entry.rank}</span>
                  <span className="mt-0.5 max-w-full truncate text-xs font-semibold text-white">
                    {entry.username}
                  </span>
                  <span className="mt-1 font-display text-sm font-bold text-lime-300">
                    {entry.points} pts
                  </span>
                </div>
              );
            })}
          </div>

          {/* Full Table */}
          <div className="scrollbar-thin mt-4 max-h-56 overflow-y-auto pr-1">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 text-slate-400">
                  <th className="pb-2 font-medium">#</th>
                  <th className="pb-2 font-medium">Fan</th>
                  <th className="pb-2 text-right font-medium">Correct</th>
                  <th className="pb-2 text-right font-medium">Streak</th>
                  <th className="pb-2 text-right font-medium">Pts</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {entries.map((e) => (
                  <tr key={e.user_id} className="text-slate-200">
                    <td className="py-2 font-mono text-slate-400">{e.rank}</td>
                    <td className="py-2 font-medium text-white">{e.username}</td>
                    <td className="py-2 text-right text-slate-300">
                      {e.correct_predictions}/{e.total_predictions}
                    </td>
                    <td className="py-2 text-right">
                      <span className="inline-flex items-center gap-0.5 text-amber-300">
                        <Flame className="h-3 w-3" /> {e.current_streak}
                      </span>
                    </td>
                    <td className="py-2 text-right font-semibold text-lime-300">{e.points}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
