"""The sitemap lists pages, not feeds, and dates a page only from the data it is made of.

Two properties, each with a negative control that proves the check can fail:

* no feed and no other non-HTML file is a sitemap entry (feeds stay on disk and stay
  discoverable through ``rel="alternate"``);
* every ``<lastmod>`` is a real past-or-present date taken from recorded data, never the build
  date, and a page with no data date has none.

Each control sabotages a real build or a real sitemap, asserts the sabotage changed the file
(a sabotage that silently no-ops would read as a pass), and asserts the named check fires.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from fhir_scorecard.audit import audit_site
from fhir_scorecard.cli import main
from fhir_scorecard.lastmod import lastmod_for, observed_dates, stamp, valid_date
from fhir_scorecard.site import DEFAULT_ORIGIN, Page, sitemap

FIXTURES = Path(__file__).resolve().parent / "fixtures"
URL = re.compile(r"<url>(.*?)</url>", re.DOTALL)


def _build(out: Path, history: Path) -> Path:
    argv = [
        "grade",
        "--offline",
        "--fixtures",
        str(FIXTURES),
        "--registry",
        str(FIXTURES / "registry.json"),
        "--out",
        str(out),
        "--history",
        str(history),
        "--origin",
        DEFAULT_ORIGIN,
    ]
    assert main(argv) == 0
    return out


@pytest.fixture
def site(tmp_path: Path) -> Path:
    return _build(tmp_path / "site", tmp_path / "h.json")


def _locs(text: str) -> list[str]:
    return re.findall(r"<loc>(.*?)</loc>", text)


def _lastmods(text: str) -> list[str]:
    return re.findall(r"<lastmod>(.*?)</lastmod>", text)


def _codes(root: Path, today: str | None = None) -> set[str]:
    return {f.code for f in audit_site(root, DEFAULT_ORIGIN, today)}


def _page(path: str, lastmod: str | None = None) -> Page:
    return Page(path=path, title="t", description="d", body="", lastmod=lastmod)


# --- feeds and non-HTML files stay out ---------------------------------------------------------


def test_a_real_build_writes_feeds_and_lists_none_of_them(site: Path) -> None:
    feeds = sorted(site.rglob("feed.xml"))
    assert feeds, "the control needs feeds to leave out"
    text = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert _locs(text)
    assert all(loc.endswith("/") for loc in _locs(text)), "every entry addresses a page directory"
    assert "feed.xml" not in text
    assert audit_site(site, DEFAULT_ORIGIN) == []


def test_the_feeds_are_still_advertised_by_the_pages_that_have_them(site: Path) -> None:
    home = (site / "index.html").read_text(encoding="utf-8")
    assert 'rel="alternate" type="application/atom+xml"' in home
    assert 'href="/fhir-scorecard/feed.xml"' in home


def test_robots_still_allows_everything_and_names_the_sitemap(site: Path) -> None:
    robots = (site / "robots.txt").read_text(encoding="utf-8")
    assert robots == f"User-agent: *\nAllow: /\nSitemap: {DEFAULT_ORIGIN}/sitemap.xml\n"


def test_negative_control_a_feed_in_the_sitemap_is_caught(site: Path) -> None:
    path = site / "sitemap.xml"
    clean = path.read_text(encoding="utf-8")
    sabotaged = clean.replace(
        "</urlset>", f"<url><loc>{DEFAULT_ORIGIN}/feed.xml</loc></url></urlset>"
    )
    assert sabotaged != clean
    path.write_text(sabotaged, encoding="utf-8")
    assert "FEED_IN_SITEMAP" in _codes(site)


def test_negative_control_a_non_html_url_in_the_sitemap_is_caught(site: Path) -> None:
    (site / "report.pdf").write_bytes(b"%PDF-1.4\n")
    path = site / "sitemap.xml"
    clean = path.read_text(encoding="utf-8")
    sabotaged = clean.replace(
        "</urlset>", f"<url><loc>{DEFAULT_ORIGIN}/report.pdf</loc></url></urlset>"
    )
    assert sabotaged != clean
    path.write_text(sabotaged, encoding="utf-8")
    assert "SITEMAP_ENTRY_NOT_HTML" in _codes(site)


# --- lastmod comes from data -------------------------------------------------------------------


def test_every_lastmod_in_a_real_build_is_a_real_date_not_after_today(site: Path) -> None:
    text = (site / "sitemap.xml").read_text(encoding="utf-8")
    stamps = _lastmods(text)
    assert stamps, "the control needs dated pages"
    today = max(stamps)
    assert all(valid_date(s, not_after=today) == s for s in stamps)


def test_pages_without_a_data_date_carry_no_lastmod(site: Path) -> None:
    entries = {
        re.search("<loc>(.*?)</loc>", e).group(1): "<lastmod>" in e  # type: ignore[union-attr]
        for e in URL.findall((site / "sitemap.xml").read_text(encoding="utf-8"))
    }
    for undated in ("how-we-grade", "claim", "privacy"):
        assert entries[f"{DEFAULT_ORIGIN}/{undated}/"] is False, undated
    assert entries[f"{DEFAULT_ORIGIN}/"] is True
    assert entries[f"{DEFAULT_ORIGIN}/endpoint/cms-blue-button-2/"] is True


def test_the_dates_come_from_recorded_observations_not_the_clock() -> None:
    observed = observed_dates(
        {"a": ["2026-01-05", "2026-01-09", "2026-01-07"], "b": ["2026-02-01"], "c": []},
        not_after="2026-10-23",
    )
    assert observed == {"a": "2026-01-09", "b": "2026-02-01"}
    groups = {"org/x": ("a", "b"), "kind": ("a", "c")}
    got = {
        path: lastmod_for(path, observed=observed, groups=groups, declared_on={"a": "2026-10-23"})
        for path in (
            "endpoint/a",
            "endpoint/a/report",
            "history/b",
            "endpoint/c",
            "org/x",
            "kind",
            "",
            "over-time",
            "over-time/2",
            "endpoint/a/capabilities",
            "endpoint/c/capabilities",
            "how-we-grade",
            "bundle",
        )
    }
    assert got == {
        "endpoint/a": "2026-01-09",
        "endpoint/a/report": "2026-01-09",
        "history/b": "2026-02-01",
        "endpoint/c": None,
        "org/x": "2026-02-01",
        "kind": "2026-01-09",
        "": "2026-02-01",
        "over-time": "2026-02-01",
        "over-time/2": "2026-02-01",
        "endpoint/a/capabilities": "2026-10-23",
        "endpoint/c/capabilities": None,
        "how-we-grade": None,
        "bundle": None,
    }


def test_a_recorded_date_after_the_run_or_not_a_date_is_dropped() -> None:
    dates = ["2026-13-40", "tomorrow", "2026-10-24", "2026-10-22", "20261022", "2026-10-23"]
    assert observed_dates({"a": dates}, not_after="2026-10-23") == {"a": "2026-10-23"}
    assert observed_dates({"a": dates[:5]}, not_after="2026-10-23") == {"a": "2026-10-22"}
    assert observed_dates({"a": dates[:2]}, not_after="2026-10-23") == {}


def test_lastmod_is_never_the_build_date_when_the_data_is_older() -> None:
    build_date = "2026-10-23"
    pages = [_page("endpoint/a"), _page(""), _page("how-we-grade")]
    stamped = stamp(pages, observed={"a": "2026-10-09"}, groups={}, declared_on={})
    text = sitemap(stamped, DEFAULT_ORIGIN)
    assert _lastmods(text) == ["2026-10-09", "2026-10-09"]
    assert build_date not in text


def _equal_to_build_date(text: str, build_date: str) -> bool:
    return build_date in _lastmods(text)


def test_negative_control_a_lastmod_equal_to_the_build_date_is_detected() -> None:
    build_date = "2026-10-23"
    honest = sitemap(
        stamp([_page("endpoint/a")], observed={"a": "2026-10-09"}, groups={}, declared_on={}),
        DEFAULT_ORIGIN,
    )
    # The sabotage: stamp from the build clock instead of the data.
    sabotaged = sitemap([_page("endpoint/a", build_date)], DEFAULT_ORIGIN)
    assert sabotaged != honest
    assert not _equal_to_build_date(honest, build_date)
    assert _equal_to_build_date(sabotaged, build_date)


def test_negative_control_a_future_lastmod_is_caught(site: Path) -> None:
    path = site / "sitemap.xml"
    clean = path.read_text(encoding="utf-8")
    today = max(_lastmods(clean))
    sabotaged = clean.replace(f"<lastmod>{today}</lastmod>", "<lastmod>2999-01-01</lastmod>", 1)
    assert sabotaged != clean
    path.write_text(sabotaged, encoding="utf-8")
    assert "SITEMAP_LASTMOD_FUTURE" in _codes(site, today)


def test_negative_control_an_invalid_lastmod_is_caught(site: Path) -> None:
    path = site / "sitemap.xml"
    clean = path.read_text(encoding="utf-8")
    today = max(_lastmods(clean))
    sabotaged = clean.replace(f"<lastmod>{today}</lastmod>", "<lastmod>2026-02-30</lastmod>", 1)
    assert sabotaged != clean
    path.write_text(sabotaged, encoding="utf-8")
    assert "SITEMAP_LASTMOD_INVALID" in _codes(site, today)


def test_a_malformed_lastmod_cannot_reach_the_sitemap() -> None:
    with pytest.raises(ValueError, match="not YYYY-MM-DD"):
        sitemap([_page("a", "2026-10-23T10:00:00Z")], DEFAULT_ORIGIN)


def test_lastmod_sits_between_loc_and_changefreq() -> None:
    text = sitemap([_page("a", "2026-10-09")], DEFAULT_ORIGIN)
    assert "</loc><lastmod>2026-10-09</lastmod><changefreq>" in text


# --- determinism -------------------------------------------------------------------------------


def test_two_builds_of_the_same_data_write_a_byte_identical_sitemap(tmp_path: Path) -> None:
    first = _build(tmp_path / "one", tmp_path / "h1.json")
    second = _build(tmp_path / "two", tmp_path / "h2.json")
    a = (first / "sitemap.xml").read_bytes()
    assert a == (second / "sitemap.xml").read_bytes()
    assert b"<lastmod>" in a


def test_negative_control_the_determinism_check_can_fail(tmp_path: Path) -> None:
    first = _build(tmp_path / "one", tmp_path / "h1.json")
    second = _build(tmp_path / "two", tmp_path / "h2.json")
    path = second / "sitemap.xml"
    clean = path.read_bytes()
    sabotaged = clean.replace(b"<lastmod>", b"<lastmod> ", 1)
    assert sabotaged != clean
    path.write_bytes(sabotaged)
    assert (first / "sitemap.xml").read_bytes() != path.read_bytes()
