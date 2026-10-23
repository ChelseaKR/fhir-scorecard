"""The payer side is not claimed to have "no equivalent public monitor".

ONC's Lantern lists "Payer endpoints" and a "Medicaid state endpoint file" among its sources and
its 2026-10-22 download carried 65 Payer and 36 State Medicaid rows (read 2026-10-23). The README
and the plan said otherwise, so this holds the correction: the retired sentence may appear only
inside a note that says it was wrong, and the README must name Lantern with the figures and the
read date it rests on.

Negative controls follow. Each asserts first that its sabotage applied, because a sabotage that
silently changes nothing reads as a pass.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The retired claim, with line breaks and runs of spaces folded away before matching.
RETIRED = re.compile(r"no\s+equivalent\s+public\s+monitor", re.IGNORECASE)
CORRECTION_MARKER = "Correction, 2026-10-23"
SUFFIXES = {".md", ".py", ".html", ".json", ".txt", ".yml", ".yaml", ".toml"}


def _texts() -> dict[str, str]:
    found: dict[str, str] = {}
    candidates = [
        *ROOT.glob("*.md"),
        *(ROOT / "docs").rglob("*"),
        *(ROOT / "src").rglob("*"),
        ROOT / "server.json",
    ]
    for path in candidates:
        if path.is_file() and path.suffix in SUFFIXES:
            found[str(path.relative_to(ROOT))] = path.read_text(encoding="utf-8")
    return found


def uncorrected_uses(texts: dict[str, str]) -> list[str]:
    """Every place the retired claim appears without a correction note just before it."""
    problems: list[str] = []
    for name, raw in sorted(texts.items()):
        text = re.sub(r"\s+", " ", raw)
        for hit in RETIRED.finditer(text):
            if CORRECTION_MARKER not in text[max(0, hit.start() - 700) : hit.start()]:
                problems.append(f"{name}: repeats {hit.group(0)!r} with no correction")
    return problems


def test_scan_is_not_vacuous() -> None:
    texts = _texts()
    assert "README.md" in texts and "docs/compliance-bundle-plan.md" in texts
    assert any(name.startswith("src/") for name in texts)


def test_nothing_repeats_the_retired_claim_without_a_correction() -> None:
    assert uncorrected_uses(_texts()) == []


def test_the_plan_keeps_the_sentence_only_inside_its_correction() -> None:
    plan = re.sub(r"\s+", " ", (ROOT / "docs" / "compliance-bundle-plan.md").read_text("utf-8"))
    assert RETIRED.search(plan), "the correction note should quote what it retires"
    assert CORRECTION_MARKER in plan


def test_the_readme_names_lantern_with_its_figures_and_read_date() -> None:
    readme = re.sub(r"\s+", " ", (ROOT / "README.md").read_text("utf-8"))
    for needle in (
        "lantern.healthit.gov",
        "96,972 rows",
        "65 labeled Payer",
        "36 State Medicaid",
        "2026-10-22",
        "2026-10-23",
        "carry no letter grade",
        "this project does not claim otherwise",
    ):
        assert needle in readme, needle


def test_the_readme_does_not_call_lantern_wrong_or_incomplete() -> None:
    readme = re.sub(r"\s+", " ", (ROOT / "README.md").read_text("utf-8")).lower()
    section = readme[readme.index("how this relates to inferno and lantern") :]
    section = section[: section.index("## registry honesty")]
    for word in ("incomplete", "inaccurate", "unreliable", "flawed", "poor", "weak"):
        assert word not in section, word


# Negative controls.


def test_control_the_old_readme_sentence_is_caught() -> None:
    texts = dict(_texts())
    before = texts["README.md"]
    texts["README.md"] = before + (
        "\nproject's target registry is the payer side, which has no equivalent\npublic monitor.\n"
    )
    assert texts["README.md"] != before  # sabotage applied, across a line break
    assert any(p.startswith("README.md") for p in uncorrected_uses(texts))


def test_control_a_correction_note_far_away_does_not_excuse_a_use() -> None:
    texts = dict(_texts())
    before = texts["docs/compliance-bundle-plan.md"]
    texts["docs/compliance-bundle-plan.md"] = (
        before + "\n\n" + ("filler " * 200) + ("which has no equivalent public monitor.")
    )
    assert texts["docs/compliance-bundle-plan.md"] != before
    assert any(p.startswith("docs/compliance-bundle-plan.md") for p in uncorrected_uses(texts))


def test_control_removing_the_correction_marker_is_caught() -> None:
    texts = dict(_texts())
    before = texts["docs/compliance-bundle-plan.md"]
    texts["docs/compliance-bundle-plan.md"] = before.replace(CORRECTION_MARKER, "Note")
    assert texts["docs/compliance-bundle-plan.md"] != before
    assert any(p.startswith("docs/compliance-bundle-plan.md") for p in uncorrected_uses(texts))
