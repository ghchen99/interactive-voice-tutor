"""Text-first widgets that work for any topic: explainers, working, open answers, quizzes and tables."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from agent.checkers import CheckerName, Verdict, check, check_steps, parse_math
from agent.widgets.base import (
    Built,
    CanvasItem,
    Contract,
    Widget,
    WidgetArgs,
    WidgetError,
    require_unique,
    verdict_lines,
)


def _truncate(text: str, limit: int = 1500) -> str:
    return text if len(text) <= limit else text[:limit] + "\n...[truncated]"


class CardArgs(WidgetArgs):
    body: str = Field(
        description="A short explanation (under 120 words). Separate paragraphs with a blank line, start bullet lines "
        "with '- ', use **bold** for key terms and LaTeX inside $...$."
    )
    key_points: list[str] = Field(default_factory=list, max_length=6, description="Optional takeaways shown as chips.")


class CardProps(Contract):
    body: str
    key_points: list[str] = Field(default_factory=list)


class Card(Widget):
    name = "card"
    description = (
        "Show a short explainer card with key points. Use it to introduce or recap an idea on any topic, "
        "then follow up with an interactive widget."
    )
    args = CardArgs
    props = CardProps
    interactive = False

    def build(self, args: CardArgs, item_id: str) -> Built:
        if len(args.body) > 1500:
            raise WidgetError("The card body is too long; keep it under 120 words and put detail in later widgets.")
        return Built(CardProps(body=args.body, key_points=args.key_points), _truncate(args.body, 200), representation="explain")


class WorkingArgs(WidgetArgs):
    prompt: str = Field(description="The task. May use LaTeX inside $...$.")
    equation: str | None = Field(
        default=None,
        description="Optional starting equation or expression in plain maths, e.g. '3x + 5 = 20'. When given, every "
        "student line is checked for algebraic equivalence with the previous step.",
    )


class WorkingProps(Contract):
    prompt: str


class WorkingResponse(Contract):
    lines: list[str] = Field(default_factory=list)


def _student_lines(response: WorkingResponse | None) -> list[str]:
    return [line for line in (response.lines if response else []) if line.strip()]


class Working(Widget):
    name = "working"
    description = (
        "Open a step-by-step working canvas where the student writes one line per step: algebra, calculations, "
        "or a short chain of reasoning on any topic."
    )
    args = WorkingArgs
    props = WorkingProps
    response = WorkingResponse

    def build(self, args: WorkingArgs, item_id: str) -> Built:
        key = {}
        if args.equation:
            try:
                parse_math(args.equation)
            except ValueError as exc:
                raise WidgetError(f"equation: {exc}. Use plain maths such as '3x + 5 = 20', or omit it.") from exc
            key["equation"] = args.equation
        return Built(WorkingProps(prompt=args.prompt), args.prompt, key, "worked steps")

    def verdicts(self, item: CanvasItem, response: WorkingResponse | None) -> dict[str, Verdict]:
        equation = (item.get("answer_key") or {}).get("equation")
        lines = _student_lines(response)
        if not equation or not lines:
            return {}
        return {f"line-{n}": verdict for n, verdict in enumerate(check_steps(equation, lines), start=1)}

    def summarize(self, item: CanvasItem, response: WorkingResponse | None) -> list[str]:
        lines = _student_lines(response)
        if not lines:
            return ["(no working yet)"]
        verdicts = self.verdicts(item, response)
        return [
            f"line-{n}: {text}" + (f" -> {verdicts[f'line-{n}'].text()}" if f"line-{n}" in verdicts else "")
            for n, text in enumerate(lines, start=1)
        ]


class FreeResponseArgs(WidgetArgs):
    prompt: str = Field(description="An open question, e.g. 'Why did the Tang dynasty decline?'.")
    rubric: list[str] = Field(
        default_factory=list, max_length=6, description="Hidden criteria a good answer meets; used to judge the answer."
    )


class FreeResponseProps(Contract):
    prompt: str


class FreeResponseResponse(Contract):
    text: str = ""


class FreeResponse(Widget):
    name = "free_response"
    description = "Ask an open question the student answers in their own words. Add a hidden rubric so you can judge it fairly."
    args = FreeResponseArgs
    props = FreeResponseProps
    response = FreeResponseResponse

    def build(self, args: FreeResponseArgs, item_id: str) -> Built:
        return Built(FreeResponseProps(prompt=args.prompt), args.prompt, {"rubric": args.rubric}, "free response")

    def summarize(self, item: CanvasItem, response: FreeResponseResponse | None) -> list[str]:
        text = response.text.strip() if response else ""
        lines = [f"Student answer: {_truncate(text, 1200)}" if text else "(no answer yet)"]
        rubric = (item.get("answer_key") or {}).get("rubric") or []
        if rubric and text:
            lines.append("Rubric (advisory, judge it yourself): " + "; ".join(rubric))
        return lines


class QuestionArgs(Contract):
    id: str = Field(description="Short id such as 'q1'.")
    prompt: str
    options: list[str] = Field(default_factory=list, description="Multiple-choice options; leave empty for a typed answer.")
    answer: str = Field(description="Expected answer, never shown to the student. Use '|' to separate accepted alternatives.")
    checker: CheckerName = Field(
        default="exact",
        description="How to check typed answers: exact (text), numeric (within 1%), algebra (equivalent maths), "
        "open (you judge it).",
    )


class QuestionProps(Contract):
    id: str
    prompt: str
    options: list[str] = Field(default_factory=list)


class QuestionsArgs(WidgetArgs):
    questions: list[QuestionArgs] = Field(min_length=1, max_length=8)


class QuestionsProps(Contract):
    questions: list[QuestionProps]


class QuestionsResponse(Contract):
    answers: dict[str, str] = Field(default_factory=dict)


class Questions(Widget):
    name = "questions"
    description = "Show multiple-choice or short-answer questions on any topic. Answers are checked automatically."
    args = QuestionsArgs
    props = QuestionsProps
    response = QuestionsResponse

    def build(self, args: QuestionsArgs, item_id: str) -> Built:
        require_unique([q.id for q in args.questions], "question id")
        for q in args.questions:
            if q.options:
                require_unique(q.options, f"option in {q.id}")
                if check("exact", q.answer.split("|")[0], "|".join(q.options)).status != "correct":
                    raise WidgetError(f"{q.id}: the answer '{q.answer}' must be one of its options.")
            elif q.checker in {"numeric", "algebra"} and check(q.checker, q.answer, q.answer).status != "correct":
                raise WidgetError(f"{q.id}: the answer '{q.answer}' cannot be read by the {q.checker} checker.")
        props = QuestionsProps(questions=[QuestionProps(id=q.id, prompt=q.prompt, options=q.options) for q in args.questions])
        key = {q.id: {"answer": q.answer, "checker": "exact" if q.options else q.checker} for q in args.questions}
        return Built(props, "; ".join(q.prompt for q in args.questions), key, "questions")

    def verdicts(self, item: CanvasItem, response: QuestionsResponse | None) -> dict[str, Verdict]:
        answers = response.answers if response else {}
        key = item.get("answer_key") or {}
        return {qid: check(spec["checker"], answers.get(qid, ""), spec["answer"]) for qid, spec in key.items()}

    def summarize(self, item: CanvasItem, response: QuestionsResponse | None) -> list[str]:
        answers = response.answers if response else {}
        key = item.get("answer_key") or {}
        prompts = {q["id"]: q["prompt"] for q in item["props"]["questions"]}
        verdicts = self.verdicts(item, response)
        return [
            f"{qid}: {prompts.get(qid, '')} -> {verdicts[qid].text()}, student '{answers.get(qid, '')}', "
            f"expected '{key[qid]['answer']}'"
            for qid in key
        ]


class TableArgs(WidgetArgs):
    columns: list[str] = Field(min_length=1, max_length=8)
    rows: list[list[str]] = Field(min_length=1, max_length=20, description="Use an empty string for cells the student fills in.")
    answers: dict[str, str] = Field(
        default_factory=dict, description="Optional expected values for blank cells keyed 'r<row>c<col>' (0-based)."
    )
    checker: Literal["exact", "numeric", "open"] = "exact"


class TableProps(Contract):
    columns: list[str]
    rows: list[list[str]]


class TableResponse(Contract):
    cells: dict[str, str] = Field(default_factory=dict)


class Table(Widget):
    name = "table"
    description = "Create a comparison, results or data table. Leave cells blank for the student to fill in."
    args = TableArgs
    props = TableProps
    response = TableResponse

    def build(self, args: TableArgs, item_id: str) -> Built:
        blanks = set()
        for r, row in enumerate(args.rows):
            if len(row) != len(args.columns):
                raise WidgetError(f"Row {r} has {len(row)} cells but there are {len(args.columns)} columns.")
            blanks |= {f"r{r}c{c}" for c, cell in enumerate(row) if not cell.strip()}
        if unknown := set(args.answers) - blanks:
            raise WidgetError(f"answers refer to cells that are not blank: {', '.join(sorted(unknown))}.")
        key = {"cells": args.answers, "checker": args.checker} if args.answers else {}
        return Built(TableProps(columns=args.columns, rows=args.rows), "Columns: " + " | ".join(args.columns), key, "table")

    def verdicts(self, item: CanvasItem, response: TableResponse | None) -> dict[str, Verdict]:
        key = item.get("answer_key") or {}
        cells = response.cells if response else {}
        return {target: check(key["checker"], cells.get(target, ""), expected) for target, expected in key.get("cells", {}).items()}

    def summarize(self, item: CanvasItem, response: TableResponse | None) -> list[str]:
        cells = response.cells if response else {}
        lines = []
        for r, row in enumerate(item["props"]["rows"]):
            shown = [cell or f"[r{r}c{c}: {cells.get(f'r{r}c{c}', '') or 'blank'}]" for c, cell in enumerate(row)]
            lines.append(f"r{r}: " + " | ".join(shown))
        key = item.get("answer_key") or {}
        return lines + verdict_lines(self.verdicts(item, response), cells, key.get("cells", {}))
