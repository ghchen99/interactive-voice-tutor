"""Write the widget contract JSON Schema used to generate the frontend types.

Run from backend/:  uv run python scripts/export_contracts.py
Then from frontend/: npm run contracts
"""

from __future__ import annotations

import json
from pathlib import Path

from agent.widgets import contract_schema

OUTPUT = Path(__file__).resolve().parents[2] / "contracts" / "widgets.schema.json"


def render() -> str:
    return json.dumps(contract_schema(), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(render(), encoding="utf-8")
    print(f"Wrote {OUTPUT}")
