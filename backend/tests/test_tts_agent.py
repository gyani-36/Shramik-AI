import io
import sys
import time
import types
import wave

from app.agents.tts_agent import TTSAgent
from app.agents.tts_backends.piper_backend import PiperBackend
from app.agents.tts_contracts import BackendSynthesis, TTSRequest


def make_wav_bytes(*, sample_rate=16_000, channels=1, frames=800):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(b"\x00\x00" * frames * channels)
    return output.getvalue()


class FakeTTSBackend:
    def __init__(self, audio=None, error=None, delay=0, started=None, release=None):
        self.audio = audio or make_wav_bytes()
        self.error = error
        self.delay = delay
        self.started = started
        self.release = release
        self.calls = []

    def synthesize(
        self,
        text,
        *,
        language,
        voice_id,
        output_format,
        max_output_size_bytes,
    ):
        self.received_limit = max_output_size_bytes
        self.calls.append((text, language, voice_id, output_format))
        if self.started is not None:
            self.started.set()
        if self.release is not None:
            self.release.wait(timeout=1)
        if self.delay:
            time.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return BackendSynthesis(
            audio_bytes=self.audio,
            media_type="audio/wav",
            format="wav",
            duration_seconds=0.05,
            sample_rate_hz=16_000,
            channels=1,
        )


def configured_agent(backend, **options):
    return TTSAgent(
        backend,
        voice_ids_by_language={"en": "en-test", "te": "te-test"},
        **options,
    )


def test_reports_missing_engine_voice_and_unsupported_tenglish():
    unavailable = TTSAgent(None).synthesize(TTSRequest(text="Hello", language="en"))
    missing_voice = TTSAgent(FakeTTSBackend()).synthesize(
        TTSRequest(text="Hello", language="en")
    )
    unsupported = configured_agent(FakeTTSBackend()).synthesize(
        TTSRequest(text="Hello worker", language="tenglish")
    )

    assert unavailable.response.error.code == "engine_unavailable"
    assert missing_voice.response.error.code == "voice_unavailable"
    assert unsupported.response.error.code == "unsupported_language"


def test_synthesizes_mocked_telugu_and_returns_audio_separate_from_json_metadata():
    backend = FakeTTSBackend()
    agent = configured_agent(backend)
    result = agent.synthesize(TTSRequest(text="నమస్కారం", language="te"))
    agent.close()

    assert result.response.success
    assert result.audio_bytes.startswith(b"RIFF")
    assert result.response.media_type == "audio/wav"
    assert result.response.voice_id == "te-test"
    assert "RIFF" not in result.response.model_dump_json()
    assert backend.calls == [("నమస్కారం", "te", "te-test", "wav")]


def test_rejects_empty_text_limits_invalid_audio_and_oversized_output():
    agent = configured_agent(
        FakeTTSBackend(audio=b"not wav"),
        max_text_length=4,
    )
    empty = agent.synthesize(TTSRequest(text="   ", language="en"))
    too_long = agent.synthesize(TTSRequest(text="hello", language="en"))
    invalid = agent.synthesize(TTSRequest(text="Hi", language="en"))
    agent.close()

    oversized_agent = configured_agent(
        FakeTTSBackend(audio=make_wav_bytes()),
        max_output_size_bytes=16,
    )
    oversized = oversized_agent.synthesize(TTSRequest(text="Hi", language="en"))
    oversized_agent.close()

    assert empty.response.error.code == "empty_text"
    assert too_long.response.error.code == "text_length_limit_exceeded"
    assert invalid.response.error.code == "invalid_audio_output"
    assert oversized.response.error.code == "output_size_limit_exceeded"


def test_rejects_bad_audio_metadata_and_provider_failures():
    bad_metadata = configured_agent(
        FakeTTSBackend(audio=make_wav_bytes(sample_rate=96_000))
    )
    invalid = bad_metadata.synthesize(TTSRequest(text="Hello", language="en"))
    bad_metadata.close()

    failed_agent = configured_agent(
        FakeTTSBackend(error=RuntimeError("private provider response"))
    )
    failed = failed_agent.synthesize(TTSRequest(text="Hello", language="en"))
    failed_agent.close()

    assert invalid.response.error.code == "invalid_audio_output"
    assert failed.response.error.code == "synthesis_failed"
    assert "private provider response" not in failed.response.error.message


def test_enforces_synthesized_audio_duration_limit():
    agent = configured_agent(
        FakeTTSBackend(audio=make_wav_bytes(frames=16_000)),
        max_output_duration_seconds=0.5,
    )
    result = agent.synthesize(TTSRequest(text="Hello", language="en"))
    agent.close()

    assert result.response.error.code == "output_duration_limit_exceeded"


def test_handles_timeout_and_synthesizes_only_successful_ai_responses():
    backend = FakeTTSBackend(delay=0.04)
    agent = configured_agent(backend, synthesis_timeout_seconds=0.002)
    timed_out = agent.synthesize(TTSRequest(text="Hello", language="en"))
    time.sleep(0.05)
    failed_response = agent.synthesize_response(
        {"success": False, "worker_response": "Do not synthesize", "detected_language": "en"}
    )
    agent.close()

    assert timed_out.response.error.code == "synthesis_timeout"
    assert failed_response.response.error.code == "response_unavailable"


def test_synthesizes_existing_ai_response_without_changing_its_contract():
    agent = configured_agent(FakeTTSBackend())
    result = agent.synthesize_response(
        {
            "success": True,
            "worker_response": "Your wage query is being reviewed.",
            "detected_language": "English",
        }
    )
    agent.close()

    assert result.response.success
    assert result.audio_bytes is not None


def test_piper_adapter_uses_preprovisioned_voices_and_reuses_loaded_voice(
    tmp_path,
    monkeypatch,
):
    model = tmp_path / "te-model.onnx"
    config = tmp_path / "te-model.onnx.json"
    model.write_bytes(b"mock local model")
    config.write_text("{}", encoding="utf-8")
    load_calls = []

    class FakeVoice:
        def synthesize_wav(self, _text, wav_file):
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16_000)
            wav_file.writeframes(b"\x00\x00" * 800)

    class FakePiperVoice:
        @staticmethod
        def load(model_path, **options):
            load_calls.append((model_path, options))
            return FakeVoice()

    monkeypatch.setitem(
        sys.modules,
        "piper",
        types.SimpleNamespace(PiperVoice=FakePiperVoice),
    )
    backend = PiperBackend({"te-test": (model, config)})

    first = backend.synthesize(
        "నమస్కారం",
        language="te",
        voice_id="te-test",
        output_format="wav",
        max_output_size_bytes=4_096,
    )
    second = backend.synthesize(
        "హలో",
        language="te",
        voice_id="te-test",
        output_format="wav",
        max_output_size_bytes=4_096,
    )

    assert first.audio_bytes.startswith(b"RIFF")
    assert second.format == "wav"
    assert len(load_calls) == 1
    assert load_calls[0][1] == {"config_path": str(config), "use_cuda": False}


def test_piper_stops_writing_at_limit_and_discards_partial_wav(
    tmp_path,
    monkeypatch,
):
    model = tmp_path / "te-model.onnx"
    config = tmp_path / "te-model.onnx.json"
    model.write_bytes(b"mock local model")
    config.write_text("{}", encoding="utf-8")
    writes = []
    completed = []
    sinks = []

    class LargeVoice:
        def synthesize_wav(self, _text, wav_file):
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16_000)
            for _ in range(1_000):
                writes.append(True)
                wav_file.writeframesraw(b"\x00\x00" * 32)
            completed.append(True)

    class FakePiperVoice:
        @staticmethod
        def load(_model_path, **_options):
            return LargeVoice()

    monkeypatch.setitem(
        sys.modules,
        "piper",
        types.SimpleNamespace(PiperVoice=FakePiperVoice),
    )
    import app.agents.tts_backends.piper_backend as piper_backend_module

    original_sink = piper_backend_module._BoundedAudioSink

    def tracking_sink(limit):
        sink = original_sink(limit)
        sinks.append(sink)
        return sink

    monkeypatch.setattr(
        piper_backend_module,
        "_BoundedAudioSink",
        tracking_sink,
    )
    agent = configured_agent(
        PiperBackend({"te-test": (model, config)}),
        max_output_size_bytes=256,
    )
    result = agent.synthesize(TTSRequest(text="నమస్కారం", language="te"))
    agent.close()

    assert result.response.error.code == "output_size_limit_exceeded"
    assert result.audio_bytes is None
    assert len(writes) < 1_000
    assert not completed
    assert len(sinks) == 1 and sinks[0].closed
