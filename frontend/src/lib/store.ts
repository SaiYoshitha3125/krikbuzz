import { create } from "zustand";
import type { BallEvent, ChatMessage, User } from "../types/match";

export type NavSection =
  | "home"
  | "ipl-live"
  | "live"
  | "predictions"
  | "leaderboard"
  | "intelligence";

export interface ToastItem {
  id: string;
  title: string;
  variant: "success" | "error" | "info";
}

interface AppState {
  token: string | null;
  user: User | null;
  authModalOpen: boolean;
  activeNav: NavSection;
  wsStatus: "connecting" | "connected" | "reconnecting" | "offline";
  onlineFans: number;
  lastSeq: number;
  latestBall: BallEvent | null;
  liveBalls: BallEvent[];
  chatMessages: ChatMessage[];
  toasts: ToastItem[];
  reducedMotion: boolean;

  setAuth: (token: string | null, user: User | null) => void;
  setAuthModalOpen: (open: boolean) => void;
  setActiveNav: (nav: NavSection) => void;
  setWsStatus: (status: "connecting" | "connected" | "reconnecting" | "offline") => void;
  setOnlineFans: (count: number) => void;
  pushBall: (ball: BallEvent) => void;
  setInitialBalls: (balls: BallEvent[]) => void;
  updateAiCommentary: (seq: number, text: string) => void;
  setChatMessages: (msgs: ChatMessage[]) => void;
  pushChatMessage: (msg: ChatMessage) => void;
  updateChatReaction: (messageId: number, reactions: Record<string, number>) => void;
  addToast: (title: string, variant?: "success" | "error" | "info") => void;
  removeToast: (id: string) => void;
  setReducedMotion: (val: boolean) => void;
}

const storedToken = localStorage.getItem("krikbuzz_token");
const storedUserRaw = localStorage.getItem("krikbuzz_user");
let storedUser: User | null = null;
try {
  storedUser = storedUserRaw ? (JSON.parse(storedUserRaw) as User) : null;
} catch {
  storedUser = null;
}

export const useAppStore = create<AppState>((set) => ({
  token: storedToken,
  user: storedUser,
  authModalOpen: false,
  activeNav: "live",
  wsStatus: "connecting",
  onlineFans: 1,
  lastSeq: 0,
  latestBall: null,
  liveBalls: [],
  chatMessages: [],
  toasts: [],
  reducedMotion:
    typeof window !== "undefined" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches,

  setAuth: (token, user) => {
    if (token && user) {
      localStorage.setItem("krikbuzz_token", token);
      localStorage.setItem("krikbuzz_user", JSON.stringify(user));
    } else {
      localStorage.removeItem("krikbuzz_token");
      localStorage.removeItem("krikbuzz_user");
    }
    set({ token, user });
  },

  setAuthModalOpen: (open) => set({ authModalOpen: open }),
  setActiveNav: (nav) => set({ activeNav: nav }),
  setWsStatus: (wsStatus) => set({ wsStatus }),
  setOnlineFans: (onlineFans) => set({ onlineFans }),

  setInitialBalls: (balls) =>
    set(() => {
      const sorted = [...balls].sort((a, b) => a.seq - b.seq);
      const last = sorted[sorted.length - 1] ?? null;
      return {
        liveBalls: sorted.slice(-60),
        latestBall: last,
        lastSeq: last ? last.seq : 0,
      };
    }),

  pushBall: (ball) =>
    set((state) => {
      if (state.liveBalls.some((b) => b.seq === ball.seq)) {
        return state;
      }
      const next = [...state.liveBalls, ball].sort((a, b) => a.seq - b.seq).slice(-60);
      return {
        liveBalls: next,
        latestBall: ball,
        lastSeq: Math.max(state.lastSeq, ball.seq),
      };
    }),

  updateAiCommentary: (seq, text) =>
    set((state) => ({
      liveBalls: state.liveBalls.map((b) => (b.seq === seq ? { ...b, ai_commentary: text } : b)),
      latestBall:
        state.latestBall && state.latestBall.seq === seq
          ? { ...state.latestBall, ai_commentary: text }
          : state.latestBall,
    })),

  setChatMessages: (msgs) => set({ chatMessages: msgs }),

  pushChatMessage: (msg) =>
    set((state) => {
      if (state.chatMessages.some((m) => m.id === msg.id)) {
        return state;
      }
      return { chatMessages: [...state.chatMessages.slice(-59), msg] };
    }),

  updateChatReaction: (messageId, reactions) =>
    set((state) => ({
      chatMessages: state.chatMessages.map((m) =>
        m.id === messageId ? { ...m, reactions } : m
      ),
    })),

  addToast: (title, variant = "info") =>
    set((state) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setTimeout(() => {
        useAppStore.getState().removeToast(id);
      }, 4000);
      return { toasts: [...state.toasts, { id, title, variant }] };
    }),

  removeToast: (id) =>
    set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) })),

  setReducedMotion: (reducedMotion) => set({ reducedMotion }),
}));
