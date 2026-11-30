"""Deterministic canvas tools for the tutor agent.

The agent never draws pixels or generates UI code. Each tool validates a typed
spec, stores the canvas item in agent state and streams a public copy (without
answer keys) to the frontend as a `canvas.*` custom event. Students reply with
structured responses (working lines, code and run output, label text, table
cells, answers) that arrive in `canvas_responses`, so no screenshots are needed.
"""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Any, Literal, NotRequired

from langchain.agents import AgentState
from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from agent.scenes import build_free_body_scene, build_graph_scene

Subject = Literal["maths", "physics", "chemistry", "biology", "computing", "general"]
CanvasItem = dict[str, Any]


def merge_by_id(
    left: dict[str, CanvasItem] | None, right: dict[str, CanvasItem | None] | None
) -> dict[str, CanvasItem]:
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


def public_item(item: CanvasItem) -> CanvasItem:
    return {key: value for key, value in item.items() if key != "answer_key"}


def _new_id(kind: str) -> str:
    return f"{kind}-{uuid.uuid4().hex[:6]}"


def _publish(runtime: ToolRuntime, item: CanvasItem, summary: str) -> Command:
    runtime.stream_writer({"type": "canvas.upsert", "item": public_item(item)})
    return Command(
        update={
            "canvas": {item["id"]: item},
            "messages": [ToolMessage(f"{summary} (item_id: {item['id']})", tool_call_id=runtime.tool_call_id)],
        }
    )


def _item(
    kind: str, title: str, subject: Subject, spec: dict[str, Any], item_id: str | None, answer_key: Any = None
) -> CanvasItem:
    item: CanvasItem = {"id": item_id or _new_id(kind), "kind": kind, "title": title, "subject": subject, "spec": spec}
    if answer_key:
        item["answer_key"] = answer_key
    return item


class CodeTest(BaseModel):
    name: str = Field(description="Short test name shown to the student.")
    code: str = Field(description="Python assertion(s) run after the student's code, e.g. 'assert add(2, 3) == 5'.")


class PlotFunction(BaseModel):
    expression: str = Field(description="Function of x using + - * / ^, sin, cos, tan, sqrt, exp, log, abs, pi, e. E.g. '2*x + 1'.")
    label: str = ""


class PlotPoint(BaseModel):
    x: float
    y: float
    label: str = ""


class Force(BaseModel):
    label: str = Field(description="Force name, e.g. 'Weight', 'Normal reaction', 'Friction', 'T'.")
    angle_deg: float = Field(description="Direction in degrees anticlockwise from the positive x axis; 270 is straight down.")
    magnitude: float = Field(default=1, description="Relative size, used only for arrow length.")
    hidden: bool = Field(default=False, description="If true the student must fill in this force's label.")


class Shape(BaseModel):
    kind: Literal["line", "arrow", "circle", "ellipse", "rect", "polygon", "polyline", "text"]
    x: float = 0
    y: float = 0
    x2: float | None = None
    y2: float | None = None
    r: float | None = None
    rx: float | None = None
    ry: float | None = None
    width: float | None = None
    height: float | None = None
    points: list[list[float]] | None = Field(default=None, description="[[x, y], ...] for polygon/polyline.")
    text: str | None = None
    size: float | None = None
    fill: str | None = Field(default=None, description="Theme colour: surface, primary, accent, warning, success, muted, none.")
    stroke: str | None = None
    dashed: bool = False


class DiagramLabel(BaseModel):
    text: str = Field(description="The correct label, e.g. 'Nucleus' or 'Bunsen burner'.")
    x: float = Field(description="Where the label sits.")
    y: float
    target_x: float = Field(description="Point on the diagram the label refers to.")
    target_y: float
    hidden: bool = Field(default=True, description="If true the student must fill in this label.")


class Question(BaseModel):
    id: str = Field(description="Short id such as 'q1'.")
    prompt: str
    options: list[str] = Field(default_factory=list, description="Multiple-choice options; leave empty for a short written answer.")
    answer: str = Field(description="Expected answer; never shown to the student.")


class Mark(BaseModel):
    target: str = Field(
        description="What is being marked: 'line-<n>' for working, 'code', a label slot id, 'r<row>c<col>' for a table cell, or a question id."
    )
    status: Literal["correct", "incorrect", "partial", "hint"]
    comment: str = ""


@tool
def open_working(
    title: str,
    prompt: str,
    runtime: ToolRuntime,
    subject: Subject = "maths",
    item_id: str | None = None,
) -> Command:
    """Open a step-by-step working-out canvas where the student writes one line per step.

    Use for algebra, calculations, physics equations and written explanations.
    The prompt may use LaTeX inside $...$. Pass item_id to replace an existing item.
    """
    item = _item("working", title, subject, {"prompt": prompt}, item_id)
    return _publish(runtime, item, f"Opened working canvas '{title}'.")


@tool
def open_code(
    title: str,
    instructions: str,
    runtime: ToolRuntime,
    starter_code: str = "",
    tests: list[CodeTest] | None = None,
    item_id: str | None = None,
) -> Command:
    """Open a Python code editor with a terminal; the student's code runs in their browser.

    Add tests (assertions) so the run reports which pass. Pass item_id to replace an existing item.
    """
    spec = {
        "language": "python",
        "instructions": instructions,
        "starter_code": starter_code,
        "tests": [test.model_dump() for test in tests or []],
    }
    item = _item("code", title, "computing", spec, item_id)
    return _publish(runtime, item, f"Opened code canvas '{title}'.")


@tool
def plot_graph(
    title: str,
    runtime: ToolRuntime,
    functions: list[PlotFunction] | None = None,
    points: list[PlotPoint] | None = None,
    x_min: float = -10,
    x_max: float = 10,
    y_min: float = -10,
    y_max: float = 10,
    item_id: str | None = None,
) -> Command:
    """Draw a coordinate graph with function curves and labelled points."""
    try:
        elements = build_graph_scene(
            [function.model_dump() for function in functions or []],
            [point.model_dump() for point in points or []],
            (x_min, x_max),
            (y_min, y_max),
        )
    except (ValueError, SyntaxError) as exc:
        return Command(update={"messages": [ToolMessage(f"Error: {exc}", tool_call_id=runtime.tool_call_id)]})
    spec = {
        "elements": elements,
        "description": "; ".join(
            [f"y = {f.expression}" for f in functions or []] + [f"point {p.label} ({p.x:g}, {p.y:g})" for p in points or []]
        ),
    }
    item = _item("diagram", title, "maths", spec, item_id)
    return _publish(runtime, item, f"Plotted graph '{title}'.")


@tool
def draw_free_body_diagram(
    title: str,
    forces: list[Force],
    runtime: ToolRuntime,
    body_label: str = "m",
    incline_deg: float = 0,
    item_id: str | None = None,
) -> Command:
    """Draw a mechanics free-body diagram. Hidden forces become label slots for the student."""
    elements, answer_key = build_free_body_scene([f.model_dump() for f in forces], body_label, incline_deg)
    spec = {
        "elements": elements,
        "description": ", ".join(f"{f.label} at {f.angle_deg:g}°" for f in forces)
        + (f" on a {incline_deg:g}° incline" if incline_deg else ""),
    }
    item = _item("diagram", title, "physics", spec, item_id, answer_key)
    return _publish(runtime, item, f"Drew free-body diagram '{title}'.")


@tool
def draw_labelled_diagram(
    title: str,
    shapes: list[Shape],
    labels: list[DiagramLabel],
    runtime: ToolRuntime,
    subject: Subject = "biology",
    item_id: str | None = None,
) -> Command:
    """Draw a labelled diagram (cells, organs, apparatus, circuits, particles) from simple shapes.

    Coordinates use a 100 x 70 canvas with y pointing down. Keep shapes simple and
    recognisable. Hidden labels become slots the student fills in.
    """
    elements: list[dict[str, Any]] = [shape.model_dump(exclude_none=True) for shape in shapes]
    answer_key: dict[str, str] = {}
    for index, label in enumerate(labels, start=1):
        pointer = {"x2": label.target_x, "y2": label.target_y}
        if label.hidden:
            slot_id = f"label-{index}"
            answer_key[slot_id] = label.text
            elements.append({"kind": "slot", "id": slot_id, "x": label.x, "y": label.y, **pointer})
        else:
            elements.append({"kind": "line", "x": label.x, "y": label.y, "stroke": "muted", **pointer})
            elements.append({"kind": "text", "x": label.x, "y": label.y - 1, "text": label.text, "size": 2.6, "anchor": "middle"})
    spec = {"elements": elements, "description": ", ".join(label.text for label in labels)}
    item = _item("diagram", title, subject, spec, item_id, answer_key)
    return _publish(runtime, item, f"Drew labelled diagram '{title}'.")


@tool
def create_table(
    title: str,
    columns: list[str],
    rows: list[list[str]],
    runtime: ToolRuntime,
    subject: Subject = "chemistry",
    item_id: str | None = None,
) -> Command:
    """Create a results or data table. Use an empty string for cells the student should fill in."""
    item = _item("table", title, subject, {"columns": columns, "rows": rows}, item_id)
    return _publish(runtime, item, f"Created table '{title}'.")


@tool
def ask_questions(
    title: str,
    questions: list[Question],
    runtime: ToolRuntime,
    subject: Subject = "general",
    item_id: str | None = None,
) -> Command:
    """Show multiple-choice or short-answer questions. Answers stay hidden from the student."""
    spec = {"questions": [q.model_dump(exclude={"answer"}) for q in questions]}
    item = _item("questions", title, subject, spec, item_id, {q.id: q.answer for q in questions})
    return _publish(runtime, item, f"Asked questions '{title}'.")


@tool
def mark_work(item_id: str, summary: str, marks: list[Mark], runtime: ToolRuntime) -> Command:
    """Show ticks, crosses and comments on the student's canvas response."""
    item = (runtime.state.get("canvas") or {}).get(item_id)
    if item is None:
        return Command(update={"messages": [ToolMessage(f"Error: no canvas item '{item_id}'.", tool_call_id=runtime.tool_call_id)]})
    feedback = {"summary": summary, "marks": {mark.target: mark.model_dump(exclude={"target"}) for mark in marks}}
    runtime.stream_writer({"type": "canvas.feedback", "item_id": item_id, "feedback": feedback})
    return Command(
        update={
            "canvas": {item_id: {**item, "feedback": feedback}},
            "messages": [ToolMessage(f"Marked '{item['title']}'.", tool_call_id=runtime.tool_call_id)],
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
            "messages": [ToolMessage(f"Closed {item_id}.", tool_call_id=runtime.tool_call_id)],
        }
    )


CANVAS_TOOLS = [
    open_working,
    open_code,
    plot_graph,
    draw_free_body_diagram,
    draw_labelled_diagram,
    create_table,
    ask_questions,
    mark_work,
    close_canvas,
]


def _truncate(text: str, limit: int = 1500) -> str:
    return text if len(text) <= limit else text[:limit] + "\n...[truncated]"


def describe_canvas(state: dict[str, Any]) -> str:
    """Render the canvas and the student's structured responses as text for the model."""
    items: dict[str, CanvasItem] = state.get("canvas") or {}
    responses: dict[str, CanvasItem] = state.get("canvas_responses") or {}
    if not items:
        return "The canvas is empty."
    sections = []
    for item_id, item in items.items():
        spec, response = item["spec"], responses.get(item_id) or {}
        lines = [f"[{item_id}] {item['kind']} ({item['subject']}): {item['title']}"]
        if item["kind"] == "working":
            lines.append(f"Prompt: {spec['prompt']}")
            student_lines = [line for line in response.get("lines", []) if line.strip()]
            lines += [f"line-{n}: {text}" for n, text in enumerate(student_lines, start=1)] or ["(no working yet)"]
        elif item["kind"] == "code":
            lines.append(f"Instructions: {spec['instructions']}")
            lines.append("Student code:\n" + _truncate(response.get("code", spec["starter_code"]) or "(empty)"))
            if "stdout" in response or "stderr" in response:
                lines.append("Last run stdout:\n" + _truncate(response.get("stdout", "")))
                if response.get("stderr"):
                    lines.append("Last run error:\n" + _truncate(response["stderr"]))
                for test in response.get("tests", []):
                    lines.append(f"test {test['name']}: {'passed' if test['passed'] else 'failed ' + test.get('message', '')}")
            else:
                lines.append("(not run yet)")
        elif item["kind"] == "diagram":
            lines.append(f"Shows: {spec.get('description', '')}")
            entered = response.get("labels", {})
            for slot_id, answer in (item.get("answer_key") or {}).items():
                lines.append(f"{slot_id}: expected '{answer}', student wrote '{entered.get(slot_id, '')}'")
        elif item["kind"] == "table":
            cells = response.get("cells", {})
            lines.append("Columns: " + " | ".join(spec["columns"]))
            for r, row in enumerate(spec["rows"]):
                shown = [cell or f"[r{r}c{c}: {cells.get(f'r{r}c{c}', '') or 'blank'}]" for c, cell in enumerate(row)]
                lines.append(f"r{r}: " + " | ".join(shown))
        elif item["kind"] == "questions":
            answers, key = response.get("answers", {}), item.get("answer_key") or {}
            for question in spec["questions"]:
                lines.append(
                    f"{question['id']}: {question['prompt']} expected '{key.get(question['id'], '')}', "
                    f"student answered '{answers.get(question['id'], '')}'"
                )
        if item.get("feedback"):
            lines.append("Your last marks: " + json.dumps(item["feedback"]["marks"]))
        sections.append("\n".join(lines))
    return "\n\n".join(sections)
