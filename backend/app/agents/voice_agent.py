from typing import Any

from app.agents.base import GeminiAgent


class VoiceAgent(GeminiAgent):
    def respond(
        self,
        query: str,
        *,
        language: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response_context = dict(context or {})
        if language:
            response_context["response_language"] = language
        prompt = self._prompt(
            "Answer the worker clearly and concisely in the requested language "
            "when provided. This is a text-only assistant; do not claim to "
            "process or produce audio. Return keys: response, language, "
            "suggested_follow_up.",
            query,
            response_context,
        )
        return self.generate_json(agent="voice", prompt=prompt)
