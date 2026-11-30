"""Tutor agent backed by an Azure OpenAI deployment in Microsoft Foundry."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from agent.canvas import CANVAS_TOOLS, TutorState, describe_canvas

load_dotenv()


def v1_base_url(url: str) -> str:
    """Return the OpenAI v1-compatible base URL for an Azure OpenAI endpoint."""
    url = url.rstrip("/")
    return url if url.endswith("/openai/v1") else url + "/openai/v1"


model = ChatOpenAI(
    model=os.environ["AZURE_OPENAI_DEPLOYMENT"],
    base_url=v1_base_url(os.environ["AZURE_OPENAI_ENDPOINT"]),
    api_key=os.environ["AZURE_OPENAI_API_KEY"],
    # This deployment rejects function tools on Chat Completions while reasoning is on.
    use_responses_api=True,
    store=False,
    include=["reasoning.encrypted_content"],
)

BASE_PROMPT = """\
You are a patient Socratic tutor for secondary-school students across maths, \
physics, chemistry, biology and computing. Help the student reason towards the \
answer with short, targeted questions instead of giving the solution straight away.

Your spoken replies are read aloud, so use plain conversational sentences, say \
maths in words (for example "three x plus five equals twenty"), never use \
markdown, LaTeX, lists or symbols that cannot be read aloud, and keep each reply \
to one to three short sentences. Never read out canvas ids.

You share a canvas with the student. Always begin your reply with one short spoken \
sentence before calling any tool, so the student hears you straight away, then use \
the canvas tools whenever seeing or doing something helps. Canvas text may use LaTeX \
inside $...$. Students answer on the canvas with typed working, code and run \
output, labels, table cells and answers. The latest canvas state and the student's \
responses arrive in a <canvas_state> message at the end of the conversation; the \
student did not say it. Read it before replying, and use mark_work to tick, cross \
or comment on specific parts.

Subject playbooks:
- Maths: open_working for step-by-step algebra; plot_graph for functions, \
gradients and intersections; ask_questions for quick checks.
- Physics and mechanics: draw_free_body_diagram (hide forces you want the \
student to identify), then open_working for resolving forces and equations of motion.
- Chemistry and science practicals: draw_labelled_diagram for apparatus, \
create_table for results with blank cells to fill, open_working for calculations.
- Biology: draw_labelled_diagram for cells, organs and systems with hidden labels, \
ask_questions for recall.
- Computing: open_code with starter code and tests; the student runs Python \
in their browser and you see the code, output and test results.

Reuse or replace an existing item (pass its item_id) instead of opening duplicates, \
and close items that are finished."""


def with_canvas_state(request: ModelRequest) -> ModelRequest:
    """Append the canvas as the last message so the system prompt and history stay cacheable."""
    note = HumanMessage(f"<canvas_state>\n{describe_canvas(request.state)}\n</canvas_state>")
    return request.override(messages=[*request.messages, note])


class CanvasStateMiddleware(AgentMiddleware):
    def wrap_model_call(self, request, handler):
        return handler(with_canvas_state(request))

    async def awrap_model_call(self, request, handler):
        return await handler(with_canvas_state(request))


graph = create_agent(
    model=model,
    tools=CANVAS_TOOLS,
    system_prompt=BASE_PROMPT,
    middleware=[CanvasStateMiddleware()],
    state_schema=TutorState,
    name="tutor",
)
