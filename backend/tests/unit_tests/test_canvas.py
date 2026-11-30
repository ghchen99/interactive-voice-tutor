import json
import math

import pytest
from langchain_core.messages import AIMessage
from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode

from agent.canvas import (
    CANVAS_TOOLS,
    TutorState,
    automatic_marks,
    describe_canvas,
    merge_by_id,
    public_item,
)
from agent.checkers import (
    check_algebra,
    check_exact,
    check_numeric,
    check_steps,
    parse_math,
)
from agent.packs import allowed_tool
from agent.scenes import (
    build_free_body_scene,
    build_graph_scene,
    build_network_scene,
    compile_expression,
)
from agent.variety import variety_note


def test_compile_expression_evaluates_supported_maths() -> None:
    f = compile_expression("2*x^2 - sqrt(x) + pi")
    assert f(4) == pytest.approx(32 - 2 + math.pi)


@pytest.mark.parametrize(
    "expression",
    ["__import__('os').system('dir')", "x.real", "open('f')", "[x for x in ()]", "'a'"],
)
def test_compile_expression_rejects_code(expression: str) -> None:
    with pytest.raises((ValueError, SyntaxError)):
        compile_expression(expression)


def test_graph_scene_breaks_curve_at_asymptote() -> None:
    elements = build_graph_scene([{"expression": "1/x", "label": ""}], [], (-5, 5), (-5, 5))
    curves = [e for e in elements if e["kind"] == "polyline"]
    assert len(curves) == 2
    for curve in curves:
        assert all(0 <= x <= 100 and 0 <= y <= 70 for x, y in curve["points"])


def test_free_body_hidden_forces_become_slots_with_answer_key() -> None:
    forces = [
        {"label": "Weight", "angle_deg": 270, "magnitude": 2, "hidden": True},
        {"label": "Tension", "angle_deg": 90, "magnitude": 2, "hidden": False},
    ]
    elements, answer_key = build_free_body_scene(forces, "m", 0)
    slots = [e for e in elements if e["kind"] == "slot"]
    assert [s["id"] for s in slots] == ["force-1"]
    assert answer_key == {"force-1": "Weight"}
    assert not any(e.get("text") == "Weight" for e in elements)
    assert all(3 <= e["y"] <= 67 for e in elements if e["kind"] in {"slot", "text"})


def test_network_scene_truncates_wide_layers_and_hides_labels() -> None:
    layers = [{"size": 3, "label": "Input"}, {"size": 20, "label": "Hidden", "hidden": True}, {"size": 2, "label": "Output"}]
    elements, answer_key = build_network_scene(layers)
    assert answer_key == {"layer-2": "Hidden"}
    assert sum(e["kind"] == "circle" for e in elements) == 3 + 6 + 2
    assert any(e.get("text") == "⋮ 20" for e in elements)
    assert all(0 <= e["x"] <= 100 and 0 <= e["y"] <= 70 for e in elements)


def test_merge_by_id_upserts_and_removes() -> None:
    merged = merge_by_id({"a": {"v": 1}, "b": {"v": 2}}, {"a": {"v": 3}, "b": None})
    assert merged == {"a": {"v": 3}}


@pytest.mark.parametrize(
    ("student", "expected", "status"),
    [("x = 5", "5", "correct"), ("2(x+1)", "2x + 2", "correct"), ("x^2", "2x", "incorrect"), ("", "5", "unanswered")],
)
def test_check_algebra(student: str, expected: str, status: str) -> None:
    assert check_algebra(student, expected).status == status


def test_check_steps_flags_the_first_wrong_line_and_recovers() -> None:
    verdicts = check_steps("3x + 5 = 20", ["3x = 15", "x = 6", "x = 5"])
    assert [v.status for v in verdicts] == ["correct", "incorrect", "correct"]


@pytest.mark.parametrize("text", ["eval(chr(95))", "x.__class__", "open(1)", "__import__"])
def test_parse_math_rejects_code(text: str) -> None:
    with pytest.raises(ValueError):
        parse_math(text)


def test_check_numeric_and_exact() -> None:
    assert check_numeric("9.8 m/s", "9.81").status == "correct"
    assert check_numeric("10", "9.81").status == "incorrect"
    assert check_exact("The nucleus", "nucleus|the nucleus").status == "correct"
    assert check_exact("nucleous", "Nucleus").status == "partial"


def _tool_graph():
    builder = StateGraph(TutorState)
    builder.add_node("tools", ToolNode(CANVAS_TOOLS))
    builder.add_edge(START, "tools")
    return builder.compile()


def _call(graph, state: dict, name: str, args: dict, call_id: str = "c1") -> dict:
    message = AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id}])
    return graph.invoke({**state, "messages": [*state.get("messages", []), message]})


def test_timeline_order_mode_hides_dates_and_checks_order() -> None:
    graph = _tool_graph()
    events = [
        {"label": "Song", "year": 960},
        {"label": "Han", "year": -206, "end_year": 220},
        {"label": "Tang", "year": 618},
    ]
    state = _call(graph, {}, "show_timeline", {"title": "Dynasties", "events": events, "mode": "order", "item_id": "t1"})
    item = state["canvas"]["t1"]
    public = json.dumps(public_item(item))
    assert "960" not in public and "618" not in public
    assert item["answer_key"] == {"order": ["Han", "Tang", "Song"]}

    state["canvas_responses"] = {"t1": {"order": ["Han", "Song", "Tang"]}}
    text = describe_canvas(state)
    assert "1/3 in the right position" in text
    assert automatic_marks(item, state["canvas_responses"]["t1"]) == {
        "Han": {"status": "correct", "comment": ""},
        "Song": {"status": "incorrect", "comment": ""},
        "Tang": {"status": "incorrect", "comment": ""},
    }
    assert state["activities"][-1]["representation"] == "timeline"


def test_concept_map_never_leaks_hidden_labels() -> None:
    graph = _tool_graph()
    args = {
        "title": "Seal food web",
        "nodes": [{"id": "krill", "label": "Krill"}, {"id": "fish", "label": "Cod", "hidden": True}, {"id": "seal", "label": "Seal"}],
        "edges": [{"source": "krill", "target": "fish", "label": "eaten by"}, {"source": "fish", "target": "seal", "label": "eaten by", "hidden": True}],
        "item_id": "m1",
    }
    state = _call(graph, {}, "show_concept_map", args)
    item = state["canvas"]["m1"]
    assert item["answer_key"] == {"fish": "Cod", "e2": "eaten by"}
    assert "Cod" not in json.dumps(public_item(item))


def test_invalid_widget_is_repaired_then_falls_back_to_a_card() -> None:
    graph = _tool_graph()
    bad = {"title": "Quiz", "questions": [{"id": "q1", "prompt": "Largest seal?", "options": ["Elephant seal", "Harp seal"], "answer": "Walrus"}]}
    state = _call(graph, {}, "show_questions", bad, "c1")
    assert state["messages"][-1].status == "error"
    assert "must be one of its options" in state["messages"][-1].content
    assert not state.get("canvas")

    state = _call(graph, state, "show_questions", {**bad, "item_id": "q-1"}, "c2")
    assert state["canvas"]["q-1"]["widget"] == "card"
    assert "plain card" in state["messages"][-1].content
    assert not state["widget_failures"]


def test_questions_are_checked_automatically() -> None:
    graph = _tool_graph()
    args = {
        "title": "Check",
        "item_id": "q1",
        "questions": [
            {"id": "a", "prompt": "Solve 2x = 10", "answer": "5", "checker": "algebra"},
            {"id": "b", "prompt": "Seals are", "options": ["Mammals", "Fish"], "answer": "Mammals"},
        ],
    }
    state = _call(graph, {}, "show_questions", args)
    state["canvas_responses"] = {"q1": {"answers": {"a": "x = 5", "b": "Fish"}}}
    state = _call(graph, state, "mark_work", {"item_id": "q1", "summary": "Nearly"}, "c2")
    marks = state["canvas"]["q1"]["feedback"]["marks"]
    assert marks["a"]["status"] == "correct" and marks["b"]["status"] == "incorrect"


def test_chart_rejects_mismatched_x_values_and_formats_years() -> None:
    graph = _tool_graph()
    series = [{"name": "Seals", "points": [{"x": "spring", "y": 3}]}]
    state = _call(graph, {}, "show_chart", {"title": "Counts", "chart_type": "line", "x_label": "Year", "y_label": "Count", "series": series})
    assert "x_kind is number" in state["messages"][-1].content

    series = [{"name": "Seals", "points": [{"x": 2000, "y": 3}, {"x": 2010, "y": 5}]}]
    args = {"title": "Counts", "chart_type": "line", "x_label": "Year", "y_label": "Count", "series": series, "item_id": "c1"}
    state = _call(graph, {}, "show_chart", args)
    spec = state["canvas"]["c1"]["props"]["spec"]
    assert spec["encoding"]["x"]["axis"]["format"] == "d"
    assert [v["x"] for v in spec["data"]["values"]] == [2000, 2010]


def test_pack_tools_are_hidden_until_loaded() -> None:
    assert not allowed_tool("show_code", [])
    assert allowed_tool("show_code", ["coding"])
    assert allowed_tool("show_timeline", [])


def test_variety_note_suggests_unused_representations() -> None:
    activities = [{"representation": "questions", "topic": "seals", "title": "Quiz"}] * 3
    note = variety_note(activities)
    assert "questions on seals" in note
    suggestions = note.split("e.g. ")[1]
    assert "questions" not in suggestions


def test_committed_contract_schema_is_up_to_date() -> None:
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "scripts" / "export_contracts.py"
    spec = importlib.util.spec_from_file_location("export_contracts", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    OUTPUT, render = module.OUTPUT, module.render

    assert OUTPUT.read_text(encoding="utf-8") == render(), "Run scripts/export_contracts.py and npm run contracts"
