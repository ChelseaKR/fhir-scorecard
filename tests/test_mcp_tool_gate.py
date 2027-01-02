"""Deterministic MCP boundary and agent tool_use conformance gate.

Verifies Gauntlet-aligned MCP invariants on ``fhir_scorecard.mcp``:

1. Read-only tool inventory and closed JSON schemas (``additionalProperties: false``, no URL,
   header, credential, or patient-identifier inputs).
2. Zero network, zero patient-data, zero authentication, and zero filesystem-write side effects
   across offline registry queries.
3. Fail-closed rejection of unknown JSON-RPC methods, unknown tools, non-object arguments,
   undeclared/injected arguments, wrong types, and path-traversal or control-character IDs.
4. Call-budget discipline and byte-for-byte determinism across multi-turn agent ``tool_use``
   trajectories.
5. Spec-cited output provenance: every retained citation in ``cited_passages`` resolves
   verbatim to passages present in the retained specification corpus under ``corpus/``.
"""

from __future__ import annotations

import ast
import hashlib
import http.client
import io
import json
import socket
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from fhir_scorecard import mcp
from fhir_scorecard.cli import main

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
MCP_SOURCE = ROOT / "src" / "fhir_scorecard" / "mcp.py"

EXPECTED_READ_ONLY_TOOLS = frozenset(
    {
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
)

FORBIDDEN_TOOL_VERBS = (
    "probe",
    "fetch",
    "write",
    "edit",
    "update",
    "delete",
    "narrate",
    "auth",
    "login",
    "token",
    "patient",
)

FORBIDDEN_PARAM_NAMES = frozenset(
    {
        "url",
        "base_url",
        "headers",
        "authorization",
        "token",
        "cookie",
        "patient",
        "patient_id",
        "path",
        "file",
    }
)


@pytest.fixture(scope="module")
def built_site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    base = tmp_path_factory.mktemp("mcp_gate")
    out = base / "site"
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
            str(base / "history.json"),
        ]
    )
    assert rc == 0
    return out


def _tree_digest(directory: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            rel = path.relative_to(directory).as_posix()
            digests[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digests, f"{directory} holds no files to hash"
    return digests


def _decode_tool_result(response: dict[str, Any] | None) -> tuple[bool, dict[str, Any]]:
    assert response is not None
    assert "result" in response, f"expected tool result envelope, got {response}"
    result = response["result"]
    is_error = bool(result.get("isError", False))
    content = result["content"]
    assert isinstance(content, list) and len(content) == 1
    assert content[0]["type"] == "text"
    payload = json.loads(content[0]["text"])
    assert isinstance(payload, dict)
    return is_error, payload


@dataclass
class BudgetedMcpHarness:
    """Deterministic agent tool_use harness enforcing an explicit call ceiling."""

    site_dir: Path
    root_dir: Path
    max_calls: int
    calls_made: int = 0
    transcript: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def use_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if self.calls_made >= self.max_calls:
            raise RuntimeError(f"MCP tool_use call budget exceeded ({self.max_calls})")
        self.calls_made += 1
        self.transcript.append((name, dict(arguments)))
        response = mcp.handle(
            self.site_dir,
            {
                "jsonrpc": "2.0",
                "id": self.calls_made,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
            root=self.root_dir,
        )
        is_error, payload = _decode_tool_result(response)
        if is_error:
            raise ValueError(f"tool {name} returned error: {payload.get('error')}")
        return payload


def test_tool_inventory_is_strictly_read_only_and_closed_schema(built_site: Path) -> None:
    response = mcp.handle(built_site, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert response is not None
    tools = response["result"]["tools"]
    names = {tool["name"] for tool in tools}
    assert names == EXPECTED_READ_ONLY_TOOLS

    for tool in tools:
        lowered_name = tool["name"].lower()
        for verb in FORBIDDEN_TOOL_VERBS:
            assert verb not in lowered_name, f"tool {tool['name']} exposes forbidden verb {verb}"
        schema = tool["inputSchema"]
        assert schema["type"] == "object"
        assert schema.get("additionalProperties") is False, (
            f"{tool['name']} must set additionalProperties=False to fail closed on injected args"
        )
        declared_props = set(schema.get("properties", {}))
        assert not (declared_props & FORBIDDEN_PARAM_NAMES), (
            f"{tool['name']} exposes forbidden parameter(s): {declared_props & FORBIDDEN_PARAM_NAMES}"
        )


def test_mcp_module_imports_no_network_or_subprocess_primitives() -> None:
    tree = ast.parse(MCP_SOURCE.read_text(encoding="utf-8"))
    forbidden_modules = {
        "socket",
        "http",
        "http.client",
        "urllib",
        "urllib.request",
        "subprocess",
        "requests",
        "httpx",
        "fhir_scorecard.fetch",
    }
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert not (imported & forbidden_modules), f"mcp.py imports forbidden module(s): {imported}"


def test_offline_queries_have_zero_network_auth_phi_or_filesystem_side_effects(
    built_site: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _forbid(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("network egress is forbidden inside the MCP server boundary")

    monkeypatch.setattr(socket, "socket", _forbid)
    monkeypatch.setattr(urllib.request, "urlopen", _forbid)
    monkeypatch.setattr(http.client, "HTTPSConnection", _forbid)
    monkeypatch.setattr("fhir_scorecard.fetch.fetch_json", _forbid)

    before_site = _tree_digest(built_site)

    harness = BudgetedMcpHarness(site_dir=built_site, root_dir=ROOT, max_calls=11)
    method = harness.use_tool("grading_method", {})
    listed = harness.use_tool("list_endpoints", {})
    assert listed["count"] == 5

    for eid in ("cms-blue-button-2", "inferno-reference", "aspirus-patient-access"):
        ep = harness.use_tool("get_endpoint", {"endpoint_id": eid})
        cited = harness.use_tool("cited_passages", {"endpoint_id": eid})
        caps = harness.use_tool("declared_capabilities", {"endpoint_id": eid})
        serialized = json.dumps([method, ep, cited, caps]).lower()
        for phi_or_auth in ("authorization:", "bearer ", "client_secret", "ssn", "dateofbirth"):
            assert phi_or_auth not in serialized

    after_site = _tree_digest(built_site)
    assert after_site == before_site, "MCP tool calls mutated files inside the site directory"


@pytest.mark.parametrize(
    "unknown_tool",
    [
        "probe_endpoint",
        "fetch_patient",
        "check_endpoint",
        "write_registry",
        "narrate",
        "__import__",
    ],
)
def test_unknown_tools_fail_closed(built_site: Path, unknown_tool: str) -> None:
    response = mcp.handle(
        built_site,
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {"name": unknown_tool, "arguments": {}},
        },
    )
    is_error, payload = _decode_tool_result(response)
    assert is_error is True
    assert f"unknown tool {unknown_tool!r}" in payload["error"]


@pytest.mark.parametrize(
    ("tool_name", "bad_args", "expected_substring"),
    [
        (
            "grading_method",
            {"url": "https://evil.example/Patient"},
            "unexpected argument(s) for grading_method: url",
        ),
        (
            "list_endpoints",
            {"kind": "payer", "patient_id": "123"},
            "unexpected argument(s) for list_endpoints: patient_id",
        ),
        ("list_endpoints", {"kind": ["payer"]}, "kind must be a string"),
        ("list_endpoints", {"grade": 100}, "grade must be a string"),
        (
            "get_endpoint",
            {"endpoint_id": "cms-blue-button-2", "headers": {"Authorization": "Bearer secret"}},
            "unexpected argument(s) for get_endpoint: headers",
        ),
        ("get_endpoint", {}, "bare identifier"),
        ("get_endpoint", {"endpoint_id": 123}, "bare identifier"),
        ("get_endpoint", {"endpoint_id": ["cms-blue-button-2"]}, "bare identifier"),
        ("get_endpoint", {"endpoint_id": "../../etc/passwd"}, "bare identifier"),
        ("cited_passages", {"endpoint_id": "../scorecards"}, "bare identifier"),
        ("declared_capabilities", {"endpoint_id": "cms-blue-button-2\x00"}, "bare identifier"),
        ("declared_capabilities", {"endpoint_id": "cms/blue"}, "bare identifier"),
        ("declared_capabilities", {"endpoint_id": "cms\\blue"}, "bare identifier"),
    ],
)
def test_malformed_or_injected_tool_arguments_fail_closed(
    built_site: Path,
    tool_name: str,
    bad_args: dict[str, Any],
    expected_substring: str,
) -> None:
    result = mcp.call_tool(built_site, tool_name, bad_args, root=ROOT)
    assert result.get("isError") is True
    payload = json.loads(result["content"][0]["text"])
    assert expected_substring in payload["error"]


@pytest.mark.parametrize(
    ("envelope", "expected_code"),
    [
        ({"jsonrpc": "2.0", "id": 1, "method": 42}, -32600),
        ({"jsonrpc": "2.0", "id": 2}, -32600),
        ({"jsonrpc": "2.0", "id": 3, "method": "tools/delete"}, -32601),
        ({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": ["not-an-object"]}, -32602),
        ({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": ""}}, -32602),
        (
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "grading_method", "arguments": "not-a-dict"},
            },
            -32602,
        ),
    ],
)
def test_malformed_jsonrpc_envelopes_fail_closed_with_protocol_codes(
    built_site: Path, envelope: dict[str, Any], expected_code: int
) -> None:
    response = mcp.handle(built_site, envelope, root=ROOT)
    assert response is not None
    assert response["error"]["code"] == expected_code


def test_stdio_stream_rejects_non_object_json_and_continues_serving(built_site: Path) -> None:
    stream_in = io.StringIO(
        '["batch-not-supported"]\n'
        '{"jsonrpc":"2.0","id":10,"method":"tools/call","params":{"name":"grading_method","arguments":{}}}\n'
    )
    stream_out = io.StringIO()
    assert mcp.serve(built_site, stream_in, stream_out, root=ROOT) == 0
    lines = [json.loads(line) for line in stream_out.getvalue().splitlines() if line.strip()]
    assert len(lines) == 2
    assert lines[0]["error"]["code"] == -32600
    is_error, payload = _decode_tool_result(lines[1])
    assert not is_error
    assert "dimensions" in payload


def test_call_budget_discipline_and_deterministic_agent_trajectory(built_site: Path) -> None:
    def _run_payer_audit_trajectory() -> list[dict[str, Any]]:
        agent = BudgetedMcpHarness(site_dir=built_site, root_dir=ROOT, max_calls=4)
        method = agent.use_tool("grading_method", {})
        payers = agent.use_tool("list_endpoints", {"kind": "payer"})
        target_id = payers["endpoints"][0]["endpoint_id"]
        scorecard = agent.use_tool("get_endpoint", {"endpoint_id": target_id})
        citations = agent.use_tool("cited_passages", {"endpoint_id": target_id})
        assert agent.calls_made == 4
        with pytest.raises(RuntimeError, match="call budget exceeded"):
            agent.use_tool("grading_method", {})
        return [method, payers, scorecard, citations]

    first = _run_payer_audit_trajectory()
    second = _run_payer_audit_trajectory()
    assert first == second

    # Refusal / not-observed trajectory completes within 3 calls and never mislabels as F.
    refusal_agent = BudgetedMcpHarness(site_dir=built_site, root_dir=ROOT, max_calls=3)
    ep = refusal_agent.use_tool("get_endpoint", {"endpoint_id": "aspirus-patient-access"})
    cited = refusal_agent.use_tool("cited_passages", {"endpoint_id": "aspirus-patient-access"})
    caps = refusal_agent.use_tool(
        "declared_capabilities", {"endpoint_id": "aspirus-patient-access"}
    )
    assert ep["endpoint"]["grade"] == "not observed"
    assert ep["endpoint"]["grade"] != "F"
    assert cited["failure_kinds"] == ["tls"]
    assert caps["rows"] is None
    assert refusal_agent.calls_made == 3


def test_spec_cited_output_provenance_verifies_against_retained_corpus(built_site: Path) -> None:
    sources = json.loads((ROOT / "corpus" / "SOURCES.json").read_text(encoding="utf-8"))
    retained_urls = {url for entry in sources["sources"] for url in entry["citation_urls"]}
    assert len(retained_urls) == 4

    from fhir_scorecard.ai.corpus import CorpusIndex

    corpus = CorpusIndex.load(ROOT)
    passage_by_id = {p.passage_id: p for doc in corpus.documents.values() for p in doc.passages}

    for eid in ("cms-blue-button-2", "inferno-reference", "oracle-health-open"):
        result = mcp.call_tool(built_site, "cited_passages", {"endpoint_id": eid}, root=ROOT)
        assert not result.get("isError")
        payload = json.loads(result["content"][0]["text"])
        assert payload["endpoint_id"] == eid
        assert payload["findings"], f"{eid} produced no findings"
        for finding in payload["findings"]:
            citation = finding["citation"]
            assert isinstance(citation, str) and citation.startswith("https://hl7.org/fhir/")
            assert citation in retained_urls
            assert finding["citation_not_retained"] == []
            assert finding["passages"], f"{eid} {finding['code']} resolved zero passages"
            for passage in finding["passages"]:
                indexed = passage_by_id[passage["passage_id"]]
                assert passage["text"] == indexed.text
                assert passage["heading"] == indexed.heading
                assert passage["source"] == corpus.documents[indexed.source_id].label
