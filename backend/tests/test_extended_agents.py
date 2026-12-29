import json
from types import SimpleNamespace
from typing import Any

import pytest

from app.agents.compliance_agent import ComplianceAgent
from app.agents.contracts import AIRequest
from app.agents.evidence_agent import EvidenceAgent
from app.agents.orchestrator import AIOrchestrator
from app.agents.report_agent import ReportAgent


class FakeModels:
    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        return SimpleNamespace(text=self.response_text)


class StubLanguageAgent:
    def __init__(self, intent: str, **data: Any) -> None:
        self.intent = intent
        self.data = data
        self.calls: list[dict[str, Any]] = []

    def understand(self, query: str, context: dict[str, Any] | None = None):
        self.calls.append({"query": query, "context": context or {}})
        return {
            "ok": True,
            "agent": "language",
            "data": {"intent": self.intent, "language": "Tenglish", **self.data},
            "error": None,
        }


class StubSpecialist:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.fail = fail

    def _result(self, method: str, *args: Any, **kwargs: Any):
        self.calls.append((method, args, kwargs))
        if self.fail:
            raise RuntimeError("private failure detail")
        return {
            "ok": True,
            "agent": "stub",
            "data": {"summary": "Preliminary result", "missing_information": []},
            "error": None,
        }

    def classify(self, *args: Any, **kwargs: Any):
        return self._result("classify", *args, **kwargs)

    def analyze(self, *args: Any, **kwargs: Any):
        return self._result("analyze", *args, **kwargs)

    def assess(self, *args: Any, **kwargs: Any):
        return self._result("assess", *args, **kwargs)

    def generate(self, *args: Any, **kwargs: Any):
        return self._result("generate", *args, **kwargs)

    def respond(self, *args: Any, **kwargs: Any):
        return self._result("respond", *args, **kwargs)


def _client(response: dict[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(
        models=FakeModels(json.dumps(response, ensure_ascii=False))
    )


def test_evidence_agent_analyzes_only_preextracted_content() -> None:
    models = FakeModels(
        '{"documents":[{"reference_id":"ev-1","identified_type":"wage_statement",'
        '"relevant_dates":[],"amounts":["10000"],"employer_details":null,'
        '"clarity_notes":[]}],"summary":"One wage statement",'
        '"relevant_evidence":["ev-1"],"missing_information":[]}'
    )
    agent = EvidenceAgent(api_key="test-key", client=SimpleNamespace(models=models))

    result = agent.analyze(
        "Check my wage proof",
        [
            {
                "reference_id": "ev-1",
                "document_type": "document",
                "metadata": {"uploaded_at": "2026-03-01"},
                "extracted_text": "Wage statement amount: INR 10000",
            }
        ],
    )

    assert result["ok"] is True
    assert result["data"]["document_count"] == 1
    assert result["data"]["ocr_performed"] is False
    assert result["data"]["documents"][0]["reference_id"] == "ev-1"
    assert result["data"]["relevant_evidence"] == ["ev-1"]
    assert "Wage statement amount" in models.calls[0]["contents"]
    assert "do not claim OCR or file access" in models.calls[0]["contents"]


def test_evidence_agent_rejects_unknown_document_reference() -> None:
    agent = EvidenceAgent(
        api_key="test-key",
        client=_client(
            {
                "documents": [{"reference_id": "fabricated-id"}],
                "summary": "Document summary",
                "relevant_evidence": ["ev-1"],
            }
        ),
    )

    response = agent.analyze(
        "Review the evidence",
        [{"reference_id": "ev-1"}],
    )

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_model_response"


def test_evidence_agent_rejects_unknown_relevant_evidence_reference() -> None:
    agent = EvidenceAgent(
        api_key="test-key",
        client=_client(
            {
                "documents": [{"reference_id": "ev-1"}],
                "summary": "Document summary",
                "relevant_evidence": ["fabricated-id"],
            }
        ),
    )

    response = agent.analyze(
        "Review the evidence",
        [{"reference_id": "ev-1"}],
    )

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_model_response"


@pytest.mark.parametrize(
    "response_data",
    [
        {"summary": "Missing documents", "relevant_evidence": []},
        {"summary": "Missing relevant evidence", "documents": []},
        {"summary": "Both arrays are missing"},
    ],
)
def test_evidence_agent_rejects_missing_required_model_arrays(
    response_data: dict[str, Any],
) -> None:
    agent = EvidenceAgent(api_key="test-key", client=_client(response_data))

    response = agent.analyze("Review the evidence", [{"reference_id": "ev-1"}])

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_model_response"


@pytest.mark.parametrize(
    "response_data",
    [
        {
            "summary": "Documents is not a list",
            "documents": "ev-1",
            "relevant_evidence": [],
        },
        {
            "summary": "Relevant evidence is not a list",
            "documents": [],
            "relevant_evidence": "ev-1",
        },
    ],
)
def test_evidence_agent_rejects_non_list_required_model_arrays(
    response_data: dict[str, Any],
) -> None:
    agent = EvidenceAgent(api_key="test-key", client=_client(response_data))

    response = agent.analyze("Review the evidence", [{"reference_id": "ev-1"}])

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_model_response"


def test_evidence_agent_handles_missing_and_invalid_evidence() -> None:
    agent = EvidenceAgent()

    missing = agent.analyze("Please review my evidence")
    invalid = agent.analyze("Please review my evidence", [{"document_type": "image"}])

    assert missing["ok"] is True
    assert missing["data"]["missing_information"] == ["evidence_references"]
    assert invalid["ok"] is False
    assert invalid["error"]["code"] == "invalid_evidence"


def test_compliance_agent_marks_assessment_preliminary_and_flags_jurisdiction() -> None:
    agent = ComplianceAgent(
        api_key="test-key",
        client=_client(
            {
                "potential_concerns": [
                    {"concern": "Unpaid overtime", "basis": "Worker report"}
                ],
                "missing_information": [],
                "verification_steps": ["Compare the wage statement to attendance."],
                "jurisdiction": "untrusted model answer",
            }
        ),
    )

    result = agent.assess("My overtime was not included.")

    assert result["ok"] is True
    assert result["data"]["assessment_status"] == "preliminary"
    assert result["data"]["legal_conclusion"] is None
    assert result["data"]["jurisdiction"] is None
    assert "jurisdiction" in result["data"]["missing_information"]


def test_report_agent_separates_worker_ai_and_verified_information() -> None:
    agent = ReportAgent(
        api_key="test-key",
        client=_client(
            {
                "summary": "The worker reports missing overtime pay.",
                "extracted_facts": ["Overtime was reported as missing."],
                "missing_information": ["Pay period"],
                "suggested_next_steps": ["Compare attendance and payroll records."],
                "evidence_references": ["invented-ref"],
            }
        ),
    )

    result = agent.generate(
        "My overtime was not paid.",
        wage_analysis={"status": "possible_short_payment"},
        context={
            "wage_details": {"expected_amount": "12000"},
            "evidence_references": [
                {"reference_id": "ev-3", "document_type": "wage_statement"}
            ],
            "prior_analyses": {
                "safety": {"missing_information": ["incident_location"]}
            },
        },
    )

    assert result["ok"] is True
    assert result["data"]["worker_provided_information"] == {
        "message": "My overtime was not paid.",
        "wage_details": {"expected_amount": "12000"},
        "evidence_references": [
            {"reference_id": "ev-3", "document_type": "wage_statement"}
        ],
    }
    assert result["data"]["evidence_references"] == [
        {"reference_id": "ev-3", "document_type": "wage_statement"}
    ]
    assert result["data"]["ai_inferred_information"]["wage"]["status"] == (
        "possible_short_payment"
    )
    assert result["data"]["ai_generated_information"] == {
        "summary": "The worker reports missing overtime pay.",
        "extracted_facts": ["Overtime was reported as missing."],
        "suggested_next_steps": ["Compare attendance and payroll records."],
    }
    assert result["data"]["verified_information"] == []
    assert result["data"]["missing_information"] == [
        "Pay period",
        "incident_location",
    ]
    json.dumps(result)


def test_report_agent_rejects_untrusted_verified_information() -> None:
    agent = ReportAgent(
        api_key="test-key",
        client=_client(
            {
                "summary": "Should not be used.",
                "extracted_facts": [],
                "suggested_next_steps": [],
            }
        ),
    )

    response = agent.generate(
        "My wages were short.",
        verified_information=["Payroll records confirmed a short payment."],
    )

    assert response["ok"] is False
    assert response["error"]["code"] == "untrusted_verified_information"
    assert agent._client.models.calls == []


def test_new_agents_reject_invalid_context_without_calling_gemini() -> None:
    evidence = EvidenceAgent(api_key="test-key", client=_client({}))
    compliance = ComplianceAgent(api_key="test-key", client=_client({}))
    report = ReportAgent(api_key="test-key", client=_client({}))

    evidence_result = evidence.analyze("Review this", context=[])
    compliance_result = compliance.assess("Assess this", context=[])
    report_result = report.generate("Summarize this", context=[])

    assert evidence_result["error"]["code"] == "invalid_context"
    assert compliance_result["error"]["code"] == "invalid_context"
    assert report_result["error"]["code"] == "invalid_context"
    assert evidence._client.models.calls == []
    assert compliance._client.models.calls == []
    assert report._client.models.calls == []


@pytest.mark.parametrize(
    ("intent", "expected_route", "expected_method"),
    [
        ("complaint", "complaint", "classify"),
        ("wage", "wage", "analyze"),
        ("safety", "safety", "classify"),
        ("evidence", "evidence", "analyze"),
        ("compliance", "compliance", "assess"),
        ("report", "report", "generate"),
    ],
)
def test_orchestrator_routes_to_one_selected_specialist(
    intent: str, expected_route: str, expected_method: str
) -> None:
    language = StubLanguageAgent(intent)
    agents = {
        "complaint": StubSpecialist(),
        "wage": StubSpecialist(),
        "safety": StubSpecialist(),
        "evidence": StubSpecialist(),
        "compliance": StubSpecialist(),
        "report": StubSpecialist(),
        "voice": StubSpecialist(),
    }
    orchestrator = AIOrchestrator(
        language_agent=language,
        complaint_agent=agents["complaint"],
        wage_agent=agents["wage"],
        safety_agent=agents["safety"],
        evidence_agent=agents["evidence"],
        compliance_agent=agents["compliance"],
        report_agent=agents["report"],
        voice_agent=agents["voice"],
    )

    response = orchestrator.handle_request(
        {
            "worker_message": "Naku issue undi",
            "preferred_language": "Tenglish",
            "conversation_id": "session-7",
        }
    )

    assert response["success"] is True
    assert response["agent_type"] == expected_route
    called = [
        (name, agent.calls[0][0])
        for name, agent in agents.items()
        if agent.calls
    ]
    assert called == [(expected_route, expected_method)]
    assert language.calls[0]["context"]["preferred_language"] == "Tenglish"
    assert "wage_details" not in language.calls[0]["context"]
    assert "evidence_references" not in language.calls[0]["context"]
    json.dumps(response)


def test_orchestrator_returns_clarification_without_calling_specialist() -> None:
    language = StubLanguageAgent(
        "ambiguous",
        needs_clarification=True,
        clarification_question="మీరు ఏ సమస్య గురించి చెబుతున్నారు?",
        missing_information=["issue_type"],
    )
    complaint = StubSpecialist()
    orchestrator = AIOrchestrator(
        language_agent=language,
        complaint_agent=complaint,
        wage_agent=StubSpecialist(),
        safety_agent=StubSpecialist(),
        evidence_agent=StubSpecialist(),
        compliance_agent=StubSpecialist(),
        report_agent=StubSpecialist(),
        voice_agent=StubSpecialist(),
    )

    response = orchestrator.handle_request({"worker_message": "Naku help kavali"})

    assert response["success"] is True
    assert response["agent_type"] == "clarification"
    assert response["worker_response"] == "మీరు ఏ సమస్య గురించి చెబుతున్నారు?"
    assert response["missing_information"] == ["issue_type"]
    assert complaint.calls == []


def test_legacy_orchestrator_isolates_language_context_and_preserves_envelope() -> None:
    language = StubLanguageAgent("complaint")
    complaint = StubSpecialist()
    orchestrator = AIOrchestrator(
        language_agent=language,
        complaint_agent=complaint,
        wage_agent=StubSpecialist(),
        safety_agent=StubSpecialist(),
        evidence_agent=StubSpecialist(),
        compliance_agent=StubSpecialist(),
        report_agent=StubSpecialist(),
        voice_agent=StubSpecialist(),
    )

    response = orchestrator.handle_query(
        "My employer withheld my pay.",
        {
            "preferred_language": "Telugu",
            "employer_name": "Factory A",
            "jurisdiction": "IN",
            "wage_details": {"expected_amount": "12000"},
            "evidence_references": [
                {
                    "reference_id": "ev-private",
                    "extracted_text": "private evidence text",
                }
            ],
            "worker_name": "Private Worker",
            "personal_contact": "private-contact",
        },
    )

    assert response["ok"] is True
    assert set(response) == {"ok", "agent", "data", "error"}
    assert language.calls[0]["context"] == {"preferred_language": "Telugu"}
    assert complaint.calls[0][1][1] == {
        "employer_name": "Factory A",
        "jurisdiction": "IN",
    }


@pytest.mark.parametrize(
    ("intent", "expected_context"),
    [
        (
            "complaint",
            {
                "employer_name": "Factory A",
                "industry": "construction",
                "employment_type": "contract",
                "jurisdiction": "IN",
            },
        ),
        (
            "wage",
            {
                "expected_amount": "12000",
                "received_amount": "10000",
                "currency": "INR",
                "pay_period": "2026-02",
            },
        ),
        (
            "safety",
            {
                "hazard": "unguarded machine",
                "hazard_type": "machine",
                "incident_location": "Zone 2",
                "incident_date": "2026-02-01",
                "injury_details": "minor cut",
                "immediate_danger": True,
            },
        ),
        ("evidence", {}),
        (
            "compliance",
            {
                "jurisdiction": "IN",
                "employer_name": "Factory A",
                "industry": "construction",
                "employment_type": "contract",
                "worker_type": "contractor",
                "expected_amount": "12000",
                "received_amount": "10000",
                "currency": "INR",
                "pay_period": "2026-02",
            },
        ),
        (
            "report",
            {
                "prior_analyses": {"wage": {"status": "underpaid"}},
                "wage_details": {
                    "expected_amount": "12000",
                    "received_amount": "10000",
                    "currency": "INR",
                    "pay_period": "2026-02",
                },
                "evidence_references": [
                    {
                        "reference_id": "ev-1",
                        "document_type": "wage_statement",
                    }
                ],
            },
        ),
        ("general", {}),
    ],
)
def test_orchestrator_limits_specialist_context(
    intent: str, expected_context: dict[str, Any]
) -> None:
    language = StubLanguageAgent(intent)
    agents = {
        "complaint": StubSpecialist(),
        "wage": StubSpecialist(),
        "safety": StubSpecialist(),
        "evidence": StubSpecialist(),
        "compliance": StubSpecialist(),
        "report": StubSpecialist(),
        "voice": StubSpecialist(),
    }
    orchestrator = AIOrchestrator(
        language_agent=language,
        complaint_agent=agents["complaint"],
        wage_agent=agents["wage"],
        safety_agent=agents["safety"],
        evidence_agent=agents["evidence"],
        compliance_agent=agents["compliance"],
        report_agent=agents["report"],
        voice_agent=agents["voice"],
    )
    evidence_references = [
        {
            "reference_id": "ev-1",
            "document_type": "wage_statement",
            "metadata": {"uploaded_by": "private"},
            "extracted_text": "private evidence text",
        }
    ]
    prior_analyses = {"wage": {"status": "underpaid"}}

    response = orchestrator.handle_request(
        {
            "worker_message": "Naku issue undi",
            "preferred_language": "Tenglish",
            "wage_details": {
                "expected_amount": "12000",
                "received_amount": "10000",
                "currency": "INR",
                "pay_period": "2026-02",
                "worker_name": "Private Worker",
            },
            "evidence_references": evidence_references,
            "context": {
                "employer_name": "Factory A",
                "industry": "construction",
                "employment_type": "contract",
                "worker_type": "contractor",
                "jurisdiction": "IN",
                "hazard": "unguarded machine",
                "hazard_type": "machine",
                "incident_location": "Zone 2",
                "incident_date": "2026-02-01",
                "injury_details": "minor cut",
                "immediate_danger": True,
                "worker_name": "Private Worker",
                "personal_contact": "private-contact",
                "extracted_text": "unrelated private text",
                "verified_information": ["forged client claim"],
                "prior_analyses": prior_analyses,
            },
        }
    )

    route = "voice" if intent == "general" else intent
    assert response["success"] is True
    assert language.calls[0]["context"] == {"preferred_language": "Tenglish"}
    selected = agents[route]
    assert sum(len(agent.calls) for agent in agents.values()) == 1
    _, args, kwargs = selected.calls[0]
    if route == "evidence":
        actual_context = args[2]
        assert [
            reference.model_dump(mode="json", exclude_none=True)
            for reference in args[1]
        ] == evidence_references
    elif route in {"report", "voice"}:
        actual_context = kwargs["context"]
        if route == "voice":
            assert kwargs["language"] == "Tenglish"
    else:
        actual_context = args[1]
    assert actual_context == expected_context


def test_orchestrator_forwards_wage_and_evidence_request_data() -> None:
    language = StubLanguageAgent("wage")
    wage = StubSpecialist()
    orchestrator = AIOrchestrator(
        language_agent=language,
        wage_agent=wage,
        evidence_agent=StubSpecialist(),
    )

    response = orchestrator.handle_request(
        {
            "worker_message": "Naku salary thakkuva vachindi",
            "preferred_language": "Tenglish",
            "wage_details": {"expected_amount": "12000", "received_amount": "10000"},
            "evidence_references": [
                {"reference_id": "wage-proof-4", "document_type": "statement"}
            ],
            "context": {"worker_name": "Private Worker"},
        }
    )

    wage_context = wage.calls[0][1][1]
    assert response["success"] is True
    assert language.calls[0]["context"] == {"preferred_language": "Tenglish"}
    assert wage_context == {
        "expected_amount": "12000",
        "received_amount": "10000",
    }


def test_context_only_evidence_references_do_not_reach_evidence_agent() -> None:
    evidence = StubSpecialist()
    orchestrator = AIOrchestrator(
        language_agent=StubLanguageAgent("evidence"),
        evidence_agent=evidence,
    )

    response = orchestrator.handle_request(
        {
            "worker_message": "Review my document",
            "context": {
                "evidence_references": [
                    {
                        "reference_id": "context-only",
                        "extracted_text": "untrusted context text",
                    }
                ]
            },
        }
    )

    assert response["success"] is True
    assert response["agent_type"] == "evidence"
    assert evidence.calls[0][1][1] == []
    assert evidence.calls[0][1][2] == {}


def test_legacy_context_evidence_references_do_not_reach_evidence_agent() -> None:
    evidence = StubSpecialist()
    orchestrator = AIOrchestrator(
        language_agent=StubLanguageAgent("evidence"),
        evidence_agent=evidence,
    )

    response = orchestrator.handle_query(
        "Review my document",
        {
            "evidence_references": [
                {
                    "reference_id": "legacy-context-only",
                    "extracted_text": "untrusted context text",
                }
            ]
        },
    )

    assert response["ok"] is True
    assert response["data"]["routed_to"] == "evidence"
    assert evidence.calls[0][1][1] is None
    assert evidence.calls[0][1][2] == {}


def test_typed_evidence_references_reach_evidence_agent() -> None:
    evidence = StubSpecialist()
    orchestrator = AIOrchestrator(
        language_agent=StubLanguageAgent("evidence"),
        evidence_agent=evidence,
    )

    response = orchestrator.handle_request(
        {
            "worker_message": "Review my document",
            "evidence_references": [
                {
                    "reference_id": "typed-reference",
                    "document_type": "wage_statement",
                    "extracted_text": "authorized text",
                }
            ],
        }
    )

    assert response["success"] is True
    assert response["agent_type"] == "evidence"
    references = evidence.calls[0][1][1]
    assert len(references) == 1
    assert references[0].reference_id == "typed-reference"
    assert references[0].extracted_text == "authorized text"


def test_typed_evidence_references_override_conflicting_context_references() -> None:
    evidence = StubSpecialist()
    orchestrator = AIOrchestrator(
        language_agent=StubLanguageAgent("evidence"),
        evidence_agent=evidence,
    )

    response = orchestrator.handle_request(
        {
            "worker_message": "Review my document",
            "evidence_references": [{"reference_id": "typed-reference"}],
            "context": {
                "evidence_references": [
                    {
                        "reference_id": "context-reference",
                        "extracted_text": "untrusted context text",
                    }
                ]
            },
        }
    )

    assert response["success"] is True
    assert response["agent_type"] == "evidence"
    references = evidence.calls[0][1][1]
    assert [reference.reference_id for reference in references] == [
        "typed-reference"
    ]


def test_orchestrator_reports_agent_failure_without_exception_details() -> None:
    orchestrator = AIOrchestrator(
        language_agent=StubLanguageAgent("evidence"),
        evidence_agent=StubSpecialist(fail=True),
    )

    response = orchestrator.handle_request({"worker_message": "Review my document"})

    assert response["success"] is False
    assert response["error"]["code"] == "agent_failure"
    assert "private failure detail" not in json.dumps(response)


def test_request_validation_and_legacy_query_envelope_are_preserved() -> None:
    orchestrator = AIOrchestrator()

    invalid = orchestrator.handle_request({"worker_message": "  "})
    legacy = orchestrator.handle_query(" ")
    typed = AIRequest(worker_message="నాకు సహాయం కావాలి")

    assert invalid["success"] is False
    assert invalid["error"]["code"] == "invalid_request"
    assert legacy == {
        "ok": False,
        "agent": "orchestrator",
        "data": None,
        "error": {
            "code": "empty_query",
            "message": "A worker query is required.",
        },
    }
    assert typed.worker_message == "నాకు సహాయం కావాలి"
