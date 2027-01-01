"""Tests for zero-extra-request browser-launch CORS and cross-document OAuth diagnostics."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import good_capability

from fhir_scorecard import cli
from fhir_scorecard.capability import (
    NO_CAPABILITY_RETRIEVED,
    NO_SMART_RETRIEVED,
    SMART_NOT_SERVED,
    parse_capability,
    parse_smart,
)
from fhir_scorecard.discovery import (
    ANSWERS,
    FIELD_ABSENT,
    HEADERS_NOT_CAPTURED,
    MISMATCH,
    NO_HEADERS_CAPTURED,
    NOT_PRESENT,
    NOT_RETRIEVED,
    QUESTIONS,
    UNREADABLE,
    VERIFIED,
    HeaderFacts,
    answers,
    block_html,
    block_json,
)
from fhir_scorecard.fetch import FetchResult

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"


def _sample_capability_bytes(
    *,
    cors: bool | None = True,
    first_endpoint: str | None = "https://idp.payer.org/authorize",
    second_endpoint: str | None = "https://idp.payer.org/token",
) -> bytes:
    doc = good_capability()
    rest = doc["rest"][0]  # type: ignore[index]
    security = rest.setdefault("security", {})
    if cors is not None:
        security["cors"] = cors
    subs = []
    if first_endpoint is not None:
        subs.append({"url": "authorize", "valueUri": first_endpoint})
    if second_endpoint is not None:
        subs.append({"url": "token", "valueUri": second_endpoint})
    if subs:
        security["extension"] = [
            {
                "url": "http://fhir-registry.smarthealthit.org/StructureDefinition/oauth-uris",
                "extension": subs,
            }
        ]
    return json.dumps(doc).encode()


def _sample_smart_bytes(
    first_endpoint: str = "https://idp.payer.org/authorize",
    second_endpoint: str = "https://idp.payer.org/token",
    challenge_methods: object = ("S256",),
) -> bytes:
    payload: dict[str, object] = {
        "authorization_endpoint": first_endpoint,
        "token_endpoint": second_endpoint,
    }
    if challenge_methods is not None:
        payload["code_challenge_methods_supported"] = (
            list(challenge_methods) if isinstance(challenge_methods, tuple) else challenge_methods
        )
    return json.dumps(payload).encode()


def _map(
    smart_facts: Any, cap_facts: Any, headers: HeaderFacts = NO_HEADERS_CAPTURED
) -> dict[str, Any]:
    out = {a.question.key: a for a in answers(smart_facts, cap_facts, headers)}
    assert list(out) == [q.key for q in QUESTIONS]
    return out


def test_every_question_cites_a_retained_corpus_url() -> None:
    retained = {
        url
        for entry in json.loads((ROOT / "corpus" / "SOURCES.json").read_text())["sources"]
        for url in entry["citation_urls"]
    }
    for question in QUESTIONS:
        assert question.citation in retained


def test_all_green_when_cors_headers_present_and_oauth_uris_match() -> None:
    cap = parse_capability(_sample_capability_bytes(cors=True))
    smart = parse_smart(_sample_smart_bytes())
    hdrs = HeaderFacts(
        headers_captured=True,
        metadata_acao="*",
        smart_acao="*",
        metadata_hsts="max-age=31536000; includeSubDomains",
        smart_status_ok=True,
    )
    res = _map(smart, cap, hdrs)
    assert all(a.answer == VERIFIED for a in res.values())


def test_cors_claim_true_without_http_header_is_flagged_as_mismatch() -> None:
    cap = parse_capability(_sample_capability_bytes(cors=True))
    smart = parse_smart(_sample_smart_bytes())
    hdrs = HeaderFacts(
        headers_captured=True, metadata_acao=None, smart_acao=None, smart_status_ok=True
    )
    res = _map(smart, cap, hdrs)
    assert res["metadata_cors"].answer == NOT_PRESENT
    assert res["smart_cors"].answer == NOT_PRESENT
    assert res["cors_declaration_agreement"].answer == MISMATCH
    assert "declares true" in res["cors_declaration_agreement"].detail


def test_cors_claim_false_with_wildcard_header_is_flagged_as_mismatch() -> None:
    cap = parse_capability(_sample_capability_bytes(cors=False))
    smart = parse_smart(_sample_smart_bytes())
    hdrs = HeaderFacts(
        headers_captured=True, metadata_acao="*", smart_acao="*", smart_status_ok=True
    )
    res = _map(smart, cap, hdrs)
    assert res["cors_declaration_agreement"].answer == MISMATCH
    assert "declares false" in res["cors_declaration_agreement"].detail


def test_cors_claim_false_without_header_is_consistent() -> None:
    cap = parse_capability(_sample_capability_bytes(cors=False))
    smart = parse_smart(_sample_smart_bytes())
    hdrs = HeaderFacts(headers_captured=True, metadata_acao=None, smart_status_ok=True)
    res = _map(smart, cap, hdrs)
    assert res["cors_declaration_agreement"].answer == VERIFIED


def test_restricted_cors_origin_is_reported_as_mismatch() -> None:
    cap = parse_capability(_sample_capability_bytes(cors=None))
    smart = parse_smart(_sample_smart_bytes())
    hdrs = HeaderFacts(
        headers_captured=True,
        metadata_acao="https://portal.only.org",
        smart_acao="https://portal.only.org",
        smart_status_ok=True,
    )
    res = _map(smart, cap, hdrs)
    assert res["metadata_cors"].answer == MISMATCH
    assert res["smart_cors"].answer == MISMATCH
    assert res["cors_declaration_agreement"].answer == FIELD_ABSENT


def test_offline_fixtures_never_invent_a_missing_cors_header_claim() -> None:
    cap = parse_capability(_sample_capability_bytes(cors=True))
    smart = parse_smart(_sample_smart_bytes())
    res = _map(smart, cap, HeaderFacts(headers_captured=False))
    assert res["metadata_cors"].answer == HEADERS_NOT_CAPTURED
    assert res["smart_cors"].answer == HEADERS_NOT_CAPTURED
    assert res["cors_declaration_agreement"].answer == HEADERS_NOT_CAPTURED


@pytest.mark.parametrize(
    "bad_uri",
    [
        "http://idp.payer.org/token",
        "https://localhost:8443/token",
        "https://127.0.0.1/token",
        "https://10.0.0.8/token",
        "https://idp.internal/token",
        "https:///token",
    ],
)
def test_unsafe_or_non_https_oauth_uris_are_caught(bad_uri: str) -> None:
    cap = parse_capability(
        _sample_capability_bytes(cors=None, first_endpoint=None, second_endpoint=None)
    )
    smart = parse_smart(_sample_smart_bytes(second_endpoint=bad_uri))
    res = _map(smart, cap)
    assert res["oauth_uri_hygiene"].answer == MISMATCH


def test_cross_document_oauth_disagreement_names_both_uris() -> None:
    cap = parse_capability(
        _sample_capability_bytes(
            first_endpoint="https://old-idp.payer.org/authorize",
            second_endpoint="https://old-idp.payer.org/token",
        )
    )
    smart = parse_smart(
        _sample_smart_bytes(
            first_endpoint="https://new-idp.payer.org/authorize/",
            second_endpoint="https://old-idp.payer.org/token",
        )
    )
    res = _map(smart, cap)
    assert res["cross_document_oauth_agreement"].answer == MISMATCH
    assert res["cross_document_oauth_agreement"].detail == (
        "authorize differs (CapabilityStatement 'https://old-idp.payer.org/authorize' vs "
        "SMART 'https://new-idp.payer.org/authorize/')"
    )


def test_unretrieved_and_unreadable_states_stay_distinct() -> None:
    unreached = _map(NO_SMART_RETRIEVED, NO_CAPABILITY_RETRIEVED)
    assert all(a.answer == NOT_RETRIEVED for a in unreached.values())

    bad_cap = parse_capability(b"not-json")
    bad_smart = parse_smart(b"not-json")
    unreadable = _map(bad_smart, bad_cap, HeaderFacts(headers_captured=True, smart_status_ok=True))
    assert unreadable["cors_declaration_agreement"].answer == UNREADABLE
    assert unreadable["oauth_uri_hygiene"].answer == UNREADABLE
    assert unreadable["cross_document_oauth_agreement"].answer == UNREADABLE
    assert unreadable["pkce_s256"].answer == UNREADABLE
    assert unreadable["r4_resource_type_hygiene"].answer == UNREADABLE

    not_served = _map(SMART_NOT_SERVED, parse_capability(_sample_capability_bytes()))
    assert not_served["smart_cors"].answer == NOT_RETRIEVED
    assert not_served["cross_document_oauth_agreement"].answer == FIELD_ABSENT
    assert not_served["pkce_s256"].answer == NOT_RETRIEVED

    empty_smart = _map(parse_smart(b"{}"), parse_capability(_sample_capability_bytes()))
    assert empty_smart["cross_document_oauth_agreement"].answer == FIELD_ABSENT
    assert empty_smart["pkce_s256"].answer == FIELD_ABSENT


def test_pkce_s256_resource_type_hygiene_and_hsts_diagnostics() -> None:
    # PKCE omitted, malformed, plain-included, and missing-S256
    cap = parse_capability(_sample_capability_bytes(cors=True))
    omitted_pkce = _map(parse_smart(_sample_smart_bytes(challenge_methods=None)), cap)
    assert omitted_pkce["pkce_s256"].answer == FIELD_ABSENT

    malformed_pkce = _map(parse_smart(_sample_smart_bytes(challenge_methods="S256")), cap)
    assert malformed_pkce["pkce_s256"].answer == UNREADABLE

    plain_pkce = _map(parse_smart(_sample_smart_bytes(challenge_methods=("S256", "plain"))), cap)
    assert plain_pkce["pkce_s256"].answer == MISMATCH
    assert "forbidden 'plain'" in plain_pkce["pkce_s256"].detail

    no_s256 = _map(parse_smart(_sample_smart_bytes(challenge_methods=("plain",))), cap)
    assert no_s256["pkce_s256"].answer == MISMATCH
    assert "omits required 'S256'" in no_s256["pkce_s256"].detail

    # Resource-type hygiene: non-R4 string, non-R4 fhirVersion (R5), R4B resource, empty rest
    bad_res_doc = good_capability()
    bad_res_doc["rest"][0]["resource"].append(  # type: ignore[index]
        {"type": "AllergyIntolerance By Id", "interaction": [{"code": "read"}]}
    )
    bad_res_cap = parse_capability(json.dumps(bad_res_doc).encode())
    assert bad_res_cap.non_r4_resource_types == ("AllergyIntolerance By Id",)
    assert (
        _map(parse_smart(_sample_smart_bytes()), bad_res_cap)["r4_resource_type_hygiene"].answer
        == MISMATCH
    )

    r5_doc = good_capability()
    r5_doc["fhirVersion"] = "5.0.0"
    r5_doc["rest"][0]["resource"].append(  # type: ignore[index]
        {"type": "ActorDefinition", "interaction": [{"code": "read"}]}
    )
    r5_cap = parse_capability(json.dumps(r5_doc).encode())
    assert r5_cap.non_r4_resource_types == ()
    assert (
        _map(parse_smart(_sample_smart_bytes()), r5_cap)["r4_resource_type_hygiene"].answer
        == FIELD_ABSENT
    )

    r4b_doc = good_capability()
    r4b_doc["fhirVersion"] = "4.3.0"
    r4b_doc["rest"][0]["resource"].append(  # type: ignore[index]
        {"type": "SubscriptionTopic", "interaction": [{"code": "read"}]}
    )
    r4b_cap = parse_capability(json.dumps(r4b_doc).encode())
    assert r4b_cap.non_r4_resource_types == ()
    assert (
        _map(parse_smart(_sample_smart_bytes()), r4b_cap)["r4_resource_type_hygiene"].answer
        == VERIFIED
    )

    empty_rest_doc = good_capability()
    empty_rest_doc["rest"] = [{"mode": "server", "resource": []}]
    empty_rest_cap = parse_capability(json.dumps(empty_rest_doc).encode())
    assert (
        _map(parse_smart(_sample_smart_bytes()), empty_rest_cap)["r4_resource_type_hygiene"].answer
        == FIELD_ABSENT
    )

    # HSTS: absent header vs zero max-age vs offline headers_not_captured
    smart_ok = parse_smart(_sample_smart_bytes())
    no_hsts = _map(smart_ok, cap, HeaderFacts(headers_captured=True, metadata_hsts=None))
    assert no_hsts["hsts_header"].answer == NOT_PRESENT
    zero_hsts = _map(smart_ok, cap, HeaderFacts(headers_captured=True, metadata_hsts="max-age=0"))
    assert zero_hsts["hsts_header"].answer == MISMATCH
    offline_hsts = _map(smart_ok, cap, HeaderFacts(headers_captured=False))
    assert offline_hsts["hsts_header"].answer == HEADERS_NOT_CAPTURED


def test_html_and_json_blocks_render_every_answer_cleanly() -> None:
    cap = parse_capability(_sample_capability_bytes(cors=True))
    smart = parse_smart(_sample_smart_bytes())
    data = block_json(
        smart,
        cap,
        HeaderFacts(headers_captured=True, metadata_acao="*", smart_acao="*", smart_status_ok=True),
    )
    assert len(data["answers"]) == len(QUESTIONS)  # type: ignore[arg-type]
    markup = block_html(smart, cap)
    assert "<h2>Browser launch and cross-document consistency</h2>" in markup
    for code in ANSWERS.values():
        assert isinstance(code, str)


def test_cli_check_and_offline_site_wire_discovery_diagnostics_without_changing_scorecards_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_fetch(url: str, **_: Any) -> FetchResult:
        if url.endswith("/metadata"):
            return FetchResult(
                url=url,
                ok=True,
                status=200,
                elapsed_ms=25,
                body=_sample_capability_bytes(cors=True),
                error=None,
                access_control_allow_origin="*",
                headers_captured=True,
            )
        return FetchResult(
            url=url,
            ok=True,
            status=200,
            elapsed_ms=25,
            body=_sample_smart_bytes(),
            error=None,
            access_control_allow_origin="*",
            headers_captured=True,
        )

    monkeypatch.setattr("fhir_scorecard.cli.fetch_json", fake_fetch)
    check_json = tmp_path / "check.json"
    assert cli.main(["check", "https://fhir.payer.org/r4", "--json-out", str(check_json)]) == 0
    out_text = capsys.readouterr().out
    assert "browser launch and cross-document diagnostics (observed, not graded):" in out_text
    assert "metadata_cors: verified" in out_text
    parsed = json.loads(check_json.read_text())
    eid = parsed["scorecards"][0]["endpoint_id"]
    assert "discovery_diagnostics" not in parsed["scorecards"][0]
    assert parsed["discovery_diagnostics"][eid]["answers"][0]["answer"] == VERIFIED

    site_dir = tmp_path / "site"
    assert (
        cli.main(
            [
                "grade",
                "--offline",
                "--fixtures",
                str(FIXTURES),
                "--registry",
                str(FIXTURES / "registry.json"),
                "--out",
                str(site_dir),
                "--history",
                str(tmp_path / "history.json"),
            ]
        )
        == 0
    )
    scorecards_doc = json.loads((site_dir / "scorecards.json").read_text())
    assert "discovery_diagnostics" not in scorecards_doc
    ep_doc = json.loads((site_dir / "api" / "endpoint" / "cms-blue-button-2.json").read_text())
    assert "discovery_diagnostics" in ep_doc
    ep_html = (site_dir / "endpoint" / "cms-blue-button-2" / "index.html").read_text()
    assert "<h2>Browser launch and cross-document consistency</h2>" in ep_html
