from typing import Any

from app.agents.complaint_agent import ComplaintAgent
from app.agents.language_agent import LanguageAgent
from app.agents.safety_agent import SafetyAgent
from app.agents.voice_agent import VoiceAgent
from app.agents.wage_agent import WageAgent


class AIOrchestrator:
    _INTENT_ROUTES = {
        "complaint": "complaint",
        "complaints": "complaint",
        "wage": "wage",
        "wages": "wage",
        "wage_discrepancy": "wage",
        "safety": "safety",
    }

    def __init__(
        self,
        *,
        language_agent: LanguageAgent | None = None,
        complaint_agent: ComplaintAgent | None = None,
        wage_agent: WageAgent | None = None,
        safety_agent: SafetyAgent | None = None,
        voice_agent: VoiceAgent | None = None,
    ) -> None:
        self.language_agent = language_agent or LanguageAgent()
        self.complaint_agent = complaint_agent or ComplaintAgent()
        self.wage_agent = wage_agent or WageAgent()
        self.safety_agent = safety_agent or SafetyAgent()
        self.voice_agent = voice_agent or VoiceAgent()

    def handle_query(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if not query.strip():
            return {
                "ok": False,
                "agent": "orchestrator",
                "data": None,
                "error": {
                    "code": "empty_query",
                    "message": "A worker query is required.",
                },
            }

        understanding = self.language_agent.understand(query, context)
        if not understanding["ok"]:
            return {
                "ok": False,
                "agent": "orchestrator",
                "data": {"understanding": understanding},
                "error": understanding["error"],
            }

        language_data = understanding["data"]
        intent = str(language_data.get("intent", "general")).strip().lower()
        route = self._INTENT_ROUTES.get(intent, "voice")
        if route == "complaint":
            result = self.complaint_agent.classify(query, context)
        elif route == "wage":
            result = self.wage_agent.analyze(query, context)
        elif route == "safety":
            result = self.safety_agent.classify(query, context)
        else:
            result = self.voice_agent.respond(
                query,
                language=language_data.get("language"),
                context=context,
            )

        return {
            "ok": result["ok"],
            "agent": "orchestrator",
            "data": {
                "intent": intent,
                "language": language_data.get("language", "unknown"),
                "routed_to": route,
                "understanding": language_data,
                "result": result,
            },
            "error": result["error"],
        }
