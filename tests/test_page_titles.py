"""Search-result copy: title and description length, uniqueness, and a grade that is not stale.

A results page cuts a title near 60 characters and a description near 155. Three endpoint
pages were measured to be cut off (growth/striking-distance-2026-10-23.md), and one of them
(BCBS Michigan's provider directory) is found by people looking for a doctor, which the page
is not. This holds the line for the pages that have been fixed and stops it from getting worse
on the rest.

The limit is not enforced on every page yet: a build of the real registry has hundreds of pages
over one limit or the other, mostly long registry names, and shortening those is a separate
change. ``_KNOWN_LONG_TITLES`` and ``_KNOWN_LONG_DESCRIPTIONS`` name the pages of a small
fixture build that are over today. A page not on a list must fit, and a page on a list must
still be over, so the lists can only shrink.

The checker is exercised by negative controls. Each one first asserts that its sabotage applied,
because a sabotage that silently changes nothing reads as a pass.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from conftest import good_capability, good_smart

from fhir_scorecard.cli import main

TITLE_MAX = 60
DESCRIPTION_MAX = 155

#: Pages of the fixture build (``_build_fixture_site``) that are over a limit today.
_KNOWN_LONG_TITLES = frozenset(
    {
        "bundle/trust",
        "endpoint/alpha-dir/capabilities",
        "history",
        "history/alpha",
        "history/alpha-dir",
        ".",
    }
)
_KNOWN_LONG_DESCRIPTIONS = frozenset(
    {
        ".",
        "availability",
        "cms-0057-f",
        "endpoint/alpha",
        "endpoint/alpha-dir",
        "endpoint/alpha-dir/capabilities",
        "endpoint/alpha-dir/report",
        "endpoint/alpha/capabilities",
        "endpoint/alpha/report",
        "history/alpha",
        "history/alpha-dir",
    }
)

#: The pages this change fixed, which must always fit.
_FIXED = {
    "bcbsm-provider-directory": "payer_provider_directory",
    "epic-sandbox": "ehr",
    "oracle-health-open": "ehr",
}

_REPO = Path(__file__).resolve().parent.parent
_GRADE_ON_PAGE = re.compile(
    r'Current grade</span>\s*<span class="grade [^"]*" aria-label="Grade ([A-F])'
)
_GRADE_IN_TITLE = re.compile(r"\bgrade ([A-F])\b")


def _meta(index: Path, root: Path) -> dict[str, object]:
    text = index.read_text(encoding="utf-8")
    title = re.search(r"<title>(.*?)</title>", text, re.S)
    description = re.search(r'<meta name="description" content="(.*?)">', text, re.S)
    assert title, f"{index} has no <title>"
    grade = _GRADE_ON_PAGE.search(text)
    return {
        "path": str(index.parent.relative_to(root)),
        "title": html.unescape(title.group(1)),
        "description": html.unescape(description.group(1)) if description else "",
        "grade": grade.group(1) if grade else None,
    }


def _scan(root: Path) -> list[dict[str, object]]:
    return [_meta(p, root) for p in sorted(root.rglob("index.html"))]


def _fixtures(base: Path, ids: list[str]) -> Path:
    for eid in ids:
        directory = base / eid
        directory.mkdir(parents=True)
        (directory / "metadata.json").write_text(json.dumps(good_capability()))
        (directory / "smart.json").write_text(json.dumps(good_smart()))
    return base


def _build(registry: dict, ids: list[str], tmp_path: Path, name: str) -> Path:
    registry_path = tmp_path / f"{name}-registry.json"
    registry_path.write_text(json.dumps(registry))
    out = tmp_path / name
    code = main(
        [
            "grade",
            "--registry",
            str(registry_path),
            "--offline",
            "--fixtures",
            str(_fixtures(tmp_path / f"{name}-fixtures", ids)),
            "--out",
            str(out),
            "--history",
            str(tmp_path / f"{name}-history.json"),
            "--origin",
            "https://example.test",
        ]
    )
    assert code == 0
    return out


def _fixture_site(tmp_path: Path) -> Path:
    entries = [
        {
            "id": "alpha",
            "name": "Alpha Health Patient Access API",
            "kind": "payer",
            "base_url": "https://alpha.test/r4",
            "verification": {"method": "fixture", "date": "2026-08-05"},
        },
        {
            "id": "alpha-dir",
            "name": "Alpha Health Provider Directory API",
            "kind": "payer_provider_directory",
            "base_url": "https://alpha.test/pd",
            "verification": {"method": "fixture", "date": "2026-08-05"},
        },
    ]
    return _build({"endpoints": entries}, ["alpha", "alpha-dir"], tmp_path, "fixture-site")


def _real_pages_site(tmp_path: Path) -> Path:
    """The three fixed pages, built from the shipped registry's own names and ids."""
    real = json.loads((_REPO / "data" / "registry.json").read_text(encoding="utf-8"))
    wanted = [e for e in real["endpoints"] if e["id"] in _FIXED]
    assert sorted(e["id"] for e in wanted) == sorted(_FIXED)
    return _build({"endpoints": wanted}, sorted(_FIXED), tmp_path, "real-pages-site")


def check(
    pages: list[dict[str, object]],
    long_titles: frozenset[str] = frozenset(),
    long_descriptions: frozenset[str] = frozenset(),
) -> list[str]:
    """Every problem found, as a sentence. Empty means the pages hold."""
    problems: list[str] = []
    seen: dict[str, str] = {}
    for page in pages:
        path, title, description = str(page["path"]), str(page["title"]), str(page["description"])
        if len(title) > TITLE_MAX and path not in long_titles:
            problems.append(f"{path}: title is {len(title)} characters, over {TITLE_MAX}")
        if len(description) > DESCRIPTION_MAX and path not in long_descriptions:
            problems.append(
                f"{path}: description is {len(description)} characters, over {DESCRIPTION_MAX}"
            )
        if title in seen:
            problems.append(f"{path}: title duplicates {seen[title]}: {title!r}")
        seen.setdefault(title, path)
        stated = _GRADE_IN_TITLE.search(title)
        if stated and page["grade"] and stated.group(1) != page["grade"]:
            problems.append(
                f"{path}: title says grade {stated.group(1)} but the page's own grade is "
                f"{page['grade']}"
            )
    by_path = {str(p["path"]): p for p in pages}
    for path in long_titles:
        if path in by_path and len(str(by_path[path]["title"])) <= TITLE_MAX:
            problems.append(f"{path}: now fits; remove it from _KNOWN_LONG_TITLES")
    for path in long_descriptions:
        if path in by_path and len(str(by_path[path]["description"])) <= DESCRIPTION_MAX:
            problems.append(f"{path}: now fits; remove it from _KNOWN_LONG_DESCRIPTIONS")
    return problems


def test_every_built_page_fits_or_is_on_the_shrinking_list(tmp_path: Path) -> None:
    pages = _scan(_fixture_site(tmp_path))
    assert len(pages) >= 20  # a scan that found nothing would pass vacuously
    assert check(pages, _KNOWN_LONG_TITLES, _KNOWN_LONG_DESCRIPTIONS) == []


def test_the_fixed_pages_fit_with_no_exemption_and_carry_their_own_grade(tmp_path: Path) -> None:
    pages = {str(p["path"]): p for p in _scan(_real_pages_site(tmp_path))}
    for eid in _FIXED:
        page = pages[f"endpoint/{eid}"]
        grade = page["grade"]
        assert grade in {"A", "B", "C", "D", "F"}
        assert f"grade {grade}" in str(page["title"]), page["title"]
        assert len(str(page["title"])) <= TITLE_MAX, page["title"]
        assert len(str(page["description"])) <= DESCRIPTION_MAX, page["description"]


def test_the_bcbsm_page_says_it_is_the_developer_api_not_the_member_search(
    tmp_path: Path,
) -> None:
    root = _real_pages_site(tmp_path)
    page = (root / "endpoint" / "bcbsm-provider-directory" / "index.html").read_text()
    assert "not for the member provider search" in page
    assert "not the member provider search" in page  # in the description
    # The sentence sits with the heading, and it links to nothing.
    sentence = re.search(r'<p class="endpoint-note">(.*?)</p>', page, re.S)
    assert sentence and "<a " not in sentence.group(1)
    # No other endpoint page carries it.
    other = (root / "endpoint" / "epic-sandbox" / "index.html").read_text()
    assert "endpoint-note" not in other


def test_the_availability_page_defines_a_fhir_endpoint(tmp_path: Path) -> None:
    page = (_fixture_site(tmp_path) / "availability" / "index.html").read_text()
    assert (
        "A FHIR endpoint is the web address where a health system, insurer, or software\n"
        "vendor publishes its FHIR API."
    ) in page


def test_a_grade_in_a_title_is_derived_not_written(tmp_path: Path) -> None:
    """Change the grade in the data and the title follows, so no letter can be left behind."""
    from fhir_scorecard.site import endpoint_copy

    class Card:
        endpoint_id = "bcbsm-provider-directory"
        name = "Blue Cross Blue Shield of Michigan Provider Directory API"
        grade = "A"

    assert "grade A" in endpoint_copy(Card(), "x")[0]
    Card.grade = "F"
    title, description = endpoint_copy(Card(), "x")
    assert "grade F" in title and "graded F" in description
    assert "grade A" not in title and "graded A" not in description


# Negative controls. Each asserts first that the sabotage changed something.


def test_control_an_over_long_title_is_caught(tmp_path: Path) -> None:
    pages = _scan(_real_pages_site(tmp_path))
    target = next(p for p in pages if p["path"] == "endpoint/epic-sandbox")
    original = str(target["title"])
    target["title"] = original + " " + "x" * 40
    assert len(str(target["title"])) > TITLE_MAX >= len(original)  # sabotage applied
    problems = check(pages)
    assert any("endpoint/epic-sandbox" in p and "title is" in p for p in problems), problems


def test_control_an_over_long_description_is_caught(tmp_path: Path) -> None:
    pages = _scan(_real_pages_site(tmp_path))
    target = next(p for p in pages if p["path"] == "endpoint/oracle-health-open")
    original = str(target["description"])
    target["description"] = original + " " + "x" * 80
    assert len(str(target["description"])) > DESCRIPTION_MAX >= len(original)
    assert any("description is" in p for p in check(pages))


def test_control_a_stale_hard_coded_grade_is_caught(tmp_path: Path) -> None:
    pages = _scan(_real_pages_site(tmp_path))
    target = next(p for p in pages if p["path"] == "endpoint/bcbsm-provider-directory")
    real = str(target["grade"])
    stale = "D" if real != "D" else "C"
    original = str(target["title"])
    target["title"] = original.replace(f"grade {real}", f"grade {stale}")
    assert target["title"] != original  # sabotage applied
    assert f"grade {stale}" in str(target["title"])
    problems = check(pages)
    assert any("title says grade" in p and "bcbsm" in p for p in problems), problems


def test_control_a_duplicate_title_is_caught(tmp_path: Path) -> None:
    pages = _scan(_real_pages_site(tmp_path))
    first, second = [p for p in pages if p["grade"]][:2]
    assert first["title"] != second["title"]
    second["title"] = first["title"]
    assert first["title"] == second["title"]  # sabotage applied
    assert any("duplicates" in p for p in check(pages)), check(pages)


def test_control_a_stale_exemption_is_caught(tmp_path: Path) -> None:
    pages = _scan(_fixture_site(tmp_path))
    fits = next(str(p["path"]) for p in pages if len(str(p["title"])) <= TITLE_MAX)
    problems = check(pages, _KNOWN_LONG_TITLES | {fits}, _KNOWN_LONG_DESCRIPTIONS)
    assert any(fits in p and "now fits" in p for p in problems), problems
