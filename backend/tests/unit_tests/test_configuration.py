from langgraph.pregel import Pregel

from agent.graph import graph


def test_graph_compiles() -> None:
    assert isinstance(graph, Pregel)
