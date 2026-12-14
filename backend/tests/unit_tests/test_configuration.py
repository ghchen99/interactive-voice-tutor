from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.pregel import Pregel

from agent.graph import graph, said_this_turn, widget_shown_this_turn


def test_graph_compiles() -> None:
    assert isinstance(graph, Pregel)


def _call(name: str, call_id: str) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": {}, "id": call_id}])


def test_widget_tools_close_after_one_successful_widget_per_turn() -> None:
    earlier_turn = [HumanMessage("hi"), _call("show_card", "a"), ToolMessage("ok", tool_call_id="a")]
    assert not widget_shown_this_turn([*earlier_turn, HumanMessage("next")])

    failed = [HumanMessage("next"), _call("show_order", "b"), ToolMessage("Error", tool_call_id="b", status="error")]
    assert not widget_shown_this_turn(failed)
    assert not widget_shown_this_turn([HumanMessage("x"), _call("load_packs", "c"), ToolMessage("ok", tool_call_id="c")])

    shown = [*failed, _call("show_order", "d"), ToolMessage("ok", tool_call_id="d")]
    assert widget_shown_this_turn(shown)


def test_said_this_turn_only_includes_the_current_turn() -> None:
    speaking_call = AIMessage(
        [{"type": "reasoning", "summary": []}, {"type": "text", "text": "Your answer is correct."}],
        tool_calls=[{"name": "mark_work", "args": {}, "id": "m"}],
    )
    messages = [HumanMessage("hi"), AIMessage("Earlier reply?"), HumanMessage("blubber"), speaking_call]
    assert said_this_turn([*messages, ToolMessage("ok", tool_call_id="m")]) == "Your answer is correct."
    assert said_this_turn([*messages, HumanMessage("next")]) == ""
