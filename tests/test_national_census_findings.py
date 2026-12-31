"""Every figure in the 2026-12-31 national federal-marketplace census brief is recomputed."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from fhir_scorecard.cohort import load_cohort_dir
from fhir_scorecard.coverage import (
    DOCUMENTED_UNREACHABLE,
    NO_PUBLIC_URL_FOUND,
    NOT_YET_REVIEWED,
    VERIFIED,
    classify,
    counts,
    coverage_svg,
    publishing_estimate,
    read_frame,
    read_reviewed_rows_by_cohort,
)
from fhir_scorecard.registry import load_registry
from fhir_scorecard.statistics import Proportion

ROOT = Path(__file__).resolve().parent.parent
FRAME_CSV = ROOT / "data" / "frames" / "qhp-landscape-py2026-individual-medical.csv"
COHORT_DIR = ROOT / "data" / "cohorts"
REGISTRY = ROOT / "data" / "registry.json"
BRIEF_MD = ROOT / "docs" / "findings" / "2026-12-31-national-marketplace-fhir-census.md"
BRIEF_JSON = ROOT / "docs" / "findings" / "2026-12-31-national-marketplace-fhir-census.json"
CENSUS_SVG = ROOT / "docs" / "assets" / "national-marketplace-census-2026.svg"


def _load_universe() -> tuple[list[Any], tuple[Any, ...], list[Any]]:
    endpoints = [e for e in load_registry(REGISTRY) if e.enabled]
    cohorts = load_cohort_dir(COHORT_DIR, frozenset(e.endpoint_id for e in endpoints))
    orgs = classify(
        read_frame(FRAME_CSV),
        cohorts,
        endpoints,
        read_reviewed_rows_by_cohort(COHORT_DIR),
    )
    return endpoints, cohorts, orgs


def _table_rows(markdown: str) -> list[list[str]]:
    return [
        [cell.strip() for cell in line.split("|")]
        for line in markdown.splitlines()
        if line.startswith("|")
    ]


def test_national_census_svg_asset_matches_deterministic_generator() -> None:
    _, _, orgs = _load_universe()
    assert CENSUS_SVG.read_text(encoding="utf-8") == coverage_svg(orgs, standalone=True) + "\n"


def test_national_census_json_matches_committed_frame_and_cohorts() -> None:
    endpoints, cohorts, orgs = _load_universe()
    evidence = json.loads(BRIEF_JSON.read_text(encoding="utf-8"))
    tally = counts(orgs)
    estimate = publishing_estimate(orgs)
    assert isinstance(estimate, Proportion)

    assert evidence["frame_states"] == 30
    assert evidence["frame_organizations"] == len(orgs) == 176
    assert evidence["reviewed_states"] == 30
    assert evidence["reviewed_organizations"] == 176
    assert evidence["populations"] == tally
    assert tally == {
        VERIFIED: 94,
        DOCUMENTED_UNREACHABLE: 9,
        NO_PUBLIC_URL_FOUND: 73,
        NOT_YET_REVIEWED: 0,
    }
    assert evidence["verified_publishing_share"] == estimate.as_dict()

    ep_by_id = {e.endpoint_id: e for e in endpoints}
    mp_cohorts = [c for c in cohorts if c.cohort_id.endswith("-marketplace")]
    mp_eids = sorted({eid for c in mp_cohorts for m in c.included for eid in m.endpoint_ids})
    eid_counts = Counter(eid for c in mp_cohorts for m in c.included for eid in m.endpoint_ids)
    assert evidence["distinct_marketplace_endpoints"] == {
        "total": len(mp_eids),
        "payer": sum(1 for eid in mp_eids if ep_by_id[eid].kind == "payer"),
        "payer_provider_directory": sum(
            1 for eid in mp_eids if ep_by_id[eid].kind == "payer_provider_directory"
        ),
        "live_capability": sum(
            1 for eid in mp_eids if ep_by_id[eid].verification_basis == "live_capability"
        ),
        "publisher_documented": sum(
            1 for eid in mp_eids if ep_by_id[eid].verification_basis == "publisher_documented"
        ),
        "shared_across_multiple_state_rows": sum(1 for n in eid_counts.values() if n > 1),
    }


def test_national_census_markdown_tables_and_wilson_interval_match_evidence() -> None:
    _, _, orgs = _load_universe()
    evidence = json.loads(BRIEF_JSON.read_text(encoding="utf-8"))
    md = BRIEF_MD.read_text(encoding="utf-8")
    flat = " ".join(md.split())
    estimate = publishing_estimate(orgs)
    assert isinstance(estimate, Proportion)

    expected_clause = (
        f"{estimate.point * 100:.1f}% of {len(orgs)} "
        f"(95% Wilson score interval: {estimate.low * 100:.1f}% to {estimate.high * 100:.1f}%)"
    )
    assert expected_clause in flat
    assert "compliance determination" in flat
    assert "not compliant" not in flat.lower()
    assert "non-compliant" not in flat.lower()

    # Check every two-column numeric row in the markdown tables against the JSON evidence.
    two_col_counts = {
        cells[1]: int(cells[2])
        for cells in _table_rows(md)
        if len(cells) >= 4 and re.fullmatch(r"\d+", cells[2]) and len(cells[1]) > 2
    }
    mix = evidence["verified_surface_mix"]
    distinct = evidence["distinct_marketplace_endpoints"]
    assert (
        two_col_counts[
            "Verified (`verified`): publishes a base URL a CapabilityStatement was retrieved from"
        ]
        == evidence["populations"][VERIFIED]
    )
    assert (
        two_col_counts[
            "Documented, unreachable (`documented_unreachable`): publishes a base URL in its own materials that did not answer"
        ]
        == evidence["populations"][DOCUMENTED_UNREACHABLE]
    )
    assert (
        two_col_counts[
            "Reviewed, no public base URL (`no_public_url_found`): documentation reviewed, no unauthenticated base URL printed"
        ]
        == evidence["populations"][NO_PUBLIC_URL_FOUND]
    )
    assert (
        two_col_counts[
            "Not yet reviewed (`not_yet_reviewed`): backlog marker, never attributed to an issuer"
        ]
        == 0
    )
    assert (
        two_col_counts[
            "Both Patient Access and Provider Directory answered with a CapabilityStatement"
        ]
        == mix["both_patient_access_and_provider_directory_live"]
    )
    assert (
        two_col_counts["Patient Access only answered with a CapabilityStatement"]
        == mix["patient_access_only_live"]
    )
    assert (
        two_col_counts["Provider Directory only answered with a CapabilityStatement"]
        == mix["provider_directory_only_live"]
    )
    assert (
        two_col_counts["Total distinct endpoints cited by marketplace cohorts"] == distinct["total"]
    )


def test_national_census_markdown_state_table_matches_every_state_exactly() -> None:
    _, _, orgs = _load_universe()
    by_state: dict[str, list[Any]] = {}
    for org in orgs:
        by_state.setdefault(org.state, []).append(org)

    md_states = {
        cells[1]: (
            int(cells[2]),
            int(cells[3]),
            int(cells[4]),
            int(cells[5]),
            int(cells[6]),
        )
        for cells in _table_rows(BRIEF_MD.read_text(encoding="utf-8"))
        if len(cells) == 8 and re.fullmatch(r"[A-Z]{2}", cells[1])
    }
    assert len(md_states) == 30
    for state, rows in by_state.items():
        tally = counts(rows)
        assert md_states[state] == (
            len(rows),
            tally[VERIFIED],
            tally[DOCUMENTED_UNREACHABLE],
            tally[NO_PUBLIC_URL_FOUND],
            tally[NOT_YET_REVIEWED],
        )
