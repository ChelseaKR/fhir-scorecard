"""ADR 0008 is accepted, and accepted is not enabled; the documents must say both truthfully.

The ADR, README, ROADMAP and CHANGELOG each state whether grade recording is on. These tests hold
those statements equal to the workflow: while no workflow passes ``--grade-history``, every
document must say the record is not enabled yet, and none may still call the ADR proposed.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADR = ROOT / "docs" / "adr" / "0008-grade-history.md"
WORKFLOWS = ROOT / ".github" / "workflows"
FLAG = "--grade-history"


def _status_line(text: str) -> str:
    lines = text.splitlines()
    return lines[lines.index("## Status") + 2]


def _workflows_enable_recording(workflows: dict[str, str]) -> bool:
    return any(FLAG in body for body in workflows.values())


def _workflows() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(WORKFLOWS.glob("*.yml"))}


def test_the_adr_status_is_accepted_with_its_date() -> None:
    assert _status_line(ADR.read_text(encoding="utf-8")).startswith("Accepted - 2026-10-22.")


def test_no_document_still_calls_the_adr_proposed() -> None:
    # CHANGELOG.md is left out on purpose: the 0.3.0 entry records what was true when 0.3.0 shipped.
    for name in ("README.md", "ROADMAP.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "adr/0008-grade-history.md), proposed" not in text, name
        assert "A proposal for an opt-in, separate record" not in text, name


def test_while_no_workflow_passes_the_flag_the_documents_say_it_is_not_enabled() -> None:
    if _workflows_enable_recording(_workflows()):
        # Recording was switched on by a later change; that change owns rewriting these lines.
        return
    adr = ADR.read_text(encoding="utf-8")
    assert "nothing in the daily workflow\npasses the flag" in adr
    assert "Accepted is not enabled" in adr
    assert "still not enabled" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "does not pass the flag yet" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_the_not_enabled_check_notices_a_workflow_that_passes_the_flag() -> None:
    """Negative control: the sabotage (a workflow passing the flag) must apply and be detected."""
    real = _workflows()
    sabotaged = {**real, "pages.yml": real["pages.yml"] + f"\n      run: grade {FLAG} x.json\n"}
    assert sabotaged["pages.yml"] != real["pages.yml"], "sabotage did not apply"
    assert _workflows_enable_recording(sabotaged)
    assert not _workflows_enable_recording(real)


def test_the_status_reader_rejects_a_proposed_adr() -> None:
    """Negative control for the first test: a Proposed status line must not pass as Accepted."""
    text = ADR.read_text(encoding="utf-8")
    sabotaged = text.replace("Accepted - 2026-10-22.", "Proposed - 2026-10-17.", 1)
    assert sabotaged != text, "sabotage did not apply"
    assert not _status_line(sabotaged).startswith("Accepted - 2026-10-22.")
