"""FastAPI voice gateway.

Run alongside the Agent Server (`langgraph dev`):
    uvicorn voice.app:app --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket
from fastapi.responses import FileResponse

from voice.agent_client import TutorAgent
from voice.config import load_settings
from voice.session import VoiceSession

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.settings = load_settings()
    app.state.agent = TutorAgent(app.state.settings)
    yield


app = FastAPI(title="Interactive voice tutor gateway", lifespan=lifespan)


@app.get("/")
async def dev_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws/voice")
async def voice(websocket: WebSocket) -> None:
    state = websocket.app.state
    await VoiceSession(websocket, state.settings, state.agent).run()
