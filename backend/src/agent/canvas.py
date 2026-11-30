"""Canvas tools for the tutor agent, generated from the widget registry.

The agent never draws pixels or writes UI code. Each `show_<widget>` tool
validates typed arguments, builds public props plus a server-only answer key, and
streams the public item to the frontend as a `canvas.upsert` custom event.
Students reply with structured responses that arrive in `canvas_responses`, so
no screenshots are needed. Invalid arguments get one repair attempt; a second
failure degrades to a plain card so the lesson keeps going.
"""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Any, Literal, NotRequired

from langchain.agents import AgentState
from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.types import Command
from pydantic import BaseModel, Field, ValidationError

from agent.packs import PACKS, pack_guidance
from agent.variety import append_activities
from agent.widgets import WIDGETS, Built, CanvasItem, Widget, WidgetArgs

FAILURES_BEFORE_FALLBACK = 2


def merge_by_id(left: dict[str, Any] | None, right: dict[str, Any] | None) -> dict[str, Any]:
    """Upsert items by id; a None value removes the item."""
    merged = dict(left or {})
    for item_id, item in (right or {}).items():
        if item is None:
            merged.pop(item_id, None)
        else:
            merged[item_id] = item
    return merged


class TutorState(AgentState):
    canvas: NotRequired[Annotated[dict[str, CanvasItem], merge_by_id]]
    canvas_responses: NotRequired[Annotated[dict[str, CanvasItem], merge_by_id]]
    activities: NotRequired[Annotated[list[dict[str, Any]], append_activities]]
    widget_failures: NotRequired[Annotated[dict[str, int], merge_by_id]]
    active_packs: NotRequired[list[str]]


SERVER_ONLY = {"answer_key", "description"}


def public_item(item: CanvasItem) -> CanvasItem:
    return {key: value for key, value in item.items() if key not in SERVER_ONLY}


def _new_id(widget: str) -> str:
    return f"{widget}-{uuid.uuid4().hex[:6]}"


def _message(runtime: ToolRuntime, text: str, error: bool = False) -> ToolMessage:
    return ToolMessage(text, tool_call_id=runtime.tool_call_id, status="error" if error else "success")


def _make_item(widget: str, args: WidgetArgs, item_id: str, built: Built) -> CanvasItem:
    item: CanvasItem = {
        "id": item_id,
        "widget": widget,
        "title": args.title,
        "topic": args.topic,
        "props": built.props.model_dump(mode="json", exclude_none=True),
        "description": built.description,
    }
    if built.answer_key:
        item["answer_key"] = built.answer_key
    return item


def _publish(runtime: ToolRuntime, item: CanvasItem, built: Built, summary: str, widget: str | None = None) -> Command:
    runtime.stream_writer({"type": "canvas.upsert", "item": public_item(item)})
    activity = {"widget": item["widget"], "representation": built.representation or item["widget"], "topic": item["topic"], "title": item["title"]}
    return Command(
        update={
            "canvas": {item["id"]: item},
            # Clear stale student work when an item is replaced.
            "canvas_responses": {item["id"]: None},
            "activities": [activity],
            "widget_failures": {widget or item["widget"]: None},
            "messages": [_message(runtime, f"{summary} (item_id: {item['id']})")],
        }
    )


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return "; ".join(f"{'.'.join(str(p) for p in e['loc']) or 'value'}: {e['msg']}" for e in exc.errors()[:5])
    return str(exc)


def _failed(runtime: ToolRuntime, widget: Widget, args: WidgetArgs, item_id: str, exc: Exception) -> Command:
    failures = (runtime.state.get("widget_failures") or {}).get(widget.name, 0) + 1
    error = _error_text(exc)
    if failures < FAILURES_BEFORE_FALLBACK:
        return Command(
            update={
                "widget_failures": {widget.name: failures},
                "messages": [
                    _message(
                        runtime,
                        f"Error: {error}\nFix the arguments and call {widget.tool_name} again. "
                        "If it fails again a plain card is shown instead.",
                        error=True,
                    )
                ],
            }
        )
    card = WIDGETS["card"]
    card_args = card.args(title=args.title, topic=args.topic, body=widget.fallback_text(args) or args.title)
    built = card.build(card_args, item_id)
    item = _make_item("card", card_args, item_id, built)
    return _publish(runtime, item, built, f"Could not build the {widget.name} ({error}), so a plain card was shown instead.", widget.name)


def widget_tool(widget: Widget) -> BaseTool:
    """Build a typed `show_<name>` tool from a widget contract."""

    def run(runtime: ToolRuntime, **kwargs: Any) -> Command:
        args = widget.args.model_validate(kwargs)
        item_id = args.item_id or _new_id(widget.name)
        try:
            built = widget.build(args, item_id)
        except ValueError as exc:  # WidgetError and nested ValidationErrors
            return _failed(runtime, widget, args, item_id, exc)
        return _publish(runtime, _make_item(widget.name, args, item_id, built), built, f"Showed {widget.name} '{args.title}'.")

    return StructuredTool.from_function(func=run, name=widget.tool_name, description=widget.description, args_schema=widget.args)


def parse_response(widget: Widget, raw: dict[str, Any] | None) -> Any:
    """Validate the client's response against the contract; unreadable responses are ignored."""
    if not raw:
        return None
    try:
        return widget.response.model_validate(raw)
    except ValidationError:
        return None


class Mark(BaseModel):
    target: str = Field(
        description="What is being marked: 'line-<n>' for working, 'code', a label slot or node/edge id, "
        "'r<row>c<col>' for a table cell, a question id, or an item's text for order/categorise/match."
    )
    status: Literal["correct", "incorrect", "partial", "hint"]
    comment: str = ""


def automatic_marks(item: CanvasItem, raw_response: dict[str, Any] | None) -> dict[str, dict[str, str]]:
    widget = WIDGETS.get(item.get("widget", ""))
    if widget is None:
        return {}
    marks = {}
    for target, verdict in widget.verdicts(item, parse_response(widget, raw_response)).items():
        if verdict.status in {"correct", "incorrect", "partial"}:
            # Only partial details are safe to show; others could give the answer away.
            marks[target] = {"status": verdict.status, "comment": verdict.detail if verdict.status == "partial" else ""}
    return marks


@tool
def mark_work(item_id: str, summary: str, runtime: ToolRuntime, marks: list[Mark] | None = None) -> Command:
    """Show ticks, crosses and comments on the student's canvas response.

    Automatic checks are applied for you, so only add marks for hints, comments,
    or answers that cannot be checked automatically (open answers, rubrics).
    """
    item = (runtime.state.get("canvas") or {}).get(item_id)
    if item is None:
        return Command(update={"messages": [_message(runtime, f"Error: no canvas item '{item_id}'.", error=True)]})
    combined = automatic_marks(item, (runtime.state.get("canvas_responses") or {}).get(item_id))
    combined.update({mark.target: mark.model_dump(exclude={"target"}) for mark in marks or []})
    feedback = {"summary": summary, "marks": combined}
    runtime.stream_writer({"type": "canvas.feedback", "item_id": item_id, "feedback": feedback})
    return Command(
        update={
            "canvas": {item_id: {**item, "feedback": feedback}},
            "messages": [_message(runtime, f"Marked '{item['title']}' ({len(combined)} marks).")],
        }
    )


@tool
def close_canvas(item_id: str, runtime: ToolRuntime) -> Command:
    """Remove a canvas item the student no longer needs."""
    runtime.stream_writer({"type": "canvas.remove", "item_id": item_id})
    return Command(
        update={
            "canvas": {item_id: None},
            "canvas_responses": {item_id: None},
            "messages": [_message(runtime, f"Closed {item_id}.")],
        }
    )


PackName = Literal[tuple(PACKS)]  # type: ignore[valid-type]


@tool
def load_packs(packs: list[PackName], runtime: ToolRuntime) -> Command:  # type: ignore[valid-type]
    """Load up to three domain packs for the current topic, replacing the active ones.

    Packs add teaching guidance and, for some domains, extra tools (coding adds show_code).
    Any topic can be taught without a pack.
    """
    active = list(dict.fromkeys(packs))[:3]
    return Command(
        update={
            "active_packs": active,
            "messages": [_message(runtime, f"Loaded packs: {', '.join(active) or 'none'}.\n{pack_guidance(active)}")],
        }
    )


CANVAS_TOOLS: list[BaseTool] = [*(widget_tool(widget) for widget in WIDGETS.values()), mark_work, close_canvas, load_packs]


def describe_canvas(state: dict[str, Any]) -> str:
    """Render the canvas and the student's structured responses as text for the model."""
    items: dict[str, CanvasItem] = state.get("canvas") or {}
    responses: dict[str, dict[str, Any]] = state.get("canvas_responses") or {}
    if not items:
        return "The canvas is empty."
    sections = []
    for item_id, item in items.items():
        widget = WIDGETS.get(item.get("widget", ""))
        if widget is None:
            sections.append(f"[{item_id}] (unsupported item, close it)")
            continue
        topic = f" ({item['topic']})" if item.get("topic") else ""
        lines = [f"[{item_id}] {widget.name}{topic}: {item['title']}"]
        if item.get("description"):
            lines.append(f"Shows: {item['description']}")
        raw = responses.get(item_id)
        response = parse_response(widget, raw)
        if raw and response is None:
            lines.append("(the student's response could not be read)")
        lines += widget.summarize(item, response)
        if item.get("feedback"):
            lines.append("Your last marks: " + json.dumps(item["feedback"]["marks"]))
        sections.append("\n".join(lines))
    return "\n\n".join(sections)
