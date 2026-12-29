import multiprocessing
import time
from multiprocessing import shared_memory
from types import SimpleNamespace

import pytest

from app.agents.audio_processor import AudioProcessor


class FakeContainer:
    def __init__(
        self,
        *,
        format_name="wav",
        codec="pcm_s16le",
        channels=1,
        sample_rate=16_000,
        frames=None,
        duration=None,
        decode_error=None,
        close_event=None,
    ):
        self.format = SimpleNamespace(name=format_name)
        self.streams = SimpleNamespace(
            audio=[
                SimpleNamespace(
                    index=0,
                    codec_context=SimpleNamespace(
                        name=codec,
                        channels=channels,
                        sample_rate=sample_rate,
                    ),
                )
            ]
        )
        self.duration = duration
        self._frames = frames if frames is not None else [
            SimpleNamespace(samples=16_000, sample_rate=16_000)
        ]
        self._decode_error = decode_error
        self.closed = False
        self.close_event = close_event

    def decode(self, *, audio):
        assert audio == 0
        if self._decode_error is not None:
            raise self._decode_error
        return iter(self._frames)

    def close(self):
        self.closed = True
        if self.close_event is not None:
            self.close_event.set()


class CloseFailureContainer(FakeContainer):
    def close(self):
        raise OSError("mock close error")


class FakeContainerOpener:
    def __init__(self, container):
        self.container = container

    def __call__(self, _file, _timeout):
        return self.container


class RaisingOpener:
    def __init__(self, error_type):
        self.error_type = error_type

    def __call__(self, _file, _timeout):
        if self.error_type == "import":
            raise ImportError("mock missing PyAV")
        raise TimeoutError("mock decoder open timeout")


class SlowOpener:
    def __init__(self, started_event):
        self.started_event = started_event

    def __call__(self, _file, _timeout):
        self.started_event.set()
        time.sleep(3)
        return FakeContainer()


class TrackedProcess:
    def __init__(self, process):
        self.process = process
        self.terminate_called = False
        self.kill_called = False
        self.alive_when_closed = None
        self.exitcode = None

    def start(self):
        self.process.start()

    def is_alive(self):
        return self.process.is_alive()

    def join(self, timeout=None):
        return self.process.join(timeout=timeout)

    def terminate(self):
        self.terminate_called = True
        return self.process.terminate()

    def kill(self):
        self.kill_called = True
        return self.process.kill()

    def close(self):
        self.alive_when_closed = self.process.is_alive()
        self.exitcode = self.process.exitcode
        self.process.close()


class ProcessRecorder:
    def __init__(self):
        self.processes = []
        self.shared_memory_names = []

    def __call__(self, *, target, args, daemon):
        self.shared_memory_names.append(args[1])
        process = multiprocessing.get_context("spawn").Process(
            target=target,
            args=args,
            daemon=daemon,
        )
        tracked = TrackedProcess(process)
        self.processes.append(tracked)
        return tracked


def wav_bytes():
    return b"RIFF\x00\x00\x00\x00WAVEdata"


def processor_for(container, **limits):
    container.close_event = multiprocessing.get_context("spawn").Event()
    return AudioProcessor(
        container_opener=FakeContainerOpener(container),
        **limits,
    )


def test_accepts_validated_audio_and_closes_container():
    container = FakeContainer()
    result = processor_for(container).process_bytes(
        wav_bytes(),
        filename="worker.wav",
        content_type="audio/wav",
    )

    assert result.success
    assert result.audio is not None
    assert result.audio.duration_seconds == 1
    assert result.audio.sample_rate_hz == 16_000
    assert container.close_event.wait(timeout=2)
    assert "RIFF" not in repr(result.audio)


def test_rejects_empty_oversized_and_unsupported_audio_before_decode():
    container = FakeContainer()
    processor = processor_for(container, max_file_size_bytes=16)

    assert processor.process_bytes(b"", filename="worker.wav").error.code == "empty_audio"
    assert (
        processor.process_bytes(b"x" * 17, filename="worker.wav").error.code
        == "file_size_limit_exceeded"
    )
    assert (
        processor.process_bytes(wav_bytes(), filename="worker.txt").error.code
        == "unsupported_format"
    )
    assert not container.close_event.is_set()


def test_rejects_signature_mime_container_and_codec_mismatches():
    assert (
        AudioProcessor().process_bytes(b"not audio", filename="worker.wav").error.code
        == "invalid_signature"
    )
    assert (
        AudioProcessor().process_bytes(
            wav_bytes(),
            filename="worker.wav",
            content_type="audio/mpeg",
        ).error.code
        == "content_type_mismatch"
    )
    assert (
        AudioProcessor().process_bytes(
            wav_bytes(),
            filename="worker.wav",
            content_type=object(),
        ).error.code
        == "invalid_content_type"
    )
    assert (
        processor_for(FakeContainer(format_name="mp3")).process_bytes(
            wav_bytes(),
            filename="worker.wav",
        ).error.code
        == "unsupported_format"
    )
    assert (
        processor_for(FakeContainer(codec="unknown")).process_bytes(
            wav_bytes(),
            filename="worker.wav",
        ).error.code
        == "unsupported_codec"
    )


def test_enforces_audio_channels_sample_rate_duration_and_empty_frames():
    cases = (
        (FakeContainer(channels=3), {"max_channels": 2}, "channel_limit_exceeded"),
        (
            FakeContainer(sample_rate=96_000),
            {},
            "sample_rate_unsupported",
        ),
        (
            FakeContainer(frames=[SimpleNamespace(samples=48_000, sample_rate=16_000)]),
            {"max_duration_seconds": 2},
            "duration_limit_exceeded",
        ),
        (FakeContainer(frames=[]), {}, "empty_audio"),
    )
    for container, limits, expected_code in cases:
        result = processor_for(container, **limits).process_bytes(
            wav_bytes(),
            filename="worker.wav",
        )
        assert not result.success
        assert result.error.code == expected_code
        assert container.close_event.wait(timeout=2)


def test_handles_missing_decoder_corruption_timeout_and_cleanup():
    missing_decoder = AudioProcessor(container_opener=RaisingOpener("import"))
    assert (
        missing_decoder.process_bytes(wav_bytes(), filename="worker.wav").error.code
        == "dependency_unavailable"
    )

    corrupt = FakeContainer(decode_error=ValueError("mock corrupt stream"))
    corrupt_result = processor_for(corrupt).process_bytes(
        wav_bytes(),
        filename="worker.wav",
    )
    assert corrupt_result.error.code == "corrupt_audio"
    assert corrupt.close_event.wait(timeout=2)

    timeout = AudioProcessor(container_opener=RaisingOpener("timeout"))
    assert (
        timeout.process_bytes(wav_bytes(), filename="worker.wav").error.code
        == "processing_timeout"
    )

    cleanup = processor_for(CloseFailureContainer()).process_bytes(
        wav_bytes(),
        filename="worker.wav",
    )
    assert cleanup.error.code == "cleanup_failed"


def test_parent_terminates_stalled_decoder_process_and_reclaims_resources():
    context = multiprocessing.get_context("spawn")
    started_event = context.Event()
    process_recorder = ProcessRecorder()
    processor = AudioProcessor(
        decode_timeout_seconds=2,
        container_opener=SlowOpener(started_event),
        process_factory=process_recorder,
    )
    started = time.monotonic()

    result = processor.process_bytes(wav_bytes(), filename="worker.wav")
    elapsed = time.monotonic() - started

    assert result.error.code == "processing_timeout"
    assert started_event.is_set()
    assert elapsed < 5
    assert len(process_recorder.processes) == 1
    worker = process_recorder.processes[0]
    assert worker.terminate_called or worker.kill_called
    assert worker.alive_when_closed is False
    assert worker.exitcode is not None
    with pytest.raises(FileNotFoundError):
        shared_memory.SharedMemory(name=process_recorder.shared_memory_names[0])
