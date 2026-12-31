"""Public GitHub Pages subpath origin (https://chelseakr.github.io/fhir-scorecard) and
high-value healthcare Implementation Guide readiness checks.

Proves:
1. ``DEFAULT_ORIGIN`` and the workflows/live-sentinel target
   ``https://chelseakr.github.io/fhir-scorecard``.
2. ``grade`` + ``audit-site`` (contract, 12 WCAG/accessibility rules, 2 transfer-weight budgets,
   and cross-surface published-grade checks) pass cleanly under
   ``--origin https://chelseakr.github.io/fhir-scorecard`` on both the offline fixture registry
   and the full 125-endpoint registry with all 21 cohorts.
3. Unprefixed root-escaping links or subresources on a ``/fhir-scorecard`` build fail closed in
   both ``audit_site`` and ``audit_weight``.
4. ``readiness`` detects declared support across ``CapabilityStatement`` (``instantiates``,
   ``implementationGuide``, ``imports``, ``meta.profile``, ``supportedProfile``, ``profile``,
   ``operation``) and SMART discovery for Da Vinci Drug Formulary, Da Vinci PAS / PDex / CRD /
   DTR (without false-positiving on Plan-Net Provider Directory canonicals), CARIN Blue Button,
   and FHIR Bulk Data Access (``$export`` / ``bulkdata`` / SMART ``system/`` scopes), without
   altering any grade letter, score, or drift fingerprint.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from fhir_scorecard import analytics, readiness
from fhir_scorecard.accessibility import audit_accessibility
from fhir_scorecard.audit import audit_site
from fhir_scorecard.backend import DECLARED, NOT_LISTED, NOT_RETRIEVED, UNREADABLE
from fhir_scorecard.capability import (
    NO_CAPABILITY_RETRIEVED,
    NO_SMART_RETRIEVED,
    parse_capability,
    parse_smart,
)
from fhir_scorecard.cli import main
from fhir_scorecard.drift import fingerprint
from fhir_scorecard.grading import grade_interop, grade_transparency
from fhir_scorecard.published import audit_published_grades
from fhir_scorecard.site import DEFAULT_ORIGIN
from fhir_scorecard.weight import audit_weight

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
PUBLIC_ORIGIN = "https://chelseakr.github.io/fhir-scorecard"


def test_default_origin_and_workflows_point_at_github_pages_observatory() -> None:
    assert DEFAULT_ORIGIN == PUBLIC_ORIGIN
    assert analytics.PRODUCTION_HOST == "chelseakr.github.io"

    pages_yml = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    live_yml = (ROOT / ".github" / "workflows" / "live-integrity.yml").read_text(encoding="utf-8")
    verify_tool = (ROOT / "tools" / "verify_live_site.py").read_text(encoding="utf-8")

    assert "fhir.chelseakr.com" not in pages_yml
    assert pages_yml.count(f'--origin "{PUBLIC_ORIGIN}"') == 3
    assert f'--url "{PUBLIC_ORIGIN}/"' in live_yml
    assert f'LIVE_URL = "{PUBLIC_ORIGIN}/"' in verify_tool


def test_offline_fixture_build_and_audit_site_pass_under_project_subpath(tmp_path: Path) -> None:
    out = tmp_path / "site"
    assert (
        main(
            [
                "grade",
                "--offline",
                "--fixtures",
                str(FIXTURES),
                "--registry",
                str(FIXTURES / "registry.json"),
                "--out",
                str(out),
                "--history",
                str(tmp_path / "history.json"),
                "--origin",
                PUBLIC_ORIGIN,
            ]
        )
        == 0
    )
    assert main(["audit-site", str(out), "--origin", PUBLIC_ORIGIN]) == 0

    home = (out / "index.html").read_text(encoding="utf-8")
    assert f'<link rel="canonical" href="{PUBLIC_ORIGIN}/">' in home
    assert f'<meta property="og:url" content="{PUBLIC_ORIGIN}/">' in home
    assert f'<meta property="og:image" content="{PUBLIC_ORIGIN}/assets/social-card.png">' in home
    assert 'href="/fhir-scorecard/assets/site.css"' in home
    assert 'href="/fhir-scorecard/how-we-grade/"' in home
    assert 'href="/fhir-scorecard/ig-readiness/"' in home
    assert f'"url": "{PUBLIC_ORIGIN}/"' in home

    setup_html = (out / "bundle" / "setup" / "index.html").read_text(encoding="utf-8")
    assert 'action="/fhir-scorecard/bundle/setup/"' in setup_html

    sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
    assert f"<loc>{PUBLIC_ORIGIN}/</loc>" in sitemap
    assert f"<loc>{PUBLIC_ORIGIN}/ig-readiness/</loc>" in sitemap
    assert f"<loc>{PUBLIC_ORIGIN}/cms-0057-f/</loc>" in sitemap

    robots = (out / "robots.txt").read_text(encoding="utf-8")
    assert f"Sitemap: {PUBLIC_ORIGIN}/sitemap.xml" in robots

    feed = (out / "feed.xml").read_text(encoding="utf-8")
    assert f'href="{PUBLIC_ORIGIN}/feed.xml"' in feed


def test_full_125_endpoint_registry_and_21_cohorts_pass_all_four_site_audits(
    tmp_path: Path,
) -> None:
    """Proves every page, including index.html, cms-0057-f, coverage, and ig-readiness, stays
    strictly within the 65,536-byte per-page weight ceiling and passes all 12 WCAG rules on the
    real 125-endpoint registry."""
    out = tmp_path / "full-site"
    assert (
        main(
            [
                "grade",
                "--offline",
                "--fixtures",
                str(FIXTURES),
                "--registry",
                str(ROOT / "data" / "registry.json"),
                "--cohorts",
                str(ROOT / "data" / "cohorts"),
                "--out",
                str(out),
                "--history",
                str(tmp_path / "history.json"),
                "--origin",
                PUBLIC_ORIGIN,
            ]
        )
        == 0
    )
    assert audit_site(out, PUBLIC_ORIGIN) == []
    assert audit_accessibility(out) == []
    assert audit_weight(out, PUBLIC_ORIGIN) == []
    assert audit_published_grades(out) == []
    assert main(["audit-site", str(out), "--origin", PUBLIC_ORIGIN]) == 0


def test_negative_control_root_escaping_link_or_subresource_is_caught_under_subpath(
    tmp_path: Path,
) -> None:
    out = tmp_path / "site"
    assert (
        main(
            [
                "grade",
                "--offline",
                "--fixtures",
                str(FIXTURES),
                "--registry",
                str(FIXTURES / "registry.json"),
                "--out",
                str(out),
                "--history",
                str(tmp_path / "history.json"),
                "--origin",
                PUBLIC_ORIGIN,
            ]
        )
        == 0
    )
    payers = out / "payers" / "index.html"
    original = payers.read_text(encoding="utf-8")

    # Sabotage 1: an internal link that forgot the /fhir-scorecard prefix escapes the project site.
    escaped_link = original.replace('href="/fhir-scorecard/claim/"', 'href="/claim/"', 1)
    assert escaped_link != original
    payers.write_text(escaped_link, encoding="utf-8")
    assert "INTERNAL_LINK_UNBUILT" in [f.code for f in audit_site(out, PUBLIC_ORIGIN)]

    # Sabotage 2: a subresource that forgot the /fhir-scorecard prefix fails the weight audit.
    escaped_asset = original.replace(
        'href="/fhir-scorecard/assets/site.css"', 'href="/assets/site.css"', 1
    )
    assert escaped_asset != original
    payers.write_text(escaped_asset, encoding="utf-8")
    assert "WEIGHT_SUBRESOURCE_MISSING" in [f.code for f in audit_weight(out, PUBLIC_ORIGIN)]


def _cap_doc(**extra: object) -> bytes:
    doc: dict[str, object] = {
        "resourceType": "CapabilityStatement",
        "fhirVersion": "4.0.1",
        "software": {"name": "TestFHIR", "version": "1.0.0"},
        "rest": [
            {
                "mode": "server",
                "resource": [
                    {"type": "Patient", "interaction": [{"code": "read"}]},
                    {"type": "Coverage", "interaction": [{"code": "read"}]},
                    {"type": "ExplanationOfBenefit", "interaction": [{"code": "read"}]},
                    {"type": "InsurancePlan", "interaction": [{"code": "read"}]},
                    {"type": "MedicationKnowledge", "interaction": [{"code": "read"}]},
                ],
            }
        ],
        **extra,
    }
    return json.dumps(doc).encode("utf-8")


def _signals_map(cap_bytes: bytes, smart_bytes: bytes = b"{}") -> dict[str, readiness.IgSignal]:
    facts = parse_capability(cap_bytes)
    smart = parse_smart(smart_bytes)
    return {s.track.key: s for s in readiness.ig_signals(facts, smart)}


def test_implementation_guides_field_does_not_alter_grades_or_drift_fingerprint() -> None:
    without_ig = parse_capability(_cap_doc())
    with_ig = parse_capability(
        _cap_doc(
            implementationGuide=[
                "http://hl7.org/fhir/us/davinci-drug-formulary/ImplementationGuide/hl7.fhir.us.davinci-drug-formulary",
                "http://hl7.org/fhir/us/carin-bb/ImplementationGuide/hl7.fhir.us.carin-bb",
                "http://hl7.org/fhir/us/davinci-pas/ImplementationGuide/hl7.fhir.us.davinci-pas",
            ]
        )
    )
    assert len(with_ig.implementation_guides) == 3
    assert fingerprint(without_ig) == fingerprint(with_ig)
    smart = parse_smart(b"{}")
    assert asdict(grade_transparency(without_ig)) == asdict(grade_transparency(with_ig))
    assert asdict(grade_interop(without_ig, smart, kind="payer")) == asdict(
        grade_interop(with_ig, smart, kind="payer")
    )


def test_ig_readiness_detects_drug_formulary_via_ig_or_resource_profiles() -> None:
    by_ig = _signals_map(
        _cap_doc(
            implementationGuide=[
                "http://hl7.org/fhir/us/davinci-drug-formulary/ImplementationGuide/hl7.fhir.us.davinci-drug-formulary"
            ]
        )
    )
    assert by_ig["davinci_drug_formulary"].state == DECLARED
    assert "implementationGuide" in by_ig["davinci_drug_formulary"].detail

    by_profile = _signals_map(
        json.dumps(
            {
                "resourceType": "CapabilityStatement",
                "fhirVersion": "4.0.1",
                "rest": [
                    {
                        "mode": "server",
                        "resource": [
                            {
                                "type": "InsurancePlan",
                                "supportedProfile": [
                                    "http://hl7.org/fhir/us/davinci-drug-formulary/StructureDefinition/usdf-PayerInsurancePlan"
                                ],
                            },
                            {
                                "type": "MedicationKnowledge",
                                "profile": "http://hl7.org/fhir/us/davinci-drug-formulary/StructureDefinition/usdf-FormularyDrug",
                            },
                        ],
                    }
                ],
            }
        ).encode("utf-8")
    )
    assert by_profile["davinci_drug_formulary"].state == DECLARED
    assert by_profile["carin_bb"].state == NOT_LISTED


def test_ig_readiness_detects_pas_pdex_crd_dtr_and_excludes_plan_net() -> None:
    pas_pdex = _signals_map(
        json.dumps(
            {
                "resourceType": "CapabilityStatement",
                "fhirVersion": "4.0.1",
                "instantiates": [
                    "http://hl7.org/fhir/us/davinci-pas/CapabilityStatement/davinci-pas-server",
                    "http://hl7.org/fhir/us/davinci-pdex/CapabilityStatement/pdex-server",
                ],
                "implementationGuide": [
                    "http://hl7.org/fhir/us/davinci-crd/ImplementationGuide/hl7.fhir.us.davinci-crd",
                    "http://hl7.org/fhir/us/davinci-dtr/ImplementationGuide/hl7.fhir.us.davinci-dtr",
                ],
                "rest": [
                    {
                        "mode": "server",
                        "operation": [
                            {
                                "name": "$member-match",
                                "definition": "http://hl7.org/fhir/us/davinci-pdex/OperationDefinition/MemberMatch",
                            },
                            {"name": "questionnaire-package"},
                        ],
                        "resource": [
                            {
                                "type": "Claim",
                                "operation": [{"name": "$submit"}, {"name": "$inquire"}],
                            }
                        ],
                    }
                ],
            }
        ).encode("utf-8")
    )
    signal = pas_pdex["davinci_pas_pdex"]
    assert signal.state == DECLARED
    for tag in ("PAS", "PDex", "CRD", "DTR"):
        assert tag in signal.detail

    # Negative control: Da Vinci Plan-Net Provider Directory must NOT trigger PAS/PDex readiness.
    plan_net_only = _signals_map(
        _cap_doc(
            instantiates=[
                "http://hl7.org/fhir/us/davinci-pdex-plan-net/CapabilityStatement/plannet"
            ]
        )
    )
    assert plan_net_only["davinci_pas_pdex"].state == NOT_LISTED


def test_ig_readiness_detects_carin_blue_button_and_ignores_search_param_prose() -> None:
    declared = _signals_map(
        _cap_doc(
            instantiates=["http://hl7.org/fhir/us/carin-bb/CapabilityStatement/c4bb-responder"]
        )
    )
    assert declared["carin_bb"].state == DECLARED

    # cms-blue-button-2 mentions C4BB-Coverage in searchParam documentation only, not conformance.
    bb_facts = parse_capability((FIXTURES / "cms-blue-button-2" / "metadata.json").read_bytes())
    bb_smart = parse_smart((FIXTURES / "cms-blue-button-2" / "smart.json").read_bytes())
    bb_signals = {s.track.key: s for s in readiness.ig_signals(bb_facts, bb_smart)}
    assert bb_signals["carin_bb"].state == NOT_LISTED


def test_ig_readiness_detects_bulk_data_from_capability_or_smart_system_scopes() -> None:
    # Inferno declares bulkdata IG, bulkdata instantiates, $export, and SMART system/ scopes.
    inf_facts = parse_capability((FIXTURES / "inferno-reference" / "metadata.json").read_bytes())
    inf_smart = parse_smart((FIXTURES / "inferno-reference" / "smart.json").read_bytes())
    inf_signals = {s.track.key: s for s in readiness.ig_signals(inf_facts, inf_smart)}
    assert inf_signals["bulk_data"].state == DECLARED
    assert "$export" in inf_signals["bulk_data"].detail
    assert "SMART system/ scopes" in inf_signals["bulk_data"].detail

    # SMART system/*.read alone (even when CapabilityStatement lists no $export) is surfaced.
    smart_only = _signals_map(
        _cap_doc(),
        json.dumps(
            {
                "authorization_endpoint": "https://a.test/auth",
                "token_endpoint": "https://a.test/token",
                "grant_types_supported": ["client_credentials"],
                "scopes_supported": ["system/*.read"],
            }
        ).encode("utf-8"),
    )
    assert smart_only["bulk_data"].state == DECLARED
    assert "SMART system/ scopes (1)" in smart_only["bulk_data"].detail
    assert "SMART client_credentials" in smart_only["bulk_data"].detail


@pytest.mark.parametrize(
    ("facts", "smart", "expected_state"),
    [
        (NO_CAPABILITY_RETRIEVED, NO_SMART_RETRIEVED, NOT_RETRIEVED),
        (parse_capability(b"<html>login</html>"), parse_smart(b"{}"), UNREADABLE),
    ],
)
def test_ig_readiness_keeps_unretrieved_and_unreadable_apart_from_not_listed(
    facts: object, smart: object, expected_state: str
) -> None:
    signals = readiness.ig_signals(facts, smart)  # type: ignore[arg-type]
    assert {s.state for s in signals} == {expected_state}


def test_built_site_surfaces_ig_readiness_on_endpoints_api_and_matrix_page(
    tmp_path: Path,
) -> None:
    out = tmp_path / "site"
    assert (
        main(
            [
                "grade",
                "--offline",
                "--fixtures",
                str(FIXTURES),
                "--registry",
                str(FIXTURES / "registry.json"),
                "--out",
                str(out),
                "--history",
                str(tmp_path / "history.json"),
                "--origin",
                PUBLIC_ORIGIN,
            ]
        )
        == 0
    )
    inferno_page = (out / "endpoint" / "inferno-reference" / "index.html").read_text("utf-8")
    assert "<h2>Declared implementation guide readiness</h2>" in inferno_page
    assert "Da Vinci PDex US Drug Formulary" in inferno_page

    inferno_api = json.loads(
        (out / "api" / "endpoint" / "inferno-reference.json").read_text("utf-8")
    )
    tracks = {t["key"]: t for t in inferno_api["ig_readiness"]["tracks"]}
    assert tracks["bulk_data"]["state"] == DECLARED
    assert tracks["carin_bb"]["state"] == NOT_LISTED

    matrix_html = (out / "ig-readiness" / "index.html").read_text("utf-8")
    assert "<h1>Implementation guide readiness matrix</h1>" in matrix_html
    assert "ONC Inferno reference server" in matrix_html
