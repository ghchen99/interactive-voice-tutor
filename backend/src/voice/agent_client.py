"""Client for the tutor agent running on the LangGraph Agent Server."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator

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

    async def stream_reply(self, thread_id: str, text: str) -> AsyncIterator[str]:
        """Yield the tutor's reply one sentence at a time as tokens stream in."""
        buffer = ""
        async for part in self._client.runs.stream(
            thread_id,
            self._assistant_id,
            input={"messages": [{"role": "user", "content": text}]},
            stream_mode="messages-tuple",
            # A new student turn replaces any reply still being generated.
            multitask_strategy="interrupt",
        ):
            if part.event == "error":
                raise RuntimeError(f"Agent run failed: {part.data}")
            if part.event != "messages":
                continue
            message, _metadata = part.data
            if message.get("type") != "AIMessageChunk":
                continue
            buffer += content_text(message.get("content"))
            sentences, buffer = split_sentences(buffer)
            for sentence in sentences:
                yield sentence
        if buffer.strip():
            yield buffer.strip()
