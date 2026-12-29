from typing import Any

from app.agents.base import GeminiAgent


class ReportAgent(GeminiAgent):
    def generate(
        self,
        query: str,
        *,
        complaint_analysis: dict[str, Any] | None = None,
        wage_analysis: dict[str, Any] | None = None,
        safety_analysis: dict[str, Any] | None = None,
        evidence_analysis: dict[str, Any] | None = None,
        compliance_analysis: dict[str, Any] | None = None,
        verified_information: list[str] | None = None,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(query, str) or not query.strip():
            return self._error(
                "report",
                "invalid_query",
                "A non-empty worker query is required.",
            )
        if verified_information is not None and (
            not isinstance(verified_information, list)
            or not all(
                isinstance(item, str) and item.strip() for item in verified_information
            )
        ):
            return self._error(
                "report",
                "invalid_verified_information",
                "Verified information must be a list of non-empty strings.",
            )
        if verified_information:
            return self._error(
                "report",
                "untrusted_verified_information",
                "Verified information must be supplied by a trusted integration layer.",
            )
        if context is not None and not isinstance(context, dict):
            return self._error(
                "report",
                "invalid_context",
                "Context must be supplied as a JSON object.",
            )

        supplied_context = context or {}
        prior_analyses = supplied_context.get("prior_analyses") or {}
        if not isinstance(prior_analyses, dict):
            return self._error(
                "report",
                "invalid_prior_analyses",
                "Prior analyses must be supplied as a JSON object.",
            )
        prior_analyses = dict(prior_analyses)
        raw_references = supplied_context.get("evidence_references", [])
        if not isinstance(raw_references, list):
            return self._error(
                "report",
                "invalid_context",
                "evidence_references must be supplied as a list.",
            )
        evidence_references: list[dict[str, str]] = []
        for reference in raw_references:
            if not isinstance(reference, dict):
                return self._error(
                    "report",
                    "invalid_context",
                    "Each evidence reference must be a JSON object.",
                )
            reference_id = reference.get("reference_id")
            if not isinstance(reference_id, str) or not reference_id.strip():
                return self._error(
                    "report",
                    "invalid_context",
                    "Each evidence reference must include a reference_id.",
                )
            normalized_reference = {"reference_id": reference_id.strip()}
            document_type = reference.get("document_type")
            if isinstance(document_type, str) and document_type.strip():
                normalized_reference["document_type"] = document_type.strip()
            evidence_references.append(normalized_reference)

        supplied_analyses = {
            "complaint": complaint_analysis,
            "wage": wage_analysis,
            "safety": safety_analysis,
            "evidence": evidence_analysis,
            "compliance": compliance_analysis,
        }
        for name, analysis in supplied_analyses.items():
            if analysis is not None:
                if not isinstance(analysis, dict):
                    return self._error(
                        "report",
                        "invalid_analysis",
                        f"{name} analysis must be supplied as a JSON object.",
                    )
                prior_analyses[name] = analysis

        worker_information: dict[str, Any] = {"message": query.strip()}
        for field in ("wage_details", "evidence_references"):
            if field in supplied_context:
                worker_information[field] = (
                    evidence_references
                    if field == "evidence_references"
                    else supplied_context[field]
                )
        report_context = {
            "worker_provided_information": worker_information,
            "prior_analyses": prior_analyses,
        }
        prompt = self._prompt(
            "Draft a structured, plain-language worker grievance report using "
            "only the supplied worker message and analyses. Never invent names, "
            "dates, amounts, evidence, or facts. Do not convert an AI inference "
            "or allegation into a verified fact. Return keys: summary, "
            "extracted_facts, missing_information, suggested_next_steps, "
            "evidence_references. Keep advice practical and uncertainty clear.",
            query,
            report_context,
        )
        result = self.generate_json(agent="report", prompt=prompt)
        if result["ok"]:
            report = result["data"]
            if not isinstance(report.get("summary"), str) or not report["summary"].strip():
                return self._error(
                    "report",
                    "invalid_model_response",
                    "Gemini returned a report without a usable summary.",
                )
            for field in (
                "extracted_facts",
                "missing_information",
                "suggested_next_steps",
                "evidence_references",
            ):
                report.setdefault(field, [])
                if not isinstance(report[field], list):
                    return self._error(
                        "report",
                        "invalid_model_response",
                        "Gemini returned a report with an unexpected structure.",
                    )
            if not all(
                isinstance(item, str) for item in report["missing_information"]
            ):
                return self._error(
                    "report",
                    "invalid_model_response",
                    "Gemini returned missing-information entries in an unexpected format.",
                )
            for analysis in prior_analyses.values():
                if isinstance(analysis, dict):
                    inherited_missing = analysis.get("missing_information", [])
                    if isinstance(inherited_missing, list):
                        for missing_item in inherited_missing:
                            if (
                                isinstance(missing_item, str)
                                and missing_item not in report["missing_information"]
                            ):
                                report["missing_information"].append(missing_item)
            report["worker_provided_information"] = worker_information
            report["ai_inferred_information"] = prior_analyses
            report["ai_generated_information"] = {
                field: report[field]
                for field in ("summary", "extracted_facts", "suggested_next_steps")
            }
            report["verified_information"] = []
            report["evidence_references"] = evidence_references
        return result
