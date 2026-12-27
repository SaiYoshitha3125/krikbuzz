import json
import logging
import re
from typing import Any

import httpx
from app.config import get_settings
from app.redis_client import redis_bus

logger = logging.getLogger("krikbuzz.ai")
settings = get_settings()

PROFANITY_PATTERN = re.compile(
    r"\b(idiot|stupid|trash|scam|hate|kill|abuse|loser|rigged|fixed)\b",
    re.IGNORECASE,
)


class AIService:
    """Async AI client supporting Gemini, Groq, and OpenRouter with grounded fallbacks."""

    def active_provider(self) -> str:
        if settings.ai_provider == "gemini" and settings.gemini_api_key:
            return "gemini"
        if settings.ai_provider == "groq" and settings.groq_api_key:
            return "groq"
        if settings.ai_provider == "openrouter" and settings.openrouter_api_key:
            return "openrouter"
        if settings.gemini_api_key:
            return "gemini"
        if settings.groq_api_key:
            return "groq"
        if settings.openrouter_api_key:
            return "openrouter"
        return "grounded-local"

    async def _call_llm(self, system_prompt: str, user_prompt: str, max_tokens: int = 240) -> str | None:
        provider = self.active_provider()
        if provider == "grounded-local":
            return None

        if settings.ai_daily_call_cap > 0:
            within_cap = await redis_bus.check_rate_limit(
                "ai:daily_call_cap", limit=settings.ai_daily_call_cap, window_seconds=86400
            )
            if not within_cap:
                logger.warning("AI daily call cap (%d) reached; using grounded-local fallback", settings.ai_daily_call_cap)
                return None

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                if provider == "gemini":
                    model = settings.ai_model or "gemini-2.0-flash"
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={settings.gemini_api_key}"
                    resp = await client.post(
                        url,
                        json={
                            "systemInstruction": {"parts": [{"text": system_prompt}]},
                            "contents": [{"parts": [{"text": user_prompt}]}],
                            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.4},
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    return data["candidates"][0]["content"]["parts"][0]["text"].strip()

                if provider == "groq":
                    resp = await client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                        json={
                            "model": settings.ai_model or "llama-3.1-8b-instant",
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            "max_tokens": max_tokens,
                            "temperature": 0.4,
                        },
                    )
                    resp.raise_for_status()
                    return resp.json()["choices"][0]["message"]["content"].strip()

                if provider == "openrouter":
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                        json={
                            "model": settings.ai_model or "google/gemini-2.0-flash-001",
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            "max_tokens": max_tokens,
                            "temperature": 0.4,
                        },
                    )
                    resp.raise_for_status()
                    return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            logger.warning("LLM call (%s) failed: %s", provider, exc)
            return None
        return None

    async def generate_ball_commentary(self, ball_data: dict[str, Any]) -> str:
        prompt = (
            f"Over {ball_data['overs_display']}: {ball_data['bowler']} to {ball_data['batsman']}. "
            f"Runs batter: {ball_data['runs_batter']}, extras: {ball_data['runs_extras']} ({ball_data.get('extra_type')}), "
            f"wicket: {ball_data['is_wicket']} ({ball_data.get('wicket_kind')}), "
            f"four: {ball_data['is_four']}, six: {ball_data['is_six']}. "
            f"Score: {ball_data['total_runs']}/{ball_data['total_wickets']}. "
            "Write 1 crisp, broadcast-style cricket commentary sentence (max 22 words)."
        )
        llm_text = await self._call_llm(
            "You are an energetic international cricket TV broadcaster.",
            prompt,
            max_tokens=70,
        )
        if llm_text:
            return llm_text

        # Deterministic broadcast fallback grounded in exact ball fields
        if ball_data["is_wicket"]:
            return (
                f"BREAKTHROUGH! {ball_data['bowler']} removes {ball_data['dismissed_player']} "
                f"({ball_data['wicket_kind']}) — the stadium erupts at {ball_data['total_runs']}/{ball_data['total_wickets']}!"
            )
        if ball_data["is_six"]:
            return (
                f"MAXIMUM! {ball_data['batsman']} launches {ball_data['bowler']} high into the stands for SIX!"
            )
        if ball_data["is_four"]:
            return (
                f"CRACKING FOUR! {ball_data['batsman']} threads the gap off {ball_data['bowler']} to the ropes."
            )
        if ball_data.get("extra_type") == "wide":
            return f"Drifts down the leg side from {ball_data['bowler']} — called wide, extra run added."
        if ball_data.get("extra_type") == "noball":
            return f"Overstepped! No-ball by {ball_data['bowler']}, free hit coming up for {ball_data['batsman']}."
        if ball_data["runs_batter"] == 0:
            return f"Tight line from {ball_data['bowler']}, {ball_data['batsman']} defends solidly for no run."
        return (
            f"{ball_data['batsman']} works {ball_data['bowler']} into the gap for "
            f"{ball_data['runs_batter']} {'run' if ball_data['runs_batter'] == 1 else 'runs'}."
        )

    async def moderate_chat(self, message: str) -> tuple[bool, str | None]:
        if PROFANITY_PATTERN.search(message):
            return True, "Flagged by automated toxicity filter"
        return False, None

    async def answer_match_question(
        self,
        question: str,
        snapshot: dict[str, Any],
        recent_highlights: list[str],
    ) -> tuple[str, str]:
        innings = snapshot.get("current_innings") or {}
        batsmen = snapshot.get("batsmen", [])
        bowlers = snapshot.get("bowlers", [])
        partnership = snapshot.get("partnership", {"runs": 0, "balls": 0})
        data_source = snapshot.get("data_source", "demo")
        provider_status = snapshot.get("provider_status", "LIVE")
        last_updated_at = snapshot.get("last_updated_at")
        data_availability = snapshot.get("data_availability") or {}

        top_scorer = max(batsmen, key=lambda x: x["runs"], default=None)
        top_bowler = max(bowlers, key=lambda x: (x["wickets"], -x["economy"]), default=None)

        facts = {
            "match": snapshot["match"]["title"],
            "status": snapshot["match"]["status"],
            "data_source": data_source,
            "provider_status": provider_status,
            "last_updated_at": last_updated_at,
            "data_availability": data_availability,
            "innings": innings,
            "partnership": partnership,
            "top_scorer": top_scorer,
            "top_bowler": top_bowler,
            "batsmen": batsmen,
            "bowlers": bowlers,
            "recent_highlights": recent_highlights[:5],
        }

        system_prompt = (
            "You are Krikbuzz AI Match Intelligence. Answer ONLY using the verified JSON match facts provided. "
            "Never invent or fabricate statistics, players, or scores. "
            "If provider_status is DELAYED or DATA UNAVAILABLE, or if scorecard/ball-by-ball data is missing, "
            "explicitly note that in your answer. "
            "Keep answers concise, analytical, and accurate."
        )
        user_prompt = f"Verified Match Facts:\n{json.dumps(facts, default=str)}\n\nUser Question: {question}"

        llm_answer = await self._call_llm(system_prompt, user_prompt, max_tokens=220)
        if llm_answer:
            return llm_answer, self.active_provider()

        # Grounded deterministic analytical response using ONLY DB/provider facts
        status_note = ""
        if provider_status == "DATA UNAVAILABLE":
            status_note = " Note: Live provider data is currently unavailable."
        elif provider_status == "DELAYED":
            upd = f" (last updated {last_updated_at})" if last_updated_at else ""
            status_note = f" Note: Live provider data is currently delayed{upd}."

        if provider_status == "DATA UNAVAILABLE" and not innings and not batsmen and not bowlers:
            avail_msg = data_availability.get("message") or "Live scorecard and ball-by-ball data are currently unavailable from the provider."
            return f"**{snapshot['match']['title']}** — {avail_msg}", "grounded-local"

        if not innings and not batsmen and not bowlers:
            return (
                f"**{snapshot['match']['title']}** ({snapshot['match']['status']}): "
                f"Innings and scorecard statistics are not available yet.{status_note}",
                "grounded-local",
            )

        q_lower = question.lower()
        team = innings.get("batting_team", "Batting team")
        runs = innings.get("runs", 0)
        wickets = innings.get("wickets", 0)
        overs = innings.get("overs_display", "0.0")
        rr = innings.get("run_rate", 0.0)
        rrr = innings.get("required_run_rate")

        if "top scorer" in q_lower or "most runs" in q_lower or "batsman" in q_lower:
            if top_scorer:
                return (
                    f"Top scorer for {team} is **{top_scorer['name']}** with **{top_scorer['runs']} runs** "
                    f"off {top_scorer['balls']} balls (SR {top_scorer['strike_rate']}, {top_scorer['fours']} fours, {top_scorer['sixes']} sixes).{status_note}",
                    "grounded-local",
                )
            return (
                f"Batting scorecard statistics for **{snapshot['match']['title']}** are not available yet.{status_note}",
                "grounded-local",
            )
        if "wicket" in q_lower or "bowler" in q_lower or "bowling" in q_lower:
            if top_bowler:
                return (
                    f"Leading bowler is **{top_bowler['name']}** with **{top_bowler['wickets']} wickets** "
                    f"in {top_bowler['overs']} overs (Econ {top_bowler['economy']}, {top_bowler['runs']} runs conceded).{status_note}",
                    "grounded-local",
                )
            return (
                f"Bowling scorecard statistics for **{snapshot['match']['title']}** are not available yet.{status_note}",
                "grounded-local",
            )
        if "partnership" in q_lower:
            return (
                f"The current partnership has added **{partnership['runs']} runs** off **{partnership['balls']} balls** "
                f"with {team} at **{runs}/{wickets}** ({overs} ov).{status_note}",
                "grounded-local",
            )
        if "run rate" in q_lower or "rrr" in q_lower or "required" in q_lower or "chase" in q_lower:
            rrr_text = f" Required run rate is **{rrr}**." if rrr is not None else " First innings in progress."
            return (
                f"{team} is scoring at **{rr} RPO** ({runs}/{wickets} in {overs} overs).{rrr_text}{status_note}",
                "grounded-local",
            )
        if "summary" in q_lower or "highlight" in q_lower:
            hl_text = " | ".join(recent_highlights[:3]) if recent_highlights else "Ball-by-ball highlights unavailable."
            return (
                f"**{team}: {runs}/{wickets} ({overs} ov, RR {rr})**. "
                f"Partnership: {partnership['runs']} ({partnership['balls']}). "
                f"Key highlights: {hl_text}{status_note}",
                "grounded-local",
            )

        rrr_clause = f" | RRR: {rrr}" if rrr is not None else ""
        top_bat_clause = (
            f" Top scorer: {top_scorer['name']} ({top_scorer['runs']} off {top_scorer['balls']})."
            if top_scorer
            else ""
        )
        top_bowl_clause = (
            f" Top bowler: {top_bowler['name']} ({top_bowler['wickets']}/{top_bowler['runs']})."
            if top_bowler
            else ""
        )
        return (
            f"**{team}** is **{runs}/{wickets}** in **{overs} overs** (RR: {rr}{rrr_clause}). "
            f"Current partnership: {partnership['runs']} runs ({partnership['balls']} balls).{top_bat_clause}{top_bowl_clause}{status_note}",
            "grounded-local",
        )


ai_service = AIService()
