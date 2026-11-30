import asyncio
from types import SimpleNamespace

from voice.agent_client import TutorAgent, content_text, split_sentences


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
