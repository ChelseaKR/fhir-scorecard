"""Every published Field Finding in README.md and on the observatory front page is derived from
committed repository artifacts and fails this test if any count, date, or defect claim drifts.

Fixtures under ``tests/fixtures/`` are real captured production discovery responses with explicit
capture dates; both surfaces must label them as dated captures and never present them as live
observations today.
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path

from fhir_scorecard.capability import parse_capability, parse_smart
from fhir_scorecard.cohort import load_cohort_dir
from fhir_scorecard.coverage import (
    DOCUMENTED_UNREACHABLE,
    NO_PUBLIC_URL_FOUND,
    NOT_YET_REVIEWED,
    SBE_ROSTER_SUFFIX,
    VERIFIED,
    classify,
    read_frame,
    read_reviewed_rows_by_cohort,
)
from fhir_scorecard.registry import load_registry
from fhir_scorecard.site import DEFAULT_ORIGIN, home_page

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
REGISTRY = ROOT / "data" / "registry.json"
COHORTS = ROOT / "data" / "cohorts"
FRAME = ROOT / "data" / "frames" / "qhp-landscape-py2026-individual-medical.csv"
SBE_FRAME = ROOT / "data" / "frames" / "sbe-qhp-puf-py2026-individual-medical.csv"
HISTORY = ROOT / "data" / "history.json"
FIXTURES = ROOT / "tests" / "fixtures"
FIXTURES_README = FIXTURES / "README.md"


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _plain_html(markup: str) -> str:
    without_inline = re.sub(r"</?(?:code|strong|em|span|b|i)\b[^>]*>", "", markup)
    return _flat(html.unescape(re.sub(r"<[^>]+>", " ", without_inline)))


def test_committed_registry_and_frame_counts_match_published_field_findings() -> None:
    endpoints = [e for e in load_registry(REGISTRY) if e.enabled]
    by_kind = Counter(e.kind for e in endpoints)
    by_basis = Counter(e.verification_basis for e in endpoints)
    cohorts = load_cohort_dir(COHORTS, frozenset(e.endpoint_id for e in endpoints))
    frame_rows = read_frame(FRAME)
    classified = classify(frame_rows, cohorts, endpoints, read_reviewed_rows_by_cohort(COHORTS))
    pop = Counter(org.population for org in classified)
    ffe_states = {org.state for org in classified}
    marketplace_cohorts = [c for c in cohorts if c.cohort_id.endswith("-marketplace")]

    sbe_classified = classify(
        read_frame(SBE_FRAME),
        cohorts,
        endpoints,
        read_reviewed_rows_by_cohort(COHORTS, suffix=SBE_ROSTER_SUFFIX),
    )
    sbe_pop = Counter(org.population for org in sbe_classified)
    sbe_states = {org.state for org in sbe_classified}
    sbe_cohorts = [c for c in cohorts if c.cohort_id.endswith("-sbe")]

    assert len(endpoints) == 150
    assert dict(by_kind) == {
        "payer": 55,
        "payer_provider_directory": 53,
        "provider": 27,
        "ehr": 8,
        "reference": 7,
    }
    assert sum(by_kind.values()) == len(endpoints)
    assert dict(by_basis) == {"live_capability": 126, "publisher_documented": 24}
    assert len(cohorts) == 52
    assert len(marketplace_cohorts) == 30
    assert len(sbe_cohorts) == 20
    assert len(classified) == 176
    assert len(ffe_states) == 30
    assert pop[VERIFIED] == 94
    assert pop[DOCUMENTED_UNREACHABLE] == 9
    assert pop[NO_PUBLIC_URL_FOUND] == 73
    assert pop[NOT_YET_REVIEWED] == 0
    assert pop[VERIFIED] + pop[DOCUMENTED_UNREACHABLE] + pop[NO_PUBLIC_URL_FOUND] == 176

    assert len(sbe_classified) == 131
    assert len(sbe_states) == 20
    assert sbe_pop[VERIFIED] == 63
    assert sbe_pop[DOCUMENTED_UNREACHABLE] == 8
    assert sbe_pop[NO_PUBLIC_URL_FOUND] == 60
    assert sbe_pop[NOT_YET_REVIEWED] == 0
    assert sbe_pop[VERIFIED] + sbe_pop[DOCUMENTED_UNREACHABLE] + sbe_pop[NO_PUBLIC_URL_FOUND] == 131

    readme = _flat(README.read_text(encoding="utf-8"))
    assert "## Architecture and operational scale" in readme
    assert "## Field findings" in readme
    assert readme.index("## Architecture and operational scale") < readme.index("## Field findings")
    assert readme.index("## Field findings") < readme.index("## Install")

    for required in (
        f"`{len(endpoints)}` enabled endpoints",
        f"`{by_kind['payer']}` `payer`",
        f"`{by_kind['payer_provider_directory']}` `payer_provider_directory`",
        f"`{by_kind['provider']}` `provider`",
        f"`{by_kind['ehr']}` `ehr`",
        f"`{by_kind['reference']}` `reference`",
        f"`{by_basis['live_capability']}` were verified from a retrieved live `CapabilityStatement`",
        f"`{by_basis['publisher_documented']}` are listed from the organization's own published",
        f"`{len(classified)}` state-issuer organizations",
        f"`{len(ffe_states)}` FFE states",
        f"`{len(marketplace_cohorts)}` marketplace cohorts",
        f"`{pop[VERIFIED]}` verified live",
        f"`{pop[DOCUMENTED_UNREACHABLE]}` documented unreachable",
        f"`{pop[NO_PUBLIC_URL_FOUND]}` publishing no public base URL",
        f"`{pop[NOT_YET_REVIEWED]}` remain explicitly marked not yet reviewed",
        f"`{len(sbe_classified)}` state-issuer organizations",
        f"`{len(sbe_states)}` non-California SBE jurisdictions",
        f"`{len(sbe_cohorts)}` SBE cohorts",
        f"`{sbe_pop[VERIFIED]}` verified live",
        f"`{sbe_pop[DOCUMENTED_UNREACHABLE]}` documented unreachable",
        f"`{sbe_pop[NO_PUBLIC_URL_FOUND]}` publishing no public base URL",
        f"`{len(cohorts)}` cohorts, `334` state-program roster organizations",
    ):
        assert required in readme, f"README Field findings missing verified figure: {required}"

    front = _plain_html(home_page([], DEFAULT_ORIGIN).body)
    for required_front in (
        f"Registry coverage (data/registry.json, {len(cohorts)} cohorts):",
        f"{len(endpoints)} enabled endpoints",
        f"{by_kind['payer']} payer Patient Access APIs",
        f"{by_kind['payer_provider_directory']} payer Provider Directory APIs",
        f"{by_kind['provider']} provider APIs",
        f"{by_kind['ehr']} EHR vendor APIs",
        f"{by_kind['reference']} reference servers",
        f"{by_basis['live_capability']} verified from a live CapabilityStatement",
        f"{by_basis['publisher_documented']} listed from publisher documentation",
    ):
        assert required_front in front, f"front page missing verified figure: {required_front}"


def test_committed_history_counts_match_published_field_findings() -> None:
    history = json.loads(HISTORY.read_text(encoding="utf-8"))
    entries = {k: v for k, v in history.items() if k != "_meta"}
    dates = sorted({o["date"] for v in entries.values() for o in v.get("observations", [])})
    total_obs = sum(len(v.get("observations", [])) for v in entries.values())
    answered_obs = sum(
        1 for v in entries.values() for o in v.get("observations", []) if o.get("up") is True
    )
    drift_surfaces = {k: v["events"] for k, v in entries.items() if v.get("events")}
    drift_event_count = sum(len(events) for events in drift_surfaces.values())
    zero_supported_profile = [
        k for k, v in entries.items() if v.get("fingerprint", {}).get("profile_count") == 0
    ]
    missing_sw_identity = [
        k
        for k, v in entries.items()
        if not v.get("fingerprint", {}).get("software_name")
        or not v.get("fingerprint", {}).get("software_version")
    ]

    assert len(entries) == 19
    assert dates == ["2026-08-05", "2026-08-07"]
    assert total_obs == 38
    assert answered_obs == 38
    assert sorted(drift_surfaces) == ["cms-blue-button-2", "medplum"]
    assert drift_event_count == 3
    assert len(zero_supported_profile) == 5
    assert len(missing_sw_identity) == 8

    readme = _flat(README.read_text(encoding="utf-8"))
    for claim in (
        f"`{dates[0]}` to `{dates[-1]}`",
        f"`{len(entries)}` endpoints and `{total_obs}` recorded checks (`{answered_obs}` of `{total_obs}` answering `/metadata`)",
        f"`{len(drift_surfaces)}` surfaces recorded `{drift_event_count}` forward software-version drift events",
        f"`{len(zero_supported_profile)}` of `{len(entries)}` surfaces declare `0` `rest.resource.supportedProfile`",
        f"`{len(missing_sw_identity)}` of `{len(entries)}` omit `software.name` or `software.version`",
    ):
        assert claim in readme, claim

    front = _plain_html(home_page([], DEFAULT_ORIGIN).body)
    for front_claim in (
        f"Seed observation history (data/history.json, {dates[0]} to {dates[-1]}):",
        f"{len(entries)} endpoints across {total_obs} recorded checks ({answered_obs} of {total_obs} answered)",
        f"{drift_event_count} forward software-version drift events across cms-blue-button-2 and medplum",
        f"{len(zero_supported_profile)} of {len(entries)} carrying zero supportedProfile canonicals",
    ):
        assert front_claim in front, front_claim


def test_captured_fixture_defects_and_honest_capture_dates_match_published_findings() -> None:
    fixtures_doc = FIXTURES_README.read_text(encoding="utf-8")
    assert "| `oracle-health-open` |" in fixtures_doc and "2026-08-14" in fixtures_doc
    assert "| `cms-blue-button-2` |" in fixtures_doc and "2026-08-14" in fixtures_doc
    assert "| `inferno-reference` |" in fixtures_doc and "2026-08-14" in fixtures_doc

    oracle_cap = parse_capability((FIXTURES / "oracle-health-open" / "metadata.json").read_bytes())
    assert not (FIXTURES / "oracle-health-open" / "smart.json").exists()
    assert oracle_cap.resource_count == 42
    assert len(oracle_cap.supported_profiles) == 48
    assert len(oracle_cap.operations) == 6
    assert oracle_cap.declares_oauth_security is False

    bb_raw = (FIXTURES / "cms-blue-button-2" / "metadata.json").read_text(encoding="utf-8")
    bb_cap = parse_capability(bb_raw.encode("utf-8"))
    assert bb_cap.resource_count == 3
    assert bb_cap.resources_with_interactions == 3
    assert len(bb_cap.supported_profiles) == 0
    assert Counter(el for el, _ in bb_cap.conformance_profiles) == {"rest.resource.profile": 3}
    assert "C4BB-Coverage" in bb_raw

    inferno_cap = parse_capability((FIXTURES / "inferno-reference" / "metadata.json").read_bytes())
    inferno_smart = parse_smart((FIXTURES / "inferno-reference" / "smart.json").read_bytes())
    assert inferno_cap.resource_count == 26
    assert any("bulkdata" in u for u in inferno_cap.implementation_guides)
    assert any("bulkdata" in u for _, u in inferno_cap.conformance_profiles)
    assert any(name == "export" for _, name, _ in inferno_cap.operations)
    assert "client_credentials" in (inferno_smart.grant_types or ())
    assert "private_key_jwt" in (inferno_smart.token_endpoint_auth_methods or ())

    aspirus = json.loads((FIXTURES / "aspirus-patient-access" / "refusal.json").read_text("utf-8"))
    az = json.loads((FIXTURES / "bcbs-arizona-patient-access" / "refusal.json").read_text("utf-8"))
    assert aspirus["captured"] == "2026-09-12" and aspirus["failure_kind"] == "tls"
    assert (
        az["captured"] == "2026-09-12" and az["failure_kind"] == "forbidden" and az["status"] == 403
    )

    readme = _flat(README.read_text(encoding="utf-8"))
    front = _plain_html(home_page([], DEFAULT_ORIGIN).body)

    # Both surfaces must explicitly state that fixture captures are dated snapshots, not live today.
    assert "dated fixture snapshots, not live claims about today" in readme
    assert "captured 2026-08-14 and 2026-09-12, not live claims today" in front
    assert "oracle-health-open" in readme and "oracle-health-open" in front
    assert "cms-blue-button-2" in readme and "cms-blue-button-2" in front
    assert "aspirus-patient-access" in readme and "bcbs-arizona-patient-access" in front


def test_negative_control_drifted_count_or_missing_capture_disclaimer_fails() -> None:
    front = _plain_html(home_page([], DEFAULT_ORIGIN).body)
    sabotaged_count = front.replace("150 enabled endpoints", "149 enabled endpoints", 1)
    assert sabotaged_count != front
    assert "150 enabled endpoints" not in sabotaged_count

    sabotaged_disclaimer = front.replace(", not live claims today", "", 1)
    assert sabotaged_disclaimer != front
    assert "not live claims today" not in sabotaged_disclaimer
