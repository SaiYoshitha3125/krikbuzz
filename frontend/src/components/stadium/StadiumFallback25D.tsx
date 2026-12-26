import { motion } from "framer-motion";
import type { BallEvent, Innings } from "../../types/match";

interface Props {
  latestBall: BallEvent | null;
  currentInnings: Innings | null;
  teamAShort: string;
  teamBShort: string;
}

export function StadiumFallback25D({
  latestBall,
  currentInnings,
  teamAShort,
  teamBShort,
}: Props) {
  const isSix = latestBall?.is_six;
  const isFour = latestBall?.is_four;
  const isWicket = latestBall?.is_wicket;

  return (
    <div className="relative flex h-full w-full items-center justify-center overflow-hidden bg-gradient-to-b from-[#08101f] via-[#0a1728] to-[#070b14]">
      {/* Isometric tilted pitch & stadium */}
      <div
        className="relative flex h-[280px] w-[420px] items-center justify-center rounded-full border-4 border-slate-700/60 bg-emerald-900/40 shadow-[0_0_80px_rgba(16,185,129,0.25)] sm:h-[330px] sm:w-[520px]"
        style={{ transform: "perspective(800px) rotateX(48deg)" }}
      >
        {/* Outer bowl ring */}
        <div className="absolute inset-3 rounded-full border-2 border-dashed border-lime-400/50" />
        {/* 30-yard circle */}
        <div className="h-44 w-64 rounded-full border border-white/25 bg-emerald-800/40" />
        {/* Pitch */}
        <div className="absolute h-28 w-7 rounded bg-amber-200/75 shadow-inner" />

        {/* Animated ball indicator */}
        <motion.div
          key={latestBall?.seq ?? 0}
          initial={{ scale: 0.6, x: 0, y: 20, opacity: 0.9 }}
          animate={{
            scale: isSix ? 1.8 : 1.1,
            x: isSix ? 110 : isFour ? 95 : isWicket ? 0 : 35,
            y: isSix ? -95 : isFour ? -60 : isWicket ? -30 : -15,
            opacity: 1,
          }}
          transition={{ duration: 0.8, ease: "easeOut" }}
          className={`absolute h-3.5 w-3.5 rounded-full shadow-lg ${
            isWicket
              ? "bg-red-500 shadow-red-500/70"
              : isSix
                ? "bg-lime-400 shadow-lime-400/80"
                : "bg-rose-500 shadow-rose-500/50"
          }`}
        />
      </div>

      {/* Integrated scoreboard badge */}
      <div className="absolute top-4 rounded-xl border border-emerald-500/30 bg-[#070b14]/85 px-4 py-1.5 text-center backdrop-blur">
        <div className="text-[10px] font-semibold tracking-widest text-lime-400">
          {teamAShort} vs {teamBShort} • 2.5D ECO STADIUM
        </div>
        <div className="font-display text-base font-bold text-white">
          {currentInnings
            ? `${currentInnings.runs}/${currentInnings.wickets} (${currentInnings.overs_display})`
            : "0/0 (0.0)"}
        </div>
      </div>
    </div>
  );
}
