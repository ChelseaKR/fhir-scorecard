"""Every figure in the 2026-12-31 50-state + DC + Medicare Advantage census brief is recomputed."""

from __future__ import annotations

import csv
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
    SBE_ROSTER_SUFFIX,
    VERIFIED,
    classify,
    counts,
    coverage_svg,
    publishing_estimate,
    read_frame,
    read_reviewed_rows_by_cohort,
    us_map_svg,
)
from fhir_scorecard.registry import load_registry
from fhir_scorecard.statistics import Proportion

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "data" / "registry.json"
COHORT_DIR = ROOT / "data" / "cohorts"
FFE_CSV = ROOT / "data" / "frames" / "qhp-landscape-py2026-individual-medical.csv"
SBE_CSV = ROOT / "data" / "frames" / "sbe-qhp-puf-py2026-individual-medical.csv"
MA_CSV = ROOT / "data" / "frames" / "medicare-advantage-parent-orgs-2026-12.csv"
BRIEF_MD = ROOT / "docs" / "findings" / "2026-12-31-fifty-state-plus-dc-fhir-census.md"
BRIEF_JSON = ROOT / "docs" / "findings" / "2026-12-31-fifty-state-plus-dc-fhir-census.json"
BASELINE_JSON = ROOT / "data" / "baselines" / "2026-12-31-pre-cms-0057-f-baseline.json"
MAP_SVG = ROOT / "docs" / "assets" / "us-51-jurisdiction-fhir-map-2026.svg"
SBE_SVG = ROOT / "docs" / "assets" / "sbe-marketplace-census-2026.svg"


def _table_rows(markdown: str) -> list[list[str]]:
    return [
        [cell.strip() for cell in line.split("|")]
        for line in markdown.splitlines()
        if line.startswith("|")
    ]


def test_committed_map_and_sbe_svg_assets_match_deterministic_generators() -> None:
    endpoints = [e for e in load_registry(REGISTRY) if e.enabled]
    cohorts = load_cohort_dir(COHORT_DIR, frozenset(e.endpoint_id for e in endpoints))
    ffe = classify(
        read_frame(FFE_CSV), cohorts, endpoints, read_reviewed_rows_by_cohort(COHORT_DIR)
    )
    sbe = classify(
        read_frame(SBE_CSV),
        cohorts,
        endpoints,
        read_reviewed_rows_by_cohort(COHORT_DIR, suffix=SBE_ROSTER_SUFFIX),
    )
    assert (
        MAP_SVG.read_text(encoding="utf-8") == us_map_svg(ffe, sbe, cohorts, standalone=True) + "\n"
    )
    expected_sbe = coverage_svg(
        sbe,
        standalone=True,
        heading="PY2026 State-Based Exchange Public FHIR Endpoint Census",
        jurisdiction_noun="State-Based Exchange jurisdictions",
        source_note=(
            "Source: CMS PY2026 SBE QHP PUFs + URR Worksheet 1 frame + committed SBE cohort reviews."
        ),
    )
    assert SBE_SVG.read_text(encoding="utf-8") == expected_sbe + "\n"


def test_fifty_state_plus_dc_and_ma_evidence_json_matches_committed_data() -> None:
    endpoints = [e for e in load_registry(REGISTRY) if e.enabled]
    ep_by_id = {e.endpoint_id: e for e in endpoints}
    cohorts = load_cohort_dir(COHORT_DIR, frozenset(ep_by_id))
    cohort_by_id = {c.cohort_id: c for c in cohorts}
    evidence = json.loads(BRIEF_JSON.read_text(encoding="utf-8"))

    assert evidence["jurisdictions_covered"] == 51
    assert evidence["curated_cohorts"] == len(cohorts) == 52
    assert evidence["registry"]["enabled_endpoints"] == len(endpoints) == 150
    assert evidence["registry"]["by_kind"] == dict(
        sorted(Counter(e.kind for e in endpoints).items())
    )
    assert evidence["registry"]["by_verification_basis"] == dict(
        sorted(Counter(e.verification_basis for e in endpoints).items())
    )

    ffe = classify(
        read_frame(FFE_CSV), cohorts, endpoints, read_reviewed_rows_by_cohort(COHORT_DIR)
    )
    sbe = classify(
        read_frame(SBE_CSV),
        cohorts,
        endpoints,
        read_reviewed_rows_by_cohort(COHORT_DIR, suffix=SBE_ROSTER_SUFFIX),
    )
    assert evidence["frames"]["federal_marketplace_ffe"]["populations"] == counts(ffe)
    assert evidence["frames"]["state_based_exchanges_sbe"]["populations"] == counts(sbe)
    assert counts(sbe) == {
        VERIFIED: 63,
        DOCUMENTED_UNREACHABLE: 8,
        NO_PUBLIC_URL_FOUND: 60,
        NOT_YET_REVIEWED: 0,
    }

    ma = cohort_by_id["medicare-advantage"]
    ma_rows = list(csv.DictReader(MA_CSV.open(encoding="utf-8")))
    assert len(ma_rows) == len(ma.members) == 32
    assert {r["parent_organization"] for r in ma_rows} == {m.roster_name for m in ma.members}
    assert all(int(r["ma_enrollment"]) >= 100_000 for r in ma_rows)
    ma_enr = {r["parent_organization"]: int(r["ma_enrollment"]) for r in ma_rows}
    live_enr = sum(
        ma_enr[m.roster_name]
        for m in ma.included
        if any(ep_by_id[eid].verification_basis == "live_capability" for eid in m.endpoint_ids)
    )
    assert evidence["frames"]["medicare_advantage_national"]["frame_enrollment"] == sum(
        ma_enr.values()
    )
    assert evidence["frames"]["medicare_advantage_national"]["live_verified_enrollment"] == live_enr


def test_fifty_state_markdown_tables_and_pre_cms_0057_f_baseline_agree() -> None:
    endpoints = [e for e in load_registry(REGISTRY) if e.enabled]
    cohorts = load_cohort_dir(COHORT_DIR, frozenset(e.endpoint_id for e in endpoints))
    sbe = classify(
        read_frame(SBE_CSV),
        cohorts,
        endpoints,
        read_reviewed_rows_by_cohort(COHORT_DIR, suffix=SBE_ROSTER_SUFFIX),
    )
    sbe_est = publishing_estimate(sbe)
    assert isinstance(sbe_est, Proportion)

    md = BRIEF_MD.read_text(encoding="utf-8")
    flat = " ".join(md.split())
    assert "compliance determination" in flat
    assert "not compliant" not in flat.lower()
    assert "non-compliant" not in flat.lower()
    assert f"{sbe_est.point * 100:.1f}%" in flat

    # Check all 20 SBE state rows in the markdown table
    by_state: dict[str, list[Any]] = {}
    for org in sbe:
        by_state.setdefault(org.state, []).append(org)
    md_states = {
        cells[1]: (
            int(cells[2]),
            int(cells[3]),
            int(cells[4]),
            int(cells[5]),
            int(cells[6]),
        )
        for cells in _table_rows(md)
        if len(cells) == 8 and re.fullmatch(r"[A-Z]{2}", cells[1])
    }
    assert len(md_states) == 20
    for state, rows in by_state.items():
        tally = counts(rows)
        assert md_states[state] == (
            len(rows),
            tally[VERIFIED],
            tally[DOCUMENTED_UNREACHABLE],
            tally[NO_PUBLIC_URL_FOUND],
            tally[NOT_YET_REVIEWED],
        )

    baseline = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
    assert baseline["baseline_date"] == "2026-12-31"
    assert baseline["registry_summary"]["enabled_endpoints"] == len(endpoints)
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", baseline["snapshot_manifest"]["manifest_digest"])
    assert re.fullmatch(
        r"sha256:[0-9a-f]{64}", baseline["snapshot_manifest"]["endpoint_index_digest"]
    )
    ig = baseline["payer_ig_readiness_baseline"]
    assert f"`CARIN Blue Button` declared on **{ig['carin_bb']['declared']}**" in flat
    assert f"`FHIR Bulk Data ($export)` on **{ig['bulk_data']['declared']}**" in flat
    assert f"`Da Vinci Drug Formulary` on **{ig['davinci_drug_formulary']['declared']}**" in flat
    assert f"`Da Vinci PAS / PDex / CRD / DTR` on **{ig['davinci_pas_pdex']['declared']}**" in flat
