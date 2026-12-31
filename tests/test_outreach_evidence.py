"""Every empirical figure in docs/outreach/README.md stays locked to committed data."""

from __future__ import annotations

from pathlib import Path

from fhir_scorecard.cohort import load_cohort_dir
from fhir_scorecard.coverage import (
    DOCUMENTED_UNREACHABLE,
    NO_PUBLIC_URL_FOUND,
    VERIFIED,
    classify,
    counts,
    publishing_estimate,
    read_frame,
    read_reviewed_rows_by_cohort,
)
from fhir_scorecard.registry import load_registry
from fhir_scorecard.statistics import Proportion

ROOT = Path(__file__).resolve().parent.parent
OUTREACH = ROOT / "docs" / "outreach" / "README.md"


def test_outreach_kit_figures_and_non_compliance_posture() -> None:
    text = " ".join(OUTREACH.read_text(encoding="utf-8").split())
    endpoints = [e for e in load_registry(ROOT / "data" / "registry.json") if e.enabled]
    ep_by_id = {e.endpoint_id: e for e in endpoints}
    cohorts = load_cohort_dir(ROOT / "data" / "cohorts", frozenset(ep_by_id))
    orgs = classify(
        read_frame(ROOT / "data" / "frames" / "qhp-landscape-py2026-individual-medical.csv"),
        cohorts,
        endpoints,
        read_reviewed_rows_by_cohort(ROOT / "data" / "cohorts"),
    )
    tally = counts(orgs)
    estimate = publishing_estimate(orgs)
    assert isinstance(estimate, Proportion)

    assert f"**{len(orgs)} state-issuer organizations across 30" in text
    assert f"**{tally[VERIFIED]} of {len(orgs)}**" in text
    assert f"`{estimate.point * 100:.1f}%`" in text
    assert f"`{estimate.low * 100:.1f}%`" in text
    assert f"`{estimate.high * 100:.1f}%`" in text
    assert f"**{tally[DOCUMENTED_UNREACHABLE]} of {len(orgs)}**" in text
    assert f"**{tally[NO_PUBLIC_URL_FOUND]} of {len(orgs)}**" in text
    assert f"**{len(endpoints)} public FHIR endpoints**" in text
    assert f"**{len(cohorts)} curated cohorts**" in text
    assert "https://chelseakr.github.io/fhir-scorecard/claim/" in text
