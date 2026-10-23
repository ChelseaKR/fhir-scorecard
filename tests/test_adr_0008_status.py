"""ADR 0008 is accepted, and accepted is not enabled; the documents must say both truthfully.

The ADR, README, ROADMAP and CHANGELOG each state whether grade recording is on. The recording
wiring exists in ``pages.yml`` behind ``GRADE_HISTORY_RECORDING``, a repository variable that
defaults to off. These tests hold the documents equal to that workflow: they must say the switch
exists and is off, and none may claim recording is on or still call the ADR proposed.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADR = ROOT / "docs" / "adr" / "0008-grade-history.md"
PAGES = ROOT / ".github" / "workflows" / "pages.yml"
SWITCH = "GRADE_HISTORY_RECORDING"
DEFAULT_OFF = "&& 'true' || 'false'"
ON_CLAIMS = ("recording is on", "recording is enabled", "is now recording", "recording started")


def _status_line(text: str) -> str:
    lines = text.splitlines()
    return lines[lines.index("## Status") + 2]


def _workflow_switch_defaults_off(workflow: str) -> bool:
    """True when the job-level switch exists and resolves to 'false' unless a variable or box says so."""
    line = next(
        (x for x in workflow.splitlines() if x.strip().startswith("RECORD_GRADE_HISTORY:")), ""
    )
    return SWITCH in line and DEFAULT_OFF in line and "'false'" in line


def _claims_recording_is_on(text: str) -> bool:
    lowered = " ".join(text.lower().split())
    return any(claim in lowered for claim in ON_CLAIMS)


def _documents() -> dict[str, str]:
    names = ("README.md", "ROADMAP.md", "CHANGELOG.md")
    docs = {n: (ROOT / n).read_text(encoding="utf-8") for n in names}
    docs["docs/adr/0008-grade-history.md"] = ADR.read_text(encoding="utf-8")
    return docs


def test_the_adr_status_is_accepted_with_its_date() -> None:
    assert _status_line(ADR.read_text(encoding="utf-8")).startswith("Accepted - 2026-10-22.")


def test_no_document_still_calls_the_adr_proposed() -> None:
    # CHANGELOG.md is left out on purpose: the 0.3.0 entry records what was true when 0.3.0 shipped.
    for name in ("README.md", "ROADMAP.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "adr/0008-grade-history.md), proposed" not in text, name
        assert "A proposal for an opt-in, separate record" not in text, name


def test_the_workflow_switch_exists_and_defaults_to_off() -> None:
    assert _workflow_switch_defaults_off(PAGES.read_text(encoding="utf-8"))


def test_the_documents_say_the_switch_exists_and_is_off() -> None:
    adr = " ".join(ADR.read_text(encoding="utf-8").split())
    assert "behind one switch" in adr and SWITCH in adr
    assert "which defaults to off" in adr
    assert "nothing is recorded until that variable is set to `true`" in adr
    assert "Accepted is not enabled" in adr
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "recording is still off" in changelog
    assert SWITCH in changelog
    for name in ("README.md", "ROADMAP.md"):
        text = " ".join((ROOT / name).read_text(encoding="utf-8").split())
        assert SWITCH in text, name
        assert "defaults to off" in text, name
        assert "nothing is recorded until it is set" in text, name


def test_no_document_claims_recording_is_on() -> None:
    for name, text in _documents().items():
        assert not _claims_recording_is_on(text), name


def test_the_default_off_check_notices_a_switch_that_defaults_on() -> None:
    """Negative control: a switch that resolves to 'true' by default must be detected."""
    real = PAGES.read_text(encoding="utf-8")
    sabotaged = real.replace(DEFAULT_OFF, "&& 'false' || 'true'", 1)
    assert sabotaged != real, "sabotage did not apply"
    assert not _workflow_switch_defaults_off(sabotaged)
    assert _workflow_switch_defaults_off(real)


def test_the_on_claim_check_notices_a_document_that_says_recording_is_on() -> None:
    """Negative control: appending a claim that recording is on must be detected."""
    real = ADR.read_text(encoding="utf-8")
    sabotaged = real + "\nGrade recording is on for the daily publish.\n"
    assert sabotaged != real, "sabotage did not apply"
    assert _claims_recording_is_on(sabotaged)
    assert not _claims_recording_is_on(real)


def test_the_status_reader_rejects_a_proposed_adr() -> None:
    """Negative control for the status test: a Proposed status line must not pass as Accepted."""
    text = ADR.read_text(encoding="utf-8")
    sabotaged = text.replace("Accepted - 2026-10-22.", "Proposed - 2026-10-17.", 1)
    assert sabotaged != text, "sabotage did not apply"
    assert not _status_line(sabotaged).startswith("Accepted - 2026-10-22.")
