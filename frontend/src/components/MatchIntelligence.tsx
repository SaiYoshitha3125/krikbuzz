import { useState } from "react";
import { AlertTriangle, Bot, Send, Sparkles, TrendingUp } from "lucide-react";
import { api } from "../lib/api";
import { useAppStore } from "../lib/store";
import type { MatchSnapshot } from "../types/match";

interface QaMessage {
  role: "user" | "assistant";
  content: string;
  provider?: string;
}

const SUGGESTED_QUESTIONS = [
  "Who is the top scorer right now?",
  "Who is the top wicket-taker?",
  "Analyze the current partnership and run rate",
  "Give me an innings summary with 3 highlights",
];

export function MatchIntelligence({ snapshot }: { snapshot: MatchSnapshot }) {
  const { batsmen, bowlers, current_innings: inn, partnership, data_availability } = snapshot;
  const liveBalls = useAppStore((s) => s.liveBalls);

  const topScorer = [...batsmen].sort((a, b) => b.runs - a.runs)[0];
  const topBowler = [...bowlers].sort((a, b) => b.wickets - a.wickets || a.economy - b.economy)[0];

  const hasScorecard = data_availability?.scorecard_available !== false && (batsmen.length > 0 || bowlers.length > 0);
  const hasBallByBall = data_availability?.ball_by_ball_available !== false && liveBalls.length > 0;

  const highlights = hasBallByBall
    ? [...liveBalls]
        .filter((b) => b.is_wicket || b.is_six || b.is_four)
        .slice(-3)
        .reverse()
    : [];

  const [messages, setMessages] = useState<QaMessage[]>([
    {
      role: "assistant",
      content:
        "Ask me anything about the live match — scores, partnerships, run rates, top performers, or innings highlights. All answers are strictly grounded in live database records.",
      provider: "grounded-ai",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const ask = async (q: string) => {
    const question = q.trim();
    if (!question || loading) return;
    setMessages((prev) => [...prev, { role: "user", content: question }]);
    setInput("");
    setLoading(true);
    try {
      const res = await api.askMatch(snapshot.match.id, question);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.answer, provider: res.provider },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: err instanceof Error ? err.message : "Unable to reach AI Match Intelligence.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="glass-panel rounded-2xl p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-4">
        <div className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-lime-400" />
          <div>
            <h2 className="font-display text-lg font-bold text-white">AI Match Intelligence</h2>
            <p className="text-xs text-slate-400">
              Verified real-time analytics & Ask the Match assistant
            </p>
          </div>
        </div>
        <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
          DB-Grounded • Zero Hallucination
        </span>
      </div>

      {/* Verified Analytics Strip */}
      {(!hasScorecard || !hasBallByBall) && (
        <div className="mt-4 flex items-center gap-2 rounded-xl border border-amber-400/25 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
          <span>
            {data_availability?.message ||
              "Some live scorecard or ball-by-ball stats are currently unavailable or delayed. Missing stats are never fabricated."}
          </span>
        </div>
      )}

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Top Scorer
          </div>
          <div className="mt-1 font-display text-base font-bold text-white">
            {topScorer ? `${topScorer.name}` : "Unavailable"}
          </div>
          <div className="text-xs text-lime-300">
            {topScorer
              ? `${topScorer.runs} runs (${topScorer.balls}b, SR ${topScorer.strike_rate})`
              : "No batting data yet"}
          </div>
        </div>

        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Top Wicket-Taker
          </div>
          <div className="mt-1 font-display text-base font-bold text-white">
            {topBowler ? topBowler.name : "Unavailable"}
          </div>
          <div className="text-xs text-emerald-300">
            {topBowler
              ? `${topBowler.wickets}/${topBowler.runs} (${topBowler.overs} ov)`
              : "No bowling data yet"}
          </div>
        </div>

        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Current Partnership
          </div>
          <div className="mt-1 font-display text-base font-bold text-white">
            {hasScorecard ? `${partnership.runs} runs` : "Unavailable"}
          </div>
          <div className="text-xs text-slate-400">
            {hasScorecard ? `${partnership.balls} legal balls` : "No partnership data"}
          </div>
        </div>

        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Run Rate Analysis
          </div>
          <div className="mt-1 flex items-center gap-2 font-display text-base font-bold text-white">
            <TrendingUp className="h-4 w-4 text-lime-400" />
            {inn ? `CRR ${inn.run_rate.toFixed(2)}` : "CRR —"}
          </div>
          <div className="text-xs text-lime-300">
            {inn?.required_run_rate !== null && inn?.required_run_rate !== undefined
              ? `RRR ${inn.required_run_rate.toFixed(2)} required`
              : inn
                ? "First innings"
                : "Innings not started"}
          </div>
        </div>
      </div>

      {/* Innings Summary & Ask the Match */}
      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-5">
        {/* 3 Highlights */}
        <div className="rounded-xl border border-white/10 bg-white/[0.02] p-4 lg:col-span-2">
          <h3 className="font-display text-sm font-bold text-white">
            Innings Summary — 3 Key Highlights
          </h3>
          <ul className="mt-3 space-y-2.5 text-xs text-slate-300">
            {highlights.length === 0 ? (
              <li className="text-slate-500">
                {!hasBallByBall
                  ? data_availability?.message ||
                    "Ball-by-ball highlights are unavailable for this match right now."
                  : "Highlights will appear as boundaries and wickets occur."}
              </li>
            ) : (
              highlights.map((h) => (
                <li
                  key={h.seq}
                  className="rounded-lg border border-white/5 bg-white/[0.02] p-2.5 leading-relaxed"
                >
                  <span className="font-semibold text-lime-300">Ov {h.overs_display}: </span>
                  {h.ai_commentary || h.commentary}
                </li>
              ))
            )}
          </ul>
        </div>

        {/* Ask the Match Chat */}
        <div className="flex h-[280px] flex-col rounded-xl border border-white/10 bg-white/[0.02] p-4 lg:col-span-3">
          <div className="mb-2 flex flex-wrap gap-1.5">
            {SUGGESTED_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => ask(q)}
                className="rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-1 text-[11px] text-emerald-200 transition hover:bg-emerald-500/20"
              >
                {q}
              </button>
            ))}
          </div>

          <div className="scrollbar-thin flex-1 space-y-2 overflow-y-auto pr-1">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`flex gap-2 text-xs ${
                  m.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {m.role === "assistant" && (
                  <Bot className="mt-0.5 h-4 w-4 shrink-0 text-lime-400" />
                )}
                <div
                  className={`max-w-[85%] rounded-xl px-3 py-2 leading-relaxed ${
                    m.role === "user"
                      ? "bg-emerald-500 text-slate-950 font-medium"
                      : "border border-white/10 bg-[#0b1220] text-slate-200"
                  }`}
                >
                  {m.content}
                </div>
              </div>
            ))}
            {loading && (
              <div className="text-xs text-slate-400">Analyzing live match database…</div>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(input);
            }}
            className="mt-2.5 flex gap-2 border-t border-white/10 pt-2.5"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about top scorer, run rate, partnership..."
              className="flex-1 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-emerald-400/50"
            />
            <button
              type="submit"
              disabled={loading}
              aria-label="Ask AI"
              className="rounded-xl bg-lime-400 px-3.5 py-2 text-slate-950 transition hover:bg-lime-300 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>
      </div>
    </section>
  );
}
