from voice.agent_client import content_text, split_sentences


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
