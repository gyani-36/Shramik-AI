from app.agents.stt_contracts import STTError, STTResponse
from app.agents.voice_pipeline import VoicePipeline


class FakeSTTAgent:
    def transcribe(self, request):
        self.request = request
        return STTResponse(
            success=True,
            transcription="My employer has not paid my wages.",
            detected_language="en",
            processing_time_ms=12,
        )


class FakeOrchestrator:
    def __init__(self):
        self.request = None

    def handle_request(self, request):
        self.request = request
        return {
            "success": True,
            "detected_language": "English",
            "worker_response": "Your wage query is being reviewed.",
        }


def test_pipeline_sends_only_transcribed_text_to_existing_orchestrator():
    stt_agent = FakeSTTAgent()
    orchestrator = FakeOrchestrator()
    pipeline = VoicePipeline(
        stt_agent=stt_agent,
        orchestrator=orchestrator,
    )
    result = pipeline.handle_audio(
        b"private audio bytes",
        filename="speech.wav",
        language_hint="en",
    )

    assert result.success
    assert stt_agent.request.audio_bytes == b"private audio bytes"
    assert orchestrator.request == {
        "worker_message": "My employer has not paid my wages."
    }
    assert b"private audio bytes" not in repr(result).encode()


def test_pipeline_stops_on_stt_failure_without_calling_orchestrator():
    class FailedSTTAgent:
        def transcribe(self, request):
            return STTResponse(
                success=False,
                processing_time_ms=1,
                error=STTError(code="invalid_signature", message="Invalid audio."),
            )

    orchestrator = FakeOrchestrator()
    result = VoicePipeline(
        stt_agent=FailedSTTAgent(),
        orchestrator=orchestrator,
    ).handle_audio(b"bad", filename="speech.wav")

    assert not result.success
    assert result.error["code"] == "invalid_signature"
    assert orchestrator.request is None
