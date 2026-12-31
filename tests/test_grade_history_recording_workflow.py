"""The workflow that would record grade history is present, off by default, and contained.

ADR 0008 was accepted with the recording left off, because `pages.yml` needed three changes the
ADR names: restore `grade-history.json` from the `capability-history` branch, pass
`--grade-history` to the publishing run only, and persist the file in the same commit. They are
built behind one switch, and this file holds the switch to what it claims.

What is asserted is parsed out of the workflow, not restated here, and each assertion has a
negative control that sabotages a copy of the real workflow text and asserts the sabotage
*applied* before asserting the check fails. A control whose edit silently matched nothing would
read as a pass.

The persist step is also executed, against a local bare repository standing in for `origin`,
because what it must not do (drop an existing record when recording is off) is behaviour and not
text.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from fhir_scorecard import grade_history as gh
from fhir_scorecard.grading import NOT_OBSERVED, Scorecard
from fhir_scorecard.published import LETTERS, NOT_OBSERVED_LITERAL

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / ".github" / "workflows" / "pages.yml"

SWITCH = "RECORD_GRADE_HISTORY"
VARIABLE = "GRADE_HISTORY_RECORDING"
INPUT = "record_grade_history"
HISTORY_PATH = "data/grade-history.json"
GATE_IF = "env.RECORD_GRADE_HISTORY == 'true'"
SHELL_GATE = 'if [ "$RECORD_GRADE_HISTORY" = "true" ]; then'
#: Every spelling of the file this workflow may name: the working-tree path, and the root of the
#: `capability-history` branch (bare, or behind a `FETCH_HEAD:` revision).
ALLOWED_PATHS = {"data/grade-history.json", "grade-history.json", "FETCH_HEAD:grade-history.json"}


# --- reading the workflow ---------------------------------------------------------------------


def _doc(text: str) -> dict[Any, Any]:
    document = yaml.safe_load(text)
    assert isinstance(document, dict)
    return document


def _on(document: dict[Any, Any]) -> dict[str, Any]:
    # YAML 1.1 reads the bare key `on` as the boolean True.
    section = document.get("on", document.get(True))
    assert isinstance(section, dict), "pages.yml has no `on:` mapping"
    return section


def _steps(document: dict[Any, Any], job: str) -> list[dict[str, Any]]:
    steps = document["jobs"][job]["steps"]
    assert isinstance(steps, list) and steps
    return steps


def _step(document: dict[Any, Any], job: str, prefix: str) -> dict[str, Any]:
    found = [s for s in _steps(document, job) if str(s.get("name", "")).startswith(prefix)]
    assert len(found) == 1, (
        f"expected exactly one step named {prefix!r} in {job}, found {len(found)}"
    )
    return found[0]


def _evaluate(expression: str, variable: str | None, dispatched: bool | None) -> str:
    """Evaluate the switch the way Actions does for `(A && B) && 'true' || 'false'`.

    Only the three names the expression is allowed to read are bound, so a sabotage that makes it
    read something else raises instead of evaluating. `dispatched` is None on a scheduled run,
    where `inputs` is empty.
    """
    body = expression.strip()
    assert body.startswith("${{") and body.endswith("}}"), "the switch is not one expression"
    body = body[3:-2].strip()
    body = body.replace("&&", " and ").replace("||", " or ").replace("false)", "False)")
    body = re.sub(r"!=\s*false\b", "!= False", body)
    body = re.sub(r"==\s*true\b", "== True", body)
    body = body.replace(f"vars.{VARIABLE}", "VAR").replace(f"inputs.{INPUT}", "INP")
    return str(eval(body, {"__builtins__": {}}, {"VAR": variable, "INP": dispatched}))  # noqa: S307


def problems(text: str) -> list[str]:  # noqa: C901 - one flat list of independent checks
    """Everything wrong with the recording change in this workflow text. Empty means sound."""
    found: list[str] = []
    document = _doc(text)

    inputs = _on(document).get("workflow_dispatch", {}).get("inputs", {})
    dispatch_input = inputs.get(INPUT)
    if not isinstance(dispatch_input, dict):
        found.append(f"no workflow_dispatch input {INPUT}")
    elif dispatch_input.get("type") != "boolean" or dispatch_input.get("default") is not True:
        found.append(f"{INPUT} is not a boolean that defaults to true")

    grade = document["jobs"]["grade"]
    expression = str(grade.get("env", {}).get(SWITCH, ""))
    if not expression:
        found.append(f"the grade job does not define {SWITCH}")
    else:
        try:
            on = [
                (None, None), (None, True), ("", None), ("true", None), ("true", True),
                ("1", None), ("yes", True),
            ]  # fmt: skip
            off = [
                ("false", None),
                ("false", True),
                ("false", False),
                (None, False),
                ("true", False),
            ]
            wrong_off = [c for c in off if _evaluate(expression, *c) != "false"]
            wrong_on = [c for c in on if _evaluate(expression, *c) != "true"]
        except (NameError, SyntaxError, AssertionError, TypeError) as exc:
            found.append(f"the switch is not the expected expression: {exc}")
        else:
            if wrong_off:
                found.append(f"the switch is on where it must be off: {wrong_off}")
            if wrong_on:
                found.append(f"the switch is off where it must be on: {wrong_on}")

    restore = [
        s
        for s in _steps(document, "grade")
        if "grade history from its own branch" in str(s.get("name"))
    ]
    if len(restore) != 1:
        found.append("the grade job does not have exactly one grade-history restore step")
    elif restore[0].get("if") != GATE_IF:
        found.append(f"the restore step is not gated by `{GATE_IF}`")

    persist = [s for s in _steps(document, "grade") if "Persist drift" in str(s.get("name"))]
    if len(persist) != 1:
        found.append("the grade job does not have exactly one persist step")
    elif SHELL_GATE not in persist[0]["run"]:
        found.append("the persist step does not test the switch before writing the record")

    publish = [s for s in _steps(document, "grade") if "Grade and reconcile" in str(s.get("name"))]
    if len(publish) != 1:
        found.append("the grade job does not have exactly one publishing step")
    else:
        lines = publish[0]["run"].splitlines()
        flagged = [
            i
            for i, line in enumerate(lines)
            if "--grade-history" in line and not line.lstrip().startswith("#")
        ]
        if len(flagged) != 1:
            found.append(f"--grade-history appears {len(flagged)} times in the publishing step")
        elif lines[flagged[0] - 1].strip() != SHELL_GATE:
            found.append("--grade-history is not directly under the switch test")
        elif lines[flagged[0]].strip() != f"recording=(--grade-history {HISTORY_PATH})":
            found.append("--grade-history does not name data/grade-history.json")
        if sum(line.strip() == '"${recording[@]}" \\' for line in lines) != 2:
            found.append("both publishing branches must pass the switch's flag, and no others")

    for name, body in document["jobs"].items():
        for step in body.get("steps", []):
            run = str(step.get("run", ""))
            if "--grade-history" in run and not (
                name == "grade" and "Grade and reconcile" in str(step.get("name"))
            ):
                found.append(f"--grade-history is passed outside the publishing step ({name})")

    for token in re.findall(
        r"[^\s\"'=(]*grade-history\.json",
        text.replace("\\t", " "),  # printf's tab escape is a separator, not part of a path
    ):
        if token not in ALLOWED_PATHS:
            found.append(f"path {token!r} is not one of {sorted(ALLOWED_PATHS)}")

    grade_text = yaml.safe_dump(grade)
    if re.search(r"secrets\.|github\.token|GITHUB_TOKEN|GH_TOKEN", grade_text):
        found.append("the grade job references a secret or token expression")
    if "${{ vars." in "".join(str(s.get("run", "")) for s in grade["steps"]):
        found.append("a run block interpolates a variable instead of reading an env var")
    return found


@pytest.fixture(scope="module")
def workflow() -> str:
    return PAGES.read_text(encoding="utf-8")


# --- the shipped workflow ---------------------------------------------------------------------


def test_the_shipped_workflow_is_sound(workflow: str) -> None:
    assert problems(workflow) == []


def test_recording_is_on_by_default_and_kill_switches_turn_it_off(workflow: str) -> None:
    expression = str(_doc(workflow)["jobs"]["grade"]["env"][SWITCH])
    assert _evaluate(expression, None, None) == "true", "a scheduled run with no variable records"
    assert _evaluate(expression, None, True) == "true"
    assert _evaluate(expression, "true", None) == "true"
    assert _evaluate(expression, "false", None) == "false", "repository variable kill-switch works"
    assert _evaluate(expression, None, False) == "false", "manual dispatch unticked box works"


def test_the_probe_job_never_sees_the_switch_or_the_flag(workflow: str) -> None:
    probe = yaml.safe_dump(_doc(workflow)["jobs"]["probe"])
    assert "grade-history" not in probe and SWITCH not in probe and VARIABLE not in probe


def test_the_restore_step_runs_before_grading_and_reads_through_the_modules_loader(
    workflow: str,
) -> None:
    document = _doc(workflow)
    names = [str(s.get("name")) for s in _steps(document, "grade")]
    restore = next(i for i, n in enumerate(names) if "grade history from its own branch" in n)
    grade = next(i for i, n in enumerate(names) if n.startswith("Grade and reconcile"))
    persist = next(i for i, n in enumerate(names) if n.startswith("Persist drift"))
    assert restore < grade < persist
    run = _step(document, "grade", "Restore grade history")["run"]
    assert "fhir_scorecard.grade_history import load" in run, (
        "an unreadable record must stop the run"
    )
    assert "first grade-history run" in run


def test_the_scan_reads_the_workflow_and_the_documented_variable_is_the_real_one(
    workflow: str,
) -> None:
    assert workflow.count(VARIABLE) >= 2 and workflow.count(INPUT) >= 2
    doc = (ROOT / "docs" / "grade-history-recording.md").read_text(encoding="utf-8")
    assert VARIABLE in doc and INPUT in doc and HISTORY_PATH in doc


# --- negative controls: each sabotage must apply, and the check must then fail ----------------


def _sabotage(text: str, old: str, new: str, count: int | None = None) -> str:
    assert old in text, f"sabotage did not apply: {old!r} is not in the workflow"
    if count is not None:
        assert text.count(old) == count
    broken = text.replace(old, new)
    assert broken != text, "sabotage left the text unchanged"
    return broken


def test_control_gate_removed(workflow: str) -> None:
    ungated = _sabotage(workflow, f"        if: {GATE_IF}\n", "", 1)
    ungated = _sabotage(ungated, SHELL_GATE, "if true; then")
    found = problems(ungated)
    assert any("restore step is not gated" in p for p in found), found
    assert any("not directly under the switch test" in p for p in found), found
    assert any("persist step does not test the switch" in p for p in found), found


def test_control_kill_switch_broken(workflow: str) -> None:
    expression = str(_doc(workflow)["jobs"]["grade"]["env"][SWITCH])
    always = _sabotage(workflow, expression, "'true'", 1)
    assert any("on where it must be off" in p or "not the expected" in p for p in problems(always))
    default_off = _sabotage(workflow, "        default: true\n", "        default: false\n", 1)
    assert any("defaults to true" in p for p in problems(default_off))
    inverted = _sabotage(workflow, "&& 'true' || 'false'", "&& 'false' || 'true'", 1)
    assert any("off where it must be on" in p for p in problems(inverted))


def test_control_flag_leaks_to_the_probe_job(workflow: str) -> None:
    leaked = _sabotage(
        workflow,
        "          --probes-out probes-${{ matrix.os }}.json\n",
        "          --probes-out probes-${{ matrix.os }}.json\n          --grade-history data/grade-history.json\n",
        1,
    )
    assert any("outside the publishing step (probe)" in p for p in problems(leaked)), problems(
        leaked
    )


def test_control_path_escape(workflow: str) -> None:
    escaped = _sabotage(workflow, HISTORY_PATH, "../grade-history.json")
    found = problems(escaped)
    assert any("'../grade-history.json' is not one of" in p for p in found), found
    absolute = _sabotage(
        workflow, f"(--grade-history {HISTORY_PATH})", "(--grade-history /srv/grade-history.json)"
    )
    assert any("/srv/grade-history.json" in p for p in problems(absolute))


def test_control_secret_added(workflow: str) -> None:
    leaky = _sabotage(
        workflow,
        '        env:\n          HISTORY_BRANCH: capability-history\n        shell: bash\n        run: |\n          set -euo pipefail\n          if git ls-remote --exit-code --heads origin "$HISTORY_BRANCH" >/dev/null 2>&1; then\n            git fetch --no-tags --depth=1 origin "$HISTORY_BRANCH"\n            if git rev-parse',
        '        env:\n          HISTORY_BRANCH: capability-history\n          LEAK: ${{ secrets.SOME_TOKEN }}\n        shell: bash\n        run: |\n          set -euo pipefail\n          if git ls-remote --exit-code --heads origin "$HISTORY_BRANCH" >/dev/null 2>&1; then\n            git fetch --no-tags --depth=1 origin "$HISTORY_BRANCH"\n            if git rev-parse',
        1,
    )
    assert any("secret or token" in p for p in problems(leaky))


# --- the persist step, executed ----------------------------------------------------------------


def _git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    return result.stdout.strip()


def _persist(workflow: str, work: Path, record: str) -> None:
    script = _step(_doc(workflow), "grade", "Persist drift")["run"]
    env = {
        **os.environ,
        "HISTORY_BRANCH": "capability-history",
        SWITCH: record,
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }  # fmt: skip
    subprocess.run(  # noqa: S603
        ["bash", "-c", script],  # noqa: S607
        cwd=work,
        env=env,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, Path]:
    bare = tmp_path / "origin.git"
    work = tmp_path / "work"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(tmp_path, "init", "-q", str(work))
    _git(work, "remote", "add", "origin", str(bare))
    (work / "data").mkdir()
    return bare, work


def _branch_files(bare: Path) -> dict[str, str]:
    listing = _git(bare, "ls-tree", "-r", "capability-history")
    return {line.split("\t")[1]: line.split()[2] for line in listing.splitlines()}


def test_off_writes_only_history_json(workflow: str, repo: tuple[Path, Path]) -> None:
    bare, work = repo
    (work / "data" / "history.json").write_text('{"a": 1}\n')
    (work / "data" / "grade-history.json").write_text('{"leftover": true}\n')  # must be ignored
    _persist(workflow, work, "false")
    assert sorted(_branch_files(bare)) == ["history.json"]


def test_on_writes_both_files_in_one_commit_and_nothing_else(
    workflow: str, repo: tuple[Path, Path]
) -> None:
    bare, work = repo
    (work / "data" / "history.json").write_text('{"a": 1}\n')
    (work / "data" / "grade-history.json").write_text('{"b": 2}\n')
    _persist(workflow, work, "true")
    assert sorted(_branch_files(bare)) == ["grade-history.json", "history.json"]
    assert _git(bare, "rev-list", "--count", "capability-history") == "1"


def test_switching_off_never_deletes_the_record_already_on_the_branch(
    workflow: str, repo: tuple[Path, Path]
) -> None:
    bare, work = repo
    history = work / "data" / "history.json"
    history.write_text('{"a": 1}\n')
    (work / "data" / "grade-history.json").write_text('{"b": 2}\n')
    _persist(workflow, work, "true")
    kept = _branch_files(bare)["grade-history.json"]
    history.write_text('{"a": 2}\n')  # drift moved; recording is now off
    _persist(workflow, work, "false")
    after = _branch_files(bare)
    assert after.get("grade-history.json") == kept, "turning recording off dropped the record"
    assert _git(bare, "rev-list", "--count", "capability-history") == "2"


def test_a_changed_grade_record_alone_still_commits(workflow: str, repo: tuple[Path, Path]) -> None:
    bare, work = repo
    (work / "data" / "history.json").write_text('{"a": 1}\n')
    grades = work / "data" / "grade-history.json"
    grades.write_text('{"b": 2}\n')
    _persist(workflow, work, "true")
    grades.write_text('{"b": 3}\n')
    _persist(workflow, work, "true")
    assert _git(bare, "rev-list", "--count", "capability-history") == "2"
    _persist(workflow, work, "true")  # nothing changed: no third commit
    assert _git(bare, "rev-list", "--count", "capability-history") == "2"


def test_control_persist_sabotage_is_caught_by_the_execution_test(
    workflow: str, repo: tuple[Path, Path]
) -> None:
    """Carry-over removed: the 'off' run then drops the record, and the test above would fail."""
    bare, work = repo
    broken = _sabotage(
        workflow, '              grade_blob="$previous_grade"\n', "              :\n", 1
    )
    (work / "data" / "history.json").write_text('{"a": 1}\n')
    (work / "data" / "grade-history.json").write_text('{"b": 2}\n')
    _persist(broken, work, "true")
    (work / "data" / "history.json").write_text('{"a": 2}\n')
    _persist(broken, work, "false")
    assert "grade-history.json" not in _branch_files(bare)


# --- what is recorded -------------------------------------------------------------------------


def _card(endpoint_id: str, grade: str) -> Scorecard:
    return Scorecard(
        endpoint_id=endpoint_id,
        name="A name that must never be stored",
        grade=grade,
        reachable=grade != NOT_OBSERVED,
        dimensions=(),
    )


def test_the_record_holds_a_date_and_a_letter_and_absence_is_never_a_value() -> None:
    ledger: dict[str, Any] = {}
    gh.record(ledger, [_card("e1", "A"), _card("e2", NOT_OBSERVED)], "2026-11-03")
    assert set(ledger) == {"e1", "e2"}
    for entry in ledger.values():
        assert set(entry) == {"grades"}
        for row in entry["grades"]:
            assert set(row) == {"date", "grade"}
            assert row["grade"] in {*LETTERS, NOT_OBSERVED_LITERAL}
    silent = ledger["e2"]["grades"][0]["grade"]
    assert silent == NOT_OBSERVED_LITERAL
    assert silent not in {"F", "0", 0, None, ""}, "absence must not read as a failing grade or zero"
    assert "must never be stored" not in str(ledger), "the display name is not part of the record"
