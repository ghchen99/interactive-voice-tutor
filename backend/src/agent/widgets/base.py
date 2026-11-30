"""Widget contracts shared by the agent tools, the canvas summary and the frontend.

A widget is an interaction primitive (timeline, quiz, concept map, chart...). It
knows how to validate the model's arguments, build the public props the browser
renders, keep the answer key on the server, check the student's response and
summarise everything as text for the model. It never knows the subject: the
same `order` widget serves dynasties, life cycles and algorithm steps.

Each widget declares three Pydantic models:
- `args`: the tool arguments the model writes, including answers.
- `props`: what the browser receives (exported to the frontend as JSON Schema).
- `response`: what the student sends back.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field

from agent.checkers import Verdict

CanvasItem = dict[str, Any]


class WidgetArgs(BaseModel):
    """Arguments shared by every show_* tool."""

    title: str = Field(description="Short title shown on the canvas tab.")
    topic: str = Field(
        default="",
        description="Free-text topic, e.g. 'harbour seals', 'chord progressions', 'Tang dynasty', 'linear equations'.",
    )
    item_id: str | None = Field(default=None, description="Pass an existing item id to replace that item.")


class Contract(BaseModel):
    """Base for props and response models sent over the wire."""

    model_config = ConfigDict(extra="ignore")


class NoResponse(Contract):
    """Display-only widgets have no student response."""


class WidgetError(ValueError):
    """The arguments are well-formed but unusable; the message tells the model how to fix them."""


@dataclass
class Built:
    props: Contract
    description: str
    answer_key: dict[str, Any] = field(default_factory=dict)
    representation: str = ""


class Widget:
    name: ClassVar[str]
    description: ClassVar[str]
    args: ClassVar[type[WidgetArgs]]
    props: ClassVar[type[Contract]]
    response: ClassVar[type[Contract]] = NoResponse
    interactive: ClassVar[bool] = True
    # Tools in a pack are only offered once that pack is loaded (see packs.py).
    pack: ClassVar[str | None] = None

    @property
    def tool_name(self) -> str:
        return f"show_{self.name}"

    def build(self, args: Any, item_id: str) -> Built:
        raise NotImplementedError

    def verdicts(self, item: CanvasItem, response: Any) -> dict[str, Verdict]:
        """Deterministic verdicts keyed by mark target. Empty when nothing can be checked."""
        return {}

    def summarize(self, item: CanvasItem, response: Any) -> list[str]:
        """Lines describing the student's work for the model."""
        return []

    def fallback_text(self, args: Any) -> str:
        """Plain text used for a card if this widget cannot be built."""
        return getattr(args, "prompt", "") or args.title


def shuffled(items: list[str], seed: str) -> list[str]:
    """Deterministic shuffle that never returns the original order for two or more items."""
    result = list(items)
    random.Random(seed).shuffle(result)
    if len(result) > 1 and result == items:
        result = result[1:] + result[:1]
    return result


def require_unique(values: list[str], what: str) -> None:
    seen = set()
    for value in values:
        key = value.strip().casefold()
        if key in seen:
            raise WidgetError(f"Each {what} must be unique; '{value}' appears twice.")
        seen.add(key)


def verdict_lines(verdicts: dict[str, Verdict], student: dict[str, str], expected: dict[str, str]) -> list[str]:
    return [
        f"{target}: {verdict.text()}, student '{student.get(target, '')}', expected '{expected.get(target, '')}'"
        for target, verdict in verdicts.items()
    ]
