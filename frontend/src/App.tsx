import { useEffect, useRef } from "react";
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

  const homeRef = useRef<HTMLDivElement>(null);
  const liveRef = useRef<HTMLDivElement>(null);
  const predRef = useRef<HTMLDivElement>(null);
  const lbRef = useRef<HTMLDivElement>(null);
  const aiRef = useRef<HTMLDivElement>(null);

  const { data: snapshot, isLoading, isError, error } = useQuery({
    queryKey: ["matchSnapshot", MATCH_ID],
    queryFn: () => api.getMatchSnapshot(MATCH_ID),
    refetchInterval: 8000,
  });

  const { data: initialChat } = useQuery({
    queryKey: ["chat", MATCH_ID],
    queryFn: () => api.getChat(MATCH_ID),
  });

  useEffect(() => {
    if (snapshot?.recent_balls && useAppStore.getState().liveBalls.length === 0) {
      setInitialBalls(snapshot.recent_balls);
    }
  }, [snapshot, setInitialBalls]);

  useEffect(() => {
    if (initialChat) {
      setChatMessages(initialChat);
    }
  }, [initialChat, setChatMessages]);

  useMatchWebSocket(MATCH_ID);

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
                <FanChat matchId={MATCH_ID} />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="lg:col-span-5">
                <MatchTimeline />
              </div>
              <div ref={lbRef} className="lg:col-span-7">
                <LeaderboardPanel matchId={MATCH_ID} />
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
