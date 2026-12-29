from typing import Any

from app.agents.base import GeminiAgent


class LanguageAgent(GeminiAgent):
    def understand(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        prompt = self._prompt(
            "Understand this worker query. Detect whether it is Telugu, English, "
            "Tenglish (Telugu written in Latin script or mixed Telugu-English), "
            "or unknown. Identify one intent from complaint, wage, safety, "
            "evidence, compliance, report, general, or ambiguous. Respect the "
            "preferred language in context when answering. Set "
            "needs_clarification to true and provide clarification_question "
            "when the request is too ambiguous to route safely. Return keys: "
            "language, intent, normalized_query, summary, extracted_entities, "
            "needs_clarification, clarification_question.",
            query,
            context,
        )
        return self.generate_json(agent="language", prompt=prompt)
