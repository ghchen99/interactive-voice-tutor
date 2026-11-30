"""Arrangement widgets: put things in order, sort into groups, match pairs, explore or order a timeline."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from agent.checkers import Verdict, check_exact, check_order
from agent.widgets.base import (
    Built,
    CanvasItem,
    Contract,
    Widget,
    WidgetArgs,
    WidgetError,
    require_unique,
    shuffled,
)


def _order_summary(student: list[str], expected: list[str], verdicts: dict[str, Verdict]) -> list[str]:
    if not student:
        return ["(not ordered yet)", "Correct order: " + " -> ".join(expected)]
    correct = sum(v.status == "correct" for v in verdicts.values())
    return [
        "Student order: " + " -> ".join(student),
        "Correct order: " + " -> ".join(expected),
        f"{correct}/{len(expected)} in the right position.",
    ]


class OrderArgs(WidgetArgs):
    prompt: str = Field(description="What to order, e.g. 'Put the stages of a seal's life cycle in order'.")
    items: list[str] = Field(min_length=3, max_length=10, description="Items in the CORRECT order; they are shuffled for the student.")
    first_label: str = Field(default="First", description="Label for the start, e.g. 'Earliest', 'Smallest', 'Step 1'.")
    last_label: str = Field(default="Last")


class OrderProps(Contract):
    prompt: str
    items: list[str]
    first_label: str
    last_label: str


class OrderResponse(Contract):
    order: list[str] = Field(default_factory=list)


class Order(Widget):
    name = "order"
    description = "Ask the student to drag items into the correct order: processes, sequences, rankings, steps of an algorithm."
    args = OrderArgs
    props = OrderProps
    response = OrderResponse

    def build(self, args: OrderArgs, item_id: str) -> Built:
        require_unique(args.items, "item")
        props = OrderProps(prompt=args.prompt, items=shuffled(args.items, item_id), first_label=args.first_label, last_label=args.last_label)
        return Built(props, args.prompt, {"order": args.items}, "order")

    def verdicts(self, item: CanvasItem, response: OrderResponse | None) -> dict[str, Verdict]:
        return check_order(response.order if response else [], item["answer_key"]["order"])

    def summarize(self, item: CanvasItem, response: OrderResponse | None) -> list[str]:
        return _order_summary(response.order if response else [], item["answer_key"]["order"], self.verdicts(item, response))


class Category(Contract):
    name: str
    items: list[str] = Field(min_length=1)


class CategoriseArgs(WidgetArgs):
    prompt: str
    categories: list[Category] = Field(min_length=2, max_length=5, description="Each category with the items that belong in it.")


class CategoriseProps(Contract):
    prompt: str
    categories: list[str]
    items: list[str]


class CategoriseResponse(Contract):
    assignments: dict[str, str] = Field(default_factory=dict, description="Item -> chosen category.")


class Categorise(Widget):
    name = "categorise"
    description = "Ask the student to sort items into groups, e.g. predators vs prey, major vs minor chords, renewable vs not."
    args = CategoriseArgs
    props = CategoriseProps
    response = CategoriseResponse

    def build(self, args: CategoriseArgs, item_id: str) -> Built:
        require_unique([c.name for c in args.categories], "category")
        answers = {item: c.name for c in args.categories for item in c.items}
        require_unique([item for c in args.categories for item in c.items], "item")
        if len(answers) > 16:
            raise WidgetError("Use at most 16 items in total.")
        props = CategoriseProps(prompt=args.prompt, categories=[c.name for c in args.categories], items=shuffled(list(answers), item_id))
        return Built(props, args.prompt, {"assignments": answers}, "categorise")

    def verdicts(self, item: CanvasItem, response: CategoriseResponse | None) -> dict[str, Verdict]:
        chosen = response.assignments if response else {}
        return {
            target: check_exact(chosen[target], expected)
            for target, expected in item["answer_key"]["assignments"].items()
            if chosen.get(target)
        }

    def summarize(self, item: CanvasItem, response: CategoriseResponse | None) -> list[str]:
        chosen = response.assignments if response else {}
        verdicts = self.verdicts(item, response)
        return [
            f"'{target}': student put it in '{chosen.get(target, '') or 'nothing yet'}', belongs in '{expected}'"
            + (f" -> {verdicts[target].status}" if target in verdicts else "")
            for target, expected in item["answer_key"]["assignments"].items()
        ]


class Pair(Contract):
    left: str
    right: str


class MatchArgs(WidgetArgs):
    prompt: str
    pairs: list[Pair] = Field(min_length=2, max_length=8, description="Correct pairs; the right-hand side is shuffled.")


class MatchProps(Contract):
    prompt: str
    left: list[str]
    right: list[str]


class MatchResponse(Contract):
    pairs: dict[str, str] = Field(default_factory=dict, description="Left item -> chosen right item.")


class Match(Widget):
    name = "match"
    description = "Ask the student to match pairs: terms to definitions, species to habitats, chords to notes, causes to effects."
    args = MatchArgs
    props = MatchProps
    response = MatchResponse

    def build(self, args: MatchArgs, item_id: str) -> Built:
        require_unique([p.left for p in args.pairs], "left item")
        require_unique([p.right for p in args.pairs], "right item")
        props = MatchProps(prompt=args.prompt, left=[p.left for p in args.pairs], right=shuffled([p.right for p in args.pairs], item_id))
        return Built(props, args.prompt, {"pairs": {p.left: p.right for p in args.pairs}}, "match")

    def verdicts(self, item: CanvasItem, response: MatchResponse | None) -> dict[str, Verdict]:
        chosen = response.pairs if response else {}
        return {
            left: check_exact(chosen[left], right) for left, right in item["answer_key"]["pairs"].items() if chosen.get(left)
        }

    def summarize(self, item: CanvasItem, response: MatchResponse | None) -> list[str]:
        chosen = response.pairs if response else {}
        verdicts = self.verdicts(item, response)
        return [
            f"'{left}' -> student '{chosen.get(left, '') or 'nothing yet'}', expected '{right}'"
            + (f" ({verdicts[left].status})" if left in verdicts else "")
            for left, right in item["answer_key"]["pairs"].items()
        ]


class TimelineEventArgs(Contract):
    label: str = Field(description="Event or period name, e.g. 'Tang dynasty'.")
    year: float = Field(description="Start year; negative for BCE. Use decimals for finer dates.")
    end_year: float | None = Field(default=None, description="End year for periods.")
    date_label: str = Field(default="", description="How to show the date, e.g. '618–907 CE' or 'c. 1500 BCE'.")
    detail: str = Field(default="", description="One short sentence of context.")


class TimelineEvent(Contract):
    label: str
    detail: str = ""
    year: float | None = None
    end_year: float | None = None
    date_label: str = ""


class TimelineArgs(WidgetArgs):
    prompt: str = ""
    events: list[TimelineEventArgs] = Field(min_length=2, max_length=14)
    mode: Literal["explore", "order"] = Field(
        default="explore",
        description="explore shows dates on a scaled timeline; order hides dates and asks the student to put events in order.",
    )


class TimelineProps(Contract):
    prompt: str
    mode: Literal["explore", "order"]
    events: list[TimelineEvent]


class TimelineResponse(Contract):
    order: list[str] = Field(default_factory=list)


def _format_year(year: float) -> str:
    whole = f"{abs(year):g}"
    return f"{whole} BCE" if year < 0 else whole


class Timeline(Widget):
    name = "timeline"
    description = (
        "Show a timeline of events or periods (history, biographies, evolution, product or market history). "
        "In order mode the dates are hidden and the student puts the events in order."
    )
    args = TimelineArgs
    props = TimelineProps
    response = TimelineResponse

    def build(self, args: TimelineArgs, item_id: str) -> Built:
        require_unique([e.label for e in args.events], "event label")
        for event in args.events:
            if event.end_year is not None and event.end_year < event.year:
                raise WidgetError(f"'{event.label}' ends before it starts.")
        chronological = sorted(args.events, key=lambda e: e.year)
        labels = [e.label for e in chronological]
        description = ", ".join(f"{e.label} ({e.date_label or _format_year(e.year)})" for e in chronological)
        if args.mode == "order":
            by_label = {e.label: e for e in args.events}
            events = [TimelineEvent(label=label, detail=by_label[label].detail) for label in shuffled(labels, item_id)]
            return Built(TimelineProps(prompt=args.prompt, mode="order", events=events), description, {"order": labels}, "timeline")
        events = [
            TimelineEvent(
                label=e.label,
                detail=e.detail,
                year=e.year,
                end_year=e.end_year,
                date_label=e.date_label or (f"{_format_year(e.year)}–{_format_year(e.end_year)}" if e.end_year is not None else _format_year(e.year)),
            )
            for e in chronological
        ]
        return Built(TimelineProps(prompt=args.prompt, mode="explore", events=events), description, {}, "timeline")

    def verdicts(self, item: CanvasItem, response: TimelineResponse | None) -> dict[str, Verdict]:
        expected = (item.get("answer_key") or {}).get("order")
        return check_order(response.order if response else [], expected) if expected else {}

    def summarize(self, item: CanvasItem, response: TimelineResponse | None) -> list[str]:
        expected = (item.get("answer_key") or {}).get("order")
        if not expected:
            return ["(explore mode, nothing to answer)"]
        return _order_summary(response.order if response else [], expected, self.verdicts(item, response))
