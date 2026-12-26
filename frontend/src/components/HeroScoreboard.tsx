import { MapPin, Play } from "lucide-react";
import type { MatchSnapshot } from "../types/match";
import { api } from "../lib/api";
import { useAppStore } from "../lib/store";

export function HeroScoreboard({ snapshot }: { snapshot: MatchSnapshot }) {
  const { match, current_innings: inn } = snapshot;
  const addToast = useAppStore((s) => s.addToast);

  const handleSim = async (outcome: string) => {
    try {
      await api.simulateBall(match.id, outcome);
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Simulation failed", "error");
    }
  };

  const inn1 = match.innings.find((i) => i.innings_number === 1);
  const runsNeeded =
    inn && inn.target_runs ? Math.max(0, inn.target_runs - inn.runs) : null;
  const ballsLeft = inn ? Math.max(0, match.overs_limit * 6 - inn.legal_balls) : 0;

  return (
    <section className="glass-panel rounded-2xl p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-medium text-emerald-400">
            <span className="uppercase tracking-wider">{match.tournament}</span>
            <span className="text-slate-600">•</span>
            <span className="flex items-center gap-1 text-slate-400">
              <MapPin className="h-3 w-3" /> {match.venue}
            </span>
          </div>
          <h1 className="mt-1 font-display text-xl font-bold text-white sm:text-2xl">
            {match.title}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full border border-lime-400/30 bg-lime-400/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-lime-300">
            {match.status === "live" ? "In Play • Live" : match.status}
          </span>
          <div className="flex items-center gap-1 rounded-xl border border-white/10 bg-white/5 p-1">
            <button
              type="button"
              onClick={() => handleSim("auto")}
              className="flex items-center gap-1 rounded-lg bg-emerald-500/20 px-2.5 py-1 text-xs font-medium text-emerald-300 transition hover:bg-emerald-500/30"
              title="Simulate next delivery immediately"
            >
              <Play className="h-3 w-3" /> Ball
            </button>
            <button
              type="button"
              onClick={() => handleSim("6")}
              className="rounded-lg px-2 py-1 text-xs font-semibold text-lime-300 transition hover:bg-white/10"
            >
              6
            </button>
            <button
              type="button"
              onClick={() => handleSim("4")}
              className="rounded-lg px-2 py-1 text-xs font-semibold text-emerald-300 transition hover:bg-white/10"
            >
              4
            </button>
            <button
              type="button"
              onClick={() => handleSim("W")}
              className="rounded-lg px-2 py-1 text-xs font-semibold text-red-400 transition hover:bg-white/10"
            >
              W
            </button>
          </div>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3 md:items-center">
        {/* Team A & Team B Score */}
        <div className="flex items-center justify-between rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sky-500/20 font-display text-sm font-bold text-sky-300 ring-1 ring-sky-400/30">
              {match.team_a_short}
            </div>
            <div>
              <div className="text-sm font-semibold text-white">{match.team_a}</div>
              <div className="text-xs text-emerald-400">
                {inn?.batting_team === match.team_a ? "Batting" : "Bowling"}
              </div>
            </div>
          </div>
          <div className="text-right">
            <div className="font-display text-2xl font-bold text-white">
              {inn && inn.batting_team === match.team_a
                ? `${inn.runs}/${inn.wickets}`
                : inn1 && inn1.batting_team === match.team_a
                  ? `${inn1.runs}/${inn1.wickets}`
                  : "—"}
            </div>
            <div className="text-xs text-slate-400">
              {inn && inn.batting_team === match.team_a ? `(${inn.overs_display} ov)` : ""}
            </div>
          </div>
        </div>

        {/* Team B */}
        <div className="flex items-center justify-between rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-amber-500/20 font-display text-sm font-bold text-amber-300 ring-1 ring-amber-400/30">
              {match.team_b_short}
            </div>
            <div>
              <div className="text-sm font-semibold text-white">{match.team_b}</div>
              <div className="text-xs text-slate-400">
                {inn?.batting_team === match.team_b ? "Batting" : "Bowling"}
              </div>
            </div>
          </div>
          <div className="text-right">
            <div className="font-display text-2xl font-bold text-slate-200">
              {inn1 && inn1.batting_team === match.team_b
                ? `${inn1.runs}/${inn1.wickets}`
                : "—"}
            </div>
            <div className="text-xs text-slate-400">
              {inn1 && inn1.batting_team === match.team_b ? `(${inn1.overs_display} ov)` : ""}
            </div>
          </div>
        </div>

        {/* CRR / RRR / Chase Equation */}
        <div className="flex flex-col justify-center rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-4 py-3">
          <div className="flex items-center justify-between text-xs text-slate-300">
            <span>
              CRR: <strong className="text-white">{inn?.run_rate.toFixed(2) ?? "0.00"}</strong>
            </span>
            {inn?.required_run_rate !== null && inn?.required_run_rate !== undefined && (
              <span>
                RRR: <strong className="text-lime-300">{inn.required_run_rate.toFixed(2)}</strong>
              </span>
            )}
            <span>
              Target: <strong className="text-white">{inn?.target_runs ?? "—"}</strong>
            </span>
          </div>
          <div className="mt-1.5 text-xs font-medium text-lime-300">
            {runsNeeded !== null
              ? runsNeeded === 0
                ? `${inn?.batting_team} won the match!`
                : `${inn?.batting_team} need ${runsNeeded} runs in ${ballsLeft} balls`
              : match.toss_info}
          </div>
        </div>
      </div>
    </section>
  );
}
