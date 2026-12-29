import logging
from typing import Any

from pydantic import ValidationError

from app.agents.base import GeminiAgent
from app.agents.complaint_agent import ComplaintAgent
from app.agents.compliance_agent import ComplianceAgent
from app.agents.contracts import AIRequest, AIResponse, EvidenceReference
from app.agents.evidence_agent import EvidenceAgent
from app.agents.language_agent import LanguageAgent
from app.agents.report_agent import ReportAgent
from app.agents.safety_agent import SafetyAgent
from app.agents.voice_agent import VoiceAgent
from app.agents.wage_agent import WageAgent


logger = logging.getLogger(__name__)


class AIOrchestrator:
    _SPECIALIST_CONTEXT_FIELDS = {
        "complaint": (
            "employer_name",
            "industry",
            "employment_type",
            "jurisdiction",
        ),
        "wage": ("expected_amount", "received_amount", "currency", "pay_period"),
        "safety": (
            "hazard",
            "hazard_type",
            "incident_location",
            "incident_date",
            "injury_details",
            "immediate_danger",
        ),
        "evidence": (),
        "compliance": (
            "jurisdiction",
            "employer_name",
            "industry",
            "employment_type",
            "worker_type",
            "expected_amount",
            "received_amount",
            "currency",
            "pay_period",
        ),
        "report": ("prior_analyses",),
        "voice": (),
    }
    _WAGE_DETAIL_FIELDS = (
        "expected_amount",
        "received_amount",
        "currency",
        "pay_period",
    )

    _INTENT_ROUTES = {
        "complaint": "complaint",
        "complaints": "complaint",
        "grievance": "complaint",
        "workplace_grievance": "complaint",
        "wage": "wage",
        "wages": "wage",
        "wage_discrepancy": "wage",
        "safety": "safety",
        "evidence": "evidence",
        "document": "evidence",
        "documents": "evidence",
        "compliance": "compliance",
        "employer_compliance": "compliance",
        "report": "report",
        "grievance_report": "report",
        "consolidated_report": "report",
    }

    def __init__(
        self,
        *,
        language_agent: LanguageAgent | None = None,
        complaint_agent: ComplaintAgent | None = None,
        wage_agent: WageAgent | None = None,
        safety_agent: SafetyAgent | None = None,
        voice_agent: VoiceAgent | None = None,
        evidence_agent: EvidenceAgent | None = None,
        compliance_agent: ComplianceAgent | None = None,
        report_agent: ReportAgent | None = None,
    ) -> None:
        self.language_agent = (
            language_agent if language_agent is not None else LanguageAgent()
        )
        self.complaint_agent = (
            complaint_agent if complaint_agent is not None else ComplaintAgent()
        )
        self.wage_agent = wage_agent if wage_agent is not None else WageAgent()
        self.safety_agent = safety_agent if safety_agent is not None else SafetyAgent()
        self.voice_agent = voice_agent if voice_agent is not None else VoiceAgent()
        self.evidence_agent = (
            evidence_agent if evidence_agent is not None else EvidenceAgent()
        )
        self.compliance_agent = (
            compliance_agent if compliance_agent is not None else ComplianceAgent()
        )
        self.report_agent = report_agent if report_agent is not None else ReportAgent()

    def handle_query(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Preserve the original legacy envelope for existing callers."""
        return self._dispatch(query, context)

    def handle_request(self, request: AIRequest | dict[str, Any]) -> dict[str, Any]:
        try:
            ai_request = (
                request
                if isinstance(request, AIRequest)
                else AIRequest.model_validate(request)
            )
        except (ValidationError, TypeError):
            return AIResponse(
                success=False,
                agent_type="orchestrator",
                error={
                    "code": "invalid_request",
                    "message": "The AI request is invalid or missing required fields.",
                },
            ).model_dump(mode="json", exclude_none=True)

        context = dict(ai_request.context)
        if ai_request.preferred_language:
            context["preferred_language"] = ai_request.preferred_language
        if ai_request.wage_details is not None:
            context["wage_details"] = ai_request.wage_details
            context.update(ai_request.wage_details)
        evidence_references = list(ai_request.evidence_references)

        language_context = (
            {"preferred_language": ai_request.preferred_language}
            if ai_request.preferred_language
            else {}
        )
        legacy = self._dispatch(
            ai_request.worker_message,
            context,
            language_context=language_context,
            evidence_references=evidence_references,
        )
        dispatch_data = legacy.get("data") or {}
        understanding = dispatch_data.get("understanding") or {}
        result = dispatch_data.get("result") or {}
        analysis = result.get("data") or {}
        if not isinstance(analysis, dict):
            analysis = {}
        route = dispatch_data.get("routed_to", "orchestrator")
        intent = dispatch_data.get("intent")

        response_data: dict[str, Any] = {
            "success": bool(legacy.get("ok")),
            "detected_language": understanding.get("language")
            or ai_request.preferred_language,
            "detected_intent": intent,
            "agent_type": route,
            "extracted_entities": (
                understanding.get("extracted_entities")
                if isinstance(understanding.get("extracted_entities"), dict)
                else None
            ),
            "missing_information": self._string_list(
                analysis.get("missing_information")
            ),
            "worker_response": self._worker_response(analysis),
        }
        if route == "complaint":
            category = analysis.get("category")
            response_data["complaint_category"] = (
                category if isinstance(category, str) else None
            )
        elif route == "wage":
            response_data["wage_analysis"] = analysis
        elif route == "safety":
            response_data["safety_analysis"] = analysis
        elif route == "evidence":
            response_data["evidence_analysis"] = analysis
        elif route == "compliance":
            response_data["compliance_analysis"] = analysis
        elif route == "report":
            response_data["report"] = analysis
            response_data["missing_information"] = self._string_list(
                analysis.get("missing_information")
            )

        error = legacy.get("error")
        if error:
            response_data["error"] = {
                "code": str(
                    error.get("code", "agent_failure")
                    if isinstance(error, dict)
                    else "agent_failure"
                ),
                "message": str(
                    error.get("message", "The AI request failed.")
                    if isinstance(error, dict)
                    else "The AI request failed."
                ),
            }
        return AIResponse(**response_data).model_dump(
            mode="json",
            exclude_none=True,
        )

    def _dispatch(
        self,
        query: str,
        context: dict[str, Any] | None = None,
        *,
        language_context: dict[str, Any] | None = None,
        evidence_references: list[EvidenceReference] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(query, str) or not query.strip():
            return GeminiAgent._error(
                "orchestrator",
                "empty_query",
                "A worker query is required.",
            )
        if context is not None and not isinstance(context, dict):
            return GeminiAgent._error(
                "orchestrator",
                "invalid_context",
                "Context must be a JSON object.",
            )

        request_context = dict(context or {})
        request_context.pop("evidence_references", None)
        if evidence_references:
            request_context["evidence_references"] = [
                reference.model_dump(mode="json", exclude_none=True)
                for reference in evidence_references
            ]
        language_source = (
            language_context if language_context is not None else request_context
        )
        try:
            understanding = self.language_agent.understand(
                query,
                self._language_context(language_source),
            )
        except Exception:
            logger.error("Language agent raised an unexpected exception.")
            understanding = GeminiAgent._error(
                "language",
                "agent_failure",
                "The language agent could not process this request.",
            )
        if (
            not isinstance(understanding, dict)
            or not isinstance(understanding.get("ok"), bool)
            or not understanding.get("ok")
        ):
            error = (
                understanding.get("error")
                if isinstance(understanding, dict)
                else None
            )
            return {
                "ok": False,
                "agent": "orchestrator",
                "data": {"understanding": understanding},
                "error": error
                or {
                    "code": "language_agent_failure",
                    "message": "The language agent could not process this request.",
                },
            }

        language_data = understanding.get("data") or {}
        if not isinstance(language_data, dict):
            return GeminiAgent._error(
                "orchestrator",
                "invalid_language_result",
                "The language agent returned an invalid result.",
            )

        raw_intent = language_data.get("intent")
        intent = (
            raw_intent.strip().lower()
            if isinstance(raw_intent, str) and raw_intent.strip()
            else "ambiguous"
        )
        if language_data.get("needs_clarification") or intent in {
            "ambiguous",
            "unclear",
            "unknown",
        }:
            question = language_data.get("clarification_question")
            result = {
                "ok": True,
                "agent": "clarification",
                "data": {
                    "response": question
                    if isinstance(question, str) and question.strip()
                    else "Could you share a little more detail so I can direct your request?",
                    "missing_information": self._string_list(
                        language_data.get("missing_information")
                    ),
                },
                "error": None,
            }
            route = "clarification"
        else:
            route = self._INTENT_ROUTES.get(intent, "voice")
            result = self._call_specialist(
                route,
                query,
                request_context,
                evidence_references=evidence_references,
            )

        if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
            result = GeminiAgent._error(
                route,
                "invalid_agent_result",
                "The selected agent returned an invalid result.",
            )
        elif not result["ok"] and not isinstance(result.get("error"), dict):
            result["error"] = {
                "code": "agent_failure",
                "message": "The selected AI agent could not process this request.",
            }

        return {
            "ok": bool(result.get("ok")),
            "agent": "orchestrator",
            "data": {
                "intent": intent,
                "language": language_data.get("language", "unknown"),
                "routed_to": route,
                "understanding": language_data,
                "result": result,
            },
            "error": result.get("error"),
        }

    def _call_specialist(
        self,
        route: str,
        query: str,
        context: dict[str, Any],
        *,
        evidence_references: list[EvidenceReference] | None = None,
    ) -> dict[str, Any]:
        specialist_context = self._specialist_context(route, context)
        try:
            if route == "complaint":
                return self.complaint_agent.classify(query, specialist_context)
            if route == "wage":
                return self.wage_agent.analyze(query, specialist_context)
            if route == "safety":
                return self.safety_agent.classify(query, specialist_context)
            if route == "evidence":
                return self.evidence_agent.analyze(
                    query,
                    evidence_references,
                    specialist_context,
                )
            if route == "compliance":
                return self.compliance_agent.assess(query, specialist_context)
            if route == "report":
                analyses = specialist_context.get("prior_analyses") or {}
                if not isinstance(analyses, dict):
                    return GeminiAgent._error(
                        "report",
                        "invalid_prior_analyses",
                        "Prior analyses must be supplied as a JSON object.",
                    )
                return self.report_agent.generate(
                    query,
                    complaint_analysis=analyses.get("complaint"),
                    wage_analysis=analyses.get("wage"),
                    safety_analysis=analyses.get("safety"),
                    evidence_analysis=analyses.get("evidence"),
                    compliance_analysis=analyses.get("compliance"),
                    context=specialist_context,
                )
            return self.voice_agent.respond(
                query,
                language=self._language_context(context).get("preferred_language"),
                context=specialist_context,
            )
        except Exception:
            logger.error("AI specialist %s raised an unexpected exception.", route)
            return GeminiAgent._error(
                route,
                "agent_failure",
                "The selected AI agent could not process this request.",
            )

    @staticmethod
    def _language_context(context: dict[str, Any]) -> dict[str, str]:
        preferred_language = context.get("preferred_language")
        if isinstance(preferred_language, str) and preferred_language.strip():
            return {"preferred_language": preferred_language}
        return {}

    @classmethod
    def _specialist_context(
        cls, route: str, context: dict[str, Any]
    ) -> dict[str, Any]:
        permitted_fields = cls._SPECIALIST_CONTEXT_FIELDS.get(route, ())
        filtered = {
            field: context[field] for field in permitted_fields if field in context
        }

        if route in {"wage", "compliance"}:
            wage_details = context.get("wage_details")
            if isinstance(wage_details, dict):
                filtered.update(
                    {
                        field: wage_details[field]
                        for field in cls._WAGE_DETAIL_FIELDS
                        if field in wage_details
                    }
                )

        if route == "report":
            wage_details = context.get("wage_details")
            if isinstance(wage_details, dict):
                filtered["wage_details"] = {
                    field: wage_details[field]
                    for field in cls._WAGE_DETAIL_FIELDS
                    if field in wage_details
                }
            else:
                flat_wage_details = {
                    field: context[field]
                    for field in cls._WAGE_DETAIL_FIELDS
                    if field in context
                }
                if flat_wage_details:
                    filtered["wage_details"] = flat_wage_details

            if "evidence_references" in context:
                references = context["evidence_references"]
                if isinstance(references, list):
                    filtered["evidence_references"] = [
                        {
                            field: reference[field]
                            for field in ("reference_id", "document_type")
                            if field in reference
                        }
                        if isinstance(reference, dict)
                        else reference
                        for reference in references
                    ]
                else:
                    filtered["evidence_references"] = references

        return filtered

    @staticmethod
    def _string_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, str)]

    @staticmethod
    def _worker_response(data: dict[str, Any]) -> str | None:
        for key in (
            "response",
            "worker_response",
            "clarification_question",
            "recommended_next_step",
            "summary",
        ):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value
        return None
