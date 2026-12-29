from typing import Any

from app.agents.base import GeminiAgent


class ComplianceAgent(GeminiAgent):
    def assess(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if not isinstance(query, str) or not query.strip():
            return self._error(
                "compliance",
                "invalid_query",
                "A non-empty worker query is required.",
            )
        if context is not None and not isinstance(context, dict):
            return self._error(
                "compliance",
                "invalid_context",
                "Context must be supplied as a JSON object.",
            )

        supplied_context = dict(context or {})
        jurisdiction = supplied_context.get("jurisdiction")
        if jurisdiction is not None and not isinstance(jurisdiction, str):
            return self._error(
                "compliance",
                "invalid_context",
                "jurisdiction must be supplied as text.",
            )
        prompt = self._prompt(
            "Provide a preliminary issue-spotting assessment of the employer "
            "grievance. Use only supplied facts. Do not assert a legal violation, "
            "invent laws/citations, or treat an allegation as verified. If "
            "jurisdiction is missing or uncertain, state that explicitly. Return "
            "keys: potential_concerns (items with concern, basis, uncertainty), "
            "missing_information, verification_steps, jurisdiction. Suggest "
            "fact-checking steps rather than legal conclusions.",
            query,
            supplied_context,
        )
        result = self.generate_json(agent="compliance", prompt=prompt)
        if result["ok"]:
            data = result["data"]
            list_fields = (
                "potential_concerns",
                "missing_information",
                "verification_steps",
            )
            for field in list_fields:
                data.setdefault(field, [])
                if not isinstance(data[field], list):
                    return self._error(
                        "compliance",
                        "invalid_model_response",
                        "Gemini returned compliance analysis with an unexpected structure.",
                    )
            data["jurisdiction"] = jurisdiction
            data["assessment_status"] = "preliminary"
            data["legal_conclusion"] = None
            if not jurisdiction and "jurisdiction" not in data["missing_information"]:
                data["missing_information"].append("jurisdiction")
        return result
