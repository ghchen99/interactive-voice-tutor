"""Diagram presets: the model picks a preset and parameters; deterministic builders draw the scene.

Adding a preset means adding a params model with a `preset` literal, a `build`
method, and listing it in `DiagramPreset`. The model never chooses coordinates
except in the `shapes` fallback.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from agent.scenes import build_free_body_scene, build_graph_scene, build_network_scene

Element = dict[str, Any]


class PlotFunction(BaseModel):
    expression: str = Field(description="Function of x using + - * / ^, sin, cos, tan, sqrt, exp, log, abs, pi, e. E.g. '2*x + 1'.")
    label: str = ""


class PlotPoint(BaseModel):
    x: float
    y: float
    label: str = ""


class FunctionGraph(BaseModel):
    """Coordinate axes with function curves and labelled points."""

    preset: Literal["function_graph"]
    functions: list[PlotFunction] = Field(default_factory=list, max_length=4)
    points: list[PlotPoint] = Field(default_factory=list, max_length=12)
    x_min: float = -10
    x_max: float = 10
    y_min: float = -10
    y_max: float = 10

    def build(self) -> tuple[list[Element], dict[str, str], str]:
        elements = build_graph_scene(
            [f.model_dump() for f in self.functions],
            [p.model_dump() for p in self.points],
            (self.x_min, self.x_max),
            (self.y_min, self.y_max),
        )
        description = "; ".join(
            [f"y = {f.expression}" for f in self.functions] + [f"point {p.label} ({p.x:g}, {p.y:g})" for p in self.points]
        )
        return elements, {}, description


class Force(BaseModel):
    label: str = Field(description="Force name, e.g. 'Weight', 'Normal reaction', 'Friction', 'T'.")
    angle_deg: float = Field(description="Direction in degrees anticlockwise from the positive x axis; 270 is straight down.")
    magnitude: float = Field(default=1, description="Relative size, used only for arrow length.")
    hidden: bool = Field(default=False, description="If true the student must fill in this force's label.")


class FreeBody(BaseModel):
    """A mechanics free-body diagram. Hidden forces become label slots."""

    preset: Literal["free_body"]
    forces: list[Force] = Field(min_length=1, max_length=6)
    body_label: str = "m"
    incline_deg: float = 0

    def build(self) -> tuple[list[Element], dict[str, str], str]:
        elements, key = build_free_body_scene([f.model_dump() for f in self.forces], self.body_label, self.incline_deg)
        description = ", ".join(f"{f.label} at {f.angle_deg:g}°" for f in self.forces)
        if self.incline_deg:
            description += f" on a {self.incline_deg:g}° incline"
        return elements, key, description


class Layer(BaseModel):
    size: int = Field(ge=1, le=64, description="Number of neurons.")
    label: str = Field(default="", description="e.g. 'Input', 'Hidden (ReLU)', 'Output (softmax)'.")
    hidden: bool = Field(default=False, description="If true the student must fill in this layer's label.")


class NeuralNetwork(BaseModel):
    """A layered neural network diagram with all-to-all connections between consecutive layers."""

    preset: Literal["neural_network"]
    layers: list[Layer] = Field(min_length=2, max_length=6)

    def build(self) -> tuple[list[Element], dict[str, str], str]:
        elements, key = build_network_scene([layer.model_dump() for layer in self.layers])
        description = " -> ".join(f"{layer.label or 'layer'} ({layer.size})" for layer in self.layers)
        return elements, key, description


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


class Shapes(BaseModel):
    """LAST RESORT for pictures no other preset or widget covers: simple shapes on a 100 x 70 canvas, y down."""

    preset: Literal["shapes"]
    shapes: list[Shape] = Field(max_length=40)
    labels: list[DiagramLabel] = Field(default_factory=list, max_length=10)

    def build(self) -> tuple[list[Element], dict[str, str], str]:
        elements: list[Element] = [shape.model_dump(exclude_none=True) for shape in self.shapes]
        key: dict[str, str] = {}
        for index, label in enumerate(self.labels, start=1):
            pointer = {"x2": label.target_x, "y2": label.target_y}
            if label.hidden:
                slot_id = f"label-{index}"
                key[slot_id] = label.text
                elements.append({"kind": "slot", "id": slot_id, "x": label.x, "y": label.y, **pointer})
            else:
                elements.append({"kind": "line", "x": label.x, "y": label.y, "stroke": "muted", **pointer})
                elements.append({"kind": "text", "x": label.x, "y": label.y - 1, "text": label.text, "size": 2.6, "anchor": "middle"})
        return elements, key, ", ".join(label.text for label in self.labels)


DiagramPreset = Annotated[FunctionGraph | FreeBody | NeuralNetwork | Shapes, Field(discriminator="preset")]
