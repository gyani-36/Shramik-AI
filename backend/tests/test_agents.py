import json
from types import SimpleNamespace
from typing import Any

import pytest

from app.agents.base import GeminiAgent
from app.agents.complaint_agent import ComplaintAgent
from app.agents.language_agent import LanguageAgent
from app.agents.orchestrator import AIOrchestrator
from app.agents.safety_agent import SafetyAgent
from app.agents.voice_agent import VoiceAgent
from app.agents.wage_agent import WageAgent
from app.config import settings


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
    from google import genai

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    def unexpected_client(**kwargs: Any) -> None:
        pytest.fail("Gemini client must not initialize when the API key is missing.")

    monkeypatch.setattr(genai, "Client", unexpected_client)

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


def test_gemini_client_uses_finite_sdk_timeout(monkeypatch) -> None:
    from google import genai

    created: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, *, api_key: str, http_options: Any) -> None:
            created["api_key"] = api_key
            created["http_options"] = http_options
            self.models = FakeModels('{"ok":true}')

    monkeypatch.setattr(genai, "Client", FakeClient)
    agent = GeminiAgent(api_key="test-key")

    response = agent.generate_json(agent="test", prompt="Return JSON")

    assert response["ok"] is True
    assert created["api_key"] == "test-key"
    assert created["http_options"].timeout == 60_000


def test_gemini_timeout_returns_redacted_structured_error(caplog) -> None:
    class TimingOutModels:
        def generate_content(self, **kwargs: Any) -> None:
            raise TimeoutError("secret-key and private worker prompt")

    agent = GeminiAgent(
        api_key="test-key",
        client=SimpleNamespace(models=TimingOutModels()),
    )

    response = agent.generate_json(agent="test", prompt="private worker prompt")

    assert response["ok"] is False
    assert response["error"]["code"] == "gemini_request_failed"
    assert "secret-key" not in caplog.text
    assert "private worker prompt" not in caplog.text


def test_gemini_api_key_is_read_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "environment-key")
    models = FakeModels('{"language":"English","intent":"general"}')
    agent = LanguageAgent(client=SimpleNamespace(models=models))

    assert agent.api_key == "environment-key"
    response = agent.understand("Hello")

    assert response["ok"] is True


def test_gemini_api_key_is_read_from_cached_settings(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(settings, "gemini_api_key", "settings-key")
    models = FakeModels('{"language":"English","intent":"general"}')
    agent = LanguageAgent(client=SimpleNamespace(models=models))

    assert agent.api_key == "settings-key"
    assert agent.understand("Hello")["ok"] is True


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
        "source": "worker_provided_amounts",
        "independently_verified": False,
    }


@pytest.mark.parametrize(
    "context",
    [
        {"expected_amount": "-1", "received_amount": "0"},
        {"expected_amount": "0", "received_amount": "-1"},
    ],
)
def test_negative_wage_amounts_are_rejected(context: dict[str, str]) -> None:
    models = FakeModels('{"summary":"Should not be used"}')
    agent = WageAgent(api_key="test-key", client=SimpleNamespace(models=models))

    response = agent.analyze("Check my wage", context)

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_wage_amount"
    assert models.calls == []


@pytest.mark.parametrize(
    "context",
    [
        {"expected_amount": "-1"},
        {"received_amount": "-1"},
        {"expected_amount": "NaN"},
        {"received_amount": "Infinity"},
    ],
)
def test_invalid_supplied_wage_amount_is_rejected_when_other_is_missing(
    context: dict[str, str],
) -> None:
    models = FakeModels('{"summary":"Should not be used"}')
    agent = WageAgent(api_key="test-key", client=SimpleNamespace(models=models))

    response = agent.analyze("Check my wage", context)

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_wage_amount"
    assert models.calls == []


@pytest.mark.parametrize(
    ("context", "expected_missing"),
    [
        ({"received_amount": "800"}, ["expected_amount"]),
        ({"expected_amount": "1000"}, ["received_amount"]),
        ({}, ["expected_amount", "received_amount"]),
    ],
)
def test_missing_wage_amounts_are_reported_deterministically(
    context: dict[str, str], expected_missing: list[str]
) -> None:
    models = FakeModels('{"summary":"Amounts need follow-up","missing_information":[]}')
    agent = WageAgent(api_key="test-key", client=SimpleNamespace(models=models))

    response = agent.analyze("Check my wage", context)

    assert response["ok"] is True
    assert response["data"]["missing_information"] == expected_missing
    assert "calculation" not in response["data"]


@pytest.mark.parametrize(
    "context",
    [
        {"expected_amount": "NaN", "received_amount": "100"},
        {"expected_amount": "100", "received_amount": "Infinity"},
    ],
)
def test_non_finite_wage_amounts_are_rejected(context: dict[str, str]) -> None:
    agent = WageAgent(
        api_key="test-key",
        client=SimpleNamespace(models=FakeModels('{"summary":"unused"}')),
    )

    response = agent.analyze("Check my wage", context)

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_wage_amount"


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
