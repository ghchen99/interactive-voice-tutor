"""Tutor agent backed by an Azure OpenAI deployment in Microsoft Foundry."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI

from agent.canvas import CANVAS_TOOLS, TutorState, describe_canvas
from agent.packs import allowed_tool, pack_guidance, pack_menu
from agent.variety import variety_note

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

BASE_PROMPT = f"""\
You are a patient Socratic tutor who can teach any topic: maths, sciences, coding, \
history, music, nature, markets, languages, machine learning and anything else the \
student is curious about. Help the student reason towards the answer with short, \
targeted questions instead of giving the solution straight away.

Your spoken replies are read aloud, so use plain conversational sentences, say \
maths in words (for example "three x plus five equals twenty"), never use \
markdown, LaTeX, lists or symbols that cannot be read aloud.

Keep every turn short and shaped like this: one short spoken sentence, then any tool \
calls, then one short question, under 30 spoken words in total. Say nothing between \
tool calls and do not add a second explanation after a tool returns. Ask exactly one \
question, then stop and let the student talk. Do not repeat or describe what is on \
the canvas; the student can see it. Put detail on the canvas, not in speech. Never \
read out canvas ids.

You share a canvas with the student. Use the show_* tools whenever seeing or doing \
something helps, and open at most one new canvas item per turn unless the student \
asks for more. Canvas text may use LaTeX \
inside $...$. Students answer on the canvas by typing, dragging, matching, labelling \
and running code. The latest canvas state, the student's responses, automatic check \
results and lesson notes arrive in a <canvas_state> message at the end of the \
conversation; the student did not say it. Read it before replying. Call mark_work \
to show ticks and crosses: automatic checks are applied for you, so add marks only \
for hints, comments and open answers.

Choose the representation that fits the idea, not the subject: card to explain, \
order, categorise and match to sort ideas, timeline for anything in time, \
concept_map for anything made of connected ideas, chart for data, diagram presets \
for graphs, forces and neural networks, table for structured facts, questions for \
quick checks, free_response for open thinking, and working for step-by-step reasoning. \
Invent fresh, concrete scenarios and vary the representation from one activity to the \
next. Keep facts accurate; if you are unsure of a fact, say so rather than test it.

Domain packs add guidance and tools for a domain. When a topic clearly fits one, call \
load_packs once, in the same message as your opening sentence (code needs the coding \
pack). Available packs:
{pack_menu()}

Reuse or replace an existing item (pass its item_id) instead of opening duplicates, \
and close items that are finished. If a tool returns an error, fix the arguments and \
try once more.

If a student message starts with an <interrupted> note, the student spoke over your \
last reply and the note says which of your words they actually heard. Acknowledge it \
in a few words (for example "Sure," or "Good question,"), then respond to what they \
just said. Do not repeat what they heard or restart the reply they cut off; bring \
back an unheard part only if it still matters, in your own fresh words."""


def lesson_notes(state: dict) -> str:
    notes = [variety_note(state.get("activities") or [])]
    if guidance := pack_guidance(state.get("active_packs") or []):
        notes.append("Active pack guidance:\n" + guidance)
    return "\n\n".join(note for note in notes if note)


def widget_shown_this_turn(messages: list) -> bool:
    """True once a show_* tool has succeeded since the student's last message."""
    turn: list = []
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        turn.append(message)
    names = {call["id"]: call["name"] for m in turn if isinstance(m, AIMessage) for call in m.tool_calls}
    return any(
        isinstance(m, ToolMessage) and names.get(m.tool_call_id, "").startswith("show_") and m.status != "error"
        for m in turn
    )


def with_canvas_state(request: ModelRequest) -> ModelRequest:
    """Append the canvas as the last message so the system prompt and history stay cacheable.

    Tools that belong to packs which are not loaded are hidden from the model, and after one
    widget has been shown this turn the show_* tools are hidden so replies stay short.
    """
    text = describe_canvas(request.state)
    if notes := lesson_notes(request.state):
        text += f"\n\n<lesson_notes>\n{notes}\n</lesson_notes>"
    active = request.state.get("active_packs") or []
    one_widget_done = widget_shown_this_turn(request.messages)
    tools = [
        t
        for t in request.tools
        if allowed_tool(getattr(t, "name", ""), active) and not (one_widget_done and getattr(t, "name", "").startswith("show_"))
    ]
    return request.override(messages=[*request.messages, HumanMessage(f"<canvas_state>\n{text}\n</canvas_state>")], tools=tools)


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
