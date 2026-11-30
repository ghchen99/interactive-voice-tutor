"""Text-to-speech with MAI-Voice, streaming raw PCM for the browser to play."""

from __future__ import annotations

from collections.abc import Callable

import azure.cognitiveservices.speech as speechsdk

from voice.config import Settings

OUTPUT_SAMPLE_RATE = 24_000
# 100 ms of 24 kHz PCM16 per read.
CHUNK_BYTES = 4_800


def tts_config(settings: Settings) -> speechsdk.SpeechConfig:
    speech_config = speechsdk.SpeechConfig(
        subscription=settings.speech_key, endpoint=settings.speech_endpoint
    )
    speech_config.speech_synthesis_voice_name = settings.tts_voice
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Raw24Khz16BitMonoPcm
    )
    return speech_config


class Synthesizer:
    """Streams 24 kHz mono PCM16 for a piece of text without playing it locally.

    All methods block, so call them from a worker thread.
    """

    def __init__(self, speech_config: speechsdk.SpeechConfig):
        self._synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=speech_config, audio_config=None
        )
        self._connection = speechsdk.Connection.from_speech_synthesizer(self._synthesizer)

    def connect(self) -> None:
        """Open the service connection ahead of time; a cold start costs about 0.35 s."""
        self._connection.open(True)

    def stream(self, text: str, on_chunk: Callable[[bytes], None]) -> None:
        """Call `on_chunk` with PCM as soon as the service sends it, not after the whole sentence."""
        result = self._synthesizer.start_speaking_text_async(text).get()
        if result.reason == speechsdk.ResultReason.Canceled:
            details = result.cancellation_details
            raise RuntimeError(f"Speech synthesis failed: {details.reason} {details.error_details}")
        stream = speechsdk.AudioDataStream(result)
        buffer = bytes(CHUNK_BYTES)
        carry = b""
        while (size := stream.read_data(buffer)) > 0:
            # read_data overwrites `buffer` in place, so copy it before the next read. A plain
            # slice or `b"" + buffer` can return the same object.
            data = carry + bytes(memoryview(buffer)[:size])
            # Only forward whole 16-bit samples so the browser never sees a split sample.
            whole = len(data) - len(data) % 2
            carry = data[whole:]
            if whole:
                on_chunk(data[:whole])
        if stream.status == speechsdk.StreamStatus.Canceled:
            details = stream.cancellation_details
            if details.reason == speechsdk.CancellationReason.Error:
                raise RuntimeError(f"Speech synthesis failed: {details.error_details}")

    def stop(self) -> None:
        self._synthesizer.stop_speaking_async().get()
