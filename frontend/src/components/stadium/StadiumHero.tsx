import { Suspense, lazy, useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Box, Layers } from "lucide-react";
import type { BallEvent, Innings } from "../../types/match";
import { useAppStore } from "../../lib/store";
import { StadiumFallback25D } from "./StadiumFallback25D";

const IsometricStadium3D = lazy(() =>
  import("./IsometricStadium3D").then((m) => ({ default: m.IsometricStadium3D }))
);

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return !!(
      window.WebGLRenderingContext &&
      (canvas.getContext("webgl") || canvas.getContext("webgl2"))
    );
  } catch {
    return false;
  }
}

interface StadiumHeroProps {
  latestBall: BallEvent | null;
  currentInnings: Innings | null;
  teamAShort: string;
  teamBShort: string;
}

export function StadiumHero(props: StadiumHeroProps) {
  const reducedMotion = useAppStore((s) => s.reducedMotion);
  const [use3D, setUse3D] = useState(() => hasWebGL() && !reducedMotion);
  const [banner, setBanner] = useState<{ label: string; tone: string } | null>(null);

  useEffect(() => {
    const b = props.latestBall;
    if (!b) return;
    if (b.is_wicket) {
      setBanner({ label: `WICKET! ${b.dismissed_player ?? ""}`, tone: "bg-red-500/90 text-white" });
    } else if (b.is_six) {
      setBanner({ label: "MAXIMUM SIX!", tone: "bg-lime-400 text-slate-950" });
    } else if (b.is_four) {
      setBanner({ label: "CRACKING FOUR!", tone: "bg-emerald-400 text-slate-950" });
    } else if (b.is_legal && b.legal_ball_number > 0 && b.legal_ball_number % 6 === 0) {
      setBanner({ label: `END OF OVER ${b.over_number}`, tone: "bg-slate-800/90 text-lime-300 border border-lime-400/40" });
    } else {
      setBanner(null);
      return;
    }

    const timer = window.setTimeout(() => setBanner(null), 2400);
    return () => window.clearTimeout(timer);
  }, [props.latestBall]);

  return (
    <div className="relative h-[340px] w-full overflow-hidden rounded-2xl border border-white/10 bg-[#070b14] shadow-2xl sm:h-[420px] lg:h-[470px]">
      {use3D ? (
        <Suspense
          fallback={
            <div className="flex h-full w-full items-center justify-center text-sm text-slate-400">
              Loading 3D Isometric Stadium…
            </div>
          }
        >
          <IsometricStadium3D {...props} />
        </Suspense>
      ) : (
        <StadiumFallback25D {...props} />
      )}

      {/* Event Overlay Banner */}
      <AnimatePresence>
        {banner && (
          <motion.div
            initial={{ opacity: 0, y: -16, scale: 0.92 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -12, scale: 0.95 }}
            className={`pointer-events-none absolute left-1/2 top-5 -translate-x-1/2 rounded-full px-5 py-1.5 font-display text-sm font-bold tracking-wider shadow-xl ${banner.tone}`}
          >
            {banner.label}
          </motion.div>
        )}
      </AnimatePresence>

      {/* 3D / 2.5D Toggle */}
      <button
        type="button"
        onClick={() => setUse3D((v) => !v)}
        aria-label={use3D ? "Switch to 2.5D Eco Stadium" : "Switch to 3D WebGL Stadium"}
        className="glass-panel absolute bottom-3 right-3 flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-emerald-400/50 hover:text-lime-300"
      >
        {use3D ? <Layers className="h-3.5 w-3.5 text-lime-400" /> : <Box className="h-3.5 w-3.5 text-emerald-400" />}
        {use3D ? "3D Stadium" : "2.5D Eco"}
      </button>
    </div>
  );
}
