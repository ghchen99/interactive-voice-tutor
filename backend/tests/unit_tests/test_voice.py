import asyncio
import json
import time
from types import SimpleNamespace

import pytest

from voice import session as voice_session
from voice.agent_client import TutorAgent, content_text, split_sentences
from voice.interruptions import Playback


def test_split_sentences_keeps_incomplete_tail() -> None:
    sentences, rest = split_sentences("Good start. What undoes adding 5? Then we")
    assert sentences == ["Good start.", "What undoes adding 5?"]
    assert rest == "Then we"


def test_split_sentences_does_not_split_decimals() -> None:
    sentences, rest = split_sentences("x is 2.5 here")
    assert sentences == []
    assert rest == "x is 2.5 here"


def test_content_text_skips_reasoning_blocks() -> None:
    content = [
        {"type": "reasoning", "summary": []},
        {"type": "text", "text": "Nice "},
        {"type": "text", "text": "work."},
    ]
    assert content_text(content) == "Nice work."


def test_stream_reply_splits_text_from_separate_model_calls() -> None:
    def chunk(message_id: str, text: str, tool_calls: list | None = None) -> SimpleNamespace:
        message = {"type": "AIMessageChunk", "id": message_id, "content": text, "tool_call_chunks": tool_calls or []}
        return SimpleNamespace(event="messages", data=(message, {}))

    async def stream(*_args, **_kwargs):
        for part in [
            chunk("a", "Let me draw it"),
            chunk("a", "?"),
            chunk("a", "", [{"name": "plot_graph", "args": "{"}]),
            SimpleNamespace(event="custom", data={"type": "canvas.upsert"}),
            chunk("b", "What acts down"),
            chunk("b", "?"),
        ]:
            yield part

    agent = TutorAgent.__new__(TutorAgent)
    agent._assistant_id = "agent"
    agent._client = SimpleNamespace(runs=SimpleNamespace(stream=stream))

    async def collect() -> list[tuple[str, object]]:
        return [item async for item in agent.stream_reply("thread", "hi")]

    # Spoken text before a tool call is released before the tool runs, and separate
    # model calls are never glued into one sentence.
    assert asyncio.run(collect()) == [
        ("sentence", "Let me draw it?"),
        ("canvas", {"type": "canvas.upsert"}),
        ("sentence", "What acts down?"),
    ]


def test_synthesizer_stream_copies_each_chunk(monkeypatch) -> None:
    import ctypes

    import azure.cognitiveservices.speech as speechsdk

    from voice import tts

    audio = bytes(range(256)) * 40  # 10240 bytes: two full reads and a partial one.

    class FakeStream:
        status = speechsdk.StreamStatus.AllData

        def __init__(self, _result):
            self.position = 0

        def read_data(self, buffer: bytes) -> int:
            # The SDK writes into the caller's (immutable) bytes object in place.
            data = audio[self.position : self.position + len(buffer)]
            ctypes.memmove(ctypes.c_char_p(buffer), data, len(data))
            self.position += len(data)
            return len(data)

    result = SimpleNamespace(reason=speechsdk.ResultReason.SynthesizingAudioStarted)
    synthesizer = tts.Synthesizer.__new__(tts.Synthesizer)
    synthesizer._synthesizer = SimpleNamespace(start_speaking_text_async=lambda _text: SimpleNamespace(get=lambda: result))
    monkeypatch.setattr(tts.speechsdk, "AudioDataStream", FakeStream)

    chunks: list[bytes] = []
    synthesizer.stream("hello", chunks.append)
    assert b"".join(chunks) == audio


def test_playback_split_accounts_for_pause() -> None:
    playback = Playback(sentences=["One.", "Two.", "Three."])
    playback.play(0, 1.0, now=10.0)
    playback.play(1, 1.0, now=10.1)  # Queued behind sentence one, so it starts at 11.
    playback.paused(10.5, 12.5)  # Sentence two now starts at 13.
    assert playback.split(12.0) == (["One."], ["Two.", "Three."])
    assert playback.split(13.5) == (["One.", "Two."], ["Three."])
    assert playback.audible(13.9) and not playback.audible(14.5)


class _FakeSocket:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send_text(self, text: str) -> None:
        self.sent.append(json.loads(text))


def _session(monkeypatch) -> tuple[voice_session.VoiceSession, _FakeSocket, list[str]]:
    monkeypatch.setattr(voice_session, "tts_config", lambda _settings: None)
    monkeypatch.setattr(voice_session, "Synthesizer", lambda _config: object())
    monkeypatch.setattr(voice_session, "RESUME_AFTER_S", 0.05)
    socket = _FakeSocket()
    session = voice_session.VoiceSession(socket, SimpleNamespace(), SimpleNamespace())  # type: ignore[arg-type]
    prompts: list[str] = []

    async def speaking_turn(_turn_id: int, prompt: str, reply: Playback) -> None:
        # The tutor has said its first sentence and is still generating the second.
        prompts.append(prompt)
        reply.sentences += ["Plants make sugar from light.", "What do roots do?"]
        reply.play(0, 2.0, time.monotonic())
        await asyncio.sleep(60)

    session._tutor_turn = speaking_turn  # type: ignore[method-assign]
    return session, socket, prompts


def _types(socket: _FakeSocket) -> list[str]:
    return [message["type"] for message in socket.sent]


def test_short_noise_pauses_then_resumes(monkeypatch) -> None:
    async def scenario() -> None:
        session, socket, _ = _session(monkeypatch)
        await session._student_turn("What is photosynthesis?")
        await asyncio.sleep(0)
        await session._on_partial("hm")
        await asyncio.sleep(0.1)
        assert _types(socket) == ["transcript.final", "tutor.pause", "tutor.resume"]
        assert session._turn is not None and not session._turn.done()
        session._turn.cancel()

    asyncio.run(scenario())


@pytest.mark.parametrize("partial", ["wait what", "wait"])
def test_confirmed_barge_in_cancels_and_tells_the_tutor(monkeypatch, partial: str) -> None:
    async def scenario() -> None:
        session, socket, prompts = _session(monkeypatch)
        monkeypatch.setattr(voice_session, "CONFIRM_AFTER_S", 0.01)
        await session._student_turn("What is photosynthesis?")
        await asyncio.sleep(0)
        first_turn = session._turn
        await session._on_partial(partial)
        if partial == "wait":  # One word: confirmed only once speech continues.
            assert _types(socket)[-1] == "tutor.pause"
            await asyncio.sleep(0.02)
            await session._on_partial(partial)
        assert _types(socket)[-2:] == ["tutor.pause", "tutor.interrupted"]
        assert first_turn is not None and first_turn.cancelled()

        await session._on_final("Wait, what about roots?")
        await asyncio.sleep(0)
        assert socket.sent[-1] == {"type": "transcript.final", "text": "Wait, what about roots?", "turn_id": 2}
        assert prompts[1] == (
            "<interrupted>\nYou were cut off mid-reply.\n"
            'The student heard: "Plants make sugar from light."\n'
            'They did not hear: "What do roots do?"\n</interrupted>\n\nWait, what about roots?'
        )
        assert session._turn is not None
        session._turn.cancel()

    asyncio.run(scenario())
