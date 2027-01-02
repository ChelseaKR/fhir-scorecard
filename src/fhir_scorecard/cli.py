"""Command-line entry point: grade a registry of endpoints, online or from offline fixtures."""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fhir_scorecard.accessibility import audit_accessibility
from fhir_scorecard.archive import (
    ARCHIVE_PATH,
    Record,
    history_json,
    index_page,
    mode_of,
    record_page,
    records,
)
from fhir_scorecard.audit import audit_site
from fhir_scorecard.backend import block_html, block_json, check_lines
from fhir_scorecard.baseline_delta import (
    BASELINE_DELTA_API_PATH,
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
    SMART_NOT_SERVED,
    CapabilityFacts,
    SmartFacts,
    parse_capability,
    parse_smart,
)
from fhir_scorecard.ci_report import EndpointResult, to_junit, to_sarif
from fhir_scorecard.cohort import Cohort, load_cohort_dir
from fhir_scorecard.cohort_matrix import censuses
from fhir_scorecard.cohort_matrix import pages_for as census_pages
from fhir_scorecard.coverage import (
    COVERAGE_API_PATH,
    COVERAGE_PATH,
    ROSTER_SUFFIX,
    SBE_COVERAGE_API_PATH,
    SBE_COVERAGE_PATH,
    SBE_ROSTER_SUFFIX,
    FrameOrg,
    classify,
    coverage_json,
    map_page,
    read_frame,
    read_reviewed_rows_by_cohort,
    sbe_page,
)
from fhir_scorecard.coverage import page as coverage_page
from fhir_scorecard.dataset import write_dataset
from fhir_scorecard.discovery import NO_HEADERS_CAPTURED, HeaderFacts
from fhir_scorecard.discovery import block_html as discovery_block_html
from fhir_scorecard.discovery import block_json as discovery_block_json
from fhir_scorecard.discovery import check_lines as discovery_check_lines
from fhir_scorecard.drift import ensure_mode, load_history, observe, save_history
from fhir_scorecard.entity_report import pages_for as entity_report_pages
from fhir_scorecard.feeds import build_feeds, write_feeds
from fhir_scorecard.fetch import (
    TIMEOUT_S,
    UNCLASSIFIED,
    FetchResult,
    fetch_json,
    normalize_failure_kind,
)
from fhir_scorecard.gate import GRADE_ORDER, evaluate
from fhir_scorecard.grade_history import Published as GradeHistory
from fhir_scorecard.grade_history import ensure_mode as ensure_grade_mode
from fhir_scorecard.grade_history import load as load_grade_history
from fhir_scorecard.grade_history import record as record_grades
from fhir_scorecard.grade_history import refuse_past_dates
from fhir_scorecard.grade_history import save as save_grade_history
from fhir_scorecard.grading import Scorecard, build_scorecard, failure_kinds_of
from fhir_scorecard.intake import ClaimError, assess, claim_from_form
from fhir_scorecard.intake import build_proposal as build_claim_proposal
from fhir_scorecard.intake import format_comment as format_claim_comment
from fhir_scorecard.intake import format_report as format_claim_report
from fhir_scorecard.lastmod import observed_dates, stamp, valid_date
from fhir_scorecard.leaderboard import page as availability_page
from fhir_scorecard.matrix import API_DIR as DECLARATIONS_DIR
from fhir_scorecard.matrix import SCHEMA_FILE as DECLARATIONS_SCHEMA
from fhir_scorecard.matrix import capabilities_json, pages_for
from fhir_scorecard.matrix import schema_doc as declarations_schema
from fhir_scorecard.operator import (
    OperatorEndpoint,
    OperatorRegistryError,
    load_operator_registry,
)
from fhir_scorecard.over_time import pages_for as over_time_pages
from fhir_scorecard.platforms import PLATFORMS_API_PATH, platforms_json, platforms_page
from fhir_scorecard.published import audit_published_grades
from fhir_scorecard.readiness import (
    IG_READINESS_API_PATH,
    ig_block_html,
    ig_block_json,
    ig_matrix_json,
    ig_matrix_page,
)
from fhir_scorecard.readiness import page as readiness_page
from fhir_scorecard.registry import EXPECTS, KINDS, Endpoint, load_registry, version_prefix
from fhir_scorecard.report import to_json
from fhir_scorecard.reprobe import format_report, load_candidates, reprobe
from fhir_scorecard.reverify import (
    accepted_blocks,
    apply_to_registry,
    build_proposal,
    load_proposal,
    reverify_one,
    select,
)
from fhir_scorecard.reverify import format_report as format_reverify_report
from fhir_scorecard.site import (
    _KIND_SLUGS,
    DEFAULT_ORIGIN,
    Page,
    bundle_page,
    bundle_setup_page,
    bundle_trust_page,
    claim_page,
    cohort_page,
    compare_page,
    endpoint_page,
    home_page,
    how_we_grade_page,
    kind_page,
    org_display_name,
    org_page,
    org_slug,
    privacy_page,
    robots,
    sitemap,
    status_badge,
    write_assets,
    write_not_found,
    write_page,
)
from fhir_scorecard.snapshot import MANIFEST_NAME
from fhir_scorecard.snapshot import build as build_snapshot
from fhir_scorecard.snapshot import verify as verify_snapshot
from fhir_scorecard.vantage import VantageProbe, load_probe_files, reconcile, write_probes
from fhir_scorecard.weight import audit_weight

#: A fixture directory holding this instead of documents replays a *refusal*: an endpoint the
#: capture could not retrieve, with the condition it reported. It carries the three fields
#: :class:`fhir_scorecard.fetch.FetchResult` needs to describe one -- ``status`` (``null`` when
#: the connection never produced an HTTP response), ``error`` (the sentence, verbatim) and
#: ``failure_kind`` (from the closed vocabulary).
#:
#: It exists because the offline fixture set could express only one kind of failure -- a missing
#: directory, which reports ``no fixture`` and ``unclassified`` -- and so the one test that pins
#: a *published card* could pin only endpoints that answered. See ``tests/fixtures/README.md``
#: and the tests in ``tests/test_failure_kinds.py`` that read these.
REFUSAL_FIXTURE = "refusal.json"


def _offline_refusal(path: Path, url: str) -> FetchResult:
    """Replay a captured refusal. Anything unreadable is itself a retrieval failure.

    Nothing here coerces: a ``failure_kind`` outside the published vocabulary reads as
    ``unclassified`` through the same normalizer a foreign probe file goes through, rather than
    being trusted because it came off disk.
    """
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return FetchResult(
            url=url,
            ok=False,
            status=None,
            elapsed_ms=0,
            body=b"",
            error=f"unreadable refusal fixture: {exc}",
            failure_kind=UNCLASSIFIED,
        )
    status = raw.get("status") if isinstance(raw.get("status"), int) else None
    return FetchResult(
        url=url,
        ok=False,
        status=status,
        elapsed_ms=0,
        body=b"",
        error=str(raw.get("error") or "refusal fixture names no condition"),
        failure_kind=normalize_failure_kind(raw.get("failure_kind")),
    )


def _offline_fetch(fixtures: Path, endpoint_id: str, filename: str, url: str) -> FetchResult:
    refusal = fixtures / endpoint_id / REFUSAL_FIXTURE
    if refusal.is_file():
        return _offline_refusal(refusal, url)
    path = fixtures / endpoint_id / filename
    if not path.is_file():
        return FetchResult(
            url=url, ok=False, status=None, elapsed_ms=0, body=b"", error="no fixture"
        )
    return FetchResult(
        url=url, ok=True, status=200, elapsed_ms=1, body=path.read_bytes(), error=None
    )


def _grade_from_probes(
    endpoint: Endpoint,
    *,
    history: dict[str, Any],
    today: str,
    other_probes: dict[str, list[VantageProbe]],
    declared: dict[str, CapabilityFacts],
    smart_declared: dict[str, SmartFacts],
    header_declared: dict[str, HeaderFacts] | None = None,
) -> Scorecard:
    """Grade from probe files alone, making no request of this run's own.

    The publishing run used to re-probe every endpoint that the probing runs had just probed.
    That added a fourth request to each endpoint's day for nothing new, and it merged the
    publishing run's probe under a label one of the artifacts already carried, so every card
    reported one more vantage than had actually reported. A run that has three vantages'
    documents in hand has nothing left to observe.
    """
    probes = other_probes.get(endpoint.endpoint_id, [])
    # Unconditionally, including for the empty list. `reconcile([])` returns a consensus that
    # describes *zero attempts* -- `vantages == 0`, `failure_kinds == ()` -- and that object is
    # the only thing that can tell "no vantage reported on this endpoint" apart from "every
    # vantage reported and none reached it". Passing `None` instead made the grader infer the
    # difference from a synthesized error string, which read as a probe that had been made.
    #
    # It also fixes a smaller thing on the way past: with `None` here, `_failure_kinds` fell
    # back to `("unclassified",)` and filed an endpoint nobody looked at into a failure
    # population. `reconcile`'s own docstring says an empty tuple is what that case deserves.
    consensus = reconcile(probes)
    reachable = consensus is not None and consensus.reachable
    # ``is not None``, not truthiness: a vantage that reached the endpoint and got back an
    # empty body retrieved a document, just an empty one. Gating on the encoded body's
    # truthiness treated that the same as no vantage having retrieved anything, so an endpoint
    # that genuinely answered with nothing published as "not observed" instead of the
    # unparseable-document finding a directly-probed run gives the same response.
    capability_retrieved = consensus is not None and consensus.capability is not None
    smart_retrieved = consensus is not None and consensus.smart is not None
    capability_body = (consensus.capability or "").encode("utf-8") if consensus else b""
    smart_body = (consensus.smart or "").encode("utf-8") if consensus else b""
    metadata = FetchResult(
        url=f"{endpoint.base_url}/metadata",
        ok=reachable,
        status=200 if reachable else None,
        elapsed_ms=consensus.elapsed_ms if consensus is not None else 0,
        body=capability_body,
        error=None
        if reachable
        else (consensus.detail if consensus is not None else "no vantage reported"),
    )
    facts = parse_capability(capability_body) if capability_retrieved else NO_CAPABILITY_RETRIEVED
    if smart_retrieved:
        smart_facts = parse_smart(smart_body)
    elif consensus is not None and consensus.smart_requested:
        # Every vantage that reached this endpoint asked for the SMART document and none was
        # served one. That is the same observation `_grade_endpoint` makes when it probes
        # directly, and it grades identically: `parsed` False, `observed` True, I2 scored 0 of
        # 35. Reading it as an absence instead withheld those 35 points, and `grading.letter`
        # then could not pin a band. Measured 2026-09-12, when the registry held 81: that left
        # eighteen of the eighty-one live endpoints publishing no letter while all three
        # vantages held their CapabilityStatements.
        smart_facts = SMART_NOT_SERVED
    else:
        # Nobody asked, or nobody's file says whether they did. Unknown, and it stays unknown.
        smart_facts = NO_SMART_RETRIEVED
    # Kept at the one point where the facts this grade was built from exist (#102). A matrix
    # built later from a second parse of a body could describe a different document from the
    # one the grade on the same endpoint's page was computed from.
    declared[endpoint.endpoint_id] = facts
    smart_declared[endpoint.endpoint_id] = smart_facts
    if header_declared is not None:
        header_declared[endpoint.endpoint_id] = (
            HeaderFacts(
                headers_captured=consensus.headers_captured,
                metadata_acao=consensus.capability_cors,
                smart_acao=consensus.smart_cors,
                metadata_hsts=consensus.capability_hsts,
                smart_status_ok=smart_retrieved,
            )
            if consensus is not None
            else NO_HEADERS_CAPTURED
        )
    drift = observe(
        history,
        endpoint.endpoint_id,
        facts,
        today,
        reachable=reachable,
        # The same reconciliation the published card carries, computed once here and
        # handed to both, so the availability record and the card can never disagree
        # about what stopped this endpoint being reached (#117).
        failure_kinds=failure_kinds_of(metadata, consensus),
    )
    # Name the vantages that did report, so a single-vantage merge does not attribute the
    # measurement to a run that never made one.
    reported = ", ".join(sorted({p.vantage for p in probes})) or "no vantage reported"
    return build_scorecard(
        endpoint.endpoint_id,
        endpoint.name,
        metadata,
        facts,
        smart_facts,
        kind=endpoint.kind,
        vantage=reported,
        consensus=consensus,
        version_prefix=version_prefix(endpoint.expects),
        observed_since=drift.first_seen,
        drift_events=drift.recorded_events,
        drift_alternations=drift.alternations,
        availability=drift.availability.summary(),
        last_answered=drift.availability.last_answered,
        # The day this run observed what it observed, so the finding carries its own date rather
        # than borrowing the build's (#139).
        as_of=today,
    )


def _grade_endpoint(
    endpoint: Endpoint,
    *,
    offline: bool,
    fixtures: Path | None,
    history: dict[str, Any],
    today: str,
    vantage: str,
    other_probes: dict[str, list[VantageProbe]],
    probes_seen: dict[str, VantageProbe],
    declared: dict[str, CapabilityFacts],
    smart_declared: dict[str, SmartFacts],
    header_declared: dict[str, HeaderFacts] | None = None,
) -> Scorecard:
    metadata_url = f"{endpoint.base_url}/metadata"
    smart_url = f"{endpoint.base_url}/.well-known/smart-configuration"
    if offline and fixtures is not None:
        metadata = _offline_fetch(fixtures, endpoint.endpoint_id, "metadata.json", metadata_url)
        smart = _offline_fetch(fixtures, endpoint.endpoint_id, "smart.json", smart_url)
    else:
        metadata = fetch_json(metadata_url)
        smart = fetch_json(smart_url)
    mine = VantageProbe(
        vantage=vantage,
        reachable=metadata.ok,
        elapsed_ms=metadata.elapsed_ms,
        error=metadata.error,
        capability=metadata.body.decode("utf-8", "replace") if metadata.ok else None,
        smart=smart.body.decode("utf-8", "replace") if smart.ok else None,
        # Recorded whether or not the fetch produced a document: a refusal with a status is
        # still proof the endpoint answered, and the merge needs it to avoid describing a
        # running server as one it could not reach.
        status=metadata.status,
        # The /metadata result's classification (#117), carried alongside the sentence rather
        # than instead of it. Only ``metadata``: this probe's reachability is defined by that
        # document, and a SMART failure beside a retrieved CapabilityStatement is a different
        # finding that this field would silently absorb.
        failure_kind=metadata.failure_kind,
        # Unconditionally true: both fetches above run for every endpoint, whatever /metadata
        # did. Recorded rather than assumed by the reader of this file, because `smart=None`
        # cannot distinguish a document this vantage was refused from one it never asked for,
        # and the publishing run has only the file to go on.
        smart_requested=True,
        capability_cors=metadata.access_control_allow_origin if metadata.ok else None,
        smart_cors=smart.access_control_allow_origin if smart.ok else None,
        capability_hsts=metadata.strict_transport_security if metadata.ok else None,
        headers_captured=metadata.headers_captured,
    )
    probes_seen[endpoint.endpoint_id] = mine
    all_probes = [mine, *other_probes.get(endpoint.endpoint_id, [])]
    consensus = reconcile(all_probes) if len(all_probes) > 1 else None

    # Availability reflects the reconciled view: an endpoint another vantage reached was up,
    # whatever this network saw.
    was_up = consensus.reachable if consensus is not None else metadata.ok

    if metadata.ok:
        facts = parse_capability(metadata.body)
        # This run reached the host, so it did ask for the SMART document: a failed SMART fetch
        # is an observation that it is absent or unusable, and grades as one -- unless another
        # vantage holds the document, in which case it demonstrably exists and this vantage's
        # failure to get it is a fact about this vantage. That is the asymmetry the whole module
        # rests on: one vantage retrieving something settles that it is there, and one vantage
        # missing it settles nothing.
        if smart.ok:
            smart_facts = parse_smart(smart.body)
        elif consensus is not None and consensus.smart is not None:
            smart_facts = parse_smart(consensus.smart.encode("utf-8"))
        else:
            # Asked and not served. Grades exactly as the unusable document it replaces;
            # the declared app-to-server block (#97) is what can tell the two apart.
            smart_facts = SMART_NOT_SERVED
    elif consensus is not None and consensus.capability is not None:
        # This vantage was blocked but another retrieved the documents: grade their content
        # rather than scoring zero for material we simply never received. ``is not None``, not
        # truthiness: a peer vantage that reached the endpoint and got back an empty body
        # retrieved a document, just an empty one, and that must still be graded rather than
        # falling through to "nothing was retrieved by anyone".
        facts = parse_capability(consensus.capability.encode("utf-8"))
        smart_facts = (
            parse_smart(consensus.smart.encode("utf-8"))
            if consensus.smart is not None
            else NO_SMART_RETRIEVED
        )
    else:
        # Nothing was retrieved by anyone. The content dimensions are not scored, because every
        # finding in them would be a claim about a document this run never saw.
        facts = NO_CAPABILITY_RETRIEVED
        smart_facts = NO_SMART_RETRIEVED

    # Kept where the graded facts exist, for the reason `_grade_from_probes` gives.
    declared[endpoint.endpoint_id] = facts
    smart_declared[endpoint.endpoint_id] = smart_facts
    if header_declared is not None:
        header_declared[endpoint.endpoint_id] = HeaderFacts(
            headers_captured=(
                consensus.headers_captured if consensus is not None else metadata.headers_captured
            ),
            metadata_acao=(
                metadata.access_control_allow_origin
                if metadata.ok and metadata.access_control_allow_origin is not None
                else (consensus.capability_cors if consensus is not None else None)
            ),
            smart_acao=(
                smart.access_control_allow_origin
                if smart.ok and smart.access_control_allow_origin is not None
                else (consensus.smart_cors if consensus is not None else None)
            ),
            metadata_hsts=(
                metadata.strict_transport_security
                if metadata.ok and metadata.strict_transport_security is not None
                else (consensus.capability_hsts if consensus is not None else None)
            ),
            smart_status_ok=smart.ok or (consensus is not None and consensus.smart is not None),
        )
    drift = observe(
        history,
        endpoint.endpoint_id,
        facts,
        today,
        reachable=was_up,
        failure_kinds=failure_kinds_of(metadata, consensus),
    )
    return build_scorecard(
        endpoint.endpoint_id,
        endpoint.name,
        metadata,
        facts,
        smart_facts,
        kind=endpoint.kind,
        vantage=vantage,
        consensus=consensus,
        version_prefix=version_prefix(endpoint.expects),
        observed_since=drift.first_seen,
        drift_events=drift.recorded_events,
        drift_alternations=drift.alternations,
        availability=drift.availability.summary(),
        last_answered=drift.availability.last_answered,
        # The day this run observed what it observed, so the finding carries its own date rather
        # than borrowing the build's (#139).
        as_of=today,
    )


def _check_slug(base_url: str) -> str:
    """A stable, non-attributive identifier for a one-off check.

    Derived from the host the caller named, never from a path segment and never from an
    organization name this run has no verification record for. The registry's attribution rules
    do not apply to a check that publishes nothing, and inventing an entry that looked as though
    they did is the thing to avoid.
    """
    host = urlsplit(base_url).netloc.casefold()
    slug = re.sub(r"[^a-z0-9]+", "-", host).strip("-")[:64]
    return slug if re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", slug) else "checked-endpoint"


def _grade_one(
    base_url: str,
    *,
    endpoint_id: str,
    name: str,
    kind: str,
    expects: str,
    vantage: str,
    timeout: float,
    fixtures: Path | None = None,
) -> tuple[Scorecard, FetchResult, CapabilityFacts, SmartFacts, HeaderFacts]:
    """Grade one endpoint from its two public documents, and hand back what was retrieved.

    Shared by the single-endpoint check and the operator-registry run so the two cannot drift:
    a registry entry is graded by the same code, with the same not-observed handling, as a
    single ``check`` of the same address.
    """
    metadata_url = f"{base_url}/metadata"
    smart_url = f"{base_url}/.well-known/smart-configuration"
    if fixtures is not None:
        metadata = _offline_fetch(fixtures, endpoint_id, "metadata.json", metadata_url)
        smart = _offline_fetch(fixtures, endpoint_id, "smart.json", smart_url)
    else:
        metadata = fetch_json(metadata_url, timeout=timeout)
        smart = fetch_json(smart_url, timeout=timeout)
    if metadata.ok:
        facts = parse_capability(metadata.body)
        # This run reached the host, so it did ask for the SMART document: a failed fetch is an
        # observation that it is absent or unusable, and grades as one.
        smart_facts = parse_smart(smart.body) if smart.ok else SMART_NOT_SERVED
    else:
        # Nothing was retrieved. Every content finding would be a claim about a document this
        # run never saw, so the content dimensions are not scored at all.
        facts = NO_CAPABILITY_RETRIEVED
        smart_facts = NO_SMART_RETRIEVED
    card = build_scorecard(
        endpoint_id,
        name,
        metadata,
        facts,
        smart_facts,
        kind=kind,
        vantage=vantage,
        version_prefix=version_prefix(expects),
        # No drift, no availability, no first-seen date. One observation is not a record of
        # one, and a check must not write into the record the daily run keeps.
    )
    headers = HeaderFacts(
        headers_captured=metadata.headers_captured,
        metadata_acao=metadata.access_control_allow_origin if metadata.ok else None,
        smart_acao=smart.access_control_allow_origin if smart.ok else None,
        metadata_hsts=metadata.strict_transport_security if metadata.ok else None,
        smart_status_ok=smart.ok,
    )
    return card, metadata, facts, smart_facts, headers


def _print_check(
    card: Scorecard,
    base_url: str,
    facts: CapabilityFacts,
    smart: SmartFacts,
    headers: HeaderFacts = NO_HEADERS_CAPTURED,
) -> None:
    """The single-endpoint check's terminal report: the grade, each dimension, the declared
    app-to-server block (#97), and zero-request browser/cross-document diagnostics."""
    print(f"{card.grade}  {base_url}")
    for dimension in card.dimensions:
        measured = "not observed on this run" if dimension.score is None else f"{dimension.score}"
        print(f"  {dimension.title}: {measured}")
    for line in check_lines(smart, facts):
        print(line)
    for line in discovery_check_lines(smart, facts, headers):
        print(line)


def _cmd_check(args: argparse.Namespace) -> int:
    """Grade one endpoint, or every endpoint in an operator's own registry.

    Registry-free by design in both modes. :mod:`fhir_scorecard.registry` records how each
    listed endpoint was verified and who it may be attributed to; a CI check of endpoints the
    caller already operates has no such record to make, and synthesizing one would put a
    verification claim in the artifact that nobody performed. Nothing here is written to
    ``data/``, no history is opened, and no page is rendered: a check observes, reports, and
    exits.
    """
    if args.registry is not None:
        return _cmd_check_registry(args)
    if not args.base_url:
        print("check: give a BASE_URL or --registry", file=sys.stderr)
        return 2
    base_url = str(args.base_url).rstrip("/")
    if not base_url.startswith("https://"):
        print("check: base URL must be https", file=sys.stderr)
        return 2

    card, metadata, facts, smart_facts, headers = _grade_one(
        base_url,
        endpoint_id=_check_slug(base_url),
        name=args.name or urlsplit(base_url).netloc,
        kind=args.kind,
        expects=args.expects,
        vantage=args.vantage,
        timeout=args.timeout,
    )

    payload = to_json(
        [card],
        generated_at=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
        vantage=args.vantage,
        extra={
            "app_to_server": {card.endpoint_id: block_json(smart_facts, facts)},
            "discovery_diagnostics": {
                card.endpoint_id: discovery_block_json(smart_facts, facts, headers)
            },
        },
    )
    if args.json_out is not None:
        # Written before the threshold is applied, so a failing gate still leaves behind the
        # complete evidence a reader needs to disagree with it.
        try:
            out = Path(args.json_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload, encoding="utf-8")
        except OSError as exc:
            print(f"check: could not write {args.json_out}: {exc}", file=sys.stderr)
            return 2

    _print_check(card, base_url, facts, smart_facts, headers)

    outcome = evaluate(card, min_grade=args.min_grade, detail=metadata.error or "")
    if not outcome.passed:
        print(f"gate: {outcome.reason}", file=sys.stderr)
        return 1
    return 0


def _write_artifact(path: Path, text: str, label: str) -> str:
    """Write one CI artifact, or return the message explaining why it could not be written."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError as exc:
        return f"check: could not write {label} to {path}: {exc}"
    return ""


def _grade_registry(
    enabled: list[OperatorEndpoint], args: argparse.Namespace, fixtures: Path | None
) -> list[EndpointResult]:
    """Grade every enabled entry, in id order so the artifacts are stable."""
    results: list[EndpointResult] = []
    for entry in sorted(enabled, key=lambda e: e.endpoint_id):
        card, metadata, _facts, _smart, _headers = _grade_one(
            entry.base_url,
            endpoint_id=entry.endpoint_id,
            name=entry.name,
            kind=entry.kind,
            expects=entry.expects,
            vantage=args.vantage,
            timeout=args.timeout,
            fixtures=fixtures,
        )
        # The per-entry threshold wins where it is set. An operator whose sandbox and whose
        # production Patient Access API sit in one file should not have to run the tool twice
        # to hold them to different bars.
        min_grade = entry.min_grade or args.min_grade
        results.append(
            EndpointResult(
                entry=entry,
                card=card,
                outcome=evaluate(card, min_grade=min_grade, detail=metadata.error or ""),
                min_grade=min_grade,
                vantage=args.vantage,
            )
        )
    return results


def _write_registry_artifacts(
    args: argparse.Namespace, results: list[EndpointResult], cards: list[Scorecard]
) -> str:
    """Write whichever artifacts were asked for, or the message saying why one could not be."""
    wanted: list[tuple[Path | None, str, str]] = []
    if args.json_out is not None:
        payload = to_json(
            cards,
            generated_at=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
            vantage=args.vantage,
        )
        wanted.append((Path(args.json_out), payload, "the result JSON"))
    if args.junit is not None:
        wanted.append((Path(args.junit), to_junit(results), "the JUnit report"))
    if args.sarif is not None:
        wanted.append((Path(args.sarif), to_sarif(results), "the SARIF report"))
    for path, text, label in wanted:
        if path is None:
            continue
        problem = _write_artifact(path, text, label)
        if problem:
            return problem
    return ""


def _print_registry_results(results: list[EndpointResult]) -> None:
    for result in results:
        print(f"{result.card.grade}  {result.entry.endpoint_id}  {result.entry.base_url}")
        for dimension in result.card.dimensions:
            measured = (
                "not observed on this run" if dimension.score is None else f"{dimension.score}"
            )
            print(f"  {dimension.title}: {measured}")


def _cmd_check_registry(args: argparse.Namespace) -> int:
    """Grade every enabled endpoint in an operator's own registry.

    Exit 2 covers everything that stopped the run from being made: an unreadable registry, an
    entry this tool refuses (a non-https base URL among them, refused at load time and so before
    any request), or an artifact that could not be written. Exit 1 means endpoints were graded
    and a threshold the caller set was not met. A run where nothing was gradeable is never 0.
    """
    try:
        entries = load_operator_registry(Path(args.registry))
    except OperatorRegistryError as exc:
        print(f"check: {exc}", file=sys.stderr)
        return 2
    enabled = [e for e in entries if e.enabled]
    if not enabled:
        print("check: every entry in the operator registry is disabled", file=sys.stderr)
        return 2
    fixtures = Path(args.fixtures) if args.offline else None
    if args.offline and fixtures is not None and not fixtures.is_dir():
        print(
            f"check: --offline needs a fixtures directory; {fixtures} is not one", file=sys.stderr
        )
        return 2

    results = _grade_registry(enabled, args, fixtures)
    cards = [r.card for r in results]

    problem = _write_registry_artifacts(args, results, cards)
    if problem:
        print(problem, file=sys.stderr)
        return 2

    _print_registry_results(results)
    failed = [r for r in results if not r.outcome.passed]
    for result in failed:
        print(f"gate: {result.entry.endpoint_id}: {result.outcome.reason}", file=sys.stderr)

    # The roll-up separates what was graded from what was not reached. "3 endpoints checked, 0
    # below the threshold" over three endpoints nothing answered is a clean-looking summary of
    # no measurement at all, which is the same absence-as-a-value this grader refuses
    # everywhere else.
    graded = [r for r in results if r.observed]
    unreached = [r for r in results if not r.observed]
    summary = (
        f"{len(results)} endpoint(s) in the registry: {len(graded)} graded, "
        f"{len(unreached)} not reached on this run"
    )
    if unreached:
        summary += f" ({', '.join(sorted(r.entry.endpoint_id for r in unreached))})"
    print(summary)
    if not graded:
        # Said loudly, and still not turned into a failure on its own. The exit code answers
        # only the thresholds the caller set, exactly as the single-endpoint check does for the
        # same situation: a run that reached nothing is a fact about this network path, and a
        # build that goes red for it is blaming the endpoint for the runner. A caller who does
        # want that outcome has an explicit way to ask -- `--min-grade F` cannot be evaluated
        # without a grade, so it fails -- and `docs/ci-action.md` says so.
        print(
            "check: no endpoint in this registry was reached on this run, so nothing was "
            "graded. That is a fact about this run's network path as much as about these "
            "endpoints, and it is not a clean bill of health. Pass --min-grade F to make an "
            "unreached registry fail the build.",
            file=sys.stderr,
        )
    else:
        print(f"{len(failed)} of the {len(graded)} graded fell below the threshold set for them")
    return 1 if failed else 0


def _recheck(candidates_path: Path, json_out: Path | None = None) -> int:
    try:
        candidates = load_candidates(candidates_path)
    except (OSError, ValueError) as exc:
        print(f"candidates error: {exc}", file=sys.stderr)
        return 2
    results = [reprobe(c) for c in candidates]
    print(format_report(results))
    if json_out is not None:
        # A structured result, so the quarterly workflow can decide whether to open an issue
        # without grepping the human report for a marker. It used to do exactly that, which put
        # a third-party server's `software.name` in charge of the branch: a value containing
        # "NOW ANSWERS" forced a false revival issue. What a payer publishes is evidence, never
        # control flow.
        try:
            json_out.parent.mkdir(parents=True, exist_ok=True)
            json_out.write_text(
                json.dumps(
                    {
                        "revived": sum(1 for r in results if r.now_answers),
                        "checked": len(results),
                        "candidates": [
                            {"id": r.candidate.candidate_id, "now_answers": r.now_answers}
                            for r in results
                        ],
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            print(f"write error: {exc}", file=sys.stderr)
            return 2
    # Exit 0 either way: a candidate that starts answering is news, not a failure.
    return 0


def _reverify(args: argparse.Namespace) -> int:
    """Re-check registry entries, or apply a proposal a person has marked up.

    Two modes, deliberately not one. Producing a proposal reaches the network and writes only
    the proposal; applying one touches only the registry and reaches nothing. A single mode
    that fetched and wrote in one pass would put the decision and the edit in the same step,
    and the decision is the part that belongs to a person.
    """
    if args.apply is not None:
        try:
            proposal = load_proposal(args.apply)
            blocks = accepted_blocks(proposal)
            moved = apply_to_registry(args.registry, blocks)
        except (OSError, ValueError) as exc:
            print(f"reverify error: {exc}", file=sys.stderr)
            return 2
        if not moved:
            print(f"no row in {args.apply} is marked accepted; {args.registry} is unchanged")
        else:
            print(f"applied {moved} accepted re-check(s) to {args.registry}")
        return 0

    today = args.today or _dt.date.today().isoformat()
    try:
        entries = load_registry(args.registry)
        chosen = select(
            entries,
            older_than=args.older_than,
            endpoint_id=args.endpoint,
            today=today,
        )
    except (OSError, ValueError) as exc:
        print(f"registry error: {exc}", file=sys.stderr)
        return 2
    rows = [reverify_one(entry, today=today) for entry in chosen]
    print(format_reverify_report(rows))
    out = args.out or Path(f"reverify-{today}.json")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(
                build_proposal(rows, today=today, registry_path=args.registry),
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"write error: {exc}", file=sys.stderr)
        return 2
    print(f"wrote the proposal to {out}; nothing was written to {args.registry}")
    # Exit 0 either way. An entry that stopped answering is news for a person, not a build
    # failure, and this verb publishes nothing that a red exit would protect.
    return 0


def _claim(args: argparse.Namespace) -> int:
    """Read one add-endpoint submission and write a proposal and a comment.

    Exit 0 whether the claim was accepted or refused, for ``_reverify``'s reason: a refusal is
    this verb working, not a build failing, and the outcome is in the proposal file where a
    caller can read it as data. Exit 2 is reserved for a submission that could not be read at
    all, or a registry that could not be opened.

    Nothing here writes to ``--registry``. It is opened to refuse a duplicate base URL and to
    keep the suggested id from colliding, and for nothing else.
    """
    today = args.today or _dt.date.today().isoformat()
    try:
        body = args.issue.read_text(encoding="utf-8")
        claim = claim_from_form(body)
    except (OSError, ClaimError) as exc:
        print(f"claim error: {exc}", file=sys.stderr)
        return 2
    try:
        registry = load_registry(args.registry) if args.registry.exists() else []
    except (OSError, ValueError) as exc:
        print(f"registry error: {exc}", file=sys.stderr)
        return 2
    verdict = assess(claim, today=today, registry=registry)
    print(format_claim_report(verdict))
    out = args.out or Path(f"claim-{today}.json")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(
                build_claim_proposal(verdict, today=today, issue=args.issue_ref),
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        if args.comment_out is not None:
            args.comment_out.parent.mkdir(parents=True, exist_ok=True)
            args.comment_out.write_text(format_claim_comment(verdict) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"write error: {exc}", file=sys.stderr)
        return 2
    print(f"wrote the proposal to {out}; nothing was written to {args.registry}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fhir-scorecard")
    sub = parser.add_subparsers(dest="command", required=True)
    grade = sub.add_parser("grade", help="grade every enabled endpoint in the registry")
    grade.add_argument("--registry", type=Path, default=Path("data/registry.json"))
    grade.add_argument("--out", type=Path, default=Path("site"))
    grade.add_argument(
        "--offline", action="store_true", help="read fixtures instead of the network"
    )
    grade.add_argument("--fixtures", type=Path, default=None)
    grade.add_argument(
        "--history",
        type=Path,
        default=None,
        help="capability drift history file (read and updated each run); "
        "defaults to data/history.json for a live run and to "
        ".cache/offline-history.json under --offline, so a fixture run "
        "cannot write observations into the real availability record",
    )
    grade.add_argument(
        "--grade-history",
        type=Path,
        default=None,
        help="append-only record of the letter each run published (docs/adr/0008-grade-history.md). "
        "Opt-in: without it nothing about grade history is read, written or published. With "
        "it, api/endpoint/<id>.json gains a grade_change object and api/grade-history/<id>.json "
        "is written. An --offline run needs its own scratch path; fixture grades are refused in "
        "a live record",
    )
    grade.add_argument(
        "--origin",
        default=DEFAULT_ORIGIN,
        help="canonical site origin, used for canonical URLs and the sitemap",
    )
    grade.add_argument(
        "--probes-out",
        type=Path,
        default=None,
        help="write this run's per-endpoint probe results for later merging",
    )
    grade.add_argument(
        "--probes-in",
        type=Path,
        nargs="*",
        default=None,
        help="probe files from other vantages to reconcile with this run",
    )
    grade.add_argument(
        "--from-probes",
        action="store_true",
        help="grade from --probes-in alone and make no requests of this run's "
        "own; for a publishing run whose vantages have already probed",
    )
    grade.add_argument(
        "--vantage",
        default="unspecified",
        help="label for where this run measured from; latency is single-vantage "
        "and a network path difference must not be read as a server change",
    )
    grade.add_argument(
        "--cohorts",
        type=Path,
        default=None,
        help="directory of curated cohort files, each published as its own page; "
        "an absent directory means no cohorts, a file that fails validation "
        "fails the build. Defaults to data/cohorts for a live run, and to "
        "no cohorts under --offline, whose fixture registry is a subset the "
        "shipped cohorts do not match",
    )
    grade.add_argument(
        "--baseline",
        type=Path,
        default=None,
        help="frozen baseline receipt JSON for longitudinal delta tracking (/baseline-delta/); "
        "defaults to <cohorts>/../baselines/2026-12-31-pre-cms-0057-f-baseline.json when present",
    )
    mcp = sub.add_parser("mcp", help="serve the published dataset over MCP (stdio, read-only)")
    mcp.add_argument(
        "--site",
        type=Path,
        default=Path("site"),
        help="directory containing a generated api/index.json",
    )
    mcp.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="repository root holding corpus/ for the cited_passages tool",
    )
    narrate = sub.add_parser(
        "narrate",
        help="explain one published scorecard in plain language with citations verified "
        "against corpus/ (calls a model; needs the `ai` extra and FHIR_AI_PROVIDER)",
    )
    narrate.add_argument(
        "--scorecards", type=Path, default=Path("site/scorecards.json"), help="published dataset"
    )
    narrate.add_argument("--endpoint", required=True, help="endpoint_id to narrate")
    narrate.add_argument("--language", choices=("en", "es"), default="en")
    narrate.add_argument(
        "--root", type=Path, default=Path("."), help="repository root with corpus/"
    )
    narrate.add_argument("--json", action="store_true", help="emit the full record")
    bundle = sub.add_parser(
        "bundle",
        help="render a compliance report bundle: one branded, self-contained HTML report per "
        "requested endpoint, zipped with a manifest. Reads the published dataset; makes no "
        "request and computes no new finding",
    )
    bundle.add_argument(
        "--request",
        type=Path,
        required=True,
        help="a JSON file with bundle_id, program_name, accent, logo, endpoint_ids, "
        "deliver_to, cadence (the shape infra/compliance-bundle's setup route writes)",
    )
    bundle.add_argument(
        "--registry", type=Path, default=Path("data/registry.json"), help="endpoint registry"
    )
    bundle.add_argument(
        "--scorecards",
        type=Path,
        default=Path("site/scorecards.json"),
        help="the published dataset to render reports from",
    )
    bundle.add_argument(
        "--max-endpoints",
        type=int,
        default=None,
        help="cap the request to this many endpoints (the cap of the plan actually paid for); "
        "default is the widest plan's cap",
    )
    bundle.add_argument("--out", type=Path, required=True, help="output .zip path")
    bundle.add_argument(
        "--plan-out",
        type=Path,
        default=None,
        help="also write the build plan (included/refused ids) here, for a caller that must "
        "report a count before the archive finishes",
    )
    recheck = sub.add_parser(
        "recheck",
        help="re-probe previously rejected candidates; reports only, never edits the registry",
    )
    recheck.add_argument("--candidates", type=Path, default=Path("data/rejected.json"))
    recheck.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="also write a machine-readable result here, for a caller that must branch on it",
    )
    reverify = sub.add_parser(
        "reverify",
        help="re-check registry entries and propose dated reverified blocks; writes a proposal "
        "file for a person to accept and never edits the registry on its own",
    )
    reverify.add_argument("--registry", type=Path, default=Path("data/registry.json"))
    reverify.add_argument(
        "--older-than",
        default=None,
        metavar="DAYS",
        help="only entries last checked at least this many days ago, e.g. 90d. Counted from "
        "the reverification date where there is one and the curation date otherwise, so an "
        "entry nobody has ever re-checked is selected rather than skipped",
    )
    reverify.add_argument("--endpoint", default=None, help="re-check one endpoint_id only")
    reverify.add_argument(
        "--out", type=Path, default=None, help="proposal path (default: reverify-<date>.json)"
    )
    reverify.add_argument(
        "--apply",
        type=Path,
        default=None,
        metavar="PROPOSAL",
        help="merge the rows a person marked accepted in this proposal into the registry, and "
        "reach no network. Rows that observed no document can never be applied",
    )
    reverify.add_argument(
        "--today",
        default=None,
        help=argparse.SUPPRESS,  # tests pin the date
    )
    claim = sub.add_parser(
        "claim",
        help="read an add-endpoint submission, retrieve the two discovery documents, and write "
        "a proposal and a comment; never edits the registry and never opens a pull request",
    )
    claim.add_argument(
        "issue",
        type=Path,
        metavar="ISSUE_BODY",
        help="a file holding the rendered issue-form body",
    )
    claim.add_argument(
        "--registry",
        type=Path,
        default=Path("data/registry.json"),
        help="read-only: used to refuse a base URL that is already registered and to keep the "
        "suggested id from colliding. Never written",
    )
    claim.add_argument(
        "--out", type=Path, default=None, help="proposal path (default: claim-<date>.json)"
    )
    claim.add_argument(
        "--comment-out",
        type=Path,
        default=None,
        help="also write the issue comment text here, for a workflow to post verbatim",
    )
    claim.add_argument(
        "--issue-ref",
        default="",
        help="the issue this submission came from, recorded verbatim in the proposal so the "
        "artifact says what it was generated for. A local file path is deliberately not used",
    )
    claim.add_argument(
        "--today",
        default=None,
        help=argparse.SUPPRESS,  # tests pin the date
    )
    check = sub.add_parser(
        "check",
        help="grade one endpoint from its own public documents and optionally gate a build; "
        "publishes nothing and touches no registry, history, or site",
    )
    check.add_argument(
        "base_url",
        metavar="BASE_URL",
        nargs="?",
        default="",
        help="FHIR base URL, https only. Omit it and pass --registry to check several at once",
    )
    check.add_argument(
        "--registry",
        type=Path,
        default=None,
        help="an operator's own list of endpoints to check, in the same shape as "
        "data/registry.json minus the verification blocks. Each entry may set its own "
        "min_grade. Nothing under data/ is read or written",
    )
    check.add_argument(
        "--junit",
        type=Path,
        default=None,
        help="write JUnit XML here: a testsuite per kind, a testcase per endpoint and "
        "dimension. A check this run could not make is a skipped testcase naming the vantage, "
        "never a failure",
    )
    check.add_argument(
        "--sarif",
        type=Path,
        default=None,
        help="write SARIF 2.1.0 here: one result per finding, each carrying its citation. "
        "Carries no timestamp, so two runs over the same documents produce the same bytes",
    )
    check.add_argument(
        "--offline",
        action="store_true",
        help="read fixtures instead of the network, for exercising a registry run in a test",
    )
    check.add_argument(
        "--fixtures",
        type=Path,
        default=Path("tests/fixtures"),
        help="fixture directory for --offline",
    )
    check.add_argument(
        "--name",
        default="",
        help="display name for the report; defaults to the host, because a check has no "
        "verification record and must not put a name behind an address on a guess",
    )
    check.add_argument("--kind", choices=sorted(KINDS), default="reference")
    check.add_argument("--expects", choices=EXPECTS, default="r4")
    check.add_argument(
        "--min-grade",
        choices=GRADE_ORDER,
        default="",
        help="fail with exit 1 when the measured grade is below this letter. Omit it and the "
        "check is informational: it reports what it saw and exits 0",
    )
    check.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="write the complete result, with its disclaimer, before the threshold is applied",
    )
    check.add_argument(
        "--vantage",
        default="unspecified",
        help="label for where this run measured from; one run is one network path, and a "
        "latency or reachability difference must not be read as a server change",
    )
    check.add_argument("--timeout", type=float, default=TIMEOUT_S)
    audit = sub.add_parser(
        "audit-site",
        help="check a built site: the contract in fhir_scorecard.audit (sitemap completeness, "
        "canonical correctness, structured data, internal links, orphans), the mechanical "
        "accessibility rules in fhir_scorecard.accessibility, and the transfer-size budgets "
        "in fhir_scorecard.weight",
    )
    audit.add_argument("directory", metavar="DIR", type=Path, help="a built site directory")
    audit.add_argument(
        "--origin",
        default=DEFAULT_ORIGIN,
        help="the origin the site was built for; canonical URLs and sitemap entries are "
        "checked against it, so auditing a build under the wrong origin fails",
    )
    snapshot = sub.add_parser(
        "snapshot",
        help="copy a built site's machine-readable dataset files into a dated directory with a "
        "SHA-256 manifest. Writes an artifact and nothing else: it does not tag, sign, or "
        "publish, because a release here is cut only from an SSH-signed tag",
    )
    snapshot.add_argument("site", metavar="SITE", type=Path, help="a built site directory")
    snapshot.add_argument("--out", type=Path, required=True, help="the dated snapshot directory")
    snapshot.add_argument(
        "--date",
        required=True,
        help="the date this snapshot is of, recorded in the manifest. Stated rather than taken "
        "from the clock: a snapshot of yesterday's build built today is dated by the build",
    )
    check_snapshot = sub.add_parser(
        "verify-snapshot",
        help="check a snapshot against its own manifest: every file present, at the recorded "
        "size and digest, and nothing present the manifest does not name",
    )
    check_snapshot.add_argument("snapshot", metavar="DIR", type=Path, help="a snapshot directory")

    diff = sub.add_parser(
        "diff",
        help="say what changed between two retrieved documents or two runs. Reads what it is "
        "given, requests nothing, stores nothing, and exits 0 whatever it finds unless "
        "--fail-on-regression is passed",
    )
    diff.add_argument("before", metavar="A", type=Path, help="the earlier document or run")
    diff.add_argument("after", metavar="B", type=Path, help="the later document or run")
    diff.add_argument(
        "--format", choices=("text", "json"), default="text", help="output format (default text)"
    )
    diff.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="exit 1 when the later side no longer has something the earlier side had: a "
        "resource, an interaction, a declared profile, or a check that used to pass. An "
        "addition never counts, and neither does a measurement that stopped being available, "
        "because treating a lost measurement as a fall would score an absence",
    )

    concentration = sub.add_parser(
        "concentration",
        help="how many graded endpoints sit under one registrable domain, and under one "
        "declared platform. Reads committed data, requests nothing, writes nothing unless "
        "--json-out is passed",
    )
    concentration.add_argument(
        "--registry", type=Path, default=Path("data/registry.json"), help="the graded registry"
    )
    concentration.add_argument(
        "--history",
        type=Path,
        default=Path("data/history.json"),
        help="the observation record the declared-platform axis is read from. The committed "
        "copy is a seed; the record is the capability-history branch, so point this at a "
        "restored copy for the live answer",
    )
    concentration.add_argument(
        "--threshold",
        type=int,
        default=None,
        help="report whether any platform or domain spanning more than one organization "
        "reaches this many endpoints. No default: the number that matters is a judgment about "
        "what would change a decision, not a property of this data",
    )
    concentration.add_argument(
        "--json-out", type=Path, default=None, help="write both axes here as JSON"
    )

    probe_cmd = sub.add_parser(
        "probe",
        help="probe every enabled registry endpoint from an independent vantage and write a "
        "timestamped probes-*.json artifact without mutating history.json or building the site",
    )
    probe_cmd.add_argument(
        "--registry", type=Path, default=Path("data/registry.json"), help="the graded registry"
    )
    probe_cmd.add_argument(
        "--vantage",
        required=True,
        help="label in <network>/<host> form (e.g. davis-ca/residential)",
    )
    probe_cmd.add_argument(
        "--out", type=Path, required=True, help="output path for the timestamped probe JSON"
    )
    probe_cmd.add_argument("--offline", action="store_true", help="replay from --fixtures")
    probe_cmd.add_argument("--fixtures", type=Path, default=None, help="offline fixture directory")
    probe_cmd.add_argument("--timeout", type=float, default=TIMEOUT_S)
    return parser


def _history_path(args: argparse.Namespace) -> Path:
    """Where this run's observations go.

    An offline run defaults to a scratch path. The README's own offline command used to write a
    ``{"up": false}`` for every endpoint in the registry into ``data/history.json``, on a date
    that had none, and exit 0.
    """
    if args.history is not None:
        return Path(args.history)
    return Path(".cache/offline-history.json") if args.offline else Path("data/history.json")


def _cohorts_path(args: argparse.Namespace) -> Path | None:
    """Cohort directory, or None when an offline run did not ask for one.

    The shipped cohorts reference registry ids a fixture registry does not carry, and a cohort
    that references an endpoint the graded registry lacks fails the build by design.
    """
    if args.cohorts is not None:
        return Path(args.cohorts)
    return None if args.offline else Path("data/cohorts")


def _prepare_history(
    args: argparse.Namespace, today: str
) -> tuple[Path, dict[str, Any], dict[str, Any]] | str:
    """Open the run's history file, or return why this run must not write to it.

    An offline run must never append "did not answer" to a record of live observations, and a
    live run must never continue one a fixture run started. A record that exists and cannot be
    read stops the run for the same reason: see :func:`fhir_scorecard.drift.load_history`.
    """
    path = _history_path(args)
    try:
        history = load_history(path)
        ensure_mode(history, offline=args.offline)
        # The opt-in grade record is opened here too, before any probe leaves this machine, so a
        # record that cannot be read, was written by the other kind of run, or already holds a
        # later date stops the run at the start rather than after the network work is done.
        ledger = load_grade_history(args.grade_history) if args.grade_history else {}
        if args.grade_history:
            ensure_grade_mode(ledger, offline=args.offline)
            refuse_past_dates(ledger, today)
    except (OSError, ValueError) as exc:
        return str(exc)
    if args.offline and args.history is None:
        print(f"offline run: history goes to {path}, not data/history.json", file=sys.stderr)
    return path, history, ledger


def _record_grades(
    args: argparse.Namespace, ledger: dict[str, Any], scorecards: list[Scorecard], today: str
) -> GradeHistory | None:
    """Append this run's letters to the opt-in grade record, or do nothing when not asked."""
    if args.grade_history is None:
        return None
    return record_grades(ledger, scorecards, today)


def _save_grades(args: argparse.Namespace, ledger: dict[str, Any]) -> None:
    if args.grade_history is not None:
        save_grade_history(args.grade_history, ledger)


def _flag_conflict(args: argparse.Namespace) -> str | None:
    """Reject flag combinations that could only produce a claim the run cannot support."""
    if args.offline and args.fixtures is None:
        return "--offline requires --fixtures"
    if args.from_probes and not args.probes_in:
        return "--from-probes requires --probes-in"
    if args.from_probes and args.probes_out is not None:
        # A run that makes no observation has none to publish, and writing an empty or borrowed
        # probe file under this run's label is how a vantage gets counted that never reported.
        return "--from-probes makes no observation of its own; --probes-out has nothing to write"
    return None


def _run_standalone(args: argparse.Namespace) -> int | None:
    """Run the commands that need no registry, cohorts, or history, or return None.

    ``grade`` is the only command that opens the curated data; keeping the others out of its
    setup path is what lets ``check`` be genuinely registry-free rather than registry-free by
    remembering to skip a step.
    """
    # A table rather than a chain of comparisons. A chain grows one branch per verb and
    # eventually trips the complexity gate, at which point the tempting repair is to raise the
    # threshold; a table does not grow a branch at all. Built here rather than at module scope
    # so it does not have to be defined after every handler it names.
    handlers: dict[str, Callable[[argparse.Namespace], int]] = {
        "recheck": lambda args: _recheck(args.candidates, args.json_out),
        "reverify": _reverify,
        "claim": _claim,
        "check": _cmd_check,
        "mcp": _cmd_mcp,
        "narrate": _cmd_narrate,
        "audit-site": _cmd_audit_site,
        "snapshot": _cmd_snapshot,
        "verify-snapshot": _cmd_verify_snapshot,
        "diff": _cmd_diff,
        "concentration": _cmd_concentration,
        "bundle": _cmd_bundle,
        "probe": _cmd_probe,
    }
    handler = handlers.get(args.command)
    return handler(args) if handler is not None else None


def _cmd_probe(args: argparse.Namespace) -> int:
    """Probe the registry from one vantage and write a timestamped probe artifact only."""
    if args.offline and args.fixtures is None:
        print("probe: --offline requires --fixtures", file=sys.stderr)
        return 2
    vantage = str(args.vantage).strip()
    if not vantage:
        print("probe: --vantage must be non-empty", file=sys.stderr)
        return 2
    try:
        endpoints = [e for e in load_registry(args.registry) if e.enabled]
    except (OSError, ValueError) as exc:
        print(f"registry error: {exc}", file=sys.stderr)
        return 2
    probes_seen: dict[str, VantageProbe] = {}
    for endpoint in endpoints:
        metadata_url = f"{endpoint.base_url}/metadata"
        smart_url = f"{endpoint.base_url}/.well-known/smart-configuration"
        if args.offline and args.fixtures is not None:
            metadata = _offline_fetch(
                args.fixtures, endpoint.endpoint_id, "metadata.json", metadata_url
            )
            smart = _offline_fetch(args.fixtures, endpoint.endpoint_id, "smart.json", smart_url)
        else:
            metadata = fetch_json(metadata_url, timeout=args.timeout)
            smart = fetch_json(smart_url, timeout=args.timeout)
        probes_seen[endpoint.endpoint_id] = VantageProbe(
            vantage=vantage,
            reachable=metadata.ok,
            elapsed_ms=metadata.elapsed_ms,
            error=metadata.error,
            capability=metadata.body.decode("utf-8", "replace") if metadata.ok else None,
            smart=smart.body.decode("utf-8", "replace") if smart.ok else None,
            status=metadata.status,
            failure_kind=metadata.failure_kind,
            smart_requested=True,
            capability_cors=metadata.access_control_allow_origin if metadata.ok else None,
            smart_cors=smart.access_control_allow_origin if smart.ok else None,
            capability_hsts=metadata.strict_transport_security if metadata.ok else None,
            headers_captured=metadata.headers_captured,
        )
    stamped = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        write_probes(args.out, vantage, probes_seen, generated_at=stamped)
    except OSError as exc:
        print(f"write error: {exc}", file=sys.stderr)
        return 2
    reached = sum(1 for p in probes_seen.values() if p.reachable)
    print(f"probed {len(probes_seen)} endpoints from {vantage} ({reached} reached) -> {args.out}")
    return 0


def _cmd_bundle(args: argparse.Namespace) -> int:
    """Build one compliance report bundle from a validated request file.

    Deliberately registry-free of the ``grade`` path's setup: this reads the registry itself
    (every entry, not just the enabled ones -- classify() needs to see a disabled entry to
    report it rather than treating it as unknown) and the already-published dataset, and never
    probes a network. Fulfillment (infra/compliance-bundle) and hand dispatch
    (.github/workflows/compliance-bundle.yml) both go through this one command, so there is one
    implementation of "what is a valid bundle" rather than one per caller.
    """
    from fhir_scorecard.bundle import BundleError, build_bundle, parse_request

    try:
        raw = json.loads(args.request.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"request error: {exc}", file=sys.stderr)
        return 2
    if not isinstance(raw, dict):
        print("request error: the request file must hold a JSON object", file=sys.stderr)
        return 2
    try:
        max_endpoints = args.max_endpoints if args.max_endpoints is not None else 150
        request = parse_request(raw, max_endpoints=max_endpoints)
    except BundleError as exc:
        print(f"request error: {exc}", file=sys.stderr)
        return 2
    try:
        manifest = build_bundle(
            request,
            args.out,
            registry_path=args.registry,
            scorecards_path=args.scorecards,
        )
    except BundleError as exc:
        print(f"bundle error: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(
            f"bundle error: could not read {args.registry} or {args.scorecards}: {exc}",
            file=sys.stderr,
        )
        return 2
    if args.plan_out is not None:
        args.plan_out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"{manifest['included']} of {manifest['requested']} requested endpoints included; "
        f"wrote {args.out}"
    )
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    # Imported here rather than at module scope: the MCP server is only reachable through this
    # verb, and importing it for every `grade` run would load a surface that run never uses.
    from fhir_scorecard.mcp import serve

    return serve(args.site, root=args.root)


def _cmd_diff(args: argparse.Namespace) -> int:
    """Compare two artifacts and print what moved.

    Exit 2 is a usage error, meaning a file that is not there. Everything else is exit 0: a diff
    is an observation, and finding changes is what it is for. ``--fail-on-regression`` is the one
    exception, and it is opt-in because it is the operator's policy rather than this tool's
    judgment.

    A pair that could not be compared exits 0 and prints why. It deliberately does **not** trip
    ``--fail-on-regression``: "I could not read this document" is not "you removed something",
    and a build that went red on it would be reporting an absence as a finding.
    """
    from fhir_scorecard.diff import diff_paths, render_json, render_text

    for path in (args.before, args.after):
        if not path.is_file():
            print(f"diff error: {path} is not a file", file=sys.stderr)
            return 2
    try:
        report = diff_paths(args.before, args.after)
    except OSError as exc:
        print(f"diff error: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(render_json(report) if args.format == "json" else render_text(report))
    if args.fail_on_regression and report.regressions:
        return 1
    return 0


def _cmd_concentration(args: argparse.Namespace) -> int:
    """Print how concentrated the graded population is, on both axes.

    Exit 0 whatever it finds, including when a threshold is crossed. A crossing is a fact that
    reopens a question somebody has to answer; it is not a build failure, and wiring it to exit 1
    would turn a measurement into a policy this module deliberately refuses to hold (see
    ``concentration.crosses``).

    A missing history file is not an error either. It means the declared-platform axis has no
    input, which is reported as every endpoint unmeasured and named as such - the same three-state
    discipline the rest of this project runs on. Publishing zero platforms would be the bug.
    """
    from fhir_scorecard.concentration import (
        by_host,
        by_platform,
        fingerprints_from_history,
        render,
    )

    try:
        endpoints = [e for e in load_registry(args.registry) if e.enabled]
    except (OSError, ValueError) as exc:
        print(f"registry error: {exc}", file=sys.stderr)
        return 2
    history: dict[str, Any] = {}
    if args.history is not None and args.history.is_file():
        try:
            history = json.loads(args.history.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"history error: {exc}", file=sys.stderr)
            return 2
    else:
        print(
            f"note: {args.history} is not a file, so no document has been read for any "
            "endpoint and the declared-platform axis reports all of them as unmeasured",
            file=sys.stderr,
        )
    host = by_host(endpoints)
    platform = by_platform(endpoints, fingerprints_from_history(history))
    print(render(host, args.threshold))
    print()
    print(render(platform, args.threshold))
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps({"host": host.as_dict(), "platform": platform.as_dict()}, indent=2) + "\n",
            encoding="utf-8",
        )
    return 0


def _cmd_snapshot(args: argparse.Namespace) -> int:
    """Write one dated snapshot. Exit 2 for a usage error, never a partial artifact."""
    if not args.site.is_dir():
        print(f"snapshot error: {args.site} is not a directory", file=sys.stderr)
        return 2
    try:
        manifest = build_snapshot(args.site, args.out, args.date)
    except (FileExistsError, ValueError, OSError) as exc:
        print(f"snapshot error: {exc}", file=sys.stderr)
        return 2
    print(f"snapshot {args.date}: {len(manifest.files)} files under {args.out}")
    if manifest.missing:
        print(f"  not in this build, recorded in the manifest: {', '.join(manifest.missing)}")
    return 0


def _cmd_verify_snapshot(args: argparse.Namespace) -> int:
    """Check a snapshot against its manifest. Exit 1 if it disagrees, 2 if unreadable."""
    if not args.snapshot.is_dir():
        print(f"verify error: {args.snapshot} is not a directory", file=sys.stderr)
        return 2
    mismatches = verify_snapshot(args.snapshot)
    for mismatch in mismatches:
        print(mismatch)
    if mismatches:
        print(f"{len(mismatches)} snapshot mismatch(es)", file=sys.stderr)
        return 1
    print(f"snapshot verifies against {MANIFEST_NAME}")
    return 0


def _cmd_audit_site(args: argparse.Namespace) -> int:
    """Report every way a built site breaks its contract, and exit nonzero if it does.

    Four families run, and all four run every time: the site contract (sitemap, canonical,
    structured data, links, orphans), the mechanical accessibility rules, the transfer-size
    budgets, and the published-grade contract. They are not separately switchable on purpose - a
    publish that could skip one is a publish that will.

    The fourth arrived after 2026-09-12, when the first three examined every page a build wrote
    and not one of them examined a grade. `fhir_scorecard.published` states what it holds and
    what it deliberately does not decide.

    Exit 2 is reserved for "there was nothing to audit", which is a usage error and must not
    read as a clean site. Exit 1 means the site was read and found wanting.
    """
    if not args.directory.is_dir():
        print(f"audit error: {args.directory} is not a directory", file=sys.stderr)
        return 2
    findings = (
        audit_site(args.directory, args.origin.rstrip("/"))
        + audit_accessibility(args.directory)
        + audit_weight(args.directory, args.origin.rstrip("/"))
        + audit_published_grades(args.directory)
    )
    for finding in sorted(findings, key=lambda f: (f.where, f.code, f.detail)):
        print(finding)
    if findings:
        print(f"{len(findings)} site finding(s) against {args.origin}", file=sys.stderr)
        return 1
    print(
        f"site contract, accessibility, weight budgets and published grades: clean against "
        f"{args.origin}"
    )
    return 0


def _cmd_narrate(args: argparse.Namespace) -> int:
    """Narrate one published scorecard (ADR 0003). Imports the `ai` extra lazily so every
    other command keeps the standard-library-only boundary."""
    from fhir_scorecard.ai.corpus import CorpusError, CorpusIndex
    from fhir_scorecard.ai.narrate import NarrationError, narrate
    from fhir_scorecard.ai.provider import ProviderError, provider_from_env

    try:
        payload = json.loads(args.scorecards.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"narrate: cannot read {args.scorecards}: {exc}", file=sys.stderr)
        return 2
    records = payload.get("scorecards", []) if isinstance(payload, dict) else []
    record = next((r for r in records if r.get("endpoint_id") == args.endpoint), None)
    if record is None:
        print(f"narrate: unknown endpoint {args.endpoint!r}", file=sys.stderr)
        return 2
    try:
        narration = narrate(
            record,
            corpus=CorpusIndex.load(args.root),
            provider=provider_from_env(),
            language=args.language,
        )
    except (CorpusError, NarrationError, ProviderError) as exc:
        print(f"narrate: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(narration.to_dict(), indent=2, ensure_ascii=False))
        return 0
    print(f"{narration.name} ({narration.endpoint_id}): grade {narration.grade}")
    if not narration.model_called:
        # The documented outcome for a record with nothing to cite: the model
        # was never invoked, and the receipt says so rather than showing a
        # narration whose every claim was withheld.
        print(
            f"Not narrated: {narration.not_narrated_reason}. The record offers no "
            "specification passage a claim could cite, so the model was not called "
            "(0 input tokens, 0 output tokens)."
        )
        print(f"Provider: {narration.provider}. Prompt version: {narration.prompt_version}.")
        return 0
    print(narration.label)
    print()
    for number, claim in enumerate(narration.claims, start=1):
        print(f"{number}. {claim.text}")
        for citation in claim.citations:
            print(f'   - {citation.source_label} ({citation.passage_id}): "{citation.quote}"')
    if narration.withheld_count:
        print()
        print(
            f"{narration.withheld_count} statement(s) withheld because a citation did not "
            "verify against the retained specification text."
        )
    print(f"Model: {narration.model}. Prompt version: {narration.prompt_version}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    standalone = _run_standalone(args)
    if standalone is not None:
        return standalone

    conflict = _flag_conflict(args)
    if conflict is not None:
        print(conflict, file=sys.stderr)
        return 2

    try:
        endpoints = [e for e in load_registry(args.registry) if e.enabled]
    except (OSError, ValueError) as exc:
        print(f"registry error: {exc}", file=sys.stderr)
        return 2

    # Validated before any probe leaves this machine: a cohort that references an endpoint the
    # graded registry does not carry should fail the build here, not after a network run.
    cohorts_path = _cohorts_path(args)
    try:
        cohorts = (
            load_cohort_dir(cohorts_path, frozenset(e.endpoint_id for e in endpoints))
            if cohorts_path is not None
            else ()
        )
    except (OSError, ValueError) as exc:
        print(f"cohort error: {exc}", file=sys.stderr)
        return 2

    today = time.strftime("%Y-%m-%d", time.gmtime())
    prepared = _prepare_history(args, today)
    if isinstance(prepared, str):
        print(f"history error: {prepared}", file=sys.stderr)
        return 2
    history_path, history, grade_ledger = prepared
    other_probes = load_probe_files(list(args.probes_in or []))
    probes_seen: dict[str, VantageProbe] = {}
    declared: dict[str, CapabilityFacts] = {}
    smart_declared: dict[str, SmartFacts] = {}
    header_declared: dict[str, HeaderFacts] = {}
    run_vantage = args.vantage
    if args.from_probes:
        # The published "vantage" must name where the measurement came from. A run that only
        # reconciles has no vantage of its own, so it reports the ones that reported to it.
        labels = sorted({p.vantage for probes in other_probes.values() for p in probes})
        run_vantage = "reconciled from " + ", ".join(labels) if labels else "no vantage reported"
        scorecards = [
            _grade_from_probes(
                e,
                history=history,
                today=today,
                other_probes=other_probes,
                declared=declared,
                smart_declared=smart_declared,
                header_declared=header_declared,
            )
            for e in endpoints
        ]
    else:
        scorecards = [
            _grade_endpoint(
                e,
                offline=args.offline,
                fixtures=args.fixtures,
                history=history,
                today=today,
                vantage=args.vantage,
                other_probes=other_probes,
                probes_seen=probes_seen,
                declared=declared,
                smart_declared=smart_declared,
                header_declared=header_declared,
            )
            for e in endpoints
        ]
    # Opt-in grade record, updated in memory here and written beside the observation history.
    grades = _record_grades(args, grade_ledger, scorecards, today)
    # History is saved before the site is written, and stays there. The observation is a fact
    # about whether the endpoint answered, which is true whether or not this run manages to
    # render a page from it, and `_record_observation` replaces any existing row for the same
    # date, so a re-run after a failed write does not double-count the day.
    generated_at = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    try:
        save_history(history_path, history)
        _save_grades(args, grade_ledger)
        if args.probes_out is not None:
            write_probes(
                args.probes_out,
                args.vantage,
                probes_seen,
                generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            )

        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "scorecards.json").write_text(
            to_json(scorecards, generated_at=generated_at, vantage=run_vantage), encoding="utf-8"
        )
        written = _write_site(
            scorecards,
            endpoints,
            args.out,
            args.origin,
            generated_at,
            cohorts,
            history,
            cohorts_path,
            declared=declared,
            retrieved_on=today,
            smart_declared=smart_declared,
            header_declared=header_declared,
            grades=grades,
            baseline_path=args.baseline,
            vantage=run_vantage,
        )
        write_dataset(
            args.out,
            scorecards,
            endpoints,
            origin=args.origin.rstrip("/"),
            generated_at=generated_at,
            vantage=run_vantage,
            feeds=written.feeds,
            declarations=written.declarations,
            app_to_server=written.app_to_server,
            ig_readiness=written.ig_readiness,
            discovery_diagnostics=written.discovery_diagnostics,
            grades=grades,
        )
    except OSError as exc:
        # Exit 2, not 1. `docs/ci-action.md` reserves 1 for "a threshold the caller set was not
        # met", so a full disk or an unwritable --out surfacing as 1 tells a CI consumer that a
        # graded endpoint failed its gate. It did not; the tool did.
        print(f"write error: {exc}", file=sys.stderr)
        return 2

    for s in scorecards:
        print(f"{s.grade}  {s.endpoint_id}")
    return 0


def _verification_sentence(entry: Endpoint | None) -> str:
    """What the provenance section says, including how old the newest check actually is.

    The date used to be the curation date and nothing else, so an entry curated once and never
    looked at again read exactly like one re-checked this morning. Both dates are printed when
    both exist, and an entry with no re-check says that in words rather than by omission.
    """
    if entry is None:
        return "verification record unavailable"
    if entry.verification_basis == "publisher_documented":
        listed = (
            f"Listed on the organization's own publication of this base URL, not on a retrieved "
            f"conformance document: {entry.verified_method} "
            f"(recorded {entry.verified_date}). Published at {entry.verification_source}. "
            f"On the verification date this probe observed: {entry.verification_observed}."
        )
    else:
        listed = f"{entry.verified_method} (recorded {entry.verified_date})."
    if entry.reverified_date:
        return f"{listed} Re-checked {entry.reverified_date}: {entry.reverified_method}."
    return (
        f"{listed} No later re-check is recorded, so the date above is the last time anyone "
        "checked this entry against the live endpoint."
    )


def _organizations(
    scorecards: list[Scorecard],
) -> tuple[dict[str, list[Scorecard]], dict[str, tuple[str, str]]]:
    """Endpoints grouped by organization, and the org page each endpoint should link to.

    The second mapping covers only organizations with more than one surface, which are the
    only ones that get an /org/ page. It is computed before the endpoint pages are built, not
    after: building the pages first and the groups afterwards is how twelve /org/ pages came to
    be published and listed in the sitemap with no page on the site linking to any of them.
    """
    by_org: dict[str, list[Scorecard]] = {}
    for card in scorecards:
        by_org.setdefault(org_slug(card.name), []).append(card)
    org_of: dict[str, tuple[str, str]] = {}
    for slug, cards in by_org.items():
        if len(cards) > 1:
            display = org_display_name([c.name for c in cards])
            for card in cards:
                org_of[card.endpoint_id] = (display, slug)
    return by_org, org_of


#: The national frames the coverage trackers measure against, found beside the cohort directory.
FRAME_CSV_NAME = "qhp-landscape-py2026-individual-medical.csv"
SBE_FRAME_CSV_NAME = "sbe-qhp-puf-py2026-individual-medical.csv"


def _coverage_orgs(
    cohorts_dir: Path | None,
    cohorts: tuple[Cohort, ...],
    endpoints: list[Endpoint],
    scorecards: list[Scorecard],
    *,
    frame_name: str = FRAME_CSV_NAME,
    suffix: str = ROSTER_SUFFIX,
) -> list[FrameOrg]:
    if cohorts_dir is None or not cohorts:
        return []
    frame_csv = cohorts_dir.parent / "frames" / frame_name
    if not frame_csv.is_file():
        return []
    return classify(
        read_frame(frame_csv),
        cohorts,
        endpoints,
        read_reviewed_rows_by_cohort(cohorts_dir, suffix=suffix),
        {card.endpoint_id: card.failure_kinds for card in scorecards if card.failure_kinds},
    )


def _coverage_page(
    cohorts_dir: Path | None,
    cohorts: tuple[Cohort, ...],
    endpoints: list[Endpoint],
    origin: str,
    scorecards: list[Scorecard],
) -> Page | None:
    """The coverage tracker, or None when this build has no frame to track coverage against."""
    orgs = _coverage_orgs(cohorts_dir, cohorts, endpoints, scorecards)
    return coverage_page(orgs, origin) if orgs else None


@dataclass(frozen=True)
class _Written:
    """What the site build reports having written, for the files that name it.

    ``api/index.json`` names a feed or a declaration only when it is in here. Being told what was
    written, rather than assuming it, is the only way an index cannot name a file nobody wrote.
    """

    feeds: tuple[str, ...]
    #: Endpoint ids whose ``api/capabilities/<id>.json`` this build wrote.
    declarations: tuple[str, ...]
    #: Each endpoint's declared app-to-server block (#97) as data, for its API file.
    app_to_server: dict[str, dict[str, object]]
    #: Each endpoint's declared healthcare IG readiness block as data, for its API file.
    ig_readiness: dict[str, dict[str, object]]
    #: Each endpoint's zero-request browser-launch & cross-document OAuth diagnostics.
    discovery_diagnostics: dict[str, dict[str, object]]


def _declaration_pages(
    scorecards: list[Scorecard], declared: dict[str, CapabilityFacts], retrieved_on: str
) -> list[Page]:
    """Every page of every endpoint's declared-capability matrix.

    A card with no recorded declaration is a wiring fault, and it stops the build: every
    grading path records one whenever it is handed the map, so a missing entry means the facts
    were lost on the way here, and publishing "nothing was retrieved" for that endpoint would
    state an absence this run never observed.
    """
    pages: list[Page] = []
    for card in scorecards:
        facts = declared.get(card.endpoint_id)
        if facts is None:
            raise ValueError(
                f"no declaration was recorded for {card.endpoint_id!r}; the grading path that "
                "produced its card did not keep the facts it graded"
            )
        pages.extend(pages_for(card.endpoint_id, card.name, facts, retrieved_on))
    return pages


def _cohort_census_pages(
    cohorts: tuple[Cohort, ...],
    scorecards: list[Scorecard],
    declared: dict[str, CapabilityFacts],
) -> tuple[dict[str, tuple[str, ...]], list[Page]]:
    """Each cohort's declaration census pages (#102), and the kinds each cohort has one for.

    Returned together so the cohort page links exactly the census pages written beside it.
    """
    kinds = {card.endpoint_id: card.kind for card in scorecards}
    linked: dict[str, tuple[str, ...]] = {}
    pages: list[Page] = []
    for cohort in cohorts:
        items = censuses(cohort, declared, kinds)
        linked[cohort.cohort_id] = tuple(item.kind for item in items)
        for item in items:
            pages.extend(census_pages(item))
    return linked, pages


def _ig_readiness_blocks(
    scorecards: list[Scorecard],
    declared: dict[str, CapabilityFacts],
    smart_declared: dict[str, SmartFacts],
) -> dict[str, tuple[str, dict[str, object]]]:
    """Each endpoint's declared IG readiness block, as page HTML and as API data."""
    blocks: dict[str, tuple[str, dict[str, object]]] = {}
    for card in scorecards:
        smart = smart_declared.get(card.endpoint_id)
        facts = declared.get(card.endpoint_id)
        if smart is None or facts is None:
            raise ValueError(
                f"no SMART or CapabilityStatement facts were kept for {card.endpoint_id!r}"
            )
        blocks[card.endpoint_id] = (ig_block_html(facts, smart), ig_block_json(facts, smart))
    return blocks


def _app_to_server_blocks(
    scorecards: list[Scorecard],
    declared: dict[str, CapabilityFacts],
    smart_declared: dict[str, SmartFacts],
) -> dict[str, tuple[str, dict[str, object]]]:
    """Each endpoint's declared app-to-server block (#97), as page HTML and as data.

    Built once, from the facts the grade was built from, so the page and the data are one
    reading. A card whose facts were not kept stops the build, for the reason
    ``_declaration_pages`` gives: publishing "not retrieved" for it would state an absence
    nobody observed.
    """
    blocks: dict[str, tuple[str, dict[str, object]]] = {}
    for card in scorecards:
        smart = smart_declared.get(card.endpoint_id)
        facts = declared.get(card.endpoint_id)
        if smart is None or facts is None:
            raise ValueError(
                f"no SMART or CapabilityStatement facts were kept for {card.endpoint_id!r}"
            )
        blocks[card.endpoint_id] = (block_html(smart, facts), block_json(smart, facts))
    return blocks


def _discovery_blocks(
    scorecards: list[Scorecard],
    declared: dict[str, CapabilityFacts],
    smart_declared: dict[str, SmartFacts],
    header_declared: Mapping[str, HeaderFacts] | None,
) -> dict[str, tuple[str, dict[str, object]]]:
    blocks: dict[str, tuple[str, dict[str, object]]] = {}
    hdrs = header_declared or {}
    for card in scorecards:
        smart = smart_declared.get(card.endpoint_id)
        facts = declared.get(card.endpoint_id)
        if smart is None or facts is None:
            raise ValueError(
                f"no SMART or CapabilityStatement facts were kept for {card.endpoint_id!r}"
            )
        h = hdrs.get(card.endpoint_id, NO_HEADERS_CAPTURED)
        blocks[card.endpoint_id] = (
            discovery_block_html(smart, facts, h),
            discovery_block_json(smart, facts, h),
        )
    return blocks


def _write_declarations(
    out: Path,
    scorecards: list[Scorecard],
    declared: dict[str, CapabilityFacts],
    *,
    retrieved_on: str,
    origin: str,
    generated_at: str,
) -> tuple[str, ...]:
    """Write each endpoint's declaration as data, and the schema beside the dataset's."""
    target = out / DECLARATIONS_DIR
    target.mkdir(parents=True, exist_ok=True)
    for card in scorecards:
        (target / f"{card.endpoint_id}.json").write_text(
            capabilities_json(
                declared[card.endpoint_id],
                endpoint_id=card.endpoint_id,
                name=card.name,
                retrieved_on=retrieved_on,
                generated_at=generated_at,
            ),
            encoding="utf-8",
        )
    (out / DECLARATIONS_SCHEMA).write_text(declarations_schema(origin), encoding="utf-8")
    return tuple(card.endpoint_id for card in scorecards)


def _write_feeds(
    out: Path, archive: list[Record], cohorts: tuple[Cohort, ...], origin: str
) -> tuple[str, ...]:
    """Write the Atom feeds and report the site-relative path of each one written.

    The report is the contract, not the intention: :func:`_advertise_feeds` and
    ``write_dataset`` both name feeds, and neither may name one this returned value does not
    carry. ``build_feeds`` writes nothing at all when the record holds no date, so the empty
    tuple is a real answer.
    """
    return write_feeds(out, build_feeds(archive, cohorts), origin)


def _advertise_feeds(pages: list[Page], written: tuple[str, ...]) -> list[Page]:
    """Attach each page's feed, for the feeds this build actually wrote.

    A page's own directory carries its feed, so the mapping is the file path minus the
    filename - with one addition: an endpoint's record page under ``/history/<id>/`` is a view
    of the same events and is where every entry in that feed links, so it advertises the
    endpoint's feed rather than none.
    """
    feed_of = {path.rsplit("/", 1)[0] if "/" in path else "": path for path in written}
    for page_path, path in list(feed_of.items()):
        if page_path.startswith("endpoint/"):
            feed_of[f"{ARCHIVE_PATH}/{page_path.removeprefix('endpoint/')}"] = path
    return [
        replace(page, feed=feed_of[page.path]) if page.path in feed_of else page for page in pages
    ]


def _stamp_lastmod(
    pages: list[Page],
    scorecards: list[Scorecard],
    archive: list[Record],
    cohorts: tuple[Cohort, ...],
    declared: dict[str, CapabilityFacts],
    run_date: str,
) -> list[Page]:
    """Give each page the data date it is made of, where there is one (see ``lastmod``).

    ``run_date`` is the ceiling, not a source: no page is dated from it, but a recorded date
    after it is a damaged record and is dropped.
    """
    observed = observed_dates(
        {record.endpoint_id: [o.date for o in record.observations] for record in archive},
        not_after=run_date,
    )
    groups: dict[str, tuple[str, ...]] = {}
    by_kind: dict[str, list[str]] = {}
    for card in scorecards:
        by_kind.setdefault(card.kind, []).append(card.endpoint_id)
    for kind, ids in by_kind.items():
        groups[_KIND_SLUGS.get(kind, kind)] = tuple(ids)
    by_org, _ = _organizations(scorecards)
    for cards in by_org.values():
        if len(cards) > 1:
            slug = org_slug(org_display_name([c.name for c in cards]))
            groups[f"org/{slug}"] = tuple(c.endpoint_id for c in cards)
    for cohort in cohorts:
        groups[cohort.cohort_id] = tuple(i for m in cohort.included for i in m.endpoint_ids)
    declared_on = {
        endpoint_id: run_date
        for endpoint_id, facts in declared.items()
        if facts.document_sha256 and valid_date(run_date, not_after=run_date)
    }
    return stamp(pages, observed=observed, groups=groups, declared_on=declared_on)


#: Read once per site build. A missing or unreadable file is never a build failure: it is the
#: state every fixture directory and every checkout that has not touched the compliance bundle
#: is in, and ``site.bundle_offers`` sells nothing for a plan with no products, which is the
#: honest thing to say about a repository that has not priced anything yet.
_BUNDLE_PLAN_PATH = Path("data/bundle/plan.json")


def _load_bundle_plan() -> dict[str, Any]:
    try:
        data = json.loads(_BUNDLE_PLAN_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"paymentsAvailable": False, "products": {}, "max_endpoints": 0}
    return data if isinstance(data, dict) else {"paymentsAvailable": False, "products": {}}


def _write_coverage_api(
    out: Path,
    cov_orgs: list[FrameOrg],
    *,
    generated_at: str,
    origin: str,
    api_path: str = COVERAGE_API_PATH,
    page_path: str = COVERAGE_PATH,
) -> None:
    if not cov_orgs:
        return
    cov_target = out / api_path
    cov_target.parent.mkdir(parents=True, exist_ok=True)
    cov_target.write_text(
        coverage_json(cov_orgs, generated_at=generated_at, origin=origin, path=page_path),
        encoding="utf-8",
    )


def _optional_pages(*maybe_pages: Page | None) -> list[Page]:
    return [p for p in maybe_pages if p is not None]


def _resolve_baseline(
    baseline_path: Path | None, cohorts_dir: Path | None
) -> dict[str, Any] | None:
    if baseline_path is not None:
        return load_baseline(baseline_path)
    if cohorts_dir is not None:
        candidate = cohorts_dir.parent / "baselines" / BASELINE_FILENAME
        return load_baseline(candidate)
    return None


def _write_json_file(out: Path, rel_path: str, payload: str) -> None:
    target = out / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload, encoding="utf-8")


def _build_baseline_delta(
    baseline_path: Path | None,
    cohorts_dir: Path | None,
    scorecards: list[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
    header_declared: Mapping[str, HeaderFacts] | None,
    *,
    as_of: str,
    vantage: str,
    origin: str,
) -> tuple[dict[str, Any] | None, Page | None]:
    raw = _resolve_baseline(baseline_path, cohorts_dir)
    if raw is None:
        return None, None
    delta = compute_delta(
        raw,
        scorecards,
        declared,
        smart_declared,
        header_declared,
        as_of=as_of,
        vantage=vantage,
    )
    return delta, baseline_delta_page(delta, origin=origin)


def _write_site(
    scorecards: list[Scorecard],
    endpoints: list[Endpoint],
    out: Path,
    origin: str,
    generated_at: str,
    cohorts: tuple[Cohort, ...] = (),
    history: dict[str, Any] | None = None,
    cohorts_dir: Path | None = None,
    *,
    declared: dict[str, CapabilityFacts],
    retrieved_on: str,
    smart_declared: dict[str, SmartFacts],
    header_declared: Mapping[str, HeaderFacts] | None = None,
    grades: GradeHistory | None = None,
    baseline_path: Path | None = None,
    vantage: str = "",
) -> _Written:
    """One indexable page per endpoint, organization, category, cohort and observation
    record, plus each endpoint's declared-capability pages, the sitemap, the Atom feeds, and
    the machine-readable copies of each.

    Returns what was actually written, which is what lets ``api/index.json`` name a feed or a
    declaration only when there is one behind the name.
    """
    origin = origin.rstrip("/")
    by_id = {e.endpoint_id: e for e in endpoints}
    cov_orgs = _coverage_orgs(cohorts_dir, cohorts, endpoints, scorecards)
    sbe_orgs = _coverage_orgs(
        cohorts_dir,
        cohorts,
        endpoints,
        scorecards,
        frame_name=SBE_FRAME_CSV_NAME,
        suffix=SBE_ROSTER_SUFFIX,
    )
    coverage = coverage_page(cov_orgs, origin) if cov_orgs else None
    us_map_pg = map_page(cov_orgs, sbe_orgs, cohorts, origin) if (cov_orgs and sbe_orgs) else None
    sbe_coverage = sbe_page(sbe_orgs, origin) if sbe_orgs else None
    delta, delta_pg = _build_baseline_delta(
        baseline_path,
        cohorts_dir,
        scorecards,
        declared,
        smart_declared,
        header_declared,
        as_of=retrieved_on,
        vantage=vantage,
        origin=origin,
    )
    bundle_plan = _load_bundle_plan()
    pages = [
        home_page(
            scorecards,
            origin,
            cohorts,
            coverage_link=coverage is not None,
            readiness_link=True,
            ig_readiness_link=True,
            sbe_coverage_link=sbe_coverage is not None,
            platforms_link=True,
            map_link=us_map_pg is not None,
            baseline_delta_link=delta_pg is not None,
            compare_link=bool(scorecards),
        ),
        how_we_grade_page(origin),
        claim_page(origin),
        privacy_page(origin),
        bundle_page(origin, bundle_plan),
        bundle_setup_page(origin, bundle_plan),
        bundle_trust_page(origin),
    ]
    compare_pg = compare_page(scorecards, origin) if scorecards else None
    archive = records(history or {}, scorecards)
    pages.append(index_page(archive, origin, mode_of(history or {})))
    pages.append(availability_page(archive, origin))
    pages.extend(over_time_pages(archive, origin, grades=grades))
    pages.extend(_optional_pages(coverage, sbe_coverage, us_map_pg, delta_pg, compare_pg))
    pages.extend(record_page(record, origin) for record in archive)
    cards_by_id = {card.endpoint_id: card for card in scorecards}
    census_kinds, census_page_list = _cohort_census_pages(cohorts, scorecards, declared)
    pages.extend(
        cohort_page(
            cohort,
            cards_by_id,
            origin,
            declared_kinds=census_kinds[cohort.cohort_id],
        )
        for cohort in cohorts
    )
    pages.extend(census_page_list)

    blocks = _app_to_server_blocks(scorecards, declared, smart_declared)
    ig_blocks = _ig_readiness_blocks(scorecards, declared, smart_declared)
    disc_blocks = _discovery_blocks(scorecards, declared, smart_declared, header_declared)
    pages.append(
        readiness_page(
            scorecards,
            declared,
            smart_declared,
            as_of=retrieved_on,
            origin=origin,
            baseline_delta_link=delta_pg is not None,
        )
    )
    pages.append(
        ig_matrix_page(
            scorecards,
            declared,
            smart_declared,
            as_of=retrieved_on,
            origin=origin,
            baseline_summary_html=baseline_delta_summary_html(delta) if delta is not None else "",
        )
    )
    pages.append(
        platforms_page(
            endpoints,
            history=history,
            declared=declared,
            as_of=retrieved_on,
            origin=origin,
        )
    )
    by_org, org_of = _organizations(scorecards)
    for card in scorecards:
        entry = by_id.get(card.endpoint_id)
        pages.append(
            endpoint_page(
                card,
                base_url=entry.base_url if entry else "",
                verified=_verification_sentence(entry),
                origin=origin,
                organization=org_of.get(card.endpoint_id),
                # Every card gets declaration pages: `_declaration_pages` refuses to build
                # without one, so this link cannot point at a page the build did not write.
                declared=True,
                app_to_server=blocks[card.endpoint_id][0],
                ig_readiness=ig_blocks[card.endpoint_id][0],
                discovery_diagnostics=disc_blocks[card.endpoint_id][0],
            )
        )

    by_kind: dict[str, list[Scorecard]] = {}
    for card in scorecards:
        by_kind.setdefault(card.kind, []).append(card)
    pages.extend(kind_page(kind, cards, origin) for kind, cards in by_kind.items())

    # Organization pages only where an organization actually has more than one surface;
    # a page that duplicates a single endpoint page is thin content, not a search surface.
    for cards in by_org.values():
        if len(cards) > 1:
            pages.append(org_page(org_display_name([c.name for c in cards]), cards, origin))

    pages.extend(_declaration_pages(scorecards, declared, retrieved_on))

    # One free, unauthenticated report per endpoint, linked from the endpoint page it describes.
    # Built from the cards this run already graded and the registry entries already read: it
    # reaches no network and adds no request to anybody's server.
    pages.extend(
        entity_report_pages(
            scorecards,
            {entry.endpoint_id: entry.base_url for entry in endpoints},
            {
                card.endpoint_id: _verification_sentence(by_id.get(card.endpoint_id))
                for card in scorecards
            },
            origin,
            generated_at,
        )
    )

    # Two pages resolving to one file is a silent data loss, not a layout quirk: `write_page`
    # resolves `path=""` to `out_dir` itself, so a page added with an empty path overwrites the
    # home page -- which is exactly how `report.render_html`'s output was destroyed on every run
    # for the life of the site. Whichever page is written second wins, and nothing says so.
    collisions = sorted(path for path, n in Counter(page.path for page in pages).items() if n > 1)
    if collisions:
        raise ValueError(
            "two pages target the same output file, so one would silently overwrite the other: "
            + ", ".join(repr(path or "<site root>") for path in collisions)
        )
    # Feeds are written before the pages, because a page may only advertise a feed that exists.
    written = _write_feeds(out, archive, cohorts, origin)
    pages = _advertise_feeds(pages, written)
    pages = _stamp_lastmod(pages, scorecards, archive, cohorts, declared, retrieved_on)
    for page in pages:
        write_page(out, page, origin, generated_at)
    badge_dir = out / "badge"
    badge_dir.mkdir(parents=True, exist_ok=True)
    for card in scorecards:
        (badge_dir / f"{card.endpoint_id}.svg").write_text(status_badge(card), encoding="utf-8")
    archive_dir = out / "api" / ARCHIVE_PATH
    archive_dir.mkdir(parents=True, exist_ok=True)
    for record in archive:
        (archive_dir / f"{record.endpoint_id}.json").write_text(
            history_json(record, generated_at), encoding="utf-8"
        )
    _write_coverage_api(out, cov_orgs, generated_at=generated_at, origin=origin)
    _write_coverage_api(
        out,
        sbe_orgs,
        generated_at=generated_at,
        origin=origin,
        api_path=SBE_COVERAGE_API_PATH,
        page_path=SBE_COVERAGE_PATH,
    )
    _write_json_file(
        out,
        PLATFORMS_API_PATH,
        platforms_json(
            endpoints,
            history=history,
            declared=declared,
            generated_at=generated_at,
            origin=origin,
        ),
    )
    _write_json_file(
        out,
        IG_READINESS_API_PATH,
        ig_matrix_json(
            scorecards,
            declared,
            smart_declared,
            as_of=retrieved_on,
            generated_at=generated_at,
            origin=origin,
        ),
    )
    if delta is not None:
        _write_json_file(
            out,
            BASELINE_DELTA_API_PATH,
            baseline_delta_json(delta, generated_at=generated_at, origin=origin),
        )
    write_not_found(out, origin, generated_at)
    (out / "sitemap.xml").write_text(sitemap(pages, origin), encoding="utf-8")
    (out / "robots.txt").write_text(robots(origin), encoding="utf-8")
    write_assets(out)
    declarations = _write_declarations(
        out,
        scorecards,
        declared,
        retrieved_on=retrieved_on,
        origin=origin,
        generated_at=generated_at,
    )
    return _Written(
        feeds=written,
        declarations=declarations,
        app_to_server={eid: data for eid, (_, data) in blocks.items()},
        ig_readiness={eid: data for eid, (_, data) in ig_blocks.items()},
        discovery_diagnostics={eid: data for eid, (_, data) in disc_blocks.items()},
    )


if __name__ == "__main__":
    raise SystemExit(main())
