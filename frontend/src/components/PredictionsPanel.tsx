import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, Lock, Target, XCircle } from "lucide-react";
import { api } from "../lib/api";
import { useAppStore } from "../lib/store";
import type { MatchSnapshot } from "../types/match";

const BUCKETS: Array<{ id: "0-5" | "6-10" | "11+"; label: string; sub: string }> = [
  { id: "0-5", label: "0–5 Runs", sub: "Tight over" },
  { id: "6-10", label: "6–10 Runs", sub: "Balanced" },
  { id: "11+", label: "11+ Runs", sub: "Big over" },
];

export function PredictionsPanel({ snapshot }: { snapshot: MatchSnapshot }) {
  const { token, user, setAuthModalOpen, addToast } = useAppStore();
  const queryClient = useQueryClient();
  const inn = snapshot.current_innings;

  const currentOverCompleted = inn ? Math.floor(inn.legal_balls / 6) : 0;
  const ballsInCurrentOver = inn ? inn.legal_balls % 6 : 0;
  const nextPredictableOver = currentOverCompleted + 2;
  const ballsRemainingToLock = 6 - ballsInCurrentOver;

  const [countdown, setCountdown] = useState(ballsRemainingToLock * 3);
  useEffect(() => {
    setCountdown(ballsRemainingToLock * 3);
    const id = window.setInterval(() => {
      setCountdown((c) => (c > 0 ? c - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, [ballsRemainingToLock, inn?.legal_balls]);

  const { data: predictions = [] } = useQuery({
    queryKey: ["predictions", snapshot.match.id, user?.id],
    queryFn: () => api.getPredictions(snapshot.match.id, token!),
    enabled: Boolean(token && user),
  });

  const mutation = useMutation({
    mutationFn: (bucket: "0-5" | "6-10" | "11+") =>
      api.submitPrediction(snapshot.match.id, token!, {
        innings_number: inn?.innings_number ?? 2,
        over_number: nextPredictableOver,
        predicted_bucket: bucket,
      }),
    onSuccess: (pred) => {
      addToast(`Locked ${pred.predicted_bucket} runs for Over ${pred.over_number}!`, "success");
      queryClient.invalidateQueries({ queryKey: ["predictions", snapshot.match.id] });
    },
    onError: (err) => {
      addToast(err instanceof Error ? err.message : "Prediction failed", "error");
    },
  });

  const existingForNext = predictions.find(
    (p) =>
      p.over_number === nextPredictableOver &&
      p.innings_number === (inn?.innings_number ?? 2)
  );

  return (
    <div className="glass-panel rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
        <div className="flex items-center gap-2">
          <Target className="h-4 w-4 text-lime-400" />
          <h2 className="font-display text-base font-bold text-white">
            Over {nextPredictableOver} Prediction
          </h2>
        </div>
        <div className="flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-xs font-medium text-emerald-300">
          {existingForNext ? (
            <>
              <Lock className="h-3 w-3 text-lime-400" />
              <span>Picked {existingForNext.predicted_bucket}</span>
            </>
          ) : (
            <>
              <Clock className="h-3 w-3 text-lime-400" />
              <span>Locks in ~{countdown}s ({ballsRemainingToLock}b)</span>
            </>
          )}
        </div>
      </div>

      <p className="mt-2.5 text-xs text-slate-400">
        Predict total runs scored in Over {nextPredictableOver}. Correct call earns{" "}
        <strong className="text-lime-300">+10 pts</strong> (+5 streak bonus).
      </p>

      <div className="mt-3 grid grid-cols-3 gap-2.5">
        {BUCKETS.map((b) => {
          const isPicked = existingForNext?.predicted_bucket === b.id;
          return (
            <button
              key={b.id}
              type="button"
              disabled={Boolean(existingForNext) || mutation.isPending}
              onClick={() => {
                if (!token) {
                  setAuthModalOpen(true);
                  return;
                }
                mutation.mutate(b.id);
              }}
              className={`rounded-xl border p-3 text-left transition ${
                isPicked
                  ? "border-lime-400 bg-lime-400/15 text-white"
                  : existingForNext
                    ? "cursor-not-allowed border-white/5 bg-white/[0.02] text-slate-500"
                    : "border-white/10 bg-white/[0.03] text-slate-200 hover:border-emerald-400/50 hover:bg-emerald-500/10"
              }`}
            >
              <div className="font-display text-sm font-bold">{b.label}</div>
              <div className="mt-0.5 text-[11px] text-slate-400">{b.sub}</div>
            </button>
          );
        })}
      </div>

      {/* Prediction History */}
      <div className="mt-4">
        <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Your Prediction History
        </div>
        {!user ? (
          <button
            type="button"
            onClick={() => setAuthModalOpen(true)}
            className="mt-2 w-full rounded-xl border border-dashed border-white/15 py-3 text-xs text-slate-300 hover:border-emerald-400/40 hover:text-lime-300"
          >
            Sign in to track predictions & climb the leaderboard
          </button>
        ) : predictions.length === 0 ? (
          <div className="mt-2 rounded-xl border border-white/5 bg-white/[0.02] py-3 text-center text-xs text-slate-400">
            No predictions yet — pick a bucket above!
          </div>
        ) : (
          <div className="scrollbar-thin mt-2 max-h-40 space-y-1.5 overflow-y-auto pr-1">
            {predictions.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between rounded-lg border border-white/5 bg-white/[0.02] px-3 py-2 text-xs"
              >
                <div>
                  <span className="font-medium text-white">Over {p.over_number}</span>
                  <span className="ml-2 text-slate-400">Pick: {p.predicted_bucket}</span>
                </div>
                {p.status === "pending" ? (
                  <span className="rounded bg-amber-500/15 px-2 py-0.5 text-[11px] text-amber-300">
                    Pending
                  </span>
                ) : p.is_correct ? (
                  <span className="flex items-center gap-1 font-semibold text-lime-300">
                    <CheckCircle2 className="h-3.5 w-3.5" /> +{p.points_awarded} pts ({p.actual_runs}r)
                  </span>
                ) : (
                  <span className="flex items-center gap-1 text-slate-400">
                    <XCircle className="h-3.5 w-3.5 text-red-400" /> {p.actual_runs}r
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
