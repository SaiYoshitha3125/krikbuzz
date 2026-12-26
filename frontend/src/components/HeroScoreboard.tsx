import { useState } from "react";
import { AlertTriangle, Clock, MapPin, Play, Radio } from "lucide-react";
import type { DataSource, MatchSnapshot, ProviderStatus } from "../types/match";
import { api } from "../lib/api";
import { useAppStore } from "../lib/store";

export function formatLastUpdated(iso?: string | null): string {
  if (!iso) return "—";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function DataSourceBadge({ source }: { source?: DataSource }) {
  const isLiveApi = source === "ipl_live";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider ${
        isLiveApi
          ? "border-cyan-400/35 bg-cyan-400/10 text-cyan-300"
          : "border-amber-400/35 bg-amber-400/10 text-amber-300"
      }`}
    >
      <Radio className="h-3 w-3" />
      {isLiveApi ? "IPL LIVE API" : "DEMO SIMULATOR"}
    </span>
  );
}

export function ProviderStatusBadge({ status }: { status?: ProviderStatus }) {
  const resolved: ProviderStatus = status ?? "LIVE";
  const cls =
    resolved === "LIVE"
      ? "border-lime-400/35 bg-lime-400/10 text-lime-300"
      : resolved === "DELAYED"
        ? "border-amber-400/35 bg-amber-400/10 text-amber-300"
        : "border-red-400/35 bg-red-400/10 text-red-300";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider ${cls}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          resolved === "LIVE"
            ? "bg-lime-400 animate-pulse"
            : resolved === "DELAYED"
              ? "bg-amber-400"
              : "bg-red-400"
        }`}
      />
      {resolved}
    </span>
  );
}

export function TeamLogoBadge({
  logo,
  short,
  tone = "sky",
  size = "md",
}: {
  logo?: string | null;
  short: string;
  tone?: "sky" | "amber";
  size?: "sm" | "md";
}) {
  const [imgError, setImgError] = useState(false);
  const dim = size === "sm" ? "h-8 w-8 text-xs" : "h-11 w-11 text-sm";

  if (logo && !imgError) {
    return (
      <img
        src={logo}
        alt={short}
        onError={() => setImgError(true)}
        className={`${dim} shrink-0 rounded-xl bg-white/10 object-contain p-1 ring-1 ring-white/15`}
      />
    );
  }

  const toneCls =
    tone === "sky"
      ? "bg-sky-500/20 text-sky-300 ring-sky-400/30"
      : "bg-amber-500/20 text-amber-300 ring-amber-400/30";

  return (
    <div
      className={`flex ${dim} shrink-0 items-center justify-center rounded-xl font-display font-bold ring-1 ${toneCls}`}
    >
      {short}
    </div>
  );
}

export function HeroScoreboard({ snapshot }: { snapshot: MatchSnapshot }) {
  const { match, current_innings: inn } = snapshot;
  const addToast = useAppStore((s) => s.addToast);

  const dataSource = snapshot.data_source ?? match.data_source ?? (match.id === "demo" ? "demo" : "ipl_live");
  const providerStatus = snapshot.provider_status ?? match.provider_status ?? "LIVE";
  const lastUpdatedAt = snapshot.last_updated_at ?? match.last_updated_at;
  const isDemo = dataSource === "demo" || match.id === "demo";

  const handleSim = async (outcome: string) => {
    try {
      await api.simulateBall(match.id, outcome);
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Simulation failed", "error");
    }
  };

  const teamAInnings = match.innings
    .filter((i) => i.batting_team === match.team_a || i.batting_team === match.team_a_short)
    .slice(-1)[0];
  const teamBInnings = match.innings
    .filter((i) => i.batting_team === match.team_b || i.batting_team === match.team_b_short)
    .slice(-1)[0];

  const runsNeeded =
    inn && inn.target_runs ? Math.max(0, inn.target_runs - inn.runs) : null;
  const ballsLeft = inn ? Math.max(0, match.overs_limit * 6 - inn.legal_balls) : 0;

  const statusLabel =
    match.status === "live"
      ? "In Play • Live"
      : match.status === "upcoming"
        ? "Upcoming"
        : match.status === "completed"
          ? "Completed"
          : match.status;

  return (
    <section className="glass-panel rounded-2xl p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-emerald-400">
            <span className="uppercase tracking-wider">{match.tournament}</span>
            <span className="text-slate-600">•</span>
            <span className="flex items-center gap-1 text-slate-400">
              <MapPin className="h-3 w-3" /> {match.venue}
            </span>
          </div>
          <h1 className="mt-1 font-display text-xl font-bold text-white sm:text-2xl">
            {match.title}
          </h1>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <DataSourceBadge source={dataSource} />
            <ProviderStatusBadge status={providerStatus} />
            <span
              className="inline-flex items-center gap-1 text-[11px] text-slate-400"
              title={lastUpdatedAt ?? undefined}
            >
              <Clock className="h-3 w-3 text-slate-500" />
              Updated {formatLastUpdated(lastUpdatedAt)}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-wider ${
              match.status === "live"
                ? "border-lime-400/30 bg-lime-400/10 text-lime-300"
                : match.status === "upcoming"
                  ? "border-sky-400/30 bg-sky-400/10 text-sky-300"
                  : "border-slate-400/30 bg-white/5 text-slate-300"
            }`}
          >
            {statusLabel}
          </span>

          {isDemo && (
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
          )}
        </div>
      </div>

      {snapshot.data_availability?.message && (
        <div className="mt-3 flex items-center gap-2 rounded-xl border border-amber-400/30 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
          <span>{snapshot.data_availability.message}</span>
        </div>
      )}

      <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3 md:items-center">
        {/* Team A */}
        <div className="flex items-center justify-between rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3">
          <div className="flex items-center gap-3">
            <TeamLogoBadge logo={match.team_a_logo} short={match.team_a_short} tone="sky" />
            <div>
              <div className="text-sm font-semibold text-white">{match.team_a}</div>
              <div className="text-xs text-emerald-400">
                {match.status === "upcoming"
                  ? "Scheduled"
                  : inn?.batting_team === match.team_a
                    ? "Batting"
                    : "Bowling"}
              </div>
            </div>
          </div>
          <div className="text-right">
            <div className="font-display text-2xl font-bold text-white">
              {teamAInnings ? `${teamAInnings.runs}/${teamAInnings.wickets}` : "—"}
            </div>
            <div className="text-xs text-slate-400">
              {teamAInnings ? `(${teamAInnings.overs_display} ov)` : ""}
            </div>
          </div>
        </div>

        {/* Team B */}
        <div className="flex items-center justify-between rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3">
          <div className="flex items-center gap-3">
            <TeamLogoBadge logo={match.team_b_logo} short={match.team_b_short} tone="amber" />
            <div>
              <div className="text-sm font-semibold text-white">{match.team_b}</div>
              <div className="text-xs text-slate-400">
                {match.status === "upcoming"
                  ? "Scheduled"
                  : inn?.batting_team === match.team_b
                    ? "Batting"
                    : "Bowling"}
              </div>
            </div>
          </div>
          <div className="text-right">
            <div className="font-display text-2xl font-bold text-slate-200">
              {teamBInnings ? `${teamBInnings.runs}/${teamBInnings.wickets}` : "—"}
            </div>
            <div className="text-xs text-slate-400">
              {teamBInnings ? `(${teamBInnings.overs_display} ov)` : ""}
            </div>
          </div>
        </div>

        {/* CRR / RRR / Chase Equation */}
        <div className="flex flex-col justify-center rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-4 py-3">
          <div className="flex items-center justify-between text-xs text-slate-300">
            <span>
              CRR:{" "}
              <strong className="text-white">
                {inn ? inn.run_rate.toFixed(2) : "—"}
              </strong>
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
            {match.result_summary
              ? match.result_summary
              : runsNeeded !== null
                ? runsNeeded === 0
                  ? `${inn?.batting_team} won the match!`
                  : `${inn?.batting_team} need ${runsNeeded} runs in ${ballsLeft} balls`
                : match.status === "upcoming" && match.start_time
                  ? `Starts ${new Date(match.start_time).toLocaleString([], {
                      month: "short",
                      day: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}`
                  : match.toss_info || "Waiting for toss / match update"}
          </div>
        </div>
      </div>
    </section>
  );
}
