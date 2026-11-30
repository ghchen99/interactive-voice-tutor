"""Code widget: CodeMirror editor with a Pyodide terminal in the browser."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from agent.checkers import Verdict
from agent.widgets.base import (
    Built,
    CanvasItem,
    Contract,
    Widget,
    WidgetArgs,
    require_unique,
)


def _truncate(text: str, limit: int = 1500) -> str:
    return text if len(text) <= limit else text[:limit] + "\n...[truncated]"


class CodeTest(Contract):
    name: str = Field(description="Short test name shown to the student.")
    code: str = Field(description="Python assertion(s) run after the student's code, e.g. 'assert add(2, 3) == 5'.")


class CodeArgs(WidgetArgs):
    instructions: str
    starter_code: str = ""
    tests: list[CodeTest] = Field(default_factory=list, max_length=8, description="Assertions that report which parts pass.")


class CodeProps(Contract):
    language: Literal["python"]
    instructions: str
    starter_code: str
    tests: list[CodeTest]


class TestResult(Contract):
    name: str
    passed: bool
    message: str | None = None


class CodeResponse(Contract):
    code: str | None = None
    stdout: str | None = None
    stderr: str | None = None
    tests: list[TestResult] | None = None


class Code(Widget):
    name = "code"
    description = "Open a Python editor with a terminal; the student's code runs in their browser and tests report which pass."
    args = CodeArgs
    props = CodeProps
    response = CodeResponse
    pack = "coding"

    def build(self, args: CodeArgs, item_id: str) -> Built:
        require_unique([t.name for t in args.tests], "test name")
        props = CodeProps(language="python", instructions=args.instructions, starter_code=args.starter_code, tests=args.tests)
        return Built(props, args.instructions, {}, "code")

    def fallback_text(self, args: CodeArgs) -> str:
        return args.instructions

    def verdicts(self, item: CanvasItem, response: CodeResponse | None) -> dict[str, Verdict]:
        if not response or not response.tests:
            return {}
        failed = [t.name for t in response.tests if not t.passed]
        return {"code": Verdict("incorrect", "failing: " + ", ".join(failed)) if failed else Verdict("correct", "all tests pass")}

    def summarize(self, item: CanvasItem, response: CodeResponse | None) -> list[str]:
        code = response.code if response and response.code is not None else item["props"]["starter_code"]
        lines = ["Student code:\n" + _truncate(code or "(empty)")]
        if response and (response.stdout is not None or response.stderr is not None):
            lines.append("Last run stdout:\n" + _truncate(response.stdout or ""))
            if response.stderr:
                lines.append("Last run error:\n" + _truncate(response.stderr))
            for test in response.tests or []:
                lines.append(f"test {test.name}: {'passed' if test.passed else 'failed ' + (test.message or '')}")
        else:
            lines.append("(not run yet)")
        return lines
