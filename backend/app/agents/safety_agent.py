from typing import Any

from app.agents.base import GeminiAgent


class SafetyAgent(GeminiAgent):
    def classify(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        prompt = self._prompt(
            "Classify this workplace safety query. Return keys: category, "
            "urgency (routine, urgent, immediate_danger), summary, "
            "recommended_next_step. If the worker appears to be in immediate "
            "danger, advise moving to a safe place and contacting local "
            "emergency services or a trusted on-site safety contact. Do not "
            "claim that help has been contacted.",
            query,
            context,
        )
        return self.generate_json(agent="safety", prompt=prompt)
