"""ADR 0008 is accepted and enabled by default behind a non-destructive kill-switch.

The ADR, operating doc, README, ROADMAP and ``pages.yml`` must agree: grade-history recording
is enabled by default on the publishing run (and never on the probe jobs), and setting
``GRADE_HISTORY_RECORDING=false`` or clearing ``record_grade_history`` pauses recording without
deleting the existing record on ``capability-history``.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADR = ROOT / "docs" / "adr" / "0008-grade-history.md"
PAGES = ROOT / ".github" / "workflows" / "pages.yml"
SWITCH = "GRADE_HISTORY_RECORDING"
DEFAULT_ON_EXPR = "vars.GRADE_HISTORY_RECORDING != 'false' && inputs.record_grade_history != false"
STALE_OFF_CLAIMS = (
    "defaults to off",
    "nothing is recorded until it is set",
    "nothing is recorded until that variable is set",
    "accepted is not enabled",
)


def _status_line(text: str) -> str:
    lines = text.splitlines()
    return lines[lines.index("## Status") + 2]


def _workflow_switch_defaults_on_with_kill_switch(workflow: str) -> bool:
    """True when the job-level switch defaults to on and honors GRADE_HISTORY_RECORDING=false."""
    line = next(
        (x for x in workflow.splitlines() if x.strip().startswith("RECORD_GRADE_HISTORY:")), ""
    )
    return SWITCH in line and DEFAULT_ON_EXPR in line and "&& 'true' || 'false'" in line


def _claims_recording_is_off(text: str) -> bool:
    lowered = " ".join(text.lower().split())
    return any(claim in lowered for claim in STALE_OFF_CLAIMS)


def test_the_adr_status_is_accepted_and_enabled_with_its_date() -> None:
    assert _status_line(ADR.read_text(encoding="utf-8")).startswith(
        "Accepted and enabled - 2026-12-31"
    )


def test_no_document_still_calls_the_adr_proposed() -> None:
    for name in ("README.md", "ROADMAP.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "adr/0008-grade-history.md), proposed" not in text, name
        assert "A proposal for an opt-in, separate record" not in text, name


def test_the_workflow_switch_exists_and_defaults_to_on_with_kill_switch() -> None:
    assert _workflow_switch_defaults_on_with_kill_switch(PAGES.read_text(encoding="utf-8"))


def test_the_adr_and_operating_doc_describe_the_default_on_kill_switch() -> None:
    for rel in (
        "docs/adr/0008-grade-history.md",
        "docs/grade-history-recording.md",
        "README.md",
        "ROADMAP.md",
    ):
        doc = " ".join((ROOT / rel).read_text(encoding="utf-8").split())
        assert SWITCH in doc, rel
        assert not _claims_recording_is_off(doc), rel
    adr = " ".join(ADR.read_text(encoding="utf-8").split())
    assert "enabled by default" in adr.lower()


def test_the_default_on_check_notices_a_switch_that_reverts_to_default_off() -> None:
    """Negative control: reverting to an opt-in default-off switch must be detected."""
    real = PAGES.read_text(encoding="utf-8")
    sabotaged = real.replace(
        DEFAULT_ON_EXPR,
        "vars.GRADE_HISTORY_RECORDING == 'true' || inputs.record_grade_history == true",
        1,
    )
    assert sabotaged != real, "sabotage did not apply"
    assert not _workflow_switch_defaults_on_with_kill_switch(sabotaged)
    assert _workflow_switch_defaults_on_with_kill_switch(real)


def test_the_off_claim_check_notices_a_document_that_says_recording_defaults_off() -> None:
    """Negative control: a stale claim that recording defaults to off must be detected."""
    real = ADR.read_text(encoding="utf-8")
    sabotaged = real + "\nThe switch defaults to off.\n"
    assert sabotaged != real
    assert _claims_recording_is_off(sabotaged)
    assert not _claims_recording_is_off(real)


def test_the_status_reader_rejects_a_proposed_adr() -> None:
    """Negative control for the status test: a Proposed status line must not pass."""
    text = ADR.read_text(encoding="utf-8")
    sabotaged = text.replace("Accepted and enabled - 2026-12-31", "Proposed - 2026-10-17", 1)
    assert sabotaged != text
    assert not _status_line(sabotaged).startswith("Accepted and enabled - 2026-12-31")
