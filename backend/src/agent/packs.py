"""Domain packs: optional guidance and tools loaded only for the current topic.

The base prompt and universal widgets teach any topic. A pack adds depth for a
domain: teaching tips, which widgets suit it and any tools that only make sense
there (the code editor). Packs are data, so adding one needs no other code.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Pack:
    description: str
    guidance: str
    tools: tuple[str, ...] = ()


PACKS: dict[str, Pack] = {
    "maths": Pack(
        "algebra, number, geometry, calculus, statistics",
        "Use show_working with `equation` set so each student step is checked for equivalence. Use the "
        "function_graph diagram for functions, gradients and intersections, chart for statistics, and "
        "questions with the numeric or algebra checker for quick checks.",
    ),
    "sciences": Pack(
        "physics, chemistry, biology, earth science",
        "Use the free_body diagram for forces (hide forces the student should identify), then show_working for "
        "the equations. Use table for practical results with blank cells and answers, concept_map for processes, "
        "cycles and food webs, and chart for experimental data.",
    ),
    "coding": Pack(
        "programming, algorithms, data structures",
        "Use show_code with starter code and tests; you see the code, output and test results. Use order for "
        "algorithm steps, concept_map for control flow or data structures, and table to trace variables.",
        tools=("show_code",),
    ),
    "machine_learning": Pack(
        "neural networks, models, training, data",
        "Use the neural_network diagram for architectures (hide layer labels to quiz), chart for loss curves and "
        "accuracy, concept_map for pipelines, show_working for gradients by hand, and load the coding pack for "
        "hands-on code.",
    ),
    "history": Pack(
        "history, politics, civilisations, biographies",
        "Use timeline in explore mode to set the scene and in order mode to test chronology, concept_map for "
        "causes and consequences, match for people and achievements, and free_response with a rubric for "
        "'why' and 'how far' questions. Be careful with dates and say when historians disagree.",
    ),
    "music": Pack(
        "music theory, instruments, composition, music history",
        "Use table for scales, intervals and chord spellings (blank cells to fill), categorise for chord "
        "qualities or instrument families, order for building scales, match for terms, and timeline for musical "
        "periods. Spell notes plainly, e.g. 'C, E, G'.",
    ),
    "markets": Pack(
        "trading, investing, economics, personal finance",
        "Use chart with illustrative data for prices, returns and indicators, saying it is illustrative. Use "
        "show_working for returns, position sizing and risk calculations, table for scenarios, concept_map for "
        "cause and effect. Teach concepts; never give personal financial advice.",
    ),
    "nature": Pack(
        "animals, plants, ecosystems, geography",
        "Use concept_map for food webs and life cycles, categorise for classification, chart for populations, "
        "match for species and habitats, and order for life stages.",
    ),
    "languages": Pack(
        "vocabulary, grammar, writing",
        "Use match for vocabulary, order for word order, categorise for grammar groups, questions with alternatives "
        "separated by '|', and free_response with a rubric for writing.",
    ),
}

PACK_TOOLS = {tool: name for name, pack in PACKS.items() for tool in pack.tools}


def pack_menu() -> str:
    return "\n".join(f"- {name}: {pack.description}" for name, pack in PACKS.items())


def pack_guidance(active: list[str]) -> str:
    return "\n".join(f"[{name}] {PACKS[name].guidance}" for name in active if name in PACKS)


def allowed_tool(tool_name: str, active: list[str]) -> bool:
    pack = PACK_TOOLS.get(tool_name)
    return pack is None or pack in active
