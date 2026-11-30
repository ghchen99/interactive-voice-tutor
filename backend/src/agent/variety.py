"""Variety tracking so the tutor does not repeat the same kind of activity or scenario."""

from __future__ import annotations

import random
from typing import Any

Activity = dict[str, Any]

MAX_ACTIVITIES = 12

# Representations a lesson can rotate through; each maps to a widget the model can call.
REPRESENTATIONS = {
    "explain": "card",
    "worked steps": "working",
    "free response": "free_response",
    "questions": "questions",
    "table": "table",
    "order": "order",
    "categorise": "categorise",
    "match": "match",
    "timeline": "timeline",
    "concept map": "concept_map",
    "chart": "chart",
    "diagram": "diagram",
}

SCENARIO_SEEDS = [
    "a documentary film crew",
    "a market stall on a busy morning",
    "a space mission control room",
    "a detective solving a mystery",
    "a sports coach planning a season",
    "a chef running a kitchen",
    "a museum curator building an exhibit",
    "a game designer balancing a level",
    "a journalist checking a story",
    "an explorer keeping a field notebook",
    "a startup pitching to investors",
    "a ranger in a national park",
    "a musician preparing a gig",
    "a city planner redesigning a street",
]


def append_activities(left: list[Activity] | None, right: list[Activity] | None) -> list[Activity]:
    """State reducer: append new activities and keep only the most recent ones."""
    return [*(left or []), *(right or [])][-MAX_ACTIVITIES:]


def variety_note(activities: list[Activity]) -> str:
    """A short nudge towards an unused representation and a fresh scenario."""
    if not activities:
        return ""
    recent = activities[-6:]
    used = [a["representation"].split(":")[0] for a in recent]
    unused = [name for name in REPRESENTATIONS if name not in used]
    rng = random.Random(len(activities))
    suggestions = rng.sample(unused, k=min(3, len(unused))) if unused else []
    lines = ["Recent activities: " + "; ".join(f"{a['representation']} on {a['topic'] or a['title']}" for a in recent)]
    if suggestions:
        lines.append("For the next activity prefer a different representation, e.g. " + ", ".join(suggestions) + ".")
    lines.append(f"If you need a fresh scenario, consider framing it around {rng.choice(SCENARIO_SEEDS)}.")
    return "\n".join(lines)
