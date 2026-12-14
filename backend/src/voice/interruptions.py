"""Barge-in support: what the student has heard of a reply, and the note sent to the tutor."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# A barge-in is confirmed once speech continues this long after playback pauses...
CONFIRM_AFTER_S = 0.3
# ...or a partial transcript reaches this many words, or a non-empty final arrives.
CONFIRM_WORDS = 2
# Otherwise playback resumes after this long.
RESUME_AFTER_S = 0.8
# Allowance for network and audio-output latency when deciding whether the tutor is audible.
PLAYBACK_MARGIN_S = 0.25


def word_count(text: str) -> int:
    return len(text.split())


@dataclass
class Playback:
    """Estimates when the browser plays each sentence of one reply.

    The browser plays tutor audio gaplessly as it arrives, so each chunk starts at the later
    of its arrival and the end of the previous chunk.
    """

    sentences: list[str] = field(default_factory=list)
    starts: dict[int, float] = field(default_factory=dict)
    end: float = 0.0

    def play(self, index: int, seconds: float, now: float) -> None:
        start = max(self.end, now)
        self.starts.setdefault(index, start)
        self.end = start + seconds

    def audible(self, now: float) -> bool:
        return now < self.end + PLAYBACK_MARGIN_S

    def paused(self, start: float, end: float) -> None:
        """Push back audio that was due to play while the browser was paused."""
        gap = end - start
        self.starts = {i: s + gap if s >= start else s for i, s in self.starts.items()}
        if self.end > start:
            self.end += gap

    def split(self, cutoff: float) -> tuple[list[str], list[str]]:
        """Return the sentences the student heard (at least partly) before `cutoff`, and the rest."""
        heard = [s for i, s in enumerate(self.sentences) if self.starts.get(i, math.inf) < cutoff]
        return heard, self.sentences[len(heard) :]


def interruption_note(heard: list[str], unheard: list[str]) -> str:
    lines = ["You were cut off mid-reply."]
    lines.append(f'The student heard: "{" ".join(heard)}"' if heard else "The student heard none of your reply.")
    if unheard:
        lines.append(f'They did not hear: "{" ".join(unheard)}"')
    return "<interrupted>\n" + "\n".join(lines) + "\n</interrupted>"
