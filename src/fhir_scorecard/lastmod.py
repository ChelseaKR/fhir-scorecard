"""The date each sitemap entry may truthfully carry as its ``<lastmod>``.

A ``lastmod`` is a claim that the page changed on that date. The build clock cannot make that
claim: it moves every run whether or not anything the page says moved. So a date here comes
from the data the page itself is made of, and a page with no such date gets none.

The sources, by page:

* an endpoint's own pages (the scorecard, its recorded history, its report) take the latest
  date on which that endpoint was actually checked, from the observation record the page's
  availability line is computed from;
* an aggregate page (an organization, a kind, a cohort, the home page, the coverage and
  readiness pages) takes the latest such date among the endpoints it is about;
* a declared-capabilities page takes the run date its own "Retrieved on the run of" line
  prints, and only where a document was retrieved. A page that says "not retrieved on this
  run" has no data date, because nothing was retrieved;
* everything else (the grading method, the claim and privacy pages, the compliance bundle, the
  per-cohort declaration censuses) is not computed from a dated record here, so it gets no
  ``lastmod`` rather than an invented one.

A date is dropped, not repaired, when it is not a real calendar date or lies after the run
date: a record that claims to have been observed tomorrow is damaged, and a sitemap that
repeats it tells a crawler something the build knows to be false.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import date

from .site import Page

_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

#: Pages whose content is computed from every endpoint this run graded.
AGGREGATE_PATHS = frozenset(
    {
        "",
        "availability",
        "over-time",
        "history",
        "coverage",
        "sbe-coverage",
        "cms-0057-f",
        "ig-readiness",
        "platforms",
        "baseline-delta",
    }
)


def valid_date(value: object, *, not_after: str) -> str | None:
    """``value`` if it is a real ``YYYY-MM-DD`` date no later than ``not_after``, else ``None``."""
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        return None
    try:
        date.fromisoformat(value)
    except ValueError:
        return None
    return value if value <= not_after else None


def latest(dates: Iterable[str | None]) -> str | None:
    """The latest of the dates that exist; ISO dates sort as text."""
    present = [d for d in dates if d is not None]
    return max(present) if present else None


def observed_dates(observations: Mapping[str, Iterable[str]], *, not_after: str) -> dict[str, str]:
    """Per endpoint, the latest valid observation date. Endpoints with none are absent."""
    found: dict[str, str] = {}
    for endpoint_id, dates in observations.items():
        best = latest(valid_date(d, not_after=not_after) for d in dates)
        if best is not None:
            found[endpoint_id] = best
    return found


def lastmod_for(
    path: str,
    *,
    observed: Mapping[str, str],
    groups: Mapping[str, tuple[str, ...]],
    declared_on: Mapping[str, str],
) -> str | None:
    """The ``lastmod`` of the page at ``path``, or ``None`` when no data date backs one."""
    parts = path.split("/")
    if parts[0] == "endpoint" and len(parts) >= 2:
        endpoint_id = parts[1]
        if len(parts) == 2 or (len(parts) == 3 and parts[2] == "report"):
            return observed.get(endpoint_id)
        if parts[2] == "capabilities":
            return declared_on.get(endpoint_id)
        return None
    if parts[0] == "history" and len(parts) == 2:
        return observed.get(parts[1])
    if parts[0] == "over-time" and len(parts) == 2 and parts[1].isdigit():
        return latest(observed.values())
    if path in groups:
        return latest(observed.get(i) for i in groups[path])
    if path in AGGREGATE_PATHS:
        return latest(observed.values())
    return None


def stamp(
    pages: list[Page],
    *,
    observed: Mapping[str, str],
    groups: Mapping[str, tuple[str, ...]],
    declared_on: Mapping[str, str],
) -> list[Page]:
    """``pages`` with ``lastmod`` set wherever :func:`lastmod_for` has a date."""
    return [
        replace(
            page,
            lastmod=lastmod_for(
                page.path, observed=observed, groups=groups, declared_on=declared_on
            ),
        )
        for page in pages
    ]
