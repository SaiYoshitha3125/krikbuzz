import { AlertCircle } from "lucide-react";
import type { MatchSnapshot } from "../types/match";
import { ProviderStatusBadge, formatLastUpdated } from "./HeroScoreboard";

export function LiveScorecard({ snapshot }: { snapshot: MatchSnapshot }) {
  const { current_innings: inn, partnership, batsmen, bowlers, data_availability } = snapshot;

  const activeBatsmen = batsmen.filter((b) => !b.is_out);
  const recentBowlers = bowlers.slice(-3).reverse();
  const providerStatus = snapshot.provider_status ?? snapshot.match.provider_status ?? "LIVE";
  const lastUpdatedAt = snapshot.last_updated_at ?? snapshot.match.last_updated_at;

  const scorecardUnavailable =
    data_availability?.scorecard_available === false ||
    (batsmen.length === 0 && bowlers.length === 0);

  return (
    <div className="glass-panel rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="font-display text-base font-bold text-white">Live Scorecard</h2>
            <ProviderStatusBadge status={providerStatus} />
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            {inn
              ? `${inn.batting_team} • ${inn.runs}/${inn.wickets} (${inn.overs_display} ov) • Extras: ${inn.extras}`
              : snapshot.match.status === "upcoming"
                ? "Match has not started yet"
                : "Waiting for innings data"}
          </p>
        </div>
        {!scorecardUnavailable && (
          <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
            Partnership: <strong className="text-white">{partnership.runs}</strong> ({partnership.balls}b)
          </div>
        )}
      </div>

      {scorecardUnavailable ? (
        <div className="mt-4 flex flex-col items-center justify-center rounded-xl border border-white/10 bg-white/[0.02] px-4 py-8 text-center">
          <AlertCircle className="h-6 w-6 text-amber-400" />
          <p className="mt-2 text-sm font-medium text-white">
            Scorecard data unavailable
          </p>
          <p className="mt-1 max-w-md text-xs text-slate-400">
            {data_availability?.message ||
              (snapshot.match.status === "upcoming"
                ? "Player batting and bowling figures will appear once the match begins."
                : "Detailed batting and bowling stats are currently unavailable or delayed from the live provider.")}
          </p>
          <span className="mt-2 text-[11px] text-slate-500">
            Last updated: {formatLastUpdated(lastUpdatedAt)}
          </span>
        </div>
      ) : (
        <>
          {/* Batsmen Table */}
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 text-slate-400">
                  <th className="pb-2 font-medium">Batter</th>
                  <th className="pb-2 text-right font-medium">R</th>
                  <th className="pb-2 text-right font-medium">B</th>
                  <th className="pb-2 text-right font-medium">4s</th>
                  <th className="pb-2 text-right font-medium">6s</th>
                  <th className="pb-2 text-right font-medium">SR</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {batsmen.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-4 text-center text-slate-500">
                      No batting figures available yet.
                    </td>
                  </tr>
                ) : (
                  (activeBatsmen.length > 0 ? activeBatsmen : batsmen.slice(-2)).map((b) => (
                    <tr key={b.name} className="text-slate-200">
                      <td className="py-2 font-medium">
                        <span className="text-white">{b.name}</span>
                        {b.on_strike && (
                          <span className="ml-1.5 inline-block h-1.5 w-1.5 rounded-full bg-lime-400" />
                        )}
                      </td>
                      <td className="py-2 text-right font-semibold text-white">{b.runs}</td>
                      <td className="py-2 text-right text-slate-400">{b.balls}</td>
                      <td className="py-2 text-right text-slate-400">{b.fours}</td>
                      <td className="py-2 text-right text-slate-400">{b.sixes}</td>
                      <td className="py-2 text-right text-emerald-300">
                        {b.strike_rate.toFixed(1)}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Bowlers Table */}
          <div className="mt-5 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 text-slate-400">
                  <th className="pb-2 font-medium">Bowler</th>
                  <th className="pb-2 text-right font-medium">O</th>
                  <th className="pb-2 text-right font-medium">M</th>
                  <th className="pb-2 text-right font-medium">R</th>
                  <th className="pb-2 text-right font-medium">W</th>
                  <th className="pb-2 text-right font-medium">ECON</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {recentBowlers.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-4 text-center text-slate-500">
                      No bowling figures available yet.
                    </td>
                  </tr>
                ) : (
                  recentBowlers.map((bw) => (
                    <tr key={bw.name} className="text-slate-200">
                      <td className="py-2 font-medium text-white">{bw.name}</td>
                      <td className="py-2 text-right text-slate-300">{bw.overs}</td>
                      <td className="py-2 text-right text-slate-400">{bw.maidens}</td>
                      <td className="py-2 text-right text-slate-300">{bw.runs}</td>
                      <td className="py-2 text-right font-semibold text-lime-300">{bw.wickets}</td>
                      <td className="py-2 text-right text-slate-300">{bw.economy.toFixed(2)}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
