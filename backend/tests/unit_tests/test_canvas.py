import math

import pytest

from agent.canvas import describe_canvas, merge_by_id
from agent.scenes import build_free_body_scene, build_graph_scene, compile_expression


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


def test_merge_by_id_upserts_and_removes() -> None:
    merged = merge_by_id({"a": {"v": 1}, "b": {"v": 2}}, {"a": {"v": 3}, "b": None})
    assert merged == {"a": {"v": 3}}


def test_describe_canvas_includes_student_response_and_answer_key() -> None:
    state = {
        "canvas": {
            "diagram-1": {
                "id": "diagram-1",
                "kind": "diagram",
                "title": "Animal cell",
                "subject": "biology",
                "spec": {"elements": [], "description": "Nucleus"},
                "answer_key": {"label-1": "Nucleus"},
            }
        },
        "canvas_responses": {"diagram-1": {"labels": {"label-1": "nucleus"}}},
    }
    text = describe_canvas(state)
    assert "label-1: expected 'Nucleus', student wrote 'nucleus'" in text
