"""The landing page's dot map must stay inside its panel however many endpoints a row holds.

Measured in Chrome on the built layout: with ``.signal-track`` as a non-wrapping flex row inside a
grid track that could grow to fit it, a row of 40 dots ran past the right edge of the panel and the
count column of each row landed at a different x position. The two properties below are the fix, so
the stylesheet is pinned to them.
"""

from __future__ import annotations

import re
from pathlib import Path

from fhir_scorecard import site

CSS = (Path(site.__file__).parent / "assets" / "site.css").read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert match, f"{selector} has no rule"
    return match.group(1)


def test_a_long_row_of_dots_wraps_inside_the_panel() -> None:
    track = _rule(CSS, ".signal-track")
    assert "flex-wrap: wrap" in track
    assert "min-width: 0" in track


def test_the_dot_column_cannot_grow_past_its_share_of_the_row() -> None:
    row = _rule(CSS, ".signal-row")
    assert "minmax(0, 2fr)" in row
    assert "minmax(0, 1fr)" in CSS  # the narrow-screen override keeps the same guarantee


def test_negative_control_the_old_rules_are_caught() -> None:
    old_track = CSS.replace("flex-wrap: wrap;", "")
    assert "flex-wrap: wrap" not in _rule(old_track, ".signal-track")
    old_row = CSS.replace("minmax(0, 2fr)", "2fr")
    assert "minmax(0, 2fr)" not in _rule(old_row, ".signal-row")
