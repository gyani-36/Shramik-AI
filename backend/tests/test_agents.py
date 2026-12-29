import json
from types import SimpleNamespace
from typing import Any

from app.agents.base import GeminiAgent
from app.agents.complaint_agent import ComplaintAgent
from app.agents.language_agent import LanguageAgent
from app.agents.orchestrator import AIOrchestrator
from app.agents.safety_agent import SafetyAgent
from app.agents.voice_agent import VoiceAgent
from app.agents.wage_agent import WageAgent


class FakeModels:
    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        return SimpleNamespace(text=self.response_text)


class FakeAgent:
    def __init__(self, data: dict[str, Any], agent: str) -> None:
        self.data = data
        self.agent = agent

    def understand(self, query: str, context: dict[str, Any] | None = None):
        return {"ok": True, "agent": self.agent, "data": self.data, "error": None}

    def classify(self, query: str, context: dict[str, Any] | None = None):
        return {"ok": True, "agent": self.agent, "data": self.data, "error": None}

    def analyze(self, query: str, context: dict[str, Any] | None = None):
        return {"ok": True, "agent": self.agent, "data": self.data, "error": None}

    def respond(self, query: str, **kwargs: Any):
        return {"ok": True, "agent": self.agent, "data": self.data, "error": None}


def test_missing_api_key_returns_structured_error(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = LanguageAgent().understand("నాకు జీతం రాలేదు")

    assert response == {
        "ok": False,
        "agent": "language",
        "data": None,
        "error": {
            "code": "missing_api_key",
            "message": "GEMINI_API_KEY is not configured.",
        },
    }


def test_gemini_response_is_json_and_uses_configured_key() -> None:
    models = FakeModels('{"language":"Tenglish","intent":"wage"}')
    client = SimpleNamespace(models=models)
    agent = LanguageAgent(api_key="test-key", client=client)

    response = agent.understand("Naku salary raledu")

    assert response["ok"] is True
    assert response["data"]["language"] == "Tenglish"
    assert models.calls[0]["config"] == {"response_mime_type": "application/json"}
    assert models.calls[0]["model"] == "gemini-2.5-flash"


def test_gemini_api_key_is_read_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "environment-key")
    models = FakeModels('{"language":"English","intent":"general"}')
    agent = LanguageAgent(client=SimpleNamespace(models=models))

    response = agent.understand("Hello")

    assert response["ok"] is True


def test_invalid_gemini_json_is_reported() -> None:
    agent = GeminiAgent(
        api_key="test-key",
        client=SimpleNamespace(models=FakeModels("not JSON")),
    )

    response = agent.generate_json(agent="test", prompt="Return JSON")

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_model_response"


def test_gemini_request_errors_are_reported() -> None:
    class FailingModels:
        def generate_content(self, **kwargs: Any) -> None:
            raise RuntimeError("request failed")

    agent = GeminiAgent(
        api_key="test-key",
        client=SimpleNamespace(models=FailingModels()),
    )

    response = agent.generate_json(agent="test", prompt="Return JSON")

    assert response["ok"] is False
    assert response["error"]["code"] == "gemini_request_failed"


def test_wage_agent_calculates_difference_from_supplied_amounts() -> None:
    models = FakeModels('{"category":"salary","summary":"Short payment"}')
    agent = WageAgent(api_key="test-key", client=SimpleNamespace(models=models))

    response = agent.analyze(
        "My pay was short",
        {"expected_amount": "12000", "received_amount": "10000"},
    )

    assert response["ok"] is True
    assert response["data"]["calculation"] == {
        "expected_amount": "12000",
        "received_amount": "10000",
        "difference": "2000",
        "currency": "INR",
        "status": "underpaid",
    }


def test_orchestrator_routes_to_safety_agent() -> None:
    language = FakeAgent({"language": "Telugu", "intent": "safety"}, "language")
    safety = FakeAgent({"urgency": "urgent"}, "safety")
    orchestrator = AIOrchestrator(
        language_agent=language,
        safety_agent=safety,
        complaint_agent=FakeAgent({}, "complaint"),
        wage_agent=FakeAgent({}, "wage"),
        voice_agent=FakeAgent({}, "voice"),
    )

    response = orchestrator.handle_query("పని ప్రదేశంలో ప్రమాదం ఉంది")

    assert response["ok"] is True
    assert response["data"]["routed_to"] == "safety"
    assert response["data"]["result"]["data"]["urgency"] == "urgent"


def test_specialized_agents_return_json_compatible_responses() -> None:
    models = FakeModels('{"category":"test","summary":"ok"}')
    client = SimpleNamespace(models=models)
    agents = (
        ComplaintAgent(api_key="test-key", client=client),
        SafetyAgent(api_key="test-key", client=client),
        VoiceAgent(api_key="test-key", client=client),
    )

    responses = (
        agents[0].classify("My supervisor withheld my pay"),
        agents[1].classify("There is exposed wiring"),
        agents[2].respond("How do I report a problem?", language="English"),
    )

    assert all(response["ok"] for response in responses)
    json.dumps(responses)
