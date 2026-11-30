"""Client for the tutor agent running on the LangGraph Agent Server."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any

from langgraph_sdk import get_client

from voice.config import Settings

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


def content_text(content: object) -> str:
    """Return the spoken text of a message chunk, skipping reasoning blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    return ""


def split_sentences(buffer: str) -> tuple[list[str], str]:
    """Split complete sentences off the front of a streaming text buffer."""
    parts = _SENTENCE_BOUNDARY.split(buffer)
    complete = [part.strip() for part in parts[:-1] if part.strip()]
    return complete, parts[-1]


class TutorAgent:
    def __init__(self, settings: Settings):
        self._client = get_client(url=settings.langgraph_url)
        self._assistant_id = settings.assistant_id

    async def create_thread(self) -> str:
        thread = await self._client.threads.create()
        return thread["thread_id"]

    async def stream_reply(
        self, thread_id: str, text: str, canvas_responses: dict[str, dict[str, Any]] | None = None
    ) -> AsyncIterator[tuple[str, Any]]:
        """Yield ("sentence", text) as the reply streams and ("canvas", event) for canvas changes."""
        payload: dict[str, Any] = {"messages": [{"role": "user", "content": text}]}
        if canvas_responses:
            payload["canvas_responses"] = canvas_responses
        buffer = ""
        message_id = None
        async for part in self._client.runs.stream(
            thread_id,
            self._assistant_id,
            input=payload,
            stream_mode=["messages-tuple", "custom"],
            # A new student turn replaces any reply still being generated.
            multitask_strategy="interrupt",
        ):
            if part.event == "error":
                raise RuntimeError(f"Agent run failed: {part.data}")
            if part.event == "custom":
                yield "canvas", part.data
                continue
            if part.event != "messages":
                continue
            message, _metadata = part.data
            if message.get("type") != "AIMessageChunk":
                continue
            if message.get("id") != message_id or message.get("tool_call_chunks"):
                # Text ends when the model starts calling a tool or a new model call begins,
                # so speak it now instead of waiting for the tool and the next call.
                message_id = message.get("id")
                if buffer.strip():
                    yield "sentence", buffer.strip()
                buffer = ""
            buffer += content_text(message.get("content"))
            sentences, buffer = split_sentences(buffer)
            for sentence in sentences:
                yield "sentence", sentence
        if buffer.strip():
            yield "sentence", buffer.strip()
