"""Tests for the live pre- vs. post-CMS-0057-F baseline delta tracker and /compare/ UI."""

from __future__ import annotations

import json
from pathlib import Path

from fhir_scorecard.accessibility import audit_accessibility
from fhir_scorecard.audit import audit_site
from fhir_scorecard.baseline_delta import (
    BASELINE_DELTA_API_PATH,
    BASELINE_DELTA_PATH,
    BASELINE_FILENAME,
    baseline_delta_json,
    baseline_delta_page,
    baseline_delta_summary_html,
    compute_delta,
    load_baseline,
)
from fhir_scorecard.capability import (
    NO_CAPABILITY_RETRIEVED,
    NO_SMART_RETRIEVED,
    parse_capability,
    parse_smart,
)
from fhir_scorecard.cli import main
from fhir_scorecard.discovery import HeaderFacts
from fhir_scorecard.grading import Scorecard
from fhir_scorecard.readiness import IG_READINESS_API_PATH, ig_matrix_json
from fhir_scorecard.site import DEFAULT_ORIGIN, compare_page
from fhir_scorecard.weight import audit_weight

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
REAL_BASELINE = ROOT / "data" / "baselines" / BASELINE_FILENAME


def test_load_baseline_reads_real_receipt_and_rejects_missing_or_invalid(tmp_path: Path) -> None:
    loaded = load_baseline(REAL_BASELINE)
    assert loaded is not None
    assert loaded["baseline_date"] == "2026-12-31"
    assert load_baseline(tmp_path / "missing.json") is None

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not json", encoding="utf-8")
    assert load_baseline(bad_json) is None

    wrong_shape = tmp_path / "wrong.json"
    wrong_shape.write_text(json.dumps(["not-a-dict"]), encoding="utf-8")
    assert load_baseline(wrong_shape) is None

    no_date = tmp_path / "nodate.json"
    no_date.write_text(json.dumps({"vantage": "x"}), encoding="utf-8")
    assert load_baseline(no_date) is None


def test_compute_delta_and_rendering_surface_signed_changes_and_caveats() -> None:
    baseline = load_baseline(REAL_BASELINE)
    assert baseline is not None

    cap_doc = {
        "resourceType": "CapabilityStatement",
        "fhirVersion": "4.0.1",
        "instantiates": [
            "http://hl7.org/fhir/us/davinci-pdex-formulary/CapabilityStatement/usdf-server",
            "http://hl7.org/fhir/uv/bulkdata/CapabilityStatement/bulk-data",
        ],
        "rest": [
            {
                "mode": "server",
                "security": {"cors": True},
                "resource": [
                    {
                        "type": "Coverage",
                        "supportedProfile": [
                            "http://hl7.org/fhir/us/carin-bb/StructureDefinition/C4BB-Coverage"
                        ],
                    }
                ],
                "operation": [{"name": "export", "definition": "x"}],
            }
        ],
    }
    smart_doc = {
        "authorization_endpoint": "https://payer.test/auth",
        "token_endpoint": "https://payer.test/token",
        "token_endpoint_auth_methods_supported": ["private_key_jwt"],
        "grant_types_supported": ["client_credentials"],
        "capabilities": ["client-confidential-asymmetric"],
        "scopes_supported": ["system/*.read"],
        "code_challenge_methods_supported": ["S256"],
    }
    cards = [
        Scorecard("p1", "Payer One", "A", True, (), kind="payer"),
        Scorecard("p2", "Payer Two", "not observed", False, (), kind="payer_provider_directory"),
        Scorecard("e1", "EHR One", "A", True, (), kind="ehr"),
    ]
    declared = {
        "p1": parse_capability(json.dumps(cap_doc).encode()),
        "p2": NO_CAPABILITY_RETRIEVED,
        "e1": parse_capability(json.dumps(cap_doc).encode()),
    }
    smart = {
        "p1": parse_smart(json.dumps(smart_doc).encode()),
        "p2": NO_SMART_RETRIEVED,
        "e1": parse_smart(json.dumps(smart_doc).encode()),
    }
    headers = {
        "p1": HeaderFacts(
            headers_captured=True,
            metadata_acao="*",
            smart_acao="*",
            metadata_hsts="max-age=31536000",
            smart_status_ok=True,
        )
    }

    delta = compute_delta(
        baseline,
        cards,
        declared,
        smart,
        headers,
        as_of="2027-01-02",
        vantage="github-actions/Linux",
    )
    assert delta["baseline_date"] == "2026-12-31"
    assert delta["comparability"]["vantage_differs"] is True
    assert delta["comparability"]["registry_size_changed"] is True
    assert delta["registry_summary"]["enabled_endpoints"]["current"] == 3
    assert delta["registry_summary"]["enabled_endpoints"]["delta"] == 3 - 150
    assert delta["registry_summary"]["answered"]["current"] == 2

    ig_by_key = {row["key"]: row for row in delta["payer_ig_readiness"]}
    assert ig_by_key["bulk_data"]["current"] == 1
    assert ig_by_key["bulk_data"]["baseline"] == 27
    assert ig_by_key["bulk_data"]["delta"] == -26
    assert ig_by_key["bulk_data"]["not_retrieved_current"] == 1

    # Also test positive delta rendering and zero delta rendering cleanly.
    synthetic_base = {
        "baseline_date": "2026-12-31",
        "vantage": "same/vantage",
        "registry_summary": {"enabled_endpoints": 3, "answered_on_baseline_run": 1},
        "payer_ig_readiness_baseline": {
            "bulk_data": {"declared": 0, "not_listed": 1, "not_retrieved": 1, "unreadable": 0}
        },
        "payer_app_to_server_baseline": {},
        "all_endpoints_discovery_diagnostics_baseline": {},
    }
    pos_delta = compute_delta(
        synthetic_base, cards, declared, smart, headers, as_of="2027-01-02", vantage="same/vantage"
    )
    assert pos_delta["comparability"]["vantage_differs"] is False
    assert pos_delta["comparability"]["registry_size_changed"] is False

    page = baseline_delta_page(pos_delta, origin=DEFAULT_ORIGIN)
    assert page.path == BASELINE_DELTA_PATH
    assert "+1" in page.body
    assert 'class="delta-pos"' in page.body
    assert 'class="delta-flat"' in page.body

    neg_page = baseline_delta_page(delta, origin=DEFAULT_ORIGIN)
    assert 'class="delta-neg"' in neg_page.body
    assert "Vantage difference:" in neg_page.body
    assert "Registry size differs:" in neg_page.body

    summary_html = baseline_delta_summary_html(delta)
    assert f"/{BASELINE_DELTA_PATH}/" in summary_html
    assert f"/{BASELINE_DELTA_API_PATH}" in summary_html

    raw_json = json.loads(
        baseline_delta_json(delta, generated_at="2027-01-02 00:00 UTC", origin=DEFAULT_ORIGIN)
    )
    assert raw_json["baseline_date"] == "2026-12-31"
    assert raw_json["page"].endswith(f"/{BASELINE_DELTA_PATH}/")


def test_offline_grade_with_baseline_builds_valid_audited_site_and_compare_page(
    tmp_path: Path,
) -> None:
    out = tmp_path / "site"
    rc = main(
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
            "--baseline",
            str(REAL_BASELINE),
            "--origin",
            DEFAULT_ORIGIN,
        ]
    )
    assert rc == 0

    # Baseline delta page and API exist and are linked cleanly.
    assert (out / BASELINE_DELTA_PATH / "index.html").is_file()
    delta_api = json.loads((out / BASELINE_DELTA_API_PATH).read_text(encoding="utf-8"))
    assert delta_api["baseline_date"] == "2026-12-31"

    # IG readiness API exists and matches the listed endpoints.
    ig_api = json.loads((out / IG_READINESS_API_PATH).read_text(encoding="utf-8"))
    assert ig_api["count"] == len(ig_api["endpoints"]) > 0
    assert len(ig_api["tracks"]) == 4

    # /compare/ page and progressive-enhancement script exist.
    compare_html = (out / "compare" / "index.html").read_text(encoding="utf-8")
    assert 'id="compare-tool"' in compare_html
    assert 'data-site-prefix="/fhir-scorecard"' in compare_html
    assert (out / "assets" / "site-enhance.js").is_file()

    # All site contracts, accessibility checks, and weight budgets pass with zero findings.
    assert audit_site(out, DEFAULT_ORIGIN) == []
    assert audit_accessibility(out) == []
    assert audit_weight(out, DEFAULT_ORIGIN) == []


def test_ig_matrix_json_and_compare_page_edge_cases() -> None:
    single = [Scorecard("only-one", "Only One", "A", True, (), kind="payer")]
    pg = compare_page(single, "https://fhir.example.org")
    assert pg.path == "compare"
    assert 'data-site-prefix=""' in pg.body

    # Missing capability facts raise ValueError in ig_matrix_json just like ig_matrix_page.
    try:
        ig_matrix_json(
            single,
            {},
            {},
            as_of="2027-01-02",
            generated_at="2027-01-02 00:00 UTC",
            origin=DEFAULT_ORIGIN,
        )
    except ValueError as exc:
        assert "only-one" in str(exc)
    else:
        raise AssertionError("expected ValueError when capability facts are missing")
