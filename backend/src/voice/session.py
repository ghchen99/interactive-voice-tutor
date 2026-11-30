"""One realtime voice conversation over a WebSocket.

Client -> server
  binary frames                     16 kHz mono PCM16 microphone audio
  {"type": "user.text", "text"}     typed fallback for a student turn
  {"type": "canvas.update", "item_id", "response"}   student's structured canvas work
  {"type": "canvas.submit", "item_id", "title"}      ask the tutor to look at an item
  {"type": "session.stop"}          end the session

Server -> client
  {"type": "session.ready", "thread_id", "input_sample_rate", "output_sample_rate"}
  {"type": "transcript.partial", "text"}
  {"type": "transcript.final", "text", "turn_id"}
  {"type": "tutor.text", "turn_id", "text"}          one sentence of the reply
  {"type": "tutor.audio", "turn_id", "audio"}        base64 24 kHz mono PCM16
  {"type": "tutor.done", "turn_id"}
  {"type": "tutor.interrupted", "turn_id"}           stop playback for this turn
  {"type": "canvas.upsert", "turn_id", "item"}       add or replace a canvas item
  {"type": "canvas.feedback", "turn_id", "item_id", "feedback"}
  {"type": "canvas.remove", "turn_id", "item_id"}
  {"type": "error", "message"}
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from voice.agent_client import TutorAgent
from voice.config import Settings
from voice.stt import INPUT_SAMPLE_RATE, StreamingRecognizer, SttEvent
from voice.tts import OUTPUT_SAMPLE_RATE, Synthesizer, tts_config

logger = logging.getLogger(__name__)


class VoiceSession:
    def __init__(self, websocket: WebSocket, settings: Settings, agent: TutorAgent):
        self._ws = websocket
        self._settings = settings
        self._agent = agent
        self._tts_config = tts_config(settings)
        self._events: asyncio.Queue[SttEvent] = asyncio.Queue()
        self._send_lock = asyncio.Lock()
        self._thread_id = ""
        self._turn: asyncio.Task[None] | None = None
        self._turn_id = 0
        # Canvas responses changed since the last turn; sent with the next turn.
        self._pending_responses: dict[str, dict[str, Any]] = {}

    async def run(self) -> None:
        await self._ws.accept()
        loop = asyncio.get_running_loop()
        recognizer = StreamingRecognizer(
            self._settings,
            on_event=lambda event: loop.call_soon_threadsafe(self._events.put_nowait, event),
        )
        consumer: asyncio.Task[None] | None = None
        try:
            self._thread_id = await self._agent.create_thread()
            await asyncio.to_thread(recognizer.start)
            consumer = asyncio.create_task(self._consume_stt_events())
            await self._send(
                {
                    "type": "session.ready",
                    "thread_id": self._thread_id,
                    "input_sample_rate": INPUT_SAMPLE_RATE,
                    "output_sample_rate": OUTPUT_SAMPLE_RATE,
                }
            )
            await self._receive_loop(recognizer)
        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.exception("Voice session failed")
            with contextlib.suppress(Exception):
                await self._send({"type": "error", "message": str(exc)})
        finally:
            if consumer:
                consumer.cancel()
            await self._cancel_turn(notify=False)
            with contextlib.suppress(Exception):
                await asyncio.to_thread(recognizer.stop)

    async def _receive_loop(self, recognizer: StreamingRecognizer) -> None:
        while True:
            message = await self._ws.receive()
            if message["type"] == "websocket.disconnect":
                return
            if message.get("bytes"):
                recognizer.write(message["bytes"])
            elif message.get("text"):
                payload = json.loads(message["text"])
                kind = payload.get("type")
                if kind == "session.stop":
                    return
                if kind == "user.text" and payload.get("text", "").strip():
                    await self._student_turn(payload["text"].strip())
                elif kind == "canvas.update" and payload.get("item_id"):
                    self._pending_responses[payload["item_id"]] = payload.get("response") or {}
                elif kind == "canvas.submit" and payload.get("item_id"):
                    title = payload.get("title") or "my work"
                    await self._student_turn(f"I've finished '{title}' on the canvas. Can you check it?")

    async def _consume_stt_events(self) -> None:
        while True:
            kind, text = await self._events.get()
            if kind == "partial":
                # Barge-in: the student started talking over the tutor.
                await self._cancel_turn(notify=True)
                await self._send({"type": "transcript.partial", "text": text})
            elif kind == "final":
                await self._student_turn(text)
            else:
                await self._send({"type": "error", "message": f"Speech recognition error: {text}"})

    async def _student_turn(self, text: str) -> None:
        await self._cancel_turn(notify=True)
        self._turn_id += 1
        await self._send({"type": "transcript.final", "text": text, "turn_id": self._turn_id})
        self._turn = asyncio.create_task(self._tutor_turn(self._turn_id, text))

    async def _tutor_turn(self, turn_id: int, text: str) -> None:
        responses, self._pending_responses = self._pending_responses, {}
        synthesizer = Synthesizer(self._tts_config)
        try:
            async for kind, data in self._agent.stream_reply(self._thread_id, text, responses):
                if kind == "canvas":
                    await self._send({**data, "turn_id": turn_id})
                    continue
                await self._send({"type": "tutor.text", "turn_id": turn_id, "text": data})
                audio = await asyncio.to_thread(synthesizer.synthesize, data)
                await self._send(
                    {
                        "type": "tutor.audio",
                        "turn_id": turn_id,
                        "audio": base64.b64encode(audio).decode("ascii"),
                    }
                )
            await self._send({"type": "tutor.done", "turn_id": turn_id})
        except asyncio.CancelledError:
            synthesizer.stop()
            raise
        except Exception as exc:
            logger.exception("Tutor turn %s failed", turn_id)
            await self._send({"type": "error", "message": str(exc)})

    async def _cancel_turn(self, *, notify: bool) -> None:
        turn = self._turn
        if turn is None or turn.done():
            return
        turn.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await turn
        if notify:
            await self._send({"type": "tutor.interrupted", "turn_id": self._turn_id})

    async def _send(self, payload: dict[str, Any]) -> None:
        async with self._send_lock:
            await self._ws.send_text(json.dumps(payload))
