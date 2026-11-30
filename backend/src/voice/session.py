"""One realtime voice conversation over a WebSocket.

Client -> server
  binary frames                     16 kHz mono PCM16 microphone audio
  {"type": "user.text", "text"}     typed fallback for a student turn
  {"type": "canvas.update", "item_id", "response"}   student's structured canvas work
  {"type": "canvas.submit", "item_id", "title"}      ask the tutor to look at an item
  {"type": "session.stop"}          end the session

Server -> client
  binary frames                     tutor audio: 4-byte little-endian turn_id + 24 kHz mono PCM16
  {"type": "session.ready", "thread_id", "input_sample_rate", "output_sample_rate"}
  {"type": "transcript.partial", "text"}
  {"type": "transcript.final", "text", "turn_id"}
  {"type": "tutor.text", "turn_id", "text"}          sentence about to be spoken
  {"type": "tutor.done", "turn_id"}
  {"type": "tutor.interrupted", "turn_id"}           stop playback for this turn
  {"type": "canvas.upsert", "turn_id", "item"}       add or replace a canvas item
  {"type": "canvas.feedback", "turn_id", "item_id", "feedback"}
  {"type": "canvas.remove", "turn_id", "item_id"}
  {"type": "error", "message"}
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import struct
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from voice.agent_client import TutorAgent
from voice.config import Settings
from voice.stt import INPUT_SAMPLE_RATE, StreamingRecognizer, SttEvent
from voice.tts import OUTPUT_SAMPLE_RATE, Synthesizer, tts_config

logger = logging.getLogger(__name__)

# Synthesizing the next sentence while the current one plays hides the ~0.8 s
# fixed time-to-first-audio of each TTS request.
SYNTHESIZERS = 2


@dataclass
class _Speech:
    """One sentence being synthesized; `chunks` ends with None."""

    text: str
    chunks: asyncio.Queue[bytes | None] = field(default_factory=asyncio.Queue)
    task: asyncio.Task[None] | None = None


class VoiceSession:
    def __init__(self, websocket: WebSocket, settings: Settings, agent: TutorAgent):
        self._ws = websocket
        self._settings = settings
        self._agent = agent
        tts = tts_config(settings)
        self._synthesizers = [Synthesizer(tts) for _ in range(SYNTHESIZERS)]
        self._idle_synthesizers: asyncio.Queue[Synthesizer] = asyncio.Queue()
        for synthesizer in self._synthesizers:
            self._idle_synthesizers.put_nowait(synthesizer)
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
            self._thread_id, *_ = await asyncio.gather(
                self._agent.create_thread(),
                asyncio.to_thread(recognizer.start),
                *(asyncio.to_thread(s.connect) for s in self._synthesizers),
            )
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
        """Stream the reply: agent tokens, TTS and audio sending all overlap."""
        responses, self._pending_responses = self._pending_responses, {}
        loop = asyncio.get_running_loop()
        for synthesizer in self._synthesizers:
            # Re-open idle connections while the model thinks, in case the service closed them.
            loop.run_in_executor(None, self._reconnect, synthesizer)
        speeches: asyncio.Queue[_Speech | None] = asyncio.Queue()
        started: list[_Speech] = []
        producer = asyncio.create_task(self._produce_reply(turn_id, text, responses, speeches, started))
        try:
            while (speech := await speeches.get()) is not None:
                await self._send({"type": "tutor.text", "turn_id": turn_id, "text": speech.text})
                while (chunk := await speech.chunks.get()) is not None:
                    await self._send_audio(turn_id, chunk)
                await speech.task  # Re-raise synthesis errors.
            await producer
            await self._send({"type": "tutor.done", "turn_id": turn_id})
        except Exception as exc:
            logger.exception("Tutor turn %s failed", turn_id)
            await self._send({"type": "error", "message": str(exc)})
        finally:
            pending = [producer, *(s.task for s in started if s.task)]
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)

    async def _produce_reply(
        self,
        turn_id: int,
        text: str,
        responses: dict[str, dict[str, Any]],
        speeches: asyncio.Queue[_Speech | None],
        started: list[_Speech],
    ) -> None:
        try:
            async for kind, data in self._agent.stream_reply(self._thread_id, text, responses):
                if kind == "canvas":
                    await self._send({**data, "turn_id": turn_id})
                    continue
                speech = _Speech(data)
                speech.task = asyncio.create_task(self._synthesize(speech))
                started.append(speech)
                speeches.put_nowait(speech)
        finally:
            speeches.put_nowait(None)

    async def _synthesize(self, speech: _Speech) -> None:
        loop = asyncio.get_running_loop()
        # FIFO waiters keep sentences in order when both synthesizers are busy.
        synthesizer = await self._idle_synthesizers.get()
        try:
            worker = loop.run_in_executor(
                None,
                synthesizer.stream,
                speech.text,
                lambda chunk: loop.call_soon_threadsafe(speech.chunks.put_nowait, chunk),
            )
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                # Stop the service so the worker thread ends before the synthesizer is reused.
                await asyncio.to_thread(synthesizer.stop)
                with contextlib.suppress(Exception):
                    await worker
                raise
        finally:
            speech.chunks.put_nowait(None)
            self._idle_synthesizers.put_nowait(synthesizer)

    @staticmethod
    def _reconnect(synthesizer: Synthesizer) -> None:
        try:
            synthesizer.connect()
        except Exception:
            logger.warning("Could not pre-connect speech synthesis", exc_info=True)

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

    async def _send_audio(self, turn_id: int, pcm: bytes) -> None:
        async with self._send_lock:
            await self._ws.send_bytes(struct.pack("<I", turn_id) + pcm)
