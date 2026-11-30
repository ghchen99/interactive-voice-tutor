import pytest

from agent import graph

pytestmark = pytest.mark.anyio


async def test_agent_replies() -> None:
    res = await graph.ainvoke(
        {"messages": [{"role": "user", "content": "How do I solve 3x + 5 = 20?"}]}
    )
    assert res["messages"][-1].content
