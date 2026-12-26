import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useAppStore } from "./store";
import type { BallEvent, ChatMessage } from "../types/match";

function resolveWsUrl(matchId: string, since: number): string {
  const configured = import.meta.env.VITE_WS_URL;
  if (configured) {
    return `${configured.replace(/\/$/, "")}/ws?matchId=${encodeURIComponent(matchId)}&since=${since}`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws?matchId=${encodeURIComponent(matchId)}&since=${since}`;
}

export function useMatchWebSocket(matchId: string) {
  const queryClient = useQueryClient();
  const retryRef = useRef(0);
  const timerRef = useRef<number | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      const store = useAppStore.getState();
      store.setWsStatus(retryRef.current === 0 ? "connecting" : "reconnecting");

      const url = resolveWsUrl(matchId, store.lastSeq);
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        retryRef.current = 0;
        useAppStore.getState().setWsStatus("connected");
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          const s = useAppStore.getState();

          if (msg.type === "ball") {
            const ball = msg.data as BallEvent;
            s.pushBall(ball);
            queryClient.invalidateQueries({ queryKey: ["matchSnapshot", matchId] });
          } else if (msg.type === "ai_commentary") {
            s.updateAiCommentary(msg.data.seq, msg.data.ai_commentary);
          } else if (msg.type === "chat") {
            s.pushChatMessage(msg.data as ChatMessage);
          } else if (msg.type === "reaction") {
            s.updateChatReaction(msg.data.message_id, msg.data.reactions);
          } else if (msg.type === "online_count") {
            s.setOnlineFans(msg.data.online_fans);
          } else if (msg.type === "prediction_settled") {
            queryClient.invalidateQueries({ queryKey: ["leaderboard", matchId] });
            queryClient.invalidateQueries({ queryKey: ["predictions", matchId] });
            const currentUser = s.user;
            if (currentUser && msg.data.user_id === currentUser.id) {
              if (msg.data.is_correct) {
                s.addToast(
                  `Prediction hit! Over ${msg.data.over_number}: +${msg.data.points_awarded} pts`,
                  "success"
                );
              } else {
                s.addToast(
                  `Over ${msg.data.over_number} settled (${msg.data.actual_runs} runs)`,
                  "info"
                );
              }
            }
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onclose = () => {
        if (unmounted) return;
        useAppStore.getState().setWsStatus("reconnecting");
        const delay = Math.min(1000 * 2 ** retryRef.current, 10000);
        retryRef.current += 1;
        timerRef.current = window.setTimeout(connect, delay);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();

    return () => {
      unmounted = true;
      if (timerRef.current) clearTimeout(timerRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [matchId, queryClient]);
}
