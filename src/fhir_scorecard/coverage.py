"""How much of the federal-marketplace frame has a publicly checkable FHIR endpoint.

ROADMAP phase 5 listed a coverage tracker and marked it partial: *"which CMS-regulated payers
have a publicly checkable endpoint at all, with the 'documented but unreachable' and 'no public
URL found' populations counted separately and never merged. The denominator now exists ... The
tracker page itself is still open."*

The denominator is `data/frames/qhp-landscape-py2026-individual-medical.csv`: every issuer
selling an individual-market qualified health plan on HealthCare.gov, as CMS enumerates them.
The frame is national; the review proceeds a state at a time, which is why a fourth population
exists and why it is the one that matters most.

**Four populations, and no two of them may be added together.**

``VERIFIED``
    The organization publishes a base URL this project retrieved a CapabilityStatement from.

``DOCUMENTED_UNREACHABLE``
    The organization publishes a base URL in its own materials and this project could not
    retrieve a document from it. A finding about the public record, and the reason the registry
    keeps such an entry instead of pruning it.

``NO_PUBLIC_URL_FOUND``
    A review retrieved the organization's own documentation and found no base URL a stranger
    could read.

``NOT_YET_REVIEWED``
    Nobody has looked yet. **This is a fact about this project, never about the issuer**, and
    `docs/SAMPLING-FRAME.md` says so in those words. Merging it into any of the three above
    would publish this project's backlog as an issuer's silence.

That last rule is enforced rather than trusted: :func:`publishing_rate` refuses a set
containing an unreviewed organization instead of dividing by it. A rate over a partly reviewed
frame is not a coverage rate, and the only safe way to prevent one is to make it unrepresentable.

Every classification here is read from committed data and nothing else. The basis for the first
two comes from ``registry.Endpoint.verification_basis``, whose values and default are defined
and documented in that module; the third from a cohort member's exclusion record; the fourth
from the absence of a review covering that frame row. Nothing is inferred from a name, a
hostname, or a URL path.

**The join key is (state, issuer name), never the issuer name alone.** The frame's unit is a
state-issuer: a national carrier appears once per state it sells in, and CMS names corporate
siblings separately. Joining on the name alone credited 23 states with a review that only Texas
and Florida received, and would have published an Alabama issuer's status on the strength of
reading a Texas issuer's developer portal. Which frame rows a cohort reviewed is therefore read
from that cohort's own committed roster CSV, the file
``tests/test_plan_evidence.py`` already pins to be an exact state-slice of the national frame,
rather than from a state code written down here.

That key governs **which review is published**, not only whether a row counts as reviewed. Three
roster names sit in both the Texas and the Florida cohort, and a lookup keyed on the name alone
returned whichever cohort loaded last, so Florida's rows carried Texas's review text. The two
halves of the join are kept together in :func:`_members_by_row` for that reason.
"""

from __future__ import annotations

import csv
import html
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from fhir_scorecard.cohort import Cohort, CohortMember
from fhir_scorecard.conditions import CONDITION_HEADINGS, CONDITIONS, SIDES, condition_of
from fhir_scorecard.registry import Endpoint
from fhir_scorecard.site import Page, json_ld
from fhir_scorecard.statistics import Estimate, Proportion, estimate_proportion

#: Site path of the coverage tracker, and its machine-readable API path.
COVERAGE_PATH = "coverage"
COVERAGE_API_PATH = "api/coverage.json"
SBE_COVERAGE_PATH = "sbe-coverage"
SBE_COVERAGE_API_PATH = "api/sbe-coverage.json"
US_MAP_PATH = "map"

#: Small-cell suppression floor for named-organization publishing shares (ADR 0010, matching
#: mrf-honest ADR 0007). Below 20 reviewed organizations a 95% Wilson interval spans more than
#: 0.401 of the scale, so counts are published without a percentage.
ORG_SHARE_SUPPRESSION_THRESHOLD = 20

#: How a cohort's committed roster file is named beside its cohort JSON. The stem either side
#: of it is the cohort id, which is what ties a roster's rows to the members that reviewed them.
ROSTER_SUFFIX = ".roster.csv"
SBE_ROSTER_SUFFIX = ".sbe-roster.csv"

VERIFIED = "verified"
DOCUMENTED_UNREACHABLE = "documented_unreachable"
NO_PUBLIC_URL_FOUND = "no_public_url_found"
NOT_YET_REVIEWED = "not_yet_reviewed"

#: Every population, in the order the page presents them, with the sentence that defines each.
#: A classification outside this map is a bug, which :func:`classify` asserts.
POPULATIONS: dict[str, str] = {
    VERIFIED: "publishes a base URL a CapabilityStatement was retrieved from",
    DOCUMENTED_UNREACHABLE: (
        "publishes a base URL in its own materials that did not answer on the date it was checked"
    ),
    NO_PUBLIC_URL_FOUND: (
        "was reviewed, and no base URL a stranger could read was found in its own documentation"
    ),
    NOT_YET_REVIEWED: (
        "has not been reviewed by this project. A fact about this project's progress, never "
        "about what the organization publishes"
    ),
}

_SVG_ROWS: tuple[tuple[str, str, str], ...] = (
    (VERIFIED, "Verified (live CapabilityStatement)", "#1d4ed8"),
    (DOCUMENTED_UNREACHABLE, "Documented, did not answer", "#b45309"),
    (NO_PUBLIC_URL_FOUND, "Reviewed, no public base URL", "#475569"),
    (NOT_YET_REVIEWED, "Not yet reviewed", "#94a3b8"),
)

#: The three populations a review can produce. The fourth is the absence of a review.
REVIEWED_POPULATIONS: tuple[str, ...] = (VERIFIED, DOCUMENTED_UNREACHABLE, NO_PUBLIC_URL_FOUND)


@dataclass(frozen=True)
class FrameOrg:
    """One organization on the frame, and which population it falls in."""

    state: str
    roster_name: str
    population: str
    detail: str
    #: ``(endpoint id, condition)`` for each surface this organization lists that did not
    #: answer on the publishing run, in registry order (#117).
    #:
    #: Only ever populated for :data:`DOCUMENTED_UNREACHABLE`, because it is only that
    #: population whose one label covers several different facts. A ``VERIFIED`` organization
    #: may also list a surface that did not answer -- it is counted as verified on its best
    #: evidenced one -- and that surface is deliberately absent here: this is a breakdown *of*
    #: the documented-unreachable population, not a second census of every failed probe.
    surfaces: tuple[tuple[str, str], ...] = ()

    @property
    def reviewed(self) -> bool:
        return self.population != NOT_YET_REVIEWED


def read_frame(path: Path) -> list[tuple[str, str]]:
    """(state code, issuer name) for every row of a committed frame or roster CSV, in file order."""
    with path.open(newline="", encoding="utf-8") as handle:
        return [(row["state_code"], row["issuer_name"]) for row in csv.DictReader(handle)]


def read_reviewed_rows_by_cohort(
    cohort_dir: Path, *, suffix: str = ROSTER_SUFFIX
) -> dict[str, frozenset[tuple[str, str]]]:
    """Every (state, issuer name) a committed cohort roster covers, kept per cohort.

    Per cohort rather than pooled into one set, because two questions have to be answered and a
    pooled set answers only the first: *was this row reviewed*, and *which cohort reviewed it*.
    The second is what decides whose review may be published against the row, and losing it is
    how one state's review came to be published under another state's heading.

    The key is the roster file's stem, which is the cohort id: ``texas-marketplace.json`` and
    ``texas-marketplace.roster.csv`` (or ``colorado-sbe.json`` and
    ``colorado-sbe.sbe-roster.csv`` when ``suffix=SBE_ROSTER_SUFFIX``). :func:`classify` reads
    it back through ``cohort_id``, so a roster naming no loaded cohort contributes rows no
    member can answer for, and those rows stay unreviewed rather than picking up somebody
    else's review.

    A cohort with no matching roster CSV beside it - California's, whose frame is a state's own
    program roster rather than a slice of the federal file - contributes nothing here,
    correctly: its members are not rows of this frame.
    """
    return {
        roster.name[: -len(suffix)]: frozenset(read_frame(roster))
        for roster in sorted(cohort_dir.glob("*" + suffix))
    }


def _population_for(
    member_endpoints: tuple[str, ...],
    endpoints: dict[str, Endpoint],
    failure_kinds: Mapping[str, tuple[str, ...]],
) -> tuple[str, str, tuple[tuple[str, str], ...]]:
    """The population, the sentence behind it, and the condition of each unanswered surface.

    An organization with more than one surface is counted on its best-evidenced one. Publishing
    a Provider Directory that answers is a checkable endpoint whatever the Patient Access URL
    did, and counting the organization twice would break the frame's denominator.

    The third return value is the #117 breakdown, and it is empty for every population except
    ``DOCUMENTED_UNREACHABLE``. Two observations are being kept apart here and neither is
    allowed to stand in for the other: the *population* is a curation record --- on what basis
    the entry earned its place in ``data/registry.json``, carried with the date a person
    established it --- while the *condition* is what the publishing run saw today. A surface can
    be ``publisher_documented`` and answering, or ``live_capability`` and silent this morning.
    So the condition is reported as a property of the run, dated on the page as such, and never
    used to move an organization between populations.
    """
    listed = [e for e in member_endpoints if e in endpoints]
    bases = [endpoints[e].verification_basis for e in listed]
    if any(basis == "live_capability" for basis in bases):
        live = sum(1 for basis in bases if basis == "live_capability")
        return (
            VERIFIED,
            f"{live} of {len(bases)} listed surfaces answered when they were checked",
            (),
        )
    return (
        DOCUMENTED_UNREACHABLE,
        f"{len(bases)} listed {'surface' if len(bases) == 1 else 'surfaces'}, "
        "each published by the organization and not retrievable on the date it was checked",
        tuple((e, condition_of(tuple(failure_kinds.get(e, ())))) for e in listed),
    )


def _members_by_row(
    cohorts: tuple[Cohort, ...],
    reviewed_rows: Mapping[str, frozenset[tuple[str, str]]],
) -> dict[tuple[str, str], CohortMember]:
    """(state, issuer name) -> the member of the cohort that reviewed *that row*.

    Keyed on the pair on both sides, which is the whole point. Keyed on ``roster_name`` alone
    and built across every cohort at once, this map held one member per name for the whole
    frame, and the last cohort to load won every name two cohorts shared. ``load_cohort_dir``
    sorts by filename, so ``texas-marketplace.json`` loaded after ``florida-marketplace.json``
    and Florida's rows for Cigna Healthcare, Molina Healthcare and UnitedHealthcare published
    Texas's review. Molina's two exclusion reasons are materially different findings about two
    different developer portals, and Florida's was never published anywhere.

    A member may only answer for the rows its own cohort's roster covers, so the rows come from
    that cohort's entry in ``reviewed_rows`` and never from the pooled set.
    """
    by_row: dict[tuple[str, str], CohortMember] = {}
    for cohort in cohorts:
        by_name = {m.roster_name: m for m in cohort.members if m.roster_name}
        for row in sorted(reviewed_rows.get(cohort.cohort_id, frozenset())):
            member = by_name.get(row[1])
            if member is not None:
                by_row[row] = member
    return by_row


def classify(
    frame: list[tuple[str, str]],
    cohorts: tuple[Cohort, ...],
    endpoints: list[Endpoint],
    reviewed_rows: Mapping[str, frozenset[tuple[str, str]]],
    failure_kinds: Mapping[str, tuple[str, ...]] | None = None,
) -> list[FrameOrg]:
    """Every frame row assigned to exactly one population.

    Joined on ``(state, roster_name)``: the state code and the name the roster's publisher
    prints, both kept verbatim on both sides, and on *both* halves of the join. ``reviewed_rows``
    comes from the committed cohort roster CSVs, per cohort, so a member can only answer for the
    frame rows its own cohort actually reviewed. A join on the name alone puts a national
    carrier's Texas review against its rows in twenty-two other states; a join on this project's
    own normalization of a name would give the frame a denominator only this project could
    reproduce. Both are the defect ``docs/SAMPLING-FRAME.md`` exists to prevent.
    """
    by_id = {endpoint.endpoint_id: endpoint for endpoint in endpoints}
    members = _members_by_row(cohorts, reviewed_rows)
    kinds = failure_kinds or {}
    classified = []
    for state, issuer_name in frame:
        # Reviewed-ness is a property of the (state, issuer) row, not of the name, and so is the
        # review itself. A row no member of the cohort that reviewed it answers for is unreviewed.
        member = members.get((state, issuer_name))
        surfaces: tuple[tuple[str, str], ...] = ()
        if member is None:
            population, detail = NOT_YET_REVIEWED, "no review has been recorded for this state"
        elif member.endpoint_ids:
            population, detail, surfaces = _population_for(member.endpoint_ids, by_id, kinds)
        else:
            reason = member.exclusion.reason if member.exclusion else ""
            population, detail = NO_PUBLIC_URL_FOUND, reason
        classified.append(FrameOrg(state, issuer_name, population, detail, surfaces))
    return classified


def counts(orgs: list[FrameOrg]) -> dict[str, int]:
    """How many organizations fall in each population, every population present even at zero."""
    counted = Counter(org.population for org in orgs)
    return {population: counted.get(population, 0) for population in POPULATIONS}


def publishing_rate(orgs: list[FrameOrg]) -> tuple[int, int]:
    """(verified, denominator) over reviewed organizations only.

    Raises if handed an unreviewed organization. A rate whose denominator mixes "we looked and
    found nothing" with "nobody looked" is not a coverage rate, and the only reliable way to
    stop one being published is to refuse to compute it. ``docs/SAMPLING-FRAME.md``: the two
    "must never be merged".
    """
    unreviewed = [org for org in orgs if not org.reviewed]
    if unreviewed:
        raise ValueError(
            f"publishing_rate was given {len(unreviewed)} unreviewed "
            f"{'organization' if len(unreviewed) == 1 else 'organizations'} "
            f"(first: {unreviewed[0].state} {unreviewed[0].roster_name!r}). An unreviewed "
            "organization has no publishing outcome to put in a numerator or a denominator"
        )
    return sum(1 for org in orgs if org.population == VERIFIED), len(orgs)


def publishing_estimate(
    orgs: list[FrameOrg], *, threshold: int = ORG_SHARE_SUPPRESSION_THRESHOLD
) -> Estimate:
    """95% Wilson interval (with FPC on partial reviews) or stated refusal over reviewed rows.

    Unreviewed rows are excluded from both numerator and denominator and supply only the finite
    frame size ``universe_size=len(orgs)`` when ``len(reviewed) < len(orgs)`` (ADR 0010).
    """
    reviewed = [org for org in orgs if org.reviewed]
    if not reviewed:
        return estimate_proportion(numerator=0, denominator=0, threshold=threshold)
    verified, denominator = publishing_rate(reviewed)
    return estimate_proportion(
        numerator=verified,
        denominator=denominator,
        threshold=threshold,
        universe_size=len(orgs),
    )


def coverage_json(
    orgs: list[FrameOrg],
    *,
    generated_at: str,
    origin: str,
    path: str = COVERAGE_PATH,
) -> str:
    """Machine-readable coverage census and Wilson interval estimate (ADR 0010)."""
    tally = counts(orgs)
    reviewed = [org for org in orgs if org.reviewed]
    estimate = publishing_estimate(orgs)
    by_state: dict[str, list[FrameOrg]] = {}
    for org in orgs:
        by_state.setdefault(org.state, []).append(org)
    return json.dumps(
        {
            "generated_at": generated_at,
            "url": f"{origin.rstrip('/')}/{path}/",
            "frame_organizations": len(orgs),
            "frame_states": len({org.state for org in orgs}),
            "reviewed_organizations": len(reviewed),
            "reviewed_states": len({org.state for org in reviewed}),
            "suppression_threshold": ORG_SHARE_SUPPRESSION_THRESHOLD,
            "populations": tally,
            "verified_publishing_share": estimate.as_dict(),
            "states": {
                state: {
                    "frame_organizations": len(rows),
                    "populations": counts(rows),
                    "verified_publishing_share": publishing_estimate(rows).as_dict(),
                }
                for state, rows in sorted(by_state.items())
            },
        },
        indent=2,
        sort_keys=True,
    )


def unreachable_surfaces(orgs: list[FrameOrg]) -> list[tuple[FrameOrg, str, str]]:
    """Every listed surface of every documented-unreachable organization, with its condition.

    One row per surface rather than per organization, and that is the whole reason this is a
    separate cut of the data. The populations count organizations, and an organization is in
    exactly one of them; conditions belong to surfaces, and one organization can list two that
    failed differently. Counting organizations by condition would either double-count one, or
    pick a condition for it, and picking is the thing #117 exists to stop.
    """
    return [
        (org, endpoint_id, condition)
        for org in orgs
        if org.population == DOCUMENTED_UNREACHABLE
        for endpoint_id, condition in org.surfaces
    ]


def condition_counts(orgs: list[FrameOrg]) -> dict[str, int]:
    """How many documented-unreachable *surfaces* were in each condition, every one present.

    Present even at zero, like :func:`counts`, so a condition that stopped occurring reads as
    zero occurrences rather than disappearing from the page.
    """
    counted = Counter(condition for _, _, condition in unreachable_surfaces(orgs))
    return {condition: counted.get(condition, 0) for condition in CONDITIONS}


def subtotal(orgs: list[FrameOrg], conditions: Sequence[str]) -> int:
    """How many surfaces are in the given conditions, refusing a total that spans two sides.

    The refusal is the point, and it is the same shape as :func:`publishing_rate`'s. #117 exists
    because "the surface answered and declined this request" and "the public record produced no
    document" were published as one number about a named organization. Grouping them for
    presentation is fine --- that is what :data:`CONDITIONS` does --- but *adding* them
    reconstructs exactly the merged figure, one level up, where it is harder to notice. The only
    reliable way to stop that being published is to make it unrepresentable.

    ``neither`` is a side of its own and cannot be added to either of the others: an
    unclassified condition, a disagreement between vantages, and a surface this build has no
    result for are each evidence about this project's reading, not about the organization.
    """
    unknown = [condition for condition in conditions if condition not in SIDES]
    if unknown:
        raise ValueError(f"not conditions this module publishes: {sorted(unknown)}")
    sides = {SIDES[condition] for condition in conditions}
    if len(sides) > 1:
        raise ValueError(
            f"subtotal was asked for one number over conditions on {len(sides)} sides "
            f"({', '.join(sorted(sides))}). A surface that answered and declined this request "
            "and a surface that produced no document are different findings about different "
            "things, and a count covering both is the merge #117 exists to prevent"
        )
    wanted = set(conditions)
    return sum(1 for _, _, condition in unreachable_surfaces(orgs) if condition in wanted)


def _condition_rows(orgs: list[FrameOrg]) -> str:
    tally = condition_counts(orgs)
    return "".join(
        f'<tr><th scope="row">{html.escape(CONDITION_HEADINGS[condition])}</th>'
        f"<td>{tally[condition]}</td><td>{html.escape(meaning)}</td></tr>"
        for condition, meaning in CONDITIONS.items()
    )


def _surface_rows(orgs: list[FrameOrg]) -> str:
    rows = sorted(
        unreachable_surfaces(orgs),
        key=lambda row: (row[0].state, row[0].roster_name.lower(), row[1]),
    )
    return "".join(
        f'<tr><th scope="row">{html.escape(org.roster_name)}</th>'
        f"<td>{html.escape(org.state)}</td>"
        f"<td><code>{html.escape(endpoint_id)}</code></td>"
        f"<td>{html.escape(CONDITION_HEADINGS[condition])}</td></tr>"
        for org, endpoint_id, condition in rows
    )


def _conditions_section(orgs: list[FrameOrg]) -> str:
    """The #117 breakdown, or a sentence saying why there is none.

    Absent rather than empty when this build has no surfaces to break down: a table of zeros
    under a heading about conditions reads as "every condition was checked and none occurred",
    which is a measurement, and it would not be one.
    """
    surfaces = unreachable_surfaces(orgs)
    if not surfaces:
        return (
            "<p>No organization in this population lists a surface on this build, so there is "
            "no condition to report.</p>"
        )
    return f"""<p>What "did not answer" was, for each of the {len(surfaces)} listed
{"surface" if len(surfaces) == 1 else "surfaces"} these organizations publish. This is a
property of the publishing run, not of the curation record above: the population says on what
basis the entry earned its place in the registry, and the condition says what the surface did
on the day this page was generated.</p>
<div class="usa-alert usa-alert--info usa-alert--slim"><div class="usa-alert__body">
<p class="usa-alert__text">These counts are never added to each other. A surface that answered
and declined this request and a surface that produced no document are different facts about
different things, and one number covering both is what this breakdown exists to replace. This
project does not read either condition as a choice or as a defect; it reports the condition it
observed, and the counts below are of surfaces, not of organizations.</p>
</div></div>
<table class="usa-table usa-table--striped">
<caption>Listed surfaces of documented-unreachable organizations, by observed condition</caption>
<thead><tr><th scope="col">Condition</th><th scope="col">Surfaces</th>
<th scope="col">What it means</th></tr></thead>
<tbody>{_condition_rows(orgs)}</tbody></table>
<div class="usa-table-container--scrollable" tabindex="0" role="region"
aria-label="Documented-unreachable surfaces and their conditions">
<table class="usa-table usa-table--striped">
<caption>Each listed surface and the condition observed on this run</caption>
<thead><tr><th scope="col">Organization</th><th scope="col">State</th>
<th scope="col">Endpoint</th><th scope="col">Condition</th></tr></thead>
<tbody>{_surface_rows(orgs)}</tbody></table></div>"""


def _state_rows(orgs: list[FrameOrg]) -> str:
    by_state: dict[str, list[FrameOrg]] = {}
    for org in orgs:
        by_state.setdefault(org.state, []).append(org)
    rows = []
    for state in sorted(by_state):
        in_state = by_state[state]
        tally = counts(in_state)
        reviewed = [org for org in in_state if org.reviewed]
        status = f"{len(reviewed)} of {len(in_state)} reviewed" if reviewed else "not yet reviewed"
        cells = "".join(f"<td>{tally[population]}</td>" for population in REVIEWED_POPULATIONS)
        rows.append(
            f'<tr><th scope="row">{html.escape(state)}</th><td>{len(in_state)}</td>'
            f"{cells}<td>{tally[NOT_YET_REVIEWED]}</td><td>{html.escape(status)}</td></tr>"
        )
    return "".join(rows)


def _population_list(orgs: list[FrameOrg], population: str) -> str:
    named = sorted(
        (org for org in orgs if org.population == population),
        key=lambda org: (org.state, org.roster_name.lower()),
    )
    if not named:
        return "<p>No organization on the reviewed part of the frame is in this population.</p>"
    items = "".join(
        f"<li><strong>{html.escape(org.roster_name)}</strong> ({html.escape(org.state)})"
        + (f": {html.escape(org.detail)}" if org.detail else "")
        + "</li>"
        for org in named
    )
    return f"<ul>{items}</ul>"


def _svg_bar_row(label: str, count: int, total: int, y: int, color: str, *, extra: str = "") -> str:
    track_x, track_w = 248, 290
    bar_w = round(track_w * count / total) if total and count else 0
    bar = (
        f'<rect x="{track_x}" y="{y}" width="{bar_w}" height="18" rx="4" fill="{color}"/>'
        if bar_w
        else ""
    )
    suffix = f" {html.escape(extra)}" if extra else ""
    return (
        f'<text x="20" y="{y + 13}" fill="#0f172a" font-size="12.5" font-weight="600">'
        f"{html.escape(label)}</text>"
        f'<rect x="{track_x}" y="{y}" width="{track_w}" height="18" rx="4" fill="#e2e8f0"/>'
        f"{bar}"
        f'<text x="{track_x + track_w + 12}" y="{y + 13}" fill="#0f172a" font-size="12.5" '
        f'font-weight="700">{count}{suffix}</text>'
    )


def coverage_svg(
    orgs: list[FrameOrg],
    *,
    standalone: bool = False,
    heading: str = "PY2026 Federal Marketplace Public FHIR Endpoint Census",
    jurisdiction_noun: str = "HealthCare.gov states",
    source_note: str = (
        "Source: CMS QHP Landscape PY2026 Individual Medical frame + committed state cohort reviews."
    ),
) -> str:
    """Deterministic zero-JS SVG comparison of the four separate frame populations."""
    tally = counts(orgs)
    total = len(orgs)
    reviewed = [org for org in orgs if org.reviewed]
    states = len({org.state for org in orgs})
    reviewed_states = len({org.state for org in reviewed})
    estimate = publishing_estimate(orgs)
    ci_note = (
        f"({estimate.point * 100:.1f}%; 95% CI {estimate.low * 100:.1f}%-{estimate.high * 100:.1f}%)"
        if isinstance(estimate, Proportion)
        else ""
    )
    rows_svg = "".join(
        _svg_bar_row(
            label,
            tally[pop],
            total,
            72 + idx * 36,
            color,
            extra=ci_note if pop == VERIFIED else "",
        )
        for idx, (pop, label, color) in enumerate(_SVG_ROWS)
    )
    summary = (
        f"Four separate populations across {total} state-issuer organizations in {states} states "
        f"({len(reviewed)} reviewed in {reviewed_states} states): "
        f"{tally[VERIFIED]} verified, {tally[DOCUMENTED_UNREACHABLE]} documented unreachable, "
        f"{tally[NO_PUBLIC_URL_FOUND]} reviewed with no public base URL, "
        f"{tally[NOT_YET_REVIEWED]} not yet reviewed."
    )
    xmlns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    style = "" if standalone else ' style="max-width:100%;height:auto;margin:0.75rem 0 1.25rem;"'
    return (
        f'<svg{xmlns} viewBox="0 0 720 232" role="img" '
        f'aria-label="{html.escape(summary)}"{style} '
        'font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif">'
        '<rect x="1" y="1" width="718" height="230" rx="8" fill="#f8fafc" stroke="#cbd5e1"/>'
        '<text x="20" y="28" fill="#0f172a" font-size="15" font-weight="700">'
        f"{html.escape(heading)}</text>"
        '<text x="20" y="48" fill="#475569" font-size="12">'
        f"{len(reviewed)} of {total} state-issuer organizations reviewed across "
        f"{reviewed_states} of {states} {html.escape(jurisdiction_noun)} (four populations, never summed)"
        "</text>"
        f"{rows_svg}"
        '<text x="20" y="220" fill="#64748b" font-size="11">'
        f"{html.escape(source_note)}"
        "</text></svg>"
    )


def _headline_and_tail(orgs: list[FrameOrg]) -> tuple[str, str]:
    tally = counts(orgs)
    reviewed = [org for org in orgs if org.reviewed]
    if reviewed:
        verified, denominator = publishing_rate(reviewed)
        estimate = publishing_estimate(orgs)
        interval_clause = (
            f" ({estimate.point * 100:.1f}%, {estimate.confidence * 100:.0f}% Wilson score "
            f"interval {estimate.low * 100:.1f}% to {estimate.high * 100:.1f}%)"
            if isinstance(estimate, Proportion)
            else f" (percentage suppressed below {ORG_SHARE_SUPPRESSION_THRESHOLD} reviewed organizations)"
        )
        so_far = " so far" if tally[NOT_YET_REVIEWED] else ""
        headline = (
            f"Of the {denominator} organizations reviewed{so_far}, {verified} publish a base URL "
            f"this project retrieved a conformance document from{interval_clause}."
        )
    else:
        headline = (
            "No state on this frame has been reviewed yet, so there is no publishing outcome to "
            "report for any organization on it."
        )
    unreviewed_tail = (
        f" The other {tally[NOT_YET_REVIEWED]} have not been looked at, which is a fact about "
        "this project."
        if tally[NOT_YET_REVIEWED]
        else " Zero organizations on the frame remain unreviewed."
    )
    return headline, unreviewed_tail


#: 12x8 US cartogram grid coordinates ``(col, row)`` for all 50 US states and DC (51 total).
US_TILE_GRID: dict[str, tuple[int, int]] = {
    "AK": (0, 0),
    "ME": (11, 0),
    "VT": (10, 1),
    "NH": (11, 1),
    "WA": (1, 2),
    "ID": (2, 2),
    "MT": (3, 2),
    "ND": (4, 2),
    "MN": (5, 2),
    "IL": (6, 2),
    "WI": (7, 2),
    "MI": (8, 2),
    "NY": (9, 2),
    "RI": (10, 2),
    "MA": (11, 2),
    "OR": (1, 3),
    "NV": (2, 3),
    "WY": (3, 3),
    "SD": (4, 3),
    "IA": (5, 3),
    "IN": (6, 3),
    "OH": (7, 3),
    "PA": (8, 3),
    "NJ": (9, 3),
    "CT": (10, 3),
    "CA": (1, 4),
    "UT": (2, 4),
    "CO": (3, 4),
    "NE": (4, 4),
    "MO": (5, 4),
    "KY": (6, 4),
    "WV": (7, 4),
    "VA": (8, 4),
    "MD": (9, 4),
    "DE": (10, 4),
    "AZ": (2, 5),
    "NM": (3, 5),
    "KS": (4, 5),
    "AR": (5, 5),
    "TN": (6, 5),
    "NC": (7, 5),
    "SC": (8, 5),
    "DC": (9, 5),
    "OK": (4, 6),
    "LA": (5, 6),
    "MS": (6, 6),
    "AL": (7, 6),
    "GA": (8, 6),
    "HI": (0, 7),
    "TX": (4, 7),
    "FL": (8, 7),
}


def _tile_fill(verified: int, total: int) -> str:
    if total <= 0:
        return "#64748b"
    if verified == 0:
        return "#92400e"
    ratio = verified / total
    if ratio >= 0.60:
        return "#1e3a8a"
    if ratio >= 0.35:
        return "#1d4ed8"
    return "#334155"


def _state_cohort_map(cohorts: Sequence[Cohort]) -> dict[str, str]:
    by_state: dict[str, str] = {}
    for c in cohorts:
        if c.cohort_id == "california":
            by_state["CA"] = "california"
        for m in c.members:
            for prog in m.programs:
                if (prog.endswith("-marketplace") and len(prog) == 14) or (
                    prog.endswith("-sbe") and len(prog) == 6
                ):
                    by_state.setdefault(prog[:2].upper(), c.cohort_id)
    return by_state


def _jurisdiction_cells(
    ffe_orgs: Sequence[FrameOrg],
    sbe_orgs: Sequence[FrameOrg],
    cohorts: Sequence[Cohort],
) -> dict[str, tuple[str, int, int, str]]:
    """Map state code -> ``(frame_tag, verified_count, total_count, cohort_id)``."""
    cohort_of = _state_cohort_map(cohorts)
    cells: dict[str, tuple[str, int, int, str]] = {}
    for tag, group in (("FFE", ffe_orgs), ("SBE", sbe_orgs)):
        by_st: dict[str, list[FrameOrg]] = {}
        for org in group:
            by_st.setdefault(org.state, []).append(org)
        for st, rows in by_st.items():
            ver = sum(1 for r in rows if r.population == VERIFIED)
            cells[st] = (tag, ver, len(rows), cohort_of.get(st, ""))
    for c in cohorts:
        if c.cohort_id == "california":
            cells["CA"] = ("CA", len(c.included), len(c.members), "california")
    return cells


def us_map_svg(
    ffe_orgs: Sequence[FrameOrg],
    sbe_orgs: Sequence[FrameOrg],
    cohorts: Sequence[Cohort],
    *,
    standalone: bool = False,
) -> str:
    """Zero-JS 51-jurisdiction US cartogram tile map across FFE (30), SBE (20), and CA (1)."""
    cells = _jurisdiction_cells(ffe_orgs, sbe_orgs, cohorts)
    if len(cells) < 51:
        return ""
    tot_ver = sum(v for _, v, _, _ in cells.values())
    tot_orgs = sum(n for _, _, n, _ in cells.values())
    tiles: list[str] = []
    for st, (col, row) in sorted(US_TILE_GRID.items()):
        tag, ver, total, cid = cells[st]
        x = 18 + col * 60
        y = 64 + row * 50
        fill = _tile_fill(ver, total)
        stroke = "#fcd34d" if tag != "FFE" else "#93c5fd"
        inner = (
            f'<rect x="{x}" y="{y}" width="54" height="44" rx="5" fill="{fill}" stroke="{stroke}"/>'
            f'<text x="{x + 27}" y="{y + 18}" fill="#fff" font-size="12" font-weight="700">'
            f"{st}</text>"
            f'<text x="{x + 27}" y="{y + 34}" fill="#e2e8f0" font-size="10.5">{ver}/{total}</text>'
        )
        if not standalone and cid:
            tiles.append(
                f'<a href="/{html.escape(cid)}/" aria-label="{st} ({tag}): {ver}/{total} verified">'
                f"{inner}</a>"
            )
        else:
            tiles.append(inner)
    summary = (
        f"51-jurisdiction US public FHIR endpoint census map (all 50 states and DC): "
        f"{tot_ver} of {tot_orgs} state-program organizations verified across 30 FFE states, "
        "20 SBE jurisdictions, and California."
    )
    xmlns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    interactive = "" if standalone else ' data-interactive-map="true"'
    style = "" if standalone else ' style="max-width:100%;height:auto;margin:0.75rem 0 1.25rem;"'
    return (
        f'<svg{xmlns}{interactive} viewBox="0 0 750 496" role="img" aria-label="{html.escape(summary)}"{style} '
        'font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif">'
        '<rect x="1" y="1" width="748" height="494" rx="8" fill="#0f172a" stroke="#334155"/>'
        '<text x="18" y="26" fill="#f8fafc" font-size="15" font-weight="700">'
        "50-State + DC Public Payer FHIR Discovery Census (Verified / Frame Orgs)</text>"
        '<text x="18" y="45" fill="#cbd5e1" font-size="11.5">'
        f"All 51 US jurisdictions reviewed ({tot_ver} of {tot_orgs} state-program rows verified; "
        "blue border = FFE, gold border = SBE / CA)</text>"
        f'<g text-anchor="middle" stroke-width="1.5">{"".join(tiles)}</g>'
        '<rect x="18" y="472" width="12" height="12" rx="2" fill="#1e3a8a"/>'
        '<text x="35" y="482" fill="#cbd5e1" font-size="11">&gt;=60% verified</text>'
        '<rect x="135" y="472" width="12" height="12" rx="2" fill="#1d4ed8"/>'
        '<text x="152" y="482" fill="#cbd5e1" font-size="11">35%-59%</text>'
        '<rect x="225" y="472" width="12" height="12" rx="2" fill="#334155"/>'
        '<text x="242" y="482" fill="#cbd5e1" font-size="11">1%-34%</text>'
        '<rect x="308" y="472" width="12" height="12" rx="2" fill="#92400e"/>'
        '<text x="325" y="482" fill="#cbd5e1" font-size="11">0% live-verified</text>'
        "</svg>"
    )


def map_page(
    ffe_orgs: Sequence[FrameOrg],
    sbe_orgs: Sequence[FrameOrg],
    cohorts: Sequence[Cohort],
    origin: str,
) -> Page | None:
    """Dedicated 50-state + DC interactive zero-JS SVG map page at ``/map/``."""
    cells = _jurisdiction_cells(ffe_orgs, sbe_orgs, cohorts)
    if len(cells) < 51:
        return None
    svg = us_map_svg(ffe_orgs, sbe_orgs, cohorts)
    tot_ver = sum(v for _, v, _, _ in cells.values())
    tot_orgs = sum(n for _, _, n, _ in cells.values())
    rows = "".join(
        f'<tr><th scope="row">{st}</th><td>{tag}</td><td>{ver}</td><td>{total}</td>'
        f'<td><a href="/{html.escape(cid)}/"><code>/{html.escape(cid)}/</code></a></td></tr>'
        for st, (tag, ver, total, cid) in sorted(cells.items())
    )
    ma_note = (
        ' See also the <a href="/medicare-advantage/">national Medicare Advantage '
        "parent-organization cohort</a>."
        if any(c.cohort_id == "medicare-advantage" for c in cohorts)
        else ""
    )
    body = f"""
<nav class="usa-breadcrumb" aria-label="Breadcrumbs"><ol class="usa-breadcrumb__list">
<li class="usa-breadcrumb__list-item">
<a href="/" class="usa-breadcrumb__link"><span>Home</span></a></li>
<li class="usa-breadcrumb__list-item usa-current" aria-current="page">
<span>50-state + DC coverage map</span></li>
</ol></nav>
<p class="eyebrow">51-jurisdiction national overview</p>
<h1>50-state and District of Columbia public FHIR discovery map</h1>
<p class="lede">Every US state and DC is covered by a fixed public issuer roster: 30
HealthCare.gov states (<a href="/{COVERAGE_PATH}/">federal-marketplace census</a>), 20
State-Based Exchange jurisdictions (<a href="/{SBE_COVERAGE_PATH}/">SBE census</a>), and
<a href="/california/">California</a> ({tot_ver} of {tot_orgs} state-program rows verified from a
retrieved CapabilityStatement).{ma_note}</p>
<div class="usa-alert usa-alert--info usa-alert--slim"><div class="usa-alert__body">
<p class="usa-alert__text">Select any tile below to open that jurisdiction's curated cohort page.
The three frames have distinct regulatory hooks (45 CFR 156.221 on HealthCare.gov, Medicaid
managed care in Medi-Cal, and <code>none-through-this-roster</code> on State-Based Exchanges) and
keep their formal statistical intervals separate on <a href="/{COVERAGE_PATH}/">/{
        COVERAGE_PATH
    }/</a>
and <a href="/{SBE_COVERAGE_PATH}/">/{SBE_COVERAGE_PATH}/</a>.</p>
</div></div>
{svg}
<h2>All 51 jurisdictions</h2>
<table class="usa-table usa-table--striped">
<caption>50 US states and DC by exchange frame and verified public FHIR discovery count</caption>
<thead><tr><th scope="col">Jurisdiction</th><th scope="col">Frame</th>
<th scope="col">Verified</th><th scope="col">Roster orgs</th>
<th scope="col">Cohort page</th></tr></thead>
<tbody>{rows}</tbody></table>
{
        json_ld(
            {
                "@context": "https://schema.org",
                "@type": "Dataset",
                "name": "50-state and DC public payer FHIR discovery census map",
                "description": (
                    "Zero-JS 51-jurisdiction US map of verified public FHIR endpoint discovery "
                    "across 30 HealthCare.gov states, 20 State-Based Exchanges, and California."
                ),
                "url": f"{origin}/{US_MAP_PATH}/",
                "isAccessibleForFree": True,
            }
        )
    }
"""
    return Page(
        path=US_MAP_PATH,
        title="50-state + DC public payer FHIR discovery map",
        description=(
            f"All 50 US states and DC mapped across fixed public issuer rosters ({tot_ver} of "
            f"{tot_orgs} state-program rows verified from a live CapabilityStatement)."
        ),
        body=body,
        priority="0.8",
    )


def sbe_page(
    orgs: list[FrameOrg],
    origin: str,
    *,
    us_map_html: str = "",
) -> Page:
    """Coverage tracker for the 20 non-California State-Based Exchange jurisdictions."""
    tally = counts(orgs)
    reviewed = [org for org in orgs if org.reviewed]
    states = {org.state for org in orgs}
    reviewed_states = {org.state for org in reviewed}
    headline, unreviewed_tail = _headline_and_tail(orgs)
    svg = coverage_svg(
        orgs,
        heading="PY2026 State-Based Exchange Public FHIR Endpoint Census",
        jurisdiction_noun="State-Based Exchange jurisdictions",
        source_note=(
            "Source: CMS PY2026 SBE QHP PUFs + URR Worksheet 1 frame + committed SBE cohort reviews."
        ),
    )
    pop_rows = "".join(
        f'<tr><th scope="row">{html.escape(population.replace("_", " "))}</th>'
        f"<td>{tally[population]}</td><td>{html.escape(meaning)}</td></tr>"
        for population, meaning in POPULATIONS.items()
    )
    body = f"""
<nav class="usa-breadcrumb" aria-label="Breadcrumbs"><ol class="usa-breadcrumb__list">
<li class="usa-breadcrumb__list-item">
<a href="/" class="usa-breadcrumb__link"><span>Home</span></a></li>
<li class="usa-breadcrumb__list-item usa-current" aria-current="page">
<span>State-based exchange coverage</span></li>
</ol></nav>
<p class="eyebrow">State-based exchange coverage</p>
<h1>How much of the State-Based Exchange individual market has a publicly checkable FHIR endpoint</h1>
<p class="lede">{headline} That figure is over the reviewed part of the PY2026 State-Based
Exchange frame: {len(reviewed)} of {len(orgs)} state-issuer organizations, across
{len(reviewed_states)} of {len(states)} jurisdictions.{unreviewed_tail}</p>
<div class="usa-alert usa-alert--info usa-alert--slim"><div class="usa-alert__body">
<p class="usa-alert__text">Tracked separately from the <a href="/{COVERAGE_PATH}/">30-state
HealthCare.gov federal-marketplace census</a> on purpose: CMS-9115-F's qualified-health-plan
prong (45 CFR 156.221) reaches issuers on the federally-facilitated exchanges, whereas these 20
jurisdictions (plus <a href="/california/">California</a>) operate State-Based Exchanges. Every
member here carries <code>obligation_basis: none-through-this-roster</code>, and the four
populations below are never summed.</p>
</div></div>
<h2>The four populations</h2>
{svg}
{f"<h2>All 50 states and DC at a glance</h2>{us_map_html}" if us_map_html else ""}
<table class="usa-table usa-table--striped">
<caption>Organizations on the CMS PY2026 State-Based Exchange QHP + URR Individual Medical frame</caption>
<thead><tr><th scope="col">Population</th><th scope="col">Organizations</th>
<th scope="col">What it means</th></tr></thead>
<tbody>{pop_rows}</tbody></table>
<h2>By jurisdiction</h2>
<table class="usa-table usa-table--striped">
<caption>State-Based Exchange frame organizations by jurisdiction and population</caption>
<thead><tr><th scope="col">Jurisdiction</th><th scope="col">On the frame</th>
<th scope="col">Verified</th><th scope="col">Documented, unreachable</th>
<th scope="col">No public URL found</th><th scope="col">Not yet reviewed</th>
<th scope="col">Review status</th></tr></thead>
<tbody>{_state_rows(orgs)}</tbody></table>
<h2>Publishes a base URL that answered</h2>
{_population_list(orgs, VERIFIED)}
<h2>Publishes a base URL that did not answer</h2>
<p>Listed on the issuer's own publication of a base URL whose conformance document could not be
retrieved unauthenticated on the review date.</p>
{_population_list(orgs, DOCUMENTED_UNREACHABLE)}
<h3>What "did not answer" was</h3>
{_conditions_section(orgs)}
<h2>Reviewed, no base URL a stranger could read</h2>
<p>No rule this project reads requires an issuer to print its FHIR base URL where an
unregistered visitor can read it; this records only whether public conformance is independently
checkable without registration.</p>
{_population_list(orgs, NO_PUBLIC_URL_FOUND)}
<h2>Not yet reviewed</h2>
<p>{tally[NOT_YET_REVIEWED]} organizations remain unreviewed on the PY2026 State-Based Exchange
frame. See <a href="https://github.com/ChelseaKR/fhir-scorecard/blob/main/docs/SAMPLING-FRAME.md">the
sampling frame</a>.</p>
{
        json_ld(
            {
                "@context": "https://schema.org",
                "@type": "Dataset",
                "name": "Public FHIR endpoint coverage of the PY2026 State-Based Exchange frame",
                "description": (
                    "Every individual-market medical issuer across the 20 non-California "
                    "State-Based Exchange jurisdictions in CMS's PY2026 SBE QHP Public Use Files "
                    "joined to URR Worksheet 1, assigned to one of four separate populations."
                ),
                "url": f"{origin}/{SBE_COVERAGE_PATH}/",
                "isAccessibleForFree": True,
            }
        )
    }
"""
    return Page(
        path=SBE_COVERAGE_PATH,
        title="State-based exchange coverage: which SBE issuers publish a checkable FHIR endpoint",
        description=(
            f"{len(reviewed)} of {len(orgs)} organizations across {len(states)} State-Based "
            "Exchange jurisdictions reviewed in four separate populations: verified, documented "
            "but unreachable, no public URL found, and not yet reviewed."
        ),
        body=body,
        priority="0.8",
    )


def page(orgs: list[FrameOrg], origin: str) -> Page:
    """The coverage tracker: four populations over the frame, none of them added together."""
    tally = counts(orgs)
    reviewed = [org for org in orgs if org.reviewed]
    states = {org.state for org in orgs}
    reviewed_states = {org.state for org in reviewed}
    headline, unreviewed_tail = _headline_and_tail(orgs)
    body = f"""
<nav class="usa-breadcrumb" aria-label="Breadcrumbs"><ol class="usa-breadcrumb__list">
<li class="usa-breadcrumb__list-item">
<a href="/" class="usa-breadcrumb__link"><span>Home</span></a></li>
<li class="usa-breadcrumb__list-item usa-current" aria-current="page">
<span>Coverage</span></li>
</ol></nav>
<p class="eyebrow">Coverage</p>
<h1>How much of the federal marketplace has a publicly checkable FHIR endpoint</h1>
<p class="lede">{headline} That figure is over the reviewed part of the frame only:
{len(reviewed)} of {len(orgs)} organizations, in {len(reviewed_states)} of {len(states)} states.{
        unreviewed_tail
    }</p>
<div class="usa-alert usa-alert--info usa-alert--slim"><div class="usa-alert__body">
<p class="usa-alert__text">The four counts below are never added together and never reported as
one number. "Nobody has looked yet" is not evidence about an issuer, and a rate whose
denominator mixed it with "we looked and found nothing" would publish this project's backlog as
an issuer's silence. The code refuses to compute such a rate rather than relying on nobody
asking for one.</p>
</div></div>
<h2>The four populations</h2>
{coverage_svg(orgs)}
<table class="usa-table usa-table--striped">
<caption>Organizations on the CMS QHP Landscape PY2026 Individual Medical frame</caption>
<thead><tr><th scope="col">Population</th><th scope="col">Organizations</th>
<th scope="col">What it means</th></tr></thead>
<tbody>{
        "".join(
            f'<tr><th scope="row">{html.escape(population.replace("_", " "))}</th>'
            f"<td>{tally[population]}</td><td>{html.escape(meaning)}</td></tr>"
            for population, meaning in POPULATIONS.items()
        )
    }</tbody></table>
<h2>By state</h2>
<table class="usa-table usa-table--striped">
<caption>Frame organizations by state and population</caption>
<thead><tr><th scope="col">State</th><th scope="col">On the frame</th>
<th scope="col">Verified</th><th scope="col">Documented, unreachable</th>
<th scope="col">No public URL found</th><th scope="col">Not yet reviewed</th>
<th scope="col">Review status</th></tr></thead>
<tbody>{_state_rows(orgs)}</tbody></table>
<h2>Publishes a base URL that answered</h2>
{_population_list(orgs, VERIFIED)}
<h2>Publishes a base URL that did not answer</h2>
<p>A finding about the public record rather than a gap in this one. Such an endpoint stays
listed and keeps being probed from every vantage, because an entry that was dropped cannot be
corrected.</p>
{_population_list(orgs, DOCUMENTED_UNREACHABLE)}
<h3>What "did not answer" was</h3>
{_conditions_section(orgs)}
<h2>Reviewed, no base URL a stranger could read</h2>
<p>The federal rule these organizations are in frame for does not require an issuer to print
its base URL where an unregistered visitor can read it, so this is not a compliance finding
about anyone. What a missing base URL costs is narrower and worth naming exactly: conformance
stops being checkable by anyone who has not already entered a business relationship with the
plan.</p>
{_population_list(orgs, NO_PUBLIC_URL_FOUND)}
<h2>Not yet reviewed</h2>
<p>{tally[NOT_YET_REVIEWED]} organizations, in the states this project has not reached. Each
state-issuer's documentation has to be found and read by a person, which is why cohorts are
published per state as they are completed rather than all at once. Until a state is reviewed
its issuers are carried here and nowhere else, and never rendered as publishing nothing. See
<a href="https://github.com/ChelseaKR/fhir-scorecard/blob/main/docs/SAMPLING-FRAME.md">the
sampling frame</a>.</p>
{
        json_ld(
            {
                "@context": "https://schema.org",
                "@type": "Dataset",
                "name": "Public FHIR endpoint coverage of the federal marketplace frame",
                "description": (
                    "Every issuer on CMS's QHP Landscape PY2026 Individual Medical file, assigned to one "
                    "of four populations: a verified public FHIR endpoint, a documented endpoint that "
                    "did not answer, no public base URL found by review, or not yet reviewed. The "
                    "documented-unreachable population is broken down by the condition each listed "
                    "surface was observed in, and those conditions are never added together."
                ),
                "url": f"{origin}/{COVERAGE_PATH}/",
                "isAccessibleForFree": True,
            }
        )
    }
"""
    return Page(
        path=COVERAGE_PATH,
        title="Coverage: which marketplace issuers publish a checkable FHIR endpoint",
        description=(
            f"{len(reviewed)} of {len(orgs)} organizations on CMS's federal-marketplace frame "
            "have been reviewed, in four populations that are never added together: verified, "
            "documented but unreachable, no public URL found, and not yet reviewed."
        ),
        body=body,
        priority="0.8",
    )
