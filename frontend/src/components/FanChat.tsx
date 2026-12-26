import { useState } from "react";
import { MessageSquare, Send, Users } from "lucide-react";
import { api } from "../lib/api";
import { useAppStore } from "../lib/store";

const EMOJIS = ["🔥", "🏏", "⚡", "👏"];

export function FanChat({ matchId }: { matchId: string }) {
  const { chatMessages, token, user, onlineFans, setAuthModalOpen, addToast } = useAppStore();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !user) {
      setAuthModalOpen(true);
      return;
    }
    const trimmed = text.trim();
    if (!trimmed) return;

    setSending(true);
    try {
      await api.sendChat(matchId, token, {
        message: trimmed,
        team_tag: user.favorite_team,
        action: "message",
      });
      setText("");
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to send message", "error");
    } finally {
      setSending(false);
    }
  };

  const handleReact = async (messageId: number, emoji: string) => {
    if (!token) {
      setAuthModalOpen(true);
      return;
    }
    try {
      await api.sendChat(matchId, token, {
        message: emoji,
        action: "react",
        message_id: messageId,
        emoji,
      });
    } catch {
      // ignore
    }
  };

  return (
    <div className="glass-panel flex h-[430px] flex-col rounded-2xl p-5">
      <div className="flex items-center justify-between border-b border-white/10 pb-3">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-4 w-4 text-emerald-400" />
          <h2 className="font-display text-base font-bold text-white">Fan Zone</h2>
        </div>
        <span className="flex items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-xs text-slate-300">
          <Users className="h-3 w-3 text-lime-400" /> {onlineFans} online
        </span>
      </div>

      <div className="scrollbar-thin mt-3 flex-1 space-y-2.5 overflow-y-auto pr-1">
        {chatMessages.length === 0 ? (
          <div className="py-10 text-center text-xs text-slate-400">
            Be the first fan to cheer in the chat!
          </div>
        ) : (
          chatMessages.map((m) => (
            <div
              key={m.id}
              className="rounded-xl border border-white/5 bg-white/[0.02] p-2.5 text-xs"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span
                    className="flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-bold text-slate-950"
                    style={{ backgroundColor: m.avatar_color }}
                  >
                    {m.username.slice(0, 1).toUpperCase()}
                  </span>
                  <span className="font-semibold text-white">{m.username}</span>
                  <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                    {m.team_tag}
                  </span>
                </div>
                <div className="flex items-center gap-1">
                  {EMOJIS.map((em) => {
                    const cnt = m.reactions?.[em] ?? 0;
                    return (
                      <button
                        key={em}
                        type="button"
                        onClick={() => handleReact(m.id, em)}
                        className="rounded bg-white/5 px-1.5 py-0.5 text-[10px] text-slate-300 transition hover:bg-white/15"
                      >
                        {em} {cnt > 0 ? cnt : ""}
                      </button>
                    );
                  })}
                </div>
              </div>
              <p className="mt-1.5 text-slate-200">{m.message}</p>
            </div>
          ))
        )}
      </div>

      <form onSubmit={handleSend} className="mt-3 flex gap-2 border-t border-white/10 pt-3">
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={user ? "Cheer for your team (AI moderated)..." : "Sign in to join fan chat..."}
          maxLength={400}
          className="flex-1 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-emerald-400/50"
        />
        <button
          type="submit"
          disabled={sending}
          aria-label="Send chat message"
          className="flex items-center justify-center rounded-xl bg-emerald-500 px-3.5 py-2 text-slate-950 transition hover:bg-lime-400 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}
