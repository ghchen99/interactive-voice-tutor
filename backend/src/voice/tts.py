"""Text-to-speech with MAI-Voice, returning raw PCM for the browser to play."""

from __future__ import annotations

import azure.cognitiveservices.speech as speechsdk

from voice.config import Settings

OUTPUT_SAMPLE_RATE = 24_000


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
    """Synthesises text into 24 kHz mono PCM16 without playing it locally."""

    def __init__(self, speech_config: speechsdk.SpeechConfig):
        self._synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=speech_config, audio_config=None
        )

    def synthesize(self, text: str) -> bytes:
        result = self._synthesizer.speak_text_async(text).get()
        if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
            return result.audio_data
        details = result.cancellation_details
        raise RuntimeError(f"Speech synthesis failed: {details.reason} {details.error_details}")

    def stop(self) -> None:
        self._synthesizer.stop_speaking_async()
