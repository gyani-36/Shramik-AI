from typing import Any

from app.agents.base import GeminiAgent


class ComplaintAgent(GeminiAgent):
    def classify(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        prompt = self._prompt(
            "Classify the worker's workplace complaint. Return keys: category, "
            "severity (low, medium, high), summary, recommended_next_step. "
            "Do not invent facts not present in the input.",
            query,
            context,
        )
        return self.generate_json(agent="complaint", prompt=prompt)
