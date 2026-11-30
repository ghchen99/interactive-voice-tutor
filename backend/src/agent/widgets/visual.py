"""Visual widgets: preset diagrams, auto-laid-out concept maps and data charts.

None of these ask the model for coordinates (except the `shapes` fallback preset):
diagrams come from deterministic presets, concept maps are laid out in the
browser by ELK, and charts are compiled into a Vega-Lite spec here.
"""

from __future__ import annotations

import math
import re
from typing import Any, Literal

from pydantic import Field

from agent.checkers import Verdict, check_exact
from agent.presets import DiagramPreset
from agent.scenes import lint_scene
from agent.widgets.base import (
    Built,
    CanvasItem,
    Contract,
    Widget,
    WidgetArgs,
    WidgetError,
    require_unique,
    verdict_lines,
)


class SceneElement(Contract):
    kind: Literal["line", "arrow", "circle", "ellipse", "rect", "polygon", "polyline", "text", "slot"]
    id: str | None = None
    x: float
    y: float
    x2: float | None = None
    y2: float | None = None
    r: float | None = None
    rx: float | None = None
    ry: float | None = None
    width: float | None = None
    height: float | None = None
    points: list[list[float]] | None = None
    text: str | None = None
    size: float | None = None
    anchor: Literal["start", "middle", "end"] | None = None
    fill: str | None = None
    stroke: str | None = None
    dashed: bool | None = None


class DiagramArgs(WidgetArgs):
    diagram: DiagramPreset = Field(
        description="Pick a preset: function_graph (curves and points), free_body (forces on a body), "
        "neural_network (layers of neurons), shapes (last resort, simple shapes on a 100 x 70 canvas)."
    )


class DiagramProps(Contract):
    elements: list[SceneElement]
    description: str


class LabelsResponse(Contract):
    labels: dict[str, str] = Field(default_factory=dict)


def _label_verdicts(item: CanvasItem, response: LabelsResponse | None) -> dict[str, Verdict]:
    labels = response.labels if response else {}
    return {slot: check_exact(labels.get(slot, ""), expected) for slot, expected in (item.get("answer_key") or {}).items()}


class Diagram(Widget):
    name = "diagram"
    description = (
        "Draw a diagram from a preset: maths function graphs, physics free-body diagrams, neural-network layers. "
        "Hidden labels become slots the student fills in. Prefer concept_map for anything made of boxes and arrows."
    )
    args = DiagramArgs
    props = DiagramProps
    response = LabelsResponse

    def build(self, args: DiagramArgs, item_id: str) -> Built:
        try:
            elements, key, description = args.diagram.build()
        except (ValueError, SyntaxError) as exc:
            raise WidgetError(str(exc)) from exc
        lint_scene(elements, check_overlap=args.diagram.preset == "shapes")
        props = DiagramProps(elements=[SceneElement.model_validate(e) for e in elements], description=description)
        return Built(props, description, key, f"diagram:{args.diagram.preset}")

    def verdicts(self, item: CanvasItem, response: LabelsResponse | None) -> dict[str, Verdict]:
        return _label_verdicts(item, response)

    def summarize(self, item: CanvasItem, response: LabelsResponse | None) -> list[str]:
        return verdict_lines(self.verdicts(item, response), response.labels if response else {}, item.get("answer_key") or {})


class ConceptNodeArgs(Contract):
    id: str = Field(description="Short unique id, e.g. 'krill'.")
    label: str
    hidden: bool = Field(default=False, description="If true the student must fill in this node's label.")
    group: str = Field(default="", description="Optional group used for colour, e.g. 'predator', 'cause'.")


class ConceptEdgeArgs(Contract):
    source: str = Field(description="Node id the arrow starts from.")
    target: str = Field(description="Node id the arrow points to.")
    label: str = Field(default="", description="Relationship, e.g. 'eaten by', 'leads to', 'is a'.")
    hidden: bool = Field(default=False, description="If true the student must fill in this relationship.")


class ConceptMapArgs(WidgetArgs):
    prompt: str = ""
    nodes: list[ConceptNodeArgs] = Field(min_length=2, max_length=20)
    edges: list[ConceptEdgeArgs] = Field(default_factory=list, max_length=30)
    direction: Literal["down", "right"] = Field(default="down", description="Layout direction.")


class ConceptNode(Contract):
    id: str
    label: str | None = Field(default=None, description="None means the student fills it in.")
    group: str = ""


class ConceptEdge(Contract):
    id: str
    source: str
    target: str
    label: str | None = Field(default=None, description="None with slot=true means the student fills it in.")
    slot: bool = False


class ConceptMapProps(Contract):
    prompt: str
    direction: Literal["down", "right"]
    nodes: list[ConceptNode]
    edges: list[ConceptEdge]


class ConceptMap(Widget):
    name = "concept_map"
    description = (
        "Show boxes connected by labelled arrows, laid out automatically: food webs, causes and effects, "
        "family trees, processes, algorithms, how ideas relate. Hide node or edge labels for the student to fill in."
    )
    args = ConceptMapArgs
    props = ConceptMapProps
    response = LabelsResponse

    def build(self, args: ConceptMapArgs, item_id: str) -> Built:
        require_unique([n.id for n in args.nodes], "node id")
        ids = {n.id for n in args.nodes}
        key: dict[str, str] = {}
        nodes = []
        for node in args.nodes:
            if node.hidden:
                key[node.id] = node.label
            nodes.append(ConceptNode(id=node.id, label=None if node.hidden else node.label, group=node.group))
        edges = []
        for index, edge in enumerate(args.edges, start=1):
            if edge.source not in ids or edge.target not in ids:
                raise WidgetError(f"Edge {edge.source} -> {edge.target} refers to a node id that does not exist.")
            if edge.hidden and not edge.label:
                raise WidgetError(f"Hidden edge {edge.source} -> {edge.target} needs a label for the answer.")
            edge_id = f"e{index}"
            if edge.hidden:
                key[edge_id] = edge.label
            edges.append(
                ConceptEdge(id=edge_id, source=edge.source, target=edge.target, label=None if edge.hidden else edge.label or None, slot=edge.hidden)
            )
        labels = {n.id: n.label for n in args.nodes}
        description = "; ".join(
            f"{labels[e.source]} -{e.label or '->'}-> {labels[e.target]}" for e in args.edges
        ) or ", ".join(labels.values())
        props = ConceptMapProps(prompt=args.prompt, direction=args.direction, nodes=nodes, edges=edges)
        return Built(props, description, key, "concept map")

    def verdicts(self, item: CanvasItem, response: LabelsResponse | None) -> dict[str, Verdict]:
        return _label_verdicts(item, response)

    def summarize(self, item: CanvasItem, response: LabelsResponse | None) -> list[str]:
        return verdict_lines(self.verdicts(item, response), response.labels if response else {}, item.get("answer_key") or {})


class ChartPoint(Contract):
    x: float | str = Field(description="Number, category name, or ISO date such as '2024-03-01'.")
    y: float


class ChartSeries(Contract):
    name: str
    points: list[ChartPoint] = Field(min_length=1, max_length=200)


class ChartArgs(WidgetArgs):
    chart_type: Literal["line", "bar", "scatter", "area"]
    x_label: str
    y_label: str
    x_kind: Literal["number", "category", "date"] = "number"
    series: list[ChartSeries] = Field(min_length=1, max_length=6)
    caption: str = Field(default="", description="One sentence on what to notice; may hint at a question.")


class ChartProps(Contract):
    caption: str
    spec: dict[str, Any] = Field(description="Vega-Lite specification built by the backend.")


_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")


class Chart(Widget):
    name = "chart"
    description = (
        "Plot data as a line, bar, scatter or area chart: populations, prices, survey results, loss curves, "
        "experiment results. Keep data small and realistic, and say in the caption if it is illustrative."
    )
    args = ChartArgs
    props = ChartProps
    interactive = False

    def build(self, args: ChartArgs, item_id: str) -> Built:
        values = []
        for series in args.series:
            for point in series.points:
                x = point.x
                if args.x_kind == "number":
                    if isinstance(x, str):
                        try:
                            x = float(x)
                        except ValueError as exc:
                            raise WidgetError(f"x_kind is number but '{point.x}' is not a number.") from exc
                elif args.x_kind == "date" and not _DATE.match(str(x)):
                    raise WidgetError(f"x_kind is date but '{point.x}' is not an ISO date like 2024-03-01.")
                else:
                    x = str(x) if isinstance(x, str) else f"{x:g}"
                if not math.isfinite(point.y):
                    raise WidgetError("Every y value must be a finite number.")
                values.append({"series": series.name, "x": x, "y": point.y})
        x_type = {"number": "quantitative", "category": "ordinal", "date": "temporal"}[args.x_kind]
        mark: dict[str, Any] = {"type": "point" if args.chart_type == "scatter" else args.chart_type, "tooltip": True}
        if args.chart_type == "line":
            mark["point"] = True
        encoding: dict[str, Any] = {
            "x": {"field": "x", "type": x_type, "title": args.x_label},
            "y": {"field": "y", "type": "quantitative", "title": args.y_label},
        }
        if args.x_kind == "number" and all(float(v["x"]).is_integer() for v in values):
            # Whole-number x values such as years should read 2020, not 2,020.
            encoding["x"]["axis"] = {"format": "d", "tickMinStep": 1, "tickCount": 8, "labelOverlap": "greedy"}
        if len(args.series) > 1:
            encoding["color"] = {"field": "series", "type": "nominal", "title": None}
            if args.chart_type == "bar":
                encoding["xOffset"] = {"field": "series"}
        else:
            mark["color"] = "#0ea5e9"
            if args.chart_type == "line":
                mark["point"] = {"filled": True, "color": "#0ea5e9"}
        spec = {"data": {"values": values}, "mark": mark, "encoding": encoding, "width": "container", "height": 280}
        description = f"{args.chart_type} chart of {args.y_label} against {args.x_label}: " + ", ".join(
            f"{s.name} ({len(s.points)} points, y {min(p.y for p in s.points):g} to {max(p.y for p in s.points):g})" for s in args.series
        )
        return Built(ChartProps(caption=args.caption, spec=spec), description, {}, "chart")

    def summarize(self, item: CanvasItem, response: Any) -> list[str]:
        return [f"Caption: {item['props']['caption']}"] if item["props"].get("caption") else []
