from __future__ import annotations

import io
import json
import tomllib
from pathlib import Path

import pytest

from fhir_scorecard.mcp import PROTOCOL_VERSION, call_tool, handle, serve


@pytest.fixture()
def site(tmp_path: Path) -> Path:
    api = tmp_path / "api" / "endpoint"
    api.mkdir(parents=True)
    (tmp_path / "api" / "index.json").write_text(
        json.dumps(
            {
                "generated_at": "2026-08-05",
                "vantage": "test",
                "count": 2,
                "endpoints": [
                    {"endpoint_id": "alpha", "name": "Alpha", "kind": "payer", "grade": "A"},
                    {"endpoint_id": "beta", "name": "Beta", "kind": "ehr", "grade": "C"},
                ],
            }
        )
    )
    (api / "alpha.json").write_text(json.dumps({"endpoint": {"grade": "A"}, "dimensions": []}))
    return tmp_path


def _payload(result: dict) -> dict:
    return json.loads(result["content"][0]["text"])


def test_initialize_reports_the_packaged_version(site: Path) -> None:
    """``serverInfo.version`` is the version this package actually is.

    It was a hand-typed ``"0.1.0"`` literal that nothing read. A client asking this
    server what it is talking to would have kept being told ``0.1.0`` after the package
    moved on, and no gate in the repository could have noticed -- the packaged version
    lives in ``pyproject.toml`` and this string was never compared to it.

    The comparison is against the packaging metadata rather than ``__version__``, so a
    future change that stops deriving one from the other is caught here too.
    """
    with (Path(__file__).resolve().parents[1] / "pyproject.toml").open("rb") as handle_:
        declared = str(tomllib.load(handle_)["project"]["version"])

    init = handle(site, {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init is not None
    assert init["result"]["serverInfo"]["version"] == declared


def test_initialize_and_tools_list(site: Path) -> None:
    init = handle(site, {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init is not None
    assert init["result"]["protocolVersion"] == PROTOCOL_VERSION
    assert set(init["result"]["capabilities"]) == {"tools", "resources", "prompts"}
    tools = handle(site, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert tools is not None
    names = {t["name"] for t in tools["result"]["tools"]}
    assert names == {
        "list_endpoints",
        "get_endpoint",
        "cited_passages",
        "declared_capabilities",
        "get_endpoint_history",
        "get_coverage",
        "get_platform_concentration",
        "get_ig_readiness",
        "get_baseline_delta",
        "grading_method",
    }


def test_list_filters_and_carries_the_comparability_caveat(site: Path) -> None:
    everything = _payload(call_tool(site, "list_endpoints", {}))
    assert everything["count"] == 2
    assert "comparable within a kind only" in everything["note"]

    payers = _payload(call_tool(site, "list_endpoints", {"kind": "payer"}))
    assert payers["count"] == 1
    assert payers["endpoints"][0]["endpoint_id"] == "alpha"

    by_grade = _payload(call_tool(site, "list_endpoints", {"grade": "c"}))
    assert by_grade["count"] == 1 and by_grade["endpoints"][0]["endpoint_id"] == "beta"


def test_get_endpoint_and_unknown(site: Path) -> None:
    assert (
        _payload(call_tool(site, "get_endpoint", {"endpoint_id": "alpha"}))["endpoint"]["grade"]
        == "A"
    )
    assert (
        "unknown endpoint"
        in _payload(call_tool(site, "get_endpoint", {"endpoint_id": "nope"}))["error"]
    )


@pytest.mark.parametrize("bad", ["../../etc/passwd", "a/b", "a\\b", "", ".."])
def test_get_endpoint_refuses_path_traversal(site: Path, bad: str) -> None:
    """An identifier from a model must never become an arbitrary filesystem path."""
    assert (
        "bare identifier"
        in _payload(call_tool(site, "get_endpoint", {"endpoint_id": bad}))["error"]
    )
    assert (
        "bare identifier"
        in _payload(call_tool(site, "get_endpoint_history", {"endpoint_id": bad}))["error"]
    )


def test_grading_method_states_the_limits(site: Path) -> None:
    method = _payload(call_tool(site, "grading_method", {}))
    assert "not an audit" in " ".join(method["limits"])
    # An assistant reading this must not be able to call three runner images three networks,
    # nor read a failed run as a statement that the endpoint is down.
    assert any("one provider's network" in limit for limit in method["limits"])
    assert any(
        "does not establish that the endpoint is down" in limit for limit in method["limits"]
    )
    assert any("no public base URL was found" in limit for limit in method["limits"])
    assert any("50 US states" in limit for limit in method["limits"])


def test_observatory_tools_read_static_json_and_handle_missing(site: Path) -> None:
    # Missing artifacts return structured errors rather than crashing.
    assert call_tool(site, "get_coverage", {})["isError"] is True
    assert call_tool(site, "get_coverage", {"scope": "invalid"})["isError"] is True
    assert call_tool(site, "get_platform_concentration", {})["isError"] is True
    assert call_tool(site, "get_ig_readiness", {})["isError"] is True
    assert call_tool(site, "get_baseline_delta", {})["isError"] is True
    assert call_tool(site, "get_endpoint_history", {"endpoint_id": "alpha"})["isError"] is True

    # Populate published static JSON surfaces and verify filtering & passthrough.
    (site / "api" / "history").mkdir(parents=True)
    (site / "api" / "history" / "alpha.json").write_text(
        json.dumps({"endpoint_id": "alpha", "observations": [{"date": "2027-01-01"}]}),
        encoding="utf-8",
    )
    (site / "api" / "coverage.json").write_text(
        json.dumps(
            {
                "generated_at": "2027-01-02",
                "states": [{"state": "TX", "verified": 6}, {"state": "FL", "verified": 5}],
                "organizations": [{"state": "TX", "name": "Plan A"}],
            }
        ),
        encoding="utf-8",
    )
    (site / "api" / "sbe-coverage.json").write_text(
        json.dumps(
            {"generated_at": "2027-01-02", "states": [{"state": "NY"}], "organizations": []}
        ),
        encoding="utf-8",
    )
    (site / "api" / "platforms.json").write_text(
        json.dumps({"axes": {"platform": {"groups": []}}}), encoding="utf-8"
    )
    (site / "api" / "ig-readiness.json").write_text(
        json.dumps(
            {
                "count": 2,
                "tracks": [{"key": "bulk_data"}, {"key": "carin_bb"}],
                "endpoints": [
                    {
                        "endpoint_id": "alpha",
                        "kind": "payer",
                        "tracks": {
                            "bulk_data": {"state": "declared"},
                            "carin_bb": {"state": "not_listed"},
                        },
                    },
                    {
                        "endpoint_id": "beta",
                        "kind": "ehr",
                        "tracks": {
                            "bulk_data": {"state": "not_listed"},
                            "carin_bb": {"state": "not_listed"},
                        },
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    (site / "api" / "baseline-delta.json").write_text(
        json.dumps({"baseline_date": "2026-12-31", "payer_ig_readiness": []}), encoding="utf-8"
    )

    assert (
        _payload(call_tool(site, "get_endpoint_history", {"endpoint_id": "alpha"}))["endpoint_id"]
        == "alpha"
    )
    assert len(_payload(call_tool(site, "get_coverage", {"scope": "ffe"}))["states"]) == 2
    tx = _payload(call_tool(site, "get_coverage", {"scope": "ffe", "state": "tx"}))
    assert tx["state_filter"] == "TX" and len(tx["states"]) == 1 and len(tx["organizations"]) == 1
    assert _payload(call_tool(site, "get_coverage", {"scope": "sbe"}))["states"][0]["state"] == "NY"
    assert "axes" in _payload(call_tool(site, "get_platform_concentration", {}))
    ig = _payload(call_tool(site, "get_ig_readiness", {"track": "bulk_data", "kind": "payer"}))
    assert ig["count"] == 1
    assert [t["key"] for t in ig["tracks"]] == ["bulk_data"]
    assert list(ig["endpoints"][0]["tracks"]) == ["bulk_data"]
    assert _payload(call_tool(site, "get_baseline_delta", {}))["baseline_date"] == "2026-12-31"


def test_resources_and_prompts_enforce_closed_whitelist(site: Path) -> None:
    listed = handle(site, {"jsonrpc": "2.0", "id": 20, "method": "resources/list"})
    assert listed is not None
    uris = {r["uri"] for r in listed["result"]["resources"]}
    assert "fhir-scorecard://api/index.json" in uris

    read_ok = handle(
        site,
        {
            "jsonrpc": "2.0",
            "id": 21,
            "method": "resources/read",
            "params": {"uri": "fhir-scorecard://api/index.json"},
        },
    )
    assert read_ok is not None
    assert json.loads(read_ok["result"]["contents"][0]["text"])["count"] == 2

    # Disallowed / missing / malformed resource URIs fail closed with -32602.
    for params in (
        {"uri": "file:///etc/passwd"},
        {"uri": "fhir-scorecard://api/baseline-delta.json"},
        {"uri": 123},
        "not-a-dict",
    ):
        err = handle(
            site, {"jsonrpc": "2.0", "id": 22, "method": "resources/read", "params": params}
        )
        assert err is not None and err["error"]["code"] == -32602

    prompts = handle(site, {"jsonrpc": "2.0", "id": 30, "method": "prompts/list"})
    assert prompts is not None
    assert {p["name"] for p in prompts["result"]["prompts"]} == {
        "endpoint-review",
        "cms-0057-f-brief",
    }

    p1 = handle(
        site,
        {
            "jsonrpc": "2.0",
            "id": 31,
            "method": "prompts/get",
            "params": {"name": "endpoint-review", "arguments": {"endpoint_id": "alpha"}},
        },
    )
    assert p1 is not None and "alpha" in p1["result"]["messages"][0]["content"]["text"]

    p2 = handle(
        site,
        {
            "jsonrpc": "2.0",
            "id": 32,
            "method": "prompts/get",
            "params": {"name": "cms-0057-f-brief"},
        },
    )
    assert p2 is not None and "get_baseline_delta" in p2["result"]["messages"][0]["content"]["text"]

    for bad_params in (
        {"name": "endpoint-review", "arguments": {"endpoint_id": "../bad"}},
        {"name": "cms-0057-f-brief", "arguments": {"extra": "1"}},
        {"name": "unknown-prompt"},
        {"name": "endpoint-review", "arguments": "not-a-dict"},
        "not-a-dict",
    ):
        err = handle(
            site, {"jsonrpc": "2.0", "id": 33, "method": "prompts/get", "params": bad_params}
        )
        assert err is not None and err["error"]["code"] == -32602


def test_unknown_tool_and_method(site: Path) -> None:
    assert "unknown tool" in _payload(call_tool(site, "nope", {}))["error"]
    bad = handle(site, {"jsonrpc": "2.0", "id": 9, "method": "nope"})
    assert bad is not None and bad["error"]["code"] == -32601


def test_notifications_get_no_response(site: Path) -> None:
    assert handle(site, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_missing_dataset_is_an_error_not_a_crash(tmp_path: Path) -> None:
    out = io.StringIO()
    serve(
        tmp_path,
        io.StringIO(
            '{"jsonrpc":"2.0","id":1,"method":"tools/call",'
            '"params":{"name":"list_endpoints","arguments":{}}}\n'
        ),
        out,
    )
    assert "FileNotFoundError" in out.getvalue()


def test_serve_survives_malformed_input(site: Path) -> None:
    out = io.StringIO()
    serve(site, io.StringIO('not json\n\n{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n'), out)
    lines = [json.loads(x) for x in out.getvalue().splitlines() if x.strip()]
    assert lines[0]["error"]["code"] == -32700
    assert lines[1]["result"]["tools"]
