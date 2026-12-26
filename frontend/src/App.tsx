import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "./lib/api";
import { useAppStore, type NavSection } from "./lib/store";
import { useMatchWebSocket } from "./lib/ws";
import { Navbar } from "./components/Navbar";
import { HeroScoreboard } from "./components/HeroScoreboard";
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

const MATCH_ID = "demo";

export default function App() {
  const { setInitialBalls, setChatMessages, setActiveNav, latestBall } = useAppStore();
  const [selectedMatchId, setSelectedMatchId] = useState<string>(MATCH_ID);

  const homeRef = useRef<HTMLDivElement>(null);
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
    const liveExternal = matches.find((m) => m.id.startsWith("live-") && m.status === "live");
    if (liveExternal && selectedMatchId === MATCH_ID) {
      setSelectedMatchId(liveExternal.id);
    }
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
  }, [snapshot?.match.id, setInitialBalls]);

  useEffect(() => {
    if (initialChat) {
      setChatMessages(initialChat);
    }
  }, [initialChat, setChatMessages]);

  useMatchWebSocket(selectedMatchId);

  const handleNavigate = (section: NavSection) => {
    setActiveNav(section);
    const map: Record<NavSection, React.RefObject<HTMLDivElement | null>> = {
      home: homeRef,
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
            {matches.length > 1 && (
              <div className="flex flex-wrap items-center gap-2">
                {matches.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setSelectedMatchId(m.id)}
                    className={`rounded-xl border px-3 py-1.5 text-xs font-medium transition ${
                      selectedMatchId === m.id
                        ? "border-lime-400/50 bg-lime-400/15 text-lime-300"
                        : "border-white/10 bg-white/5 text-slate-300 hover:text-white"
                    }`}
                  >
                    {m.id.startsWith("live-") ? "LIVE IPL: " : "Demo: "}
                    {m.team_a_short} vs {m.team_b_short}
                  </button>
                ))}
              </div>
            )}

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
