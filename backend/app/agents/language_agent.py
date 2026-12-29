from typing import Any

from app.agents.base import GeminiAgent


class LanguageAgent(GeminiAgent):
    def understand(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        prompt = self._prompt(
            "Understand this worker query. Detect whether it is Telugu, English, "
            "Tenglish (Telugu written in Latin script or mixed Telugu-English), "
            "or unknown. Identify one intent from complaint, wage, safety, or "
            "general. Return keys: language, intent, normalized_query, summary.",
            query,
            context,
        )
        return self.generate_json(agent="language", prompt=prompt)
