"""Read-only MCP server over the published dataset.

Exposes the scorecard to an assistant without giving it network reach: the server reads the
committed dataset files and answers questions about them. There is no tool here that probes an
endpoint, because a model deciding to fetch arbitrary URLs is a different and much larger
security surface than one reading a file this project already publishes.

Speaks JSON-RPC 2.0 over stdio, stdlib only. Supports read-only tools, resources, and prompts.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO

from fhir_scorecard import __version__

PROTOCOL_VERSION = "2024-11-05"

#: Reported to every MCP client in the ``initialize`` response. The version is *derived*
#: rather than typed: it read ``0.1.0`` as a literal, which was correct on the day it was
#: written and would have gone on being reported after the package moved to ``0.2.0``.
#: Nothing asserted it, so an assistant asking this server which version it was talking to
#: would have been told a number that was simply out of date -- a stale value published as a
#: current fact, with no way for the client to tell.
SERVER_INFO = {"name": "io.github.ChelseaKR/fhir-scorecard", "version": __version__}

_TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_endpoints",
        "description": (
            "List graded FHIR endpoints, optionally filtered by kind "
            "(payer, payer_provider_directory, provider, ehr, reference) "
            "or by grade."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "description": "Filter by endpoint category"},
                "grade": {"type": "string", "description": "Filter by letter grade A-F"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_endpoint",
        "description": (
            "Full scorecard for one endpoint: every dimension, every finding with "
            "its spec citation, availability, IG readiness, discovery diagnostics, "
            "and drift history."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"endpoint_id": {"type": "string"}},
            "required": ["endpoint_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "cited_passages",
        "description": (
            "For one endpoint, each finding together with the passages of the FHIR, "
            "SMART App Launch, or US Core specification page it cites, quoted verbatim "
            "from the copies retained under corpus/. No model is called; use these "
            "passages to explain a finding in the specification's own words."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"endpoint_id": {"type": "string"}},
            "required": ["endpoint_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "declared_capabilities",
        "description": (
            "What one endpoint's CapabilityStatement declared: every resource, interaction, "
            "search parameter, operation and profile as flat rows, with the retrieval date and "
            "the document's SHA-256. An observation of a declaration, never a test of it. The "
            "state field says when there was no readable declaration, and rows is null then, "
            "never an empty list."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"endpoint_id": {"type": "string"}},
            "required": ["endpoint_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_endpoint_history",
        "description": (
            "Recorded availability observations and capability-declaration drift timeline for "
            "one endpoint, as published in api/history/<endpoint_id>.json."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"endpoint_id": {"type": "string"}},
            "required": ["endpoint_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_coverage",
        "description": (
            "Public FHIR endpoint discovery coverage census with 95% Wilson score intervals "
            "for the federal HealthCare.gov marketplace (scope='ffe', 30 states) or State-Based "
            "Exchanges (scope='sbe', 20 jurisdictions), optionally filtered by 2-letter state code."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "scope": {
                    "type": "string",
                    "enum": ["ffe", "sbe"],
                    "description": "Sampling frame to read: 'ffe' (default) or 'sbe'",
                },
                "state": {
                    "type": "string",
                    "description": "Optional 2-letter US state/jurisdiction postal code",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_platform_concentration",
        "description": (
            "Declared CapabilityStatement software vendors and shared registrable hosting "
            "domains across the registry, as published in api/platforms.json."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_ig_readiness",
        "description": (
            "Observed public declarations across healthcare implementation guide tracks "
            "(Da Vinci Drug Formulary, Da Vinci PAS/PDex/CRD/DTR, CARIN Blue Button, FHIR Bulk "
            "Data Access), optionally filtered by track key or endpoint kind."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "track": {"type": "string", "description": "Optional IG track key"},
                "kind": {"type": "string", "description": "Optional endpoint category"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_baseline_delta",
        "description": (
            "Live comparison of observed public FHIR implementation guide, Backend Services, "
            "and discovery hygiene declarations against the frozen 2026-12-31 pre-CMS-0057-F "
            "baseline receipt, including reachability (not_retrieved) deltas."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "grading_method",
        "description": (
            "How grades are computed, what each finding code checks, and the "
            "documented limits of the dataset. Read this before characterizing "
            "any grade."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
]

_ALLOWED_ARGUMENTS: dict[str, frozenset[str]] = {
    "list_endpoints": frozenset({"kind", "grade"}),
    "get_endpoint": frozenset({"endpoint_id"}),
    "cited_passages": frozenset({"endpoint_id"}),
    "declared_capabilities": frozenset({"endpoint_id"}),
    "get_endpoint_history": frozenset({"endpoint_id"}),
    "get_coverage": frozenset({"scope", "state"}),
    "get_platform_concentration": frozenset(),
    "get_ig_readiness": frozenset({"track", "kind"}),
    "get_baseline_delta": frozenset(),
    "grading_method": frozenset(),
}

_STRING_ARGUMENTS: dict[str, tuple[str, ...]] = {
    "list_endpoints": ("kind", "grade"),
    "get_coverage": ("scope", "state"),
    "get_ig_readiness": ("track", "kind"),
}

#: Closed whitelist of static site artifacts exposed via MCP resources/list & resources/read.
_RESOURCE_SPECS: tuple[tuple[str, str, str, str], ...] = (
    (
        "fhir-scorecard://api/index.json",
        "api/index.json",
        "application/json",
        "Endpoint index with current letter grades, kinds, and generation timestamp",
    ),
    (
        "fhir-scorecard://dataset.csv",
        "dataset.csv",
        "text/csv",
        "Flat CSV scorecard dataset across all enabled registry endpoints",
    ),
    (
        "fhir-scorecard://api/platforms.json",
        "api/platforms.json",
        "application/json",
        "Platform and registrable-domain concentration report",
    ),
    (
        "fhir-scorecard://api/ig-readiness.json",
        "api/ig-readiness.json",
        "application/json",
        "Implementation guide declaration matrix across all endpoint categories",
    ),
    (
        "fhir-scorecard://api/coverage.json",
        "api/coverage.json",
        "application/json",
        "PY2026 Federal Marketplace (30-state) public FHIR discovery coverage census",
    ),
    (
        "fhir-scorecard://api/sbe-coverage.json",
        "api/sbe-coverage.json",
        "application/json",
        "PY2026 State-Based Exchange (20-jurisdiction) public FHIR discovery coverage census",
    ),
    (
        "fhir-scorecard://api/baseline-delta.json",
        "api/baseline-delta.json",
        "application/json",
        "Live longitudinal delta against the frozen 2026-12-31 pre-CMS-0057-F baseline",
    ),
)

_RESOURCES_BY_URI: dict[str, tuple[str, str, str]] = {
    uri: (rel_path, mime, desc) for uri, rel_path, mime, desc in _RESOURCE_SPECS
}

_PROMPTS: list[dict[str, Any]] = [
    {
        "name": "endpoint-review",
        "description": (
            "Structured, spec-cited review of one FHIR endpoint's public discovery scorecard."
        ),
        "arguments": [
            {
                "name": "endpoint_id",
                "description": "Bare endpoint identifier (e.g. cms-blue-button-2)",
                "required": True,
            }
        ],
    },
    {
        "name": "cms-0057-f-brief",
        "description": (
            "Observational briefing on declared implementation guides and movement since the "
            "frozen 2026-12-31 pre-CMS-0057-F baseline."
        ),
        "arguments": [],
    },
]

_METHOD_NOTE = {
    "dimensions": {
        "reachability": "35% weight. Does /metadata answer, over HTTPS, in reasonable time.",
        "transparency": "35% weight. What the CapabilityStatement declares about itself.",
        "interop": "30% weight. Declared profiles and authorization surface.",
    },
    "not_observed": (
        "An endpoint whose documents no vantage retrieved on a run is published with grade "
        "'not observed' and empty dimension scores, not F. Nothing on such a record describes "
        "what the endpoint publishes, and it must not be characterized as a low grade, a "
        "failure, or an absence of declared capability. F means the endpoint answered and its "
        "documents scored below the D threshold."
    ),
    "comparability": (
        "Grades are comparable within a kind only. A payer Patient Access API and "
        "an EHR vendor sandbox answer to different implementation guides and are "
        "never ranked against each other."
    ),
    "not_applicable": (
        "Provider Directory APIs are required to be reachable without "
        "authentication and are not scored on SMART discovery or OAuth."
    ),
    "version_awareness": (
        "Each endpoint declares the FHIR release it intends to serve and is "
        "checked against that, not against R4 unconditionally."
    ),
    "limits": [
        "Observational snapshot of public surfaces; not an audit, not a compliance "
        "determination, not a statement about care quality.",
        "Latency is a median across the vantages that answered, and those vantages are three "
        "GitHub-hosted runner images on one provider's network rather than three independent "
        "networks (unless a fresh off-network probe artifact is reconciled); bands are "
        "deliberately coarse for that reason.",
        "A run in which no vantage reached an endpoint says the endpoint was not reached from "
        "that network on that day. It does not establish that the endpoint is down.",
        "Curated cohorts cover all 50 US states and DC (30 FFE states, 20 SBE jurisdictions, "
        "California) plus the 32 Medicare Advantage parent organizations enrolling >=100,000 "
        "beneficiaries; keep each sampling frame's denominator and 95% Wilson score interval "
        "distinct and do not extrapolate beyond its frame.",
        "Absence from this dataset means no public base URL was found, not that no API exists.",
    ],
}


def _load(site_dir: Path) -> dict[str, Any]:
    index_path = site_dir / "api" / "index.json"
    if not index_path.is_file():
        raise FileNotFoundError(f"no dataset at {index_path}; run 'fhir-scorecard grade' first")
    raw = json.loads(index_path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


def _load_static_json(site_dir: Path, rel_path: str, label: str) -> dict[str, Any] | str:
    target = site_dir / rel_path
    if not target.is_file():
        return f"no {label} artifact is published in this build ({rel_path})"
    raw = json.loads(target.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


def _text(payload: object) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}


def _error(message: str) -> dict[str, Any]:
    return {
        "isError": True,
        "content": [{"type": "text", "text": json.dumps({"error": message}, indent=2)}],
    }


def _bare_id(arguments: dict[str, Any]) -> str | None:
    """The requested endpoint id, or ``None`` if it could address anything but one file.

    Path traversal and type guard, shared by every tool that turns an id into a filename.
    """
    raw = arguments.get("endpoint_id")
    if not isinstance(raw, str):
        return None
    endpoint_id = raw.strip()
    if (
        not endpoint_id
        or "/" in endpoint_id
        or "\\" in endpoint_id
        or ".." in endpoint_id
        or any(ord(ch) < 0x20 for ch in endpoint_id)
    ):
        return None
    return endpoint_id


def _validate_arguments(name: str, arguments: Any) -> str | None:
    if not isinstance(arguments, dict):
        return "arguments must be a JSON object"
    allowed = _ALLOWED_ARGUMENTS.get(name)
    if allowed is None:
        return f"unknown tool {name!r}"
    extra = sorted(str(key) for key in arguments if key not in allowed)
    if extra:
        return f"unexpected argument(s) for {name}: {', '.join(extra)}"
    for key in _STRING_ARGUMENTS.get(name, ()):
        if key in arguments and arguments[key] is not None and not isinstance(arguments[key], str):
            return f"{key} must be a string"
    return None


def _declared_capabilities(site_dir: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    """One endpoint's published declaration (#102), exactly as the site serves it."""
    from fhir_scorecard.matrix import API_DIR

    endpoint_id = _bare_id(arguments)
    if endpoint_id is None:
        return _error("endpoint_id must be a bare identifier")
    path = site_dir / API_DIR / f"{endpoint_id}.json"
    if not path.is_file():
        return _error(f"no declaration is published for {endpoint_id!r}")
    return _text(json.loads(path.read_text(encoding="utf-8")))


def _endpoint_history(site_dir: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    endpoint_id = _bare_id(arguments)
    if endpoint_id is None:
        return _error("endpoint_id must be a bare identifier")
    path = site_dir / "api" / "history" / f"{endpoint_id}.json"
    if not path.is_file():
        return _error(f"no history is published for {endpoint_id!r}")
    return _text(json.loads(path.read_text(encoding="utf-8")))


def _get_coverage(site_dir: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    scope = str(arguments.get("scope") or "ffe").strip().lower()
    if scope not in {"ffe", "sbe"}:
        return _error("scope must be 'ffe' or 'sbe'")
    rel = "api/coverage.json" if scope == "ffe" else "api/sbe-coverage.json"
    loaded = _load_static_json(site_dir, rel, f"{scope} coverage")
    if isinstance(loaded, str):
        return _error(loaded)
    state = arguments.get("state")
    if state:
        code = state.strip().upper()
        states = [s for s in loaded.get("states", []) if str(s.get("state", "")).upper() == code]
        orgs = [
            o for o in loaded.get("organizations", []) if str(o.get("state", "")).upper() == code
        ]
        return _text(
            {
                "scope": scope,
                "state_filter": code,
                "generated_at": loaded.get("generated_at"),
                "states": states,
                "organizations": orgs,
            }
        )
    return _text(loaded)


def _get_ig_readiness(site_dir: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    loaded = _load_static_json(site_dir, "api/ig-readiness.json", "IG readiness")
    if isinstance(loaded, str):
        return _error(loaded)
    track = arguments.get("track")
    kind = arguments.get("kind")
    tracks = list(loaded.get("tracks", []))
    endpoints = list(loaded.get("endpoints", []))
    if track:
        tracks = [t for t in tracks if t.get("key") == track]
        endpoints = [
            {**ep, "tracks": {k: v for k, v in (ep.get("tracks") or {}).items() if k == track}}
            for ep in endpoints
        ]
    if kind:
        endpoints = [ep for ep in endpoints if ep.get("kind") == kind]
    return _text({**loaded, "count": len(endpoints), "tracks": tracks, "endpoints": endpoints})


def _list_endpoints(site_dir: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    index = _load(site_dir)
    rows = [e for e in index.get("endpoints", []) if isinstance(e, dict)]
    kind = arguments.get("kind")
    grade = arguments.get("grade")
    if kind:
        rows = [e for e in rows if e.get("kind") == kind]
    if grade:
        rows = [e for e in rows if str(e.get("grade", "")).upper() == str(grade).upper()]
    return _text(
        {
            "count": len(rows),
            "generated_at": index.get("generated_at"),
            "vantage": index.get("vantage"),
            "endpoints": rows,
            "note": _METHOD_NOTE["comparability"],
        }
    )


def _static_artifact_tool(site_dir: Path, rel_path: str, label: str) -> dict[str, Any]:
    loaded = _load_static_json(site_dir, rel_path, label)
    return _error(loaded) if isinstance(loaded, str) else _text(loaded)


def _endpoint_record_tool(
    site_dir: Path, name: str, arguments: dict[str, Any], root: Path | None
) -> dict[str, Any]:
    endpoint_id = _bare_id(arguments)
    if endpoint_id is None:
        return _error("endpoint_id must be a bare identifier")
    path = site_dir / "api" / "endpoint" / f"{endpoint_id}.json"
    if not path.is_file():
        return _error(f"unknown endpoint {endpoint_id!r}")
    record = json.loads(path.read_text(encoding="utf-8"))
    if name == "get_endpoint":
        return _text(record)
    return _text(cited_passages(record, site_dir.parent if root is None else root))


def call_tool(
    site_dir: Path, name: str, arguments: dict[str, Any], *, root: Path | None = None
) -> dict[str, Any]:
    problem = _validate_arguments(name, arguments)
    if problem is not None:
        return _error(problem)
    if name == "grading_method":
        return _text(_METHOD_NOTE)
    if name == "list_endpoints":
        return _list_endpoints(site_dir, arguments)
    if name == "declared_capabilities":
        return _declared_capabilities(site_dir, arguments)
    if name == "get_endpoint_history":
        return _endpoint_history(site_dir, arguments)
    if name == "get_coverage":
        return _get_coverage(site_dir, arguments)
    if name == "get_platform_concentration":
        return _static_artifact_tool(site_dir, "api/platforms.json", "platform concentration")
    if name == "get_ig_readiness":
        return _get_ig_readiness(site_dir, arguments)
    if name == "get_baseline_delta":
        return _static_artifact_tool(site_dir, "api/baseline-delta.json", "baseline delta")
    return _endpoint_record_tool(site_dir, name, arguments, root)


def _list_resources(site_dir: Path) -> dict[str, Any]:
    available = [
        {"uri": uri, "name": rel_path, "mimeType": mime, "description": desc}
        for uri, rel_path, mime, desc in _RESOURCE_SPECS
        if (site_dir / rel_path).is_file()
    ]
    return {"resources": available}


def _read_resource(site_dir: Path, request: dict[str, Any]) -> dict[str, Any] | str:
    params = request.get("params")
    if not isinstance(params, dict) or not isinstance(params.get("uri"), str):
        return "uri must be a string"
    uri = params["uri"]
    spec = _RESOURCES_BY_URI.get(uri)
    if spec is None:
        return f"unknown resource {uri!r}"
    rel_path, mime, _desc = spec
    target = site_dir / rel_path
    if not target.is_file():
        return f"resource {uri!r} is not present in this build"
    return {
        "contents": [{"uri": uri, "mimeType": mime, "text": target.read_text(encoding="utf-8")}]
    }


def _get_prompt(request: dict[str, Any]) -> dict[str, Any] | str:
    params = request.get("params")
    if not isinstance(params, dict) or not isinstance(params.get("name"), str):
        return "prompt name must be a string"
    name = params["name"]
    raw_args = params.get("arguments")
    if raw_args is not None and not isinstance(raw_args, dict):
        return "prompt arguments must be a JSON object"
    args = raw_args or {}
    if name == "endpoint-review":
        eid = _bare_id(args)
        if eid is None:
            return "endpoint_id must be a bare identifier"
        return {
            "description": f"Spec-cited review of {eid}",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            f"Review public FHIR endpoint '{eid}'. Call grading_method, "
                            f"get_endpoint(endpoint_id='{eid}'), and cited_passages(endpoint_id='{eid}'). "
                            "Report only observed discovery facts, keep 'not observed' distinct from 'F', "
                            "cite the retained spec passages verbatim, and never make a compliance determination."
                        ),
                    },
                }
            ],
        }
    if name == "cms-0057-f-brief":
        if args:
            return "cms-0057-f-brief accepts no arguments"
        return {
            "description": "Observational CMS-0057-F IG readiness and baseline-delta brief",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            "Summarize observed public FHIR implementation guide declarations "
                            "and movement since the 2026-12-31 pre-CMS-0057-F baseline. Call "
                            "grading_method, get_ig_readiness, and get_baseline_delta. Always "
                            "report not_retrieved deltas alongside declared deltas and never "
                            "characterize any organization as compliant or non-compliant."
                        ),
                    },
                }
            ],
        }
    return f"unknown prompt {name!r}"


def cited_passages(record: dict[str, Any], root: Path) -> dict[str, Any]:
    """Each finding with the verbatim specification passages its citation points at.

    Deterministic: lexical retrieval over the retained pages under ``corpus/``;
    no model is involved. The passages are the specification's own words, so a
    client that explains a finding can quote rather than recall.
    """
    from fhir_scorecard.ai.corpus import CorpusError, CorpusIndex
    from fhir_scorecard.ai.narrate import _findings, grounding_passages

    try:
        corpus = CorpusIndex.load(root)
    except CorpusError as exc:
        return {"error": f"corpus unavailable: {exc}"}
    findings = _findings(record)
    rows = []
    for finding in findings:
        passages, unresolved = grounding_passages([finding], corpus)
        rows.append(
            {
                "code": finding.get("code"),
                "dimension": finding.get("dimension"),
                "ok": finding.get("ok"),
                "observed": finding.get("observed", True),
                "message": finding.get("message"),
                "citation": finding.get("citation"),
                "passages": [
                    {
                        "passage_id": p.passage_id,
                        "source": corpus.documents[p.source_id].label,
                        "heading": p.heading,
                        "text": p.text,
                    }
                    for p in passages
                ],
                "citation_not_retained": unresolved,
            }
        )
    # The per-endpoint API file nests identity under "endpoint"; scorecards.json does not.
    nested = record.get("endpoint")
    endpoint: dict[str, Any] = nested if isinstance(nested, dict) else record
    return {
        "endpoint_id": endpoint.get("endpoint_id"),
        "grade": endpoint.get("grade"),
        # Why no vantage reached it, when none did (#117). An assistant asked about an endpoint
        # graded "not observed" could otherwise only say that nothing was retrieved; this is the
        # difference between a payer that requires credentials and a payer whose public record is
        # broken, and it is the difference a reader is actually asking about. Reported as the
        # condition observed, with no claim about whose choice it was.
        "failure_kinds": endpoint.get("failure_kinds") or [],
        "findings": rows,
        "note": (
            "Passages are quoted verbatim from retained copies of the cited pages "
            "(corpus/SOURCES.json). They are retrieval matches, not a determination; "
            "the finding message is the graded fact."
        ),
    }


def _call_params(request: dict[str, Any]) -> tuple[str, dict[str, Any]] | str:
    raw_params = request.get("params")
    if raw_params is not None and not isinstance(raw_params, dict):
        return "params must be a JSON object"
    params = raw_params or {}
    name = params.get("name")
    if not isinstance(name, str) or not name.strip():
        return "tool name must be a non-empty string"
    raw_arguments = params.get("arguments")
    if raw_arguments is not None and not isinstance(raw_arguments, dict):
        return "arguments must be a JSON object"
    return name, (raw_arguments if raw_arguments is not None else {})


def _rpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _dispatch_method(
    site_dir: Path, method: str, request: dict[str, Any], root: Path | None
) -> dict[str, Any] | tuple[int, str]:
    if method == "initialize":
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
            "serverInfo": SERVER_INFO,
        }
    if method == "tools/list":
        return {"tools": _TOOLS}
    if method == "tools/call":
        parsed = _call_params(request)
        if isinstance(parsed, str):
            return (-32602, parsed)
        tool_name, arguments = parsed
        return call_tool(site_dir, tool_name, arguments, root=root)
    if method == "resources/list":
        return _list_resources(site_dir)
    if method == "resources/read":
        res = _read_resource(site_dir, request)
        return (-32602, res) if isinstance(res, str) else res
    if method == "prompts/list":
        return {"prompts": _PROMPTS}
    if method == "prompts/get":
        prompt = _get_prompt(request)
        return (-32602, prompt) if isinstance(prompt, str) else prompt
    return (-32601, f"unknown method {method!r}")


def handle(
    site_dir: Path, request: dict[str, Any], *, root: Path | None = None
) -> dict[str, Any] | None:
    if not isinstance(request, dict) or not isinstance(request.get("method"), str):
        return _rpc_error(
            request.get("id") if isinstance(request, dict) else None, -32600, "invalid request"
        )
    method = request["method"]
    request_id = request.get("id")
    outcome = _dispatch_method(site_dir, method, request, root)
    if request_id is None:
        return None
    if isinstance(outcome, tuple):
        code, message = outcome
        return _rpc_error(request_id, code, message)
    return {"jsonrpc": "2.0", "id": request_id, "result": outcome}


def serve(
    site_dir: Path,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    *,
    root: Path | None = None,
) -> int:
    source = stdin if stdin is not None else sys.stdin
    sink = stdout if stdout is not None else sys.stdout
    for line in source:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            sink.write(json.dumps(_rpc_error(None, -32700, "parse error")) + "\n")
            sink.flush()
            continue
        try:
            response = handle(site_dir, request, root=root)
        except Exception as exc:  # a bad request must not kill the server
            response = _rpc_error(
                request.get("id") if isinstance(request, dict) else None,
                -32603,
                f"{type(exc).__name__}: {exc}",
            )
        if response is not None:
            sink.write(json.dumps(response) + "\n")
            sink.flush()
    return 0
