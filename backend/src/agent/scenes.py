"""Deterministic builders that turn subject-level specs into canvas scene elements.

Every scene uses a 100 x 70 view box with y pointing down. Elements share one
schema with the frontend renderer:

    line / arrow   x, y -> x2, y2 (arrow may carry a text label)
    circle         x, y, r
    ellipse        x, y, rx, ry
    rect           x, y, width, height
    polygon        points (closed), polyline points (open)
    text           x, y, text, size
    slot           id, x, y and optional pointer target x2, y2 (student fills the label)
"""

from __future__ import annotations

import ast
import math
from collections.abc import Callable
from typing import Any

VIEW_WIDTH = 100.0
VIEW_HEIGHT = 70.0

Element = dict[str, Any]

_FUNCTIONS: dict[str, Callable[..., float]] = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "sqrt": math.sqrt,
    "exp": math.exp,
    "log": math.log,
    "ln": math.log,
    "log10": math.log10,
    "abs": abs,
}
_CONSTANTS = {"pi": math.pi, "e": math.e}
_ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
    ast.USub,
    ast.UAdd,
)


def compile_expression(expression: str) -> Callable[[float], float]:
    """Compile a function of x such as '2*x^2 - 3' without allowing arbitrary code."""
    tree = ast.parse(expression.replace("^", "**"), mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            raise ValueError(f"Unsupported syntax in '{expression}'.")
        if isinstance(node, ast.Constant) and not isinstance(node.value, int | float):
            raise ValueError(f"Only numbers are allowed in '{expression}'.")
        if isinstance(node, ast.Name) and node.id not in {"x", *_FUNCTIONS, *_CONSTANTS}:
            raise ValueError(f"Unknown name '{node.id}' in '{expression}'.")
        if isinstance(node, ast.Call) and not (
            isinstance(node.func, ast.Name) and node.func.id in _FUNCTIONS and len(node.args) == 1
        ):
            raise ValueError(f"Unsupported function call in '{expression}'.")
    code = compile(tree, "<expression>", "eval")
    namespace = {"__builtins__": {}, **_FUNCTIONS, **_CONSTANTS}
    return lambda x: float(eval(code, namespace, {"x": x}))


def _nice_step(span: float) -> float:
    raw = span / 10
    magnitude = 10 ** math.floor(math.log10(raw))
    return next(m * magnitude for m in (1, 2, 5, 10) if m * magnitude >= raw)


def _format_tick(value: float) -> str:
    return f"{value:g}"


def build_graph_scene(
    functions: list[dict[str, str]],
    points: list[dict[str, Any]],
    x_range: tuple[float, float],
    y_range: tuple[float, float],
) -> list[Element]:
    """Axes, gridlines, sampled function curves and labelled points."""
    (x_min, x_max), (y_min, y_max) = x_range, y_range
    if x_max <= x_min or y_max <= y_min:
        raise ValueError("Axis ranges must have max greater than min.")
    margin = 5.0

    def to_view(x: float, y: float) -> tuple[float, float]:
        vx = margin + (x - x_min) / (x_max - x_min) * (VIEW_WIDTH - 2 * margin)
        vy = VIEW_HEIGHT - margin - (y - y_min) / (y_max - y_min) * (VIEW_HEIGHT - 2 * margin)
        return round(vx, 2), round(vy, 2)

    elements: list[Element] = []
    for axis_min, axis_max, vertical in ((x_min, x_max, True), (y_min, y_max, False)):
        step = _nice_step(axis_max - axis_min)
        value = math.ceil(axis_min / step) * step
        while value <= axis_max + 1e-9:
            if vertical:
                (x1, y1), (x2, y2) = to_view(value, y_min), to_view(value, y_max)
                label_at = to_view(value, min(max(0, y_min), y_max))
                label = {"x": label_at[0], "y": label_at[1] + 3, "anchor": "middle"}
            else:
                (x1, y1), (x2, y2) = to_view(x_min, value), to_view(x_max, value)
                label_at = to_view(min(max(0, x_min), x_max), value)
                label = {"x": label_at[0] - 1, "y": label_at[1] + 1, "anchor": "end"}
            elements.append({"kind": "line", "x": x1, "y": y1, "x2": x2, "y2": y2, "stroke": "grid"})
            if abs(value) > 1e-9:
                elements.append({"kind": "text", "text": _format_tick(value), "size": 2.2, **label})
            value += step

    if y_min <= 0 <= y_max:
        (x1, y1), (x2, y2) = to_view(x_min, 0), to_view(x_max, 0)
        elements.append({"kind": "arrow", "x": x1, "y": y1, "x2": x2, "y2": y2, "text": "x"})
    if x_min <= 0 <= x_max:
        (x1, y1), (x2, y2) = to_view(0, y_min), to_view(0, y_max)
        elements.append({"kind": "arrow", "x": x1, "y": y1, "x2": x2, "y2": y2, "text": "y"})

    palette = ["primary", "accent", "warning", "success"]
    for index, function in enumerate(functions):
        evaluate = compile_expression(function["expression"])
        stroke = palette[index % len(palette)]
        segment: list[list[float]] = []
        samples = 240
        for i in range(samples + 1):
            x = x_min + (x_max - x_min) * i / samples
            try:
                y = evaluate(x)
            except (ValueError, ZeroDivisionError, OverflowError):
                y = math.nan
            if math.isfinite(y) and y_min - (y_max - y_min) <= y <= y_max + (y_max - y_min):
                segment.append(list(to_view(x, min(max(y, y_min), y_max))))
            elif segment:
                elements.append({"kind": "polyline", "points": segment, "stroke": stroke})
                segment = []
        if len(segment) > 1:
            elements.append({"kind": "polyline", "points": segment, "stroke": stroke})
        if function.get("label"):
            label_x = x_max - (x_max - x_min) * 0.12
            try:
                label_y = min(max(evaluate(label_x), y_min), y_max)
                vx, vy = to_view(label_x, label_y)
                elements.append(
                    {"kind": "text", "x": vx, "y": vy - 2, "text": function["label"], "size": 2.8, "fill": stroke}
                )
            except (ValueError, ZeroDivisionError, OverflowError):
                pass

    for point in points:
        vx, vy = to_view(point["x"], point["y"])
        elements.append({"kind": "circle", "x": vx, "y": vy, "r": 0.9, "fill": "primary"})
        if point.get("label"):
            elements.append({"kind": "text", "x": vx + 1.5, "y": vy - 1.5, "text": point["label"], "size": 2.6})
    return elements


def build_free_body_scene(
    forces: list[dict[str, Any]], body_label: str, incline_deg: float
) -> tuple[list[Element], dict[str, str]]:
    """A body with force arrows; hidden force labels become slots for the student.

    Force angles are degrees anticlockwise from the positive x direction.
    Returns the elements and an answer key mapping slot ids to expected labels.
    """
    cx, cy, half = 50.0, 35.0, 7.0
    elements: list[Element] = []
    theta = math.radians(incline_deg)

    def rotate(dx: float, dy: float) -> list[float]:
        # Screen y points down, so a positive incline rotates the body anticlockwise on screen.
        return [
            round(cx + dx * math.cos(theta) + dy * math.sin(theta), 2),
            round(cy - dx * math.sin(theta) + dy * math.cos(theta), 2),
        ]

    if incline_deg:
        base_left = rotate(-40, half)
        base_right = rotate(40, half)
        elements.append({"kind": "line", "x": base_left[0], "y": base_left[1], "x2": base_right[0], "y2": base_right[1], "stroke": "muted"})
        elements.append({"kind": "text", "x": base_left[0] + 6, "y": base_left[1] - 1, "text": f"{incline_deg:g}°", "size": 2.6})

    corners = [rotate(-half, -half), rotate(half, -half), rotate(half, half), rotate(-half, half)]
    elements.append({"kind": "polygon", "points": corners, "fill": "surface"})
    elements.append({"kind": "text", "x": cx, "y": cy + 1, "text": body_label, "size": 3.2, "anchor": "middle"})

    largest = max((abs(f.get("magnitude") or 1) for f in forces), default=1) or 1
    answer_key: dict[str, str] = {}
    for index, force in enumerate(forces, start=1):
        angle = math.radians(force["angle_deg"])
        length = 8 + 12 * abs(force.get("magnitude") or 1) / largest
        start_x, start_y = cx + half * math.cos(angle), cy - half * math.sin(angle)
        end_x, end_y = cx + (half + length) * math.cos(angle), cy - (half + length) * math.sin(angle)
        # Keep labels inside the view box so the student can always reach them.
        label_x = min(max(end_x + 4 * math.cos(angle), 8), VIEW_WIDTH - 8)
        label_y = min(max(end_y - 4 * math.sin(angle), 3), VIEW_HEIGHT - 3)
        arrow: Element = {
            "kind": "arrow",
            "x": round(start_x, 2),
            "y": round(start_y, 2),
            "x2": round(end_x, 2),
            "y2": round(end_y, 2),
            "stroke": "primary",
        }
        elements.append(arrow)
        if force.get("hidden"):
            slot_id = f"force-{index}"
            answer_key[slot_id] = force["label"]
            elements.append({"kind": "slot", "id": slot_id, "x": round(label_x, 2), "y": round(label_y, 2)})
        else:
            elements.append(
                {"kind": "text", "x": round(label_x, 2), "y": round(label_y, 2), "text": force["label"], "size": 2.6, "anchor": "middle"}
            )
    return elements, answer_key
