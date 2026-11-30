"""Settings for the voice gateway, read from backend/.env."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

SPEECH_ENDPOINT = "https://azure-foundry-eastus.cognitiveservices.azure.com/"
TTS_VOICE = "en-US-Harper:MAI-Voice-2"
STT_LANGUAGE = "en-US"


@dataclass(frozen=True)
class Settings:
    speech_key: str
    speech_endpoint: str
    tts_voice: str
    stt_language: str
    langgraph_url: str
    assistant_id: str


def load_settings() -> Settings:
    return Settings(
        speech_key=os.environ["AZURE_OPENAI_API_KEY"],
        speech_endpoint=SPEECH_ENDPOINT,
        tts_voice=TTS_VOICE,
        stt_language=STT_LANGUAGE,
        langgraph_url=os.environ.get("LANGGRAPH_URL", "http://127.0.0.1:2024"),
        assistant_id=os.environ.get("LANGGRAPH_ASSISTANT_ID", "agent"),
    )
