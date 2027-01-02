#!/usr/bin/env python3
"""Publish composite-action outputs, a job summary, and one concise failure annotation.

Runs whatever the check exited with, so the evidence survives a failing gate. It reads the
result the check already wrote and never recomputes a grade: this script's only job is to say
out loud what the artifact says.

Two things it must not do, both of which are the reason it is a script and not three lines of
shell. It must not print ``F`` for an endpoint nobody reached, because ``not observed`` and
``F`` are different values in this project and squashing them back together in the summary
would undo the split. And it must not describe a failing gate as non-compliance, a ranking, or
a quality judgment: it reports the letter measured, the threshold the caller chose, and the
disclaimer the artifact carries.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

NOT_OBSERVED = "not observed"


def _escape_command(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _cards(artifact: dict[str, Any]) -> list[dict[str, Any]]:
    raw = artifact.get("scorecards") or []
    return [c for c in raw if isinstance(c, dict)]


def _card(artifact: dict[str, Any]) -> dict[str, Any]:
    cards = _cards(artifact)
    return cards[0] if cards else {}


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _app_to_server_lines(artifact: dict[str, Any], card: dict[str, Any]) -> list[str]:
    """The declared app-to-server block, when the check recorded one, rendered as written.

    Nothing is recomputed: each row is the question, the answer's words and the detail the
    artifact carries. An artifact without the block renders nothing here.
    """
    blocks = artifact.get("app_to_server")
    block = blocks.get(str(card.get("endpoint_id", ""))) if isinstance(blocks, dict) else None
    rows = block.get("answers") if isinstance(block, dict) else None
    if not isinstance(rows, list) or not rows:
        return []
    lines = [
        "**Declared app-to-server access** (observed, not graded)",
        "",
        "| Question | Answer |",
        "| --- | --- |",
    ]
    for row in rows:
        if isinstance(row, dict):
            answer = row.get("answer_text", row.get("answer", ""))
            lines.append(
                f"| {_cell(row.get('asks', ''))} | {_cell(answer)}: {_cell(row.get('detail', ''))} |"
            )
    lines.append("")
    return lines


def _diff_lines(diff_doc: dict[str, Any] | None) -> list[str]:
    if not diff_doc:
        return []
    changes = diff_doc.get("changes") or []
    regressions = [c for c in changes if isinstance(c, dict) and c.get("regression")]
    lines = [
        f"**Baseline diff:** {len(changes)} change(s) ({len(regressions)} regression(s)).",
        "",
    ]
    if changes:
        lines.extend(["| Subject | Change | Regression |", "| --- | --- | --- |"])
        for ch in changes:
            if not isinstance(ch, dict):
                continue
            mark = "yes" if ch.get("regression") else "no"
            lines.append(
                f"| {_cell(ch.get('subject', ''))} | {_cell(ch.get('detail', ''))} | {mark} |"
            )
        lines.append("")
    for note in diff_doc.get("notes") or []:
        lines.append(f"- {note}")
    if diff_doc.get("notes"):
        lines.append("")
    return lines


def _single_endpoint_section(
    artifact: dict[str, Any], card: dict[str, Any], passed: bool
) -> list[str]:
    grade = str(card.get("grade", ""))
    name = str(card.get("name") or "the endpoint")
    state = "passed" if passed else "did not pass"
    headline = (
        f"**{name}: not observed on this run. Gate {state}.**"
        if grade == NOT_OBSERVED
        else f"**{name}: grade {grade or '—'}. Gate {state}.**"
    )
    lines = [
        headline,
        "",
        f"Measured {artifact.get('generated_at', 'at an unrecorded time')} "
        f"from one vantage: {artifact.get('vantage', 'unspecified')}.",
        "",
    ]
    dimensions = card.get("dimensions") or []
    if isinstance(dimensions, list) and dimensions:
        lines.extend(["| Dimension | Score |", "| --- | --- |"])
        for dimension in dimensions:
            if not isinstance(dimension, dict):
                continue
            score = dimension.get("score")
            shown = "not observed on this run" if score is None else f"{score} / 100"
            lines.append(f"| {dimension.get('title', '')} | {shown} |")
        lines.append("")
    lines.extend(_app_to_server_lines(artifact, card))
    return lines


def _multi_endpoint_section(
    artifact: dict[str, Any], cards: list[dict[str, Any]], passed: bool
) -> list[str]:
    state = "passed" if passed else "did not pass"
    observed = sum(1 for c in cards if str(c.get("grade", "")) != NOT_OBSERVED)
    unobserved = len(cards) - observed
    lines = [
        f"**{len(cards)} endpoints checked ({observed} observed, {unobserved} not observed). "
        f"Gate {state}.**",
        "",
        f"Measured {artifact.get('generated_at', 'at an unrecorded time')} "
        f"from one vantage: {artifact.get('vantage', 'unspecified')}.",
        "",
        "| Endpoint | Category | Grade | Reached |",
        "| --- | --- | --- | --- |",
    ]
    for card in cards:
        grade = str(card.get("grade", ""))
        shown_grade = "not observed on this run" if grade == NOT_OBSERVED else (grade or "—")
        reached = "yes" if card.get("reachable") else "no"
        lines.append(
            f"| {_cell(card.get('name', card.get('endpoint_id', '')))} "
            f"| {_cell(card.get('kind', ''))} | {shown_grade} | {reached} |"
        )
    lines.append("")
    return lines


def build_summary(
    artifact: dict[str, Any], passed: bool, diff_doc: dict[str, Any] | None = None
) -> str:
    """A plain-language job summary grounded entirely in the written result."""
    cards = _cards(artifact)
    lines = ["## FHIR endpoint check", ""]
    if len(cards) > 1:
        lines.extend(_multi_endpoint_section(artifact, cards, passed))
    else:
        lines.extend(_single_endpoint_section(artifact, _card(artifact), passed))
    lines.extend(_diff_lines(diff_doc))
    disclaimer = artifact.get("disclaimer")
    if isinstance(disclaimer, str) and disclaimer:
        lines.extend([disclaimer, ""])
    lines.extend(
        [
            "The complete machine-readable result is at the action's `result-json` output.",
            "",
        ]
    )
    return "\n".join(lines)


def _append(path_var: str, content: str) -> None:
    path = os.environ.get(path_var)
    if path:
        with Path(path).open("a", encoding="utf-8") as handle:
            handle.write(content)


def _regression_count(diff_doc: dict[str, Any] | None) -> int | None:
    if not diff_doc:
        return None
    changes = diff_doc.get("changes") or []
    return sum(1 for c in changes if isinstance(c, dict) and c.get("regression"))


def failure_message(
    artifact: dict[str, Any], min_grade: str, diff_doc: dict[str, Any] | None = None
) -> str:
    """One sentence naming what was measured and what the caller asked for."""
    if not artifact:
        return (
            "The FHIR endpoint could not be checked; read the action log for the input or "
            "retrieval error."
        )
    regs = _regression_count(diff_doc)
    if regs:
        return (
            f"Detected {regs} spec-cited regression(s) compared with the baseline artifact. "
            "See the job summary for the exact removed or regressed items."
        )
    cards = _cards(artifact)
    if len(cards) > 1:
        unobserved = sum(1 for c in cards if str(c.get("grade", "")) == NOT_OBSERVED)
        requirement = f" Requested minimum: {min_grade}." if min_grade else ""
        return (
            f"One or more of the {len(cards)} checked endpoints did not meet their threshold "
            f"({unobserved} not observed on this run).{requirement}"
        )
    grade = str(_card(artifact).get("grade", ""))
    requirement = f" Requested minimum: {min_grade}." if min_grade else ""
    if grade == NOT_OBSERVED:
        return (
            "The endpoint's public documents were not retrieved on this run, so the requested "
            "minimum grade could not be evaluated. This is not a grade and not a finding about "
            f"what the endpoint publishes.{requirement}"
        )
    return f"Measured grade {grade} on this run.{requirement}"


def _read_json(path_str: str) -> dict[str, Any] | None:
    if not path_str:
        return None
    try:
        raw = json.loads(Path(path_str).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True)
    parser.add_argument("--gate-rc", required=True, type=int)
    parser.add_argument("--min-grade", default="")
    parser.add_argument("--write-summary", default="true")
    parser.add_argument("--sarif", default="")
    parser.add_argument("--junit", default="")
    parser.add_argument("--diff-json", default="")
    args = parser.parse_args()

    result_path = Path(args.json)
    artifact = _read_json(args.json) or {}
    diff_doc = _read_json(args.diff_json)
    passed = args.gate_rc == 0 and bool(artifact)
    card = _card(artifact)
    grade = str(card.get("grade", ""))
    regs = _regression_count(diff_doc)
    _append(
        "GITHUB_OUTPUT",
        "\n".join(
            [
                f"grade={grade}",
                f"reachable={str(bool(card.get('reachable'))).lower()}",
                f"observed={str(bool(grade) and grade != NOT_OBSERVED).lower()}",
                f"passed={str(passed).lower()}",
                f"result-json={result_path}",
                f"sarif-file={args.sarif}",
                f"junit-file={args.junit}",
                f"regressions={'' if regs is None else regs}",
                "",
            ]
        ),
    )
    if artifact and args.write_summary.casefold() == "true":
        _append("GITHUB_STEP_SUMMARY", build_summary(artifact, passed, diff_doc))
    if not passed:
        message = failure_message(artifact, args.min_grade, diff_doc)
        print(f"::error title=FHIR endpoint check::{_escape_command(message)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
