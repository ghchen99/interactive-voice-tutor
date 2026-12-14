"""Streaming speech-to-text from raw browser microphone audio."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

import azure.cognitiveservices.speech as speechsdk

from voice.config import Settings

INPUT_SAMPLE_RATE = 16_000

SttEvent = tuple[Literal["partial", "final", "error"], str]


class StreamingRecognizer:
    """Continuous recognition over a push stream of 16 kHz mono PCM16 audio.

    `on_event` is called from Speech SDK threads, so it must be thread-safe.
    """

    def __init__(self, settings: Settings, on_event: Callable[[SttEvent], None]):
        speech_config = speechsdk.SpeechConfig(
            subscription=settings.speech_key, endpoint=settings.speech_endpoint
        )
        speech_config.speech_recognition_language = settings.stt_language
        stream_format = speechsdk.audio.AudioStreamFormat(
            samples_per_second=INPUT_SAMPLE_RATE, bits_per_sample=16, channels=1
        )
        self._stream = speechsdk.audio.PushAudioInputStream(stream_format)
        self._recognizer = speechsdk.SpeechRecognizer(
            speech_config=speech_config,
            audio_config=speechsdk.audio.AudioConfig(stream=self._stream),
        )
        self._on_event = on_event
        self._recognizer.recognizing.connect(self._handle_recognizing)
        self._recognizer.recognized.connect(self._handle_recognized)
        self._recognizer.canceled.connect(self._handle_canceled)

    def start(self) -> None:
        self._recognizer.start_continuous_recognition_async().get()

    def write(self, pcm16: bytes) -> None:
        self._stream.write(pcm16)

    def stop(self) -> None:
        self._stream.close()
        self._recognizer.stop_continuous_recognition_async().get()

    def _handle_recognizing(self, evt: speechsdk.SpeechRecognitionEventArgs) -> None:
        if evt.result.text:
            self._on_event(("partial", evt.result.text))

    def _handle_recognized(self, evt: speechsdk.SpeechRecognitionEventArgs) -> None:
        # An empty final (noise, a cough) still ends the utterance, which can resume paused playback.
        if evt.result.reason == speechsdk.ResultReason.RecognizedSpeech:
            self._on_event(("final", evt.result.text or ""))
        elif evt.result.reason == speechsdk.ResultReason.NoMatch:
            self._on_event(("final", ""))

    def _handle_canceled(
        self, evt: speechsdk.SpeechRecognitionCanceledEventArgs
    ) -> None:
        if evt.cancellation_details.reason == speechsdk.CancellationReason.Error:
            self._on_event(("error", evt.cancellation_details.error_details))
