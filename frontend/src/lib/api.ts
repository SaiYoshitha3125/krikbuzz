import type {
  AskResponse,
  BallEvent,
  ChatMessage,
  LeaderboardEntry,
  Match,
  MatchSnapshot,
  Prediction,
  User,
} from "../types/match";

const API_BASE = import.meta.env.VITE_API_URL || "";

function authHeaders(token: string | null): HeadersInit {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

async function handleJson<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      detail = err.detail || detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  async signup(body: {
    username: string;
    email: string;
    password: string;
    favorite_team: string;
  }): Promise<{ access_token: string; user: User }> {
    const resp = await fetch(`${API_BASE}/api/auth/signup`, {
      method: "POST",
      headers: authHeaders(null),
      body: JSON.stringify(body),
    });
    return handleJson(resp);
  },

  async login(body: {
    username_or_email: string;
    password: string;
  }): Promise<{ access_token: string; user: User }> {
    const resp = await fetch(`${API_BASE}/api/auth/login`, {
      method: "POST",
      headers: authHeaders(null),
      body: JSON.stringify(body),
    });
    return handleJson(resp);
  },

  async getMatches(): Promise<Match[]> {
    const resp = await fetch(`${API_BASE}/api/matches`);
    return handleJson(resp);
  },

  async getMatchSnapshot(matchId: string): Promise<MatchSnapshot> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}`);
    return handleJson(resp);
  },

  async getBalls(matchId: string, since = 0): Promise<BallEvent[]> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}/balls?since=${since}`);
    return handleJson(resp);
  },

  async getLeaderboard(matchId: string): Promise<LeaderboardEntry[]> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}/leaderboard`);
    return handleJson(resp);
  },

  async getPredictions(matchId: string, token: string): Promise<Prediction[]> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}/predictions`, {
      headers: authHeaders(token),
    });
    return handleJson(resp);
  },

  async submitPrediction(
    matchId: string,
    token: string,
    body: { innings_number?: number; over_number?: number; predicted_bucket: "0-5" | "6-10" | "11+" }
  ): Promise<Prediction> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}/predictions`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(body),
    });
    return handleJson(resp);
  },

  async getChat(matchId: string): Promise<ChatMessage[]> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}/chat`);
    return handleJson(resp);
  },

  async sendChat(
    matchId: string,
    token: string,
    body: {
      message: string;
      team_tag?: string;
      action?: "message" | "react";
      message_id?: number;
      emoji?: string;
    }
  ): Promise<ChatMessage> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}/chat`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(body),
    });
    return handleJson(resp);
  },

  async askMatch(matchId: string, question: string): Promise<AskResponse> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}/ask`, {
      method: "POST",
      headers: authHeaders(null),
      body: JSON.stringify({ question }),
    });
    return handleJson(resp);
  },

  async simulateBall(matchId: string, outcome = "auto"): Promise<void> {
    const resp = await fetch(`${API_BASE}/api/matches/${matchId}/simulate`, {
      method: "POST",
      headers: authHeaders(null),
      body: JSON.stringify({ count: 1, outcome }),
    });
    await handleJson(resp);
  },
};
