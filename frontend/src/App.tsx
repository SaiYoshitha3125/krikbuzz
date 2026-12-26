import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Calendar, Clock, Tv } from "lucide-react";
import { api } from "./lib/api";
import { useAppStore, type NavSection } from "./lib/store";
import { useMatchWebSocket } from "./lib/ws";
import { Navbar } from "./components/Navbar";
import {
  DataSourceBadge,
  HeroScoreboard,
  ProviderStatusBadge,
  TeamLogoBadge,
  formatLastUpdated,
} from "./components/HeroScoreboard";
import { StadiumHero } from "./components/stadium/StadiumHero";
import { LiveScorecard } from "./components/LiveScorecard";
import { CommentaryFeed } from "./components/CommentaryFeed";
import { MatchTimeline } from "./components/MatchTimeline";
import { PredictionsPanel } from "./components/PredictionsPanel";
import { FanChat } from "./components/FanChat";
import { LeaderboardPanel } from "./components/LeaderboardPanel";
import { MatchIntelligence } from "./components/MatchIntelligence";
import { AuthModal } from "./components/AuthModal";
import { ToastContainer } from "./components/ToastContainer";
import type { Match } from "./types/match";

const MATCH_ID = "demo";
type MatchFilter = "all" | "live" | "upcoming" | "completed";

function matchScoreSummary(m: Match, teamName: string, teamShort: string): string | null {
  const inn = m.innings
    .filter((i) => i.batting_team === teamName || i.batting_team === teamShort)
    .slice(-1)[0];
  if (!inn) return null;
  return `${inn.runs}/${inn.wickets} (${inn.overs_display})`;
}

export default function App() {
  const { setInitialBalls, setChatMessages, setActiveNav, latestBall } = useAppStore();
  const [selectedMatchId, setSelectedMatchId] = useState<string>(MATCH_ID);
  const [matchFilter, setMatchFilter] = useState<MatchFilter>("all");
  const hasAutoSelectedRef = useRef(false);

  const homeRef = useRef<HTMLDivElement>(null);
  const iplLiveRef = useRef<HTMLDivElement>(null);
  const liveRef = useRef<HTMLDivElement>(null);
  const predRef = useRef<HTMLDivElement>(null);
  const lbRef = useRef<HTMLDivElement>(null);
  const aiRef = useRef<HTMLDivElement>(null);

  const { data: matches = [] } = useQuery({
    queryKey: ["matches"],
    queryFn: () => api.getMatches(),
    refetchInterval: 15000,
  });

  useEffect(() => {
    if (hasAutoSelectedRef.current || matches.length === 0) return;
    const liveExternal = matches.find(
      (m) => (m.data_source === "ipl_live" || m.id.startsWith("live-")) && m.status === "live"
    );
    if (liveExternal && selectedMatchId === MATCH_ID) {
      setSelectedMatchId(liveExternal.id);
    }
    hasAutoSelectedRef.current = true;
  }, [matches, selectedMatchId]);

  const { data: snapshot, isLoading, isError, error } = useQuery({
    queryKey: ["matchSnapshot", selectedMatchId],
    queryFn: () => api.getMatchSnapshot(selectedMatchId),
    refetchInterval: 8000,
  });

  const { data: initialChat } = useQuery({
    queryKey: ["chat", selectedMatchId],
    queryFn: () => api.getChat(selectedMatchId),
  });

  useEffect(() => {
    if (snapshot?.recent_balls) {
      setInitialBalls(snapshot.recent_balls);
    }
  }, [snapshot?.match.id, snapshot?.latest_seq, setInitialBalls]);

  useEffect(() => {
    if (initialChat) {
      setChatMessages(initialChat);
    }
  }, [initialChat, setChatMessages]);

  useMatchWebSocket(selectedMatchId);

  const demoMatch = useMemo(
    () => matches.find((m) => m.data_source === "demo" || m.id === MATCH_ID),
    [matches]
  );

  const iplMatches = useMemo(
    () => matches.filter((m) => m.data_source === "ipl_live" || (m.id !== MATCH_ID && m.data_source !== "demo")),
    [matches]
  );

  const filteredIplMatches = useMemo(() => {
    if (matchFilter === "all") return iplMatches;
    return iplMatches.filter((m) => m.status.toLowerCase() === matchFilter);
  }, [iplMatches, matchFilter]);

  const counts = useMemo(
    () => ({
      all: iplMatches.length,
      live: iplMatches.filter((m) => m.status.toLowerCase() === "live").length,
      upcoming: iplMatches.filter((m) => m.status.toLowerCase() === "upcoming").length,
      completed: iplMatches.filter((m) => m.status.toLowerCase() === "completed").length,
    }),
    [iplMatches]
  );

  const handleSelectMatch = (matchId: string) => {
    setSelectedMatchId(matchId);
    homeRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const handleNavigate = (section: NavSection) => {
    setActiveNav(section);
    const map: Record<NavSection, React.RefObject<HTMLDivElement | null>> = {
      home: homeRef,
      "ipl-live": iplLiveRef,
      live: liveRef,
      predictions: predRef,
      leaderboard: lbRef,
      intelligence: aiRef,
    };
    map[section]?.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <div className="min-h-screen bg-[#070b14] text-white">
      <Navbar onNavigate={handleNavigate} />

      <main className="mx-auto max-w-[1440px] space-y-6 px-4 py-5 sm:px-6">
        {/* IPL Live Matches & Demo Mode Browser */}
        <section ref={iplLiveRef} className="glass-panel rounded-2xl p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-cyan-400/15 text-cyan-300 ring-1 ring-cyan-400/30">
                <Tv className="h-4 w-4" />
              </div>
              <div>
                <h2 className="font-display text-base font-bold text-white">
                  IPL Live &amp; Match Centre
                </h2>
                <p className="text-xs text-slate-400">
                  Browse Live, Upcoming, and Completed IPL matches or switch to Demo Simulator
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {(["all", "live", "upcoming", "completed"] as MatchFilter[]).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setMatchFilter(tab)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize transition ${
                    matchFilter === tab
                      ? "border border-cyan-400/40 bg-cyan-400/15 text-cyan-200"
                      : "border border-white/10 bg-white/5 text-slate-300 hover:text-white"
                  }`}
                >
                  {tab} ({counts[tab]})
                </button>
              ))}

              {demoMatch && (
                <button
                  type="button"
                  onClick={() => handleSelectMatch(demoMatch.id)}
                  className={`ml-1 rounded-lg border px-3 py-1 text-xs font-semibold transition ${
                    selectedMatchId === demoMatch.id
                      ? "border-lime-400/50 bg-lime-400/15 text-lime-300"
                      : "border-amber-400/30 bg-amber-400/10 text-amber-200 hover:bg-amber-400/20"
                  }`}
                >
                  Demo Simulator: {demoMatch.team_a_short} vs {demoMatch.team_b_short}
                </button>
              )}
            </div>
          </div>

          {filteredIplMatches.length === 0 ? (
            <div className="mt-4 flex flex-col items-center justify-center rounded-xl border border-white/10 bg-white/[0.02] px-4 py-6 text-center">
              <p className="text-xs font-medium text-slate-300">
                {iplMatches.length === 0
                  ? "No live, upcoming, or completed IPL API matches are currently loaded."
                  : `No ${matchFilter} IPL matches found right now.`}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                You can continue using the Demo Simulator above, or configure CRICAPI_KEY on the backend for live IPL feeds.
              </p>
            </div>
          ) : (
            <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
              {filteredIplMatches.map((m) => {
                const isSelected = selectedMatchId === m.id;
                const scoreA = matchScoreSummary(m, m.team_a, m.team_a_short);
                const scoreB = matchScoreSummary(m, m.team_b, m.team_b_short);
                const statusLower = m.status.toLowerCase();

                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => handleSelectMatch(m.id)}
                    className={`flex flex-col justify-between rounded-xl border p-3.5 text-left transition ${
                      isSelected
                        ? "border-lime-400/50 bg-lime-400/10 shadow-lg shadow-lime-500/5"
                        : "border-white/10 bg-white/[0.03] hover:border-white/25 hover:bg-white/[0.05]"
                    }`}
                  >
                    <div>
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                            statusLower === "live"
                              ? "border-lime-400/40 bg-lime-400/15 text-lime-300"
                              : statusLower === "upcoming"
                                ? "border-sky-400/40 bg-sky-400/15 text-sky-300"
                                : "border-slate-400/30 bg-white/5 text-slate-300"
                          }`}
                        >
                          {m.status}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <DataSourceBadge source={m.data_source ?? "ipl_live"} />
                          <ProviderStatusBadge status={m.provider_status} />
                        </div>
                      </div>

                      <div className="mt-3 space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2.5 min-w-0">
                            <TeamLogoBadge
                              logo={m.team_a_logo}
                              short={m.team_a_short}
                              tone="sky"
                              size="sm"
                            />
                            <span className="truncate text-sm font-semibold text-white">
                              {m.team_a}
                            </span>
                          </div>
                          <span className="shrink-0 font-mono text-xs font-semibold text-white">
                            {scoreA ?? "—"}
                          </span>
                        </div>

                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2.5 min-w-0">
                            <TeamLogoBadge
                              logo={m.team_b_logo}
                              short={m.team_b_short}
                              tone="amber"
                              size="sm"
                            />
                            <span className="truncate text-sm font-semibold text-white">
                              {m.team_b}
                            </span>
                          </div>
                          <span className="shrink-0 font-mono text-xs font-semibold text-slate-200">
                            {scoreB ?? "—"}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-white/10 pt-2 text-[11px] text-slate-400">
                      <span className="truncate max-w-[65%]">
                        {m.result_summary ? (
                          <span className="text-lime-300">{m.result_summary}</span>
                        ) : statusLower === "upcoming" && m.start_time ? (
                          <span className="inline-flex items-center gap-1 text-sky-300">
                            <Calendar className="h-3 w-3" />
                            {new Date(m.start_time).toLocaleString([], {
                              month: "short",
                              day: "numeric",
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                          </span>
                        ) : (
                          m.venue
                        )}
                      </span>
                      <span className="inline-flex items-center gap-1 text-slate-500">
                        <Clock className="h-3 w-3" />
                        {formatLastUpdated(m.last_updated_at)}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </section>

        {isLoading ? (
          <div className="space-y-4">
            <div className="h-36 animate-pulse rounded-2xl bg-white/5" />
            <div className="h-[420px] animate-pulse rounded-2xl bg-white/5" />
          </div>
        ) : isError || !snapshot ? (
          <div className="glass-panel rounded-2xl p-8 text-center">
            <h2 className="font-display text-lg font-bold text-red-400">
              Unable to connect to Match Centre
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              {error instanceof Error ? error.message : "Backend API is unreachable."}
            </p>
          </div>
        ) : (
          <>
            <div ref={homeRef} className="space-y-4">
              <HeroScoreboard snapshot={snapshot} />
              <StadiumHero
                latestBall={latestBall}
                currentInnings={snapshot.current_innings}
                teamAShort={snapshot.match.team_a_short}
                teamBShort={snapshot.match.team_b_short}
              />
            </div>

            <div ref={liveRef} className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="space-y-6 lg:col-span-7">
                <LiveScorecard snapshot={snapshot} />
                <CommentaryFeed />
              </div>

              <div className="space-y-6 lg:col-span-5">
                <div ref={predRef}>
                  <PredictionsPanel snapshot={snapshot} />
                </div>
                <FanChat matchId={selectedMatchId} />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="lg:col-span-5">
                <MatchTimeline />
              </div>
              <div ref={lbRef} className="lg:col-span-7">
                <LeaderboardPanel matchId={selectedMatchId} />
              </div>
            </div>

            <div ref={aiRef}>
              <MatchIntelligence snapshot={snapshot} />
            </div>
          </>
        )}
      </main>

      <AuthModal />
      <ToastContainer />
    </div>
  );
}
