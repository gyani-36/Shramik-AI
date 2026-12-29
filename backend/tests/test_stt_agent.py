import threading
import time
from types import SimpleNamespace

import pytest

from app.agents.audio_processor import AudioProcessor
from app.agents.stt_agent import STTAgent
from app.agents.stt_backends.faster_whisper_backend import (
    FasterWhisperBackend,
)
from app.agents.stt_contracts import (
    BackendSegment,
    BackendTranscription,
    STTBackendError,
    STTRequest,
)


def wav_bytes():
    return b"RIFF\x00\x00\x00\x00WAVEdata"


class FakeAudioContainer:
    format = SimpleNamespace(name="wav")
    streams = SimpleNamespace(
        audio=[
            SimpleNamespace(
                index=0,
                codec_context=SimpleNamespace(
                    name="pcm_s16le",
                    channels=1,
                    sample_rate=16_000,
                ),
            )
        ]
    )
    duration = None

    def decode(self, *, audio):
        assert audio == 0
        return iter([SimpleNamespace(samples=16_000, sample_rate=16_000)])

    def close(self):
        pass


class FakeAudioOpener:
    def __call__(self, _file, _timeout):
        return FakeAudioContainer()


class MissingAudioDecoderOpener:
    def __call__(self, _file, _timeout):
        raise ImportError("dependency not installed")


def make_processor():
    return AudioProcessor(container_opener=FakeAudioOpener())


def make_request(language_hint=None):
    return STTRequest(
        audio_bytes=wav_bytes(),
        filename="speech.wav",
        content_type="audio/wav",
        language_hint=language_hint,
    )


class FakeBackend:
    def __init__(self, result=None, error=None, delay=0, started=None, release=None):
        self.result = result or BackendTranscription(
            text="పని ఎక్కడ ఉంది?",
            detected_language="TE",
            language_probability=0.93,
            segments=(BackendSegment(0, 1, "పని ఎక్కడ ఉంది?"),),
            duration_seconds=1,
        )
        self.error = error
        self.delay = delay
        self.started = started
        self.release = release
        self.language_hint = None

    def transcribe(self, audio, *, language_hint=None):
        self.language_hint = language_hint
        if self.started is not None:
            self.started.set()
        if self.release is not None:
            self.release.wait(timeout=1)
        if self.delay:
            time.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return self.result


def test_returns_mocked_telugu_transcription_and_normalizes_language():
    backend = FakeBackend()
    agent = STTAgent(backend, audio_processor=make_processor())
    try:
        response = agent.transcribe(make_request("te"))
    finally:
        agent.close()

    assert response.success
    assert response.transcription == "పని ఎక్కడ ఉంది?"
    assert response.detected_language == "te"
    assert response.language_probability == 0.93
    assert response.segments[0].end_seconds == 1
    assert backend.language_hint == "te"
    assert b"RIFF" not in response.model_dump_json().encode()
    assert "పని ఎక్కడ ఉంది?" not in repr(response)


def test_maps_unknown_language_empty_transcript_and_invalid_hint():
    unknown_backend = FakeBackend(
        result=BackendTranscription(
            text="Hello",
            detected_language="hi",
            language_probability=None,
        )
    )
    unknown_agent = STTAgent(unknown_backend, audio_processor=make_processor())
    try:
        unknown = unknown_agent.transcribe(make_request())
        empty_agent = STTAgent(
            FakeBackend(result=BackendTranscription(text="")),
            audio_processor=make_processor(),
        )
        try:
            empty = empty_agent.transcribe(make_request())
        finally:
            empty_agent.close()
        invalid_hint = unknown_agent.transcribe(
            STTRequest(audio_bytes=wav_bytes(), filename="speech.wav", language_hint="ta")
        )
    finally:
        unknown_agent.close()

    assert unknown.success and unknown.detected_language == "unknown"
    assert not empty.success and empty.error.code == "empty_transcription"
    assert not invalid_hint.success
    assert invalid_hint.error.code == "unsupported_language"


def test_maps_decoder_and_backend_failures_without_exposing_exception_text():
    processor = AudioProcessor(container_opener=MissingAudioDecoderOpener())
    agent = STTAgent(FakeBackend(), audio_processor=processor)
    try:
        unavailable = agent.transcribe(make_request())
    finally:
        agent.close()
    assert unavailable.error.code == "dependency_unavailable"
    assert "dependency not installed" not in unavailable.error.message

    agent = STTAgent(
        FakeBackend(error=STTBackendError("inference_failed", "private detail")),
        audio_processor=make_processor(),
    )
    try:
        failed = agent.transcribe(make_request())
    finally:
        agent.close()
    assert failed.error.code == "inference_failed"
    assert "private detail" not in failed.error.message


def test_enforces_backend_timeout_without_claiming_cancellation():
    backend = FakeBackend(delay=0.05)
    agent = STTAgent(
        backend,
        audio_processor=make_processor(),
        backend_timeout_seconds=0.005,
    )
    response = agent.transcribe(make_request())
    time.sleep(0.06)
    agent.close()

    assert not response.success
    assert response.error.code == "processing_timeout"


def test_limits_concurrent_requests_with_a_single_active_backend_call():
    started = threading.Event()
    release = threading.Event()
    backend = FakeBackend(started=started, release=release)
    agent = STTAgent(
        backend,
        audio_processor=make_processor(),
        queue_timeout_seconds=0.005,
    )
    first_result = []
    worker = threading.Thread(
        target=lambda: first_result.append(agent.transcribe(make_request()))
    )
    worker.start()
    assert started.wait(timeout=5)
    second_result = agent.transcribe(make_request())
    release.set()
    worker.join(timeout=1)
    agent.close()

    assert first_result[0].success
    assert second_result.error.code == "backend_busy"


def test_faster_whisper_backend_uses_local_cpu_int8_and_reuses_model(tmp_path):
    model_path = tmp_path / "small"
    model_path.mkdir()
    (model_path / "model.bin").write_bytes(b"mock model marker")
    loader_calls = []
    model_calls = []

    class MockModel:
        def transcribe(self, audio, **options):
            assert audio.read() == b"mock audio"
            model_calls.append(options)
            return (
                iter([SimpleNamespace(start=0, end=1, text="Hello worker.")]),
                SimpleNamespace(language="en", language_probability=0.9, duration=1),
            )

    def model_loader(path, **options):
        loader_calls.append((path, options))
        return MockModel()

    from app.agents.audio_processor import ValidatedAudio

    backend = FasterWhisperBackend(
        model_path,
        cpu_threads=2,
        model_loader=model_loader,
    )
    audio = ValidatedAudio(
        audio_bytes=b"mock audio",
        source_file_type="wav",
        codec="pcm_s16le",
        channels=1,
        sample_rate_hz=16_000,
        duration_seconds=1,
    )

    first = backend.transcribe(audio, language_hint="en")
    second = backend.transcribe(audio, language_hint="te")

    assert first.text == "Hello worker."
    assert second.detected_language == "en"
    assert len(loader_calls) == 1
    assert loader_calls[0][1] == {
        "device": "cpu",
        "compute_type": "int8",
        "cpu_threads": 2,
        "local_files_only": True,
    }
    assert [call["task"] for call in model_calls] == ["transcribe", "transcribe"]
    assert [call["language"] for call in model_calls] == ["en", "te"]


def test_faster_whisper_backend_does_not_load_or_download_missing_model(tmp_path):
    loader_calls = []
    backend = FasterWhisperBackend(
        tmp_path / "missing",
        model_loader=lambda *_args, **_kwargs: loader_calls.append(True),
    )
    from app.agents.audio_processor import ValidatedAudio

    audio = ValidatedAudio(
        audio_bytes=b"mock audio",
        source_file_type="wav",
        codec="pcm_s16le",
        channels=1,
        sample_rate_hz=16_000,
        duration_seconds=1,
    )

    with pytest.raises(STTBackendError) as error:
        backend.transcribe(audio)

    assert error.value.code == "model_unavailable"
    assert loader_calls == []
