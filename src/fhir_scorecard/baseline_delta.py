"""Live delta tracking against the frozen pre-CMS-0057-F baseline (2026-12-31).

Compares the current observatory run against the committed baseline receipt under
``data/baselines/2026-12-31-pre-cms-0057-f-baseline.json``. Every count is derived from the exact
same observation functions that feed ``/cms-0057-f/``, ``/ig-readiness/``, and the per-endpoint
discovery diagnostic cards:

* :func:`fhir_scorecard.readiness.ig_signals` on payer-side endpoints
* :func:`fhir_scorecard.backend.answers` on payer-side endpoints
* :func:`fhir_scorecard.discovery.diagnostics` across all enabled endpoints

**Honest comparisons, never compliance determinations.** The frozen baseline was probed from one
residential vantage (``davis-ca/residential``), while scheduled daily runs reconcile GitHub-hosted
runners (and any fresh external probe). A change in ``not_retrieved`` can shift ``declared`` or
``verified`` counts even when no payer edited its server. Every table below therefore prints the
baseline count, current count, signed delta, and the corresponding ``not_retrieved`` delta side by
side, and calls out vantage or registry-size differences explicitly.
"""

from __future__ import annotations

import html
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from fhir_scorecard.backend import (
    DECLARED,
    FIELD_ABSENT,
    NOT_LISTED,
    NOT_RETRIEVED,
    QUESTIONS,
    UNREADABLE,
    answers,
)
from fhir_scorecard.capability import CapabilityFacts, SmartFacts
from fhir_scorecard.discovery import (
    NO_HEADERS_CAPTURED,
    HeaderFacts,
)
from fhir_scorecard.discovery import QUESTIONS as DISCOVERY_QUESTIONS
from fhir_scorecard.discovery import answers as discovery_answers
from fhir_scorecard.grading import Scorecard
from fhir_scorecard.readiness import IG_STATES, IG_TRACKS, PAYER_KINDS, ig_signals
from fhir_scorecard.site import Page

#: Filename of the frozen pre-deadline baseline receipt under ``data/baselines/``.
BASELINE_FILENAME = "2026-12-31-pre-cms-0057-f-baseline.json"

#: Default relative path to the frozen baseline from a repository checkout.
DEFAULT_BASELINE_PATH = Path("data/baselines") / BASELINE_FILENAME

#: Site path of the live baseline-delta tracker page.
BASELINE_DELTA_PATH = "baseline-delta"

#: Machine-readable JSON artifact for the live baseline delta.
BASELINE_DELTA_API_PATH = "api/baseline-delta.json"

_IG_LABELS: dict[str, str] = {track.key: track.title for track in IG_TRACKS}
_BACKEND_LABELS: dict[str, str] = {q.key: q.asks for q in QUESTIONS}
_DISCOVERY_LABELS: dict[str, str] = {q.key: q.asks for q in DISCOVERY_QUESTIONS}
_BACKEND_STATES: tuple[str, ...] = (
    DECLARED,
    NOT_LISTED,
    FIELD_ABSENT,
    UNREADABLE,
    NOT_RETRIEVED,
)
_DISCOVERY_STATES: tuple[str, ...] = (
    "verified",
    "mismatch",
    "not_present",
    "field_absent",
    "unreadable",
    "not_retrieved",
)


def _e(value: object) -> str:
    return html.escape(str(value))


def _signed(delta: int) -> str:
    if delta > 0:
        return f"+{delta}"
    return str(delta)


def load_baseline(path: Path | None = None) -> dict[str, Any] | None:
    """Load a frozen baseline JSON receipt, returning ``None`` when absent or unreadable."""
    target = DEFAULT_BASELINE_PATH if path is None else path
    if not target.is_file():
        return None
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("baseline_date"), str):
        return None
    return raw


def _count_payer_ig(
    scorecards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
) -> dict[str, dict[str, int]]:
    counts: dict[str, Counter[str]] = {track.key: Counter() for track in IG_TRACKS}
    for card in scorecards:
        if card.kind not in PAYER_KINDS:
            continue
        cap = declared.get(card.endpoint_id)
        smart = smart_declared.get(card.endpoint_id)
        if cap is None or smart is None:
            continue
        for sig in ig_signals(cap, smart):
            counts[sig.track.key][sig.state] += 1
    return {
        key: {state: counts[key].get(state, 0) for state in IG_STATES} for key in sorted(counts)
    }


def _count_payer_backend(
    scorecards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
) -> dict[str, dict[str, int]]:
    counts: dict[str, Counter[str]] = {q.key: Counter() for q in QUESTIONS}
    for card in scorecards:
        if card.kind not in PAYER_KINDS:
            continue
        cap = declared.get(card.endpoint_id)
        smart = smart_declared.get(card.endpoint_id)
        if cap is None or smart is None:
            continue
        for ans in answers(smart, cap):
            counts[ans.question.key][ans.answer] += 1
    return {
        key: {state: counts[key].get(state, 0) for state in _BACKEND_STATES}
        for key in sorted(counts)
    }


def _count_discovery(
    scorecards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
    header_declared: Mapping[str, HeaderFacts] | None,
) -> dict[str, dict[str, int]]:
    counts: dict[str, Counter[str]] = {q.key: Counter() for q in DISCOVERY_QUESTIONS}
    headers = header_declared or {}
    for card in scorecards:
        cap = declared.get(card.endpoint_id)
        smart = smart_declared.get(card.endpoint_id)
        if cap is None or smart is None:
            continue
        hdr = headers.get(card.endpoint_id, NO_HEADERS_CAPTURED)
        for diag in discovery_answers(smart, cap, hdr):
            counts[diag.question.key][diag.answer] += 1
    return {
        key: {state: counts[key].get(state, 0) for state in _DISCOVERY_STATES}
        for key in sorted(counts)
    }


def _diff_metric_group(
    baseline_group: Mapping[str, Any],
    current_group: Mapping[str, dict[str, int]],
    *,
    labels: Mapping[str, str],
    primary_state: str,
    states: Sequence[str],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    keys = sorted(set(baseline_group) | set(current_group))
    for key in keys:
        base_raw = baseline_group.get(key)
        base_counts = base_raw if isinstance(base_raw, Mapping) else {}
        curr_counts = current_group.get(key, {})
        state_deltas: dict[str, dict[str, int]] = {}
        for state in states:
            b_val = int(base_counts.get(state, 0))
            c_val = int(curr_counts.get(state, 0))
            state_deltas[state] = {
                "baseline": b_val,
                "current": c_val,
                "delta": c_val - b_val,
            }
        primary = state_deltas[primary_state]
        unreached = state_deltas[NOT_RETRIEVED]
        rows.append(
            {
                "key": key,
                "label": labels.get(key, key),
                "primary_state": primary_state,
                "baseline": primary["baseline"],
                "current": primary["current"],
                "delta": primary["delta"],
                "not_retrieved_baseline": unreached["baseline"],
                "not_retrieved_current": unreached["current"],
                "not_retrieved_delta": unreached["delta"],
                "states": state_deltas,
            }
        )
    return rows


def _registry_summary_delta(
    baseline_summary: Mapping[str, Any],
    scorecards: Sequence[Scorecard],
) -> dict[str, Any]:
    curr_enabled = len(scorecards)
    curr_answered = sum(1 for c in scorecards if c.reachable)
    base_enabled = int(baseline_summary.get("enabled_endpoints", 0))
    base_answered = int(baseline_summary.get("answered_on_baseline_run", 0))
    curr_by_kind: dict[str, int] = dict(sorted(Counter(c.kind for c in scorecards).items()))
    curr_grades: dict[str, dict[str, int]] = {}
    for card in scorecards:
        bucket = curr_grades.setdefault(card.kind, {})
        bucket[card.grade] = bucket.get(card.grade, 0) + 1
    curr_grades = {k: dict(sorted(v.items())) for k, v in sorted(curr_grades.items())}
    return {
        "enabled_endpoints": {
            "baseline": base_enabled,
            "current": curr_enabled,
            "delta": curr_enabled - base_enabled,
        },
        "answered": {
            "baseline": base_answered,
            "current": curr_answered,
            "delta": curr_answered - base_answered,
        },
        "by_kind_current": curr_by_kind,
        "grades_by_kind_current": curr_grades,
    }


def compute_delta(
    baseline: Mapping[str, Any],
    scorecards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
    header_declared: Mapping[str, HeaderFacts] | None = None,
    *,
    as_of: str,
    vantage: str = "",
) -> dict[str, Any]:
    """Compute signed deltas between a frozen baseline receipt and the current run."""
    base_summary = baseline.get("registry_summary")
    summary_map = base_summary if isinstance(base_summary, Mapping) else {}
    registry_delta = _registry_summary_delta(summary_map, scorecards)

    base_ig = baseline.get("payer_ig_readiness_baseline")
    ig_rows = _diff_metric_group(
        base_ig if isinstance(base_ig, Mapping) else {},
        _count_payer_ig(scorecards, declared, smart_declared),
        labels=_IG_LABELS,
        primary_state=DECLARED,
        states=IG_STATES,
    )
    base_backend = baseline.get("payer_app_to_server_baseline")
    backend_rows = _diff_metric_group(
        base_backend if isinstance(base_backend, Mapping) else {},
        _count_payer_backend(scorecards, declared, smart_declared),
        labels=_BACKEND_LABELS,
        primary_state=DECLARED,
        states=_BACKEND_STATES,
    )
    base_disc = baseline.get("all_endpoints_discovery_diagnostics_baseline")
    discovery_rows = _diff_metric_group(
        base_disc if isinstance(base_disc, Mapping) else {},
        _count_discovery(scorecards, declared, smart_declared, header_declared),
        labels=_DISCOVERY_LABELS,
        primary_state="verified",
        states=_DISCOVERY_STATES,
    )

    baseline_vantage = str(baseline.get("vantage", ""))
    vantage_differs = bool(vantage and baseline_vantage and vantage != baseline_vantage)
    registry_changed = registry_delta["enabled_endpoints"]["delta"] != 0
    manifest = baseline.get("snapshot_manifest")
    manifest_map = manifest if isinstance(manifest, Mapping) else {}

    return {
        "baseline_date": str(baseline.get("baseline_date", "")),
        "baseline_vantage": baseline_vantage,
        "baseline_purpose": str(baseline.get("purpose", "")),
        "baseline_manifest_digest": str(manifest_map.get("manifest_digest", "")),
        "baseline_archive_branch": str(manifest_map.get("archive_branch", "")),
        "as_of": as_of,
        "current_vantage": vantage,
        "comparability": {
            "vantage_differs": vantage_differs,
            "registry_size_changed": registry_changed,
            "note": (
                "Deltas compare aggregate observation counts between the frozen baseline receipt "
                "and this run. Shifts in reachability (not_retrieved) or registry membership "
                "affect raw declaration counts and are reported beside every metric so vantage "
                "changes are never mistaken for server changes."
            ),
        },
        "registry_summary": registry_delta,
        "payer_ig_readiness": ig_rows,
        "payer_app_to_server": backend_rows,
        "all_endpoints_discovery_diagnostics": discovery_rows,
    }


def baseline_delta_json(
    delta: Mapping[str, Any],
    *,
    generated_at: str,
    origin: str,
) -> str:
    """Serialize the baseline delta as a machine-readable JSON document."""
    payload = {
        "generated_at": generated_at,
        "page": f"{origin.rstrip('/')}/{BASELINE_DELTA_PATH}/",
        "disclaimer": (
            "Observational comparison of public FHIR discovery declarations against the frozen "
            "pre-deadline baseline receipt; not a compliance determination."
        ),
        **delta,
    }
    return json.dumps(payload, indent=2) + "\n"


def _delta_badge(delta: int) -> str:
    if delta > 0:
        return f'<span class="delta-pos">{_signed(delta)}</span>'
    if delta < 0:
        return f'<span class="delta-neg">{_signed(delta)}</span>'
    return '<span class="delta-flat">0</span>'


def _metric_table(
    rows: Sequence[Mapping[str, Any]],
    *,
    caption: str,
    primary_heading: str,
) -> str:
    body_rows = "".join(
        f'<tr><th scope="row">{_e(row["label"])}</th>'
        f"<td>{int(row['baseline'])}</td>"
        f"<td>{int(row['current'])}</td>"
        f"<td>{_delta_badge(int(row['delta']))}</td>"
        f"<td>{int(row['not_retrieved_baseline'])} → {int(row['not_retrieved_current'])} "
        f"({_signed(int(row['not_retrieved_delta']))})</td></tr>"
        for row in rows
    )
    return (
        '<div class="usa-table-container--scrollable" tabindex="0">'
        '<table class="usa-table usa-table--striped">'
        f"<caption>{_e(caption)}</caption>"
        f'<thead><tr><th scope="col">Signal</th>'
        f'<th scope="col">{_e(primary_heading)} (baseline)</th>'
        f'<th scope="col">{_e(primary_heading)} (current)</th>'
        f'<th scope="col">Delta</th>'
        f'<th scope="col">Not retrieved (baseline → current)</th></tr></thead>'
        f"<tbody>{body_rows}</tbody></table></div>"
    )


def baseline_delta_summary_html(delta: Mapping[str, Any]) -> str:
    """Compact summary block suitable for embedding on ``/ig-readiness/``."""
    base_date = _e(delta.get("baseline_date", ""))
    as_of = _e(delta.get("as_of", ""))
    ig_rows = delta.get("payer_ig_readiness") or []
    table = _metric_table(
        ig_rows,
        caption=f"Payer-side implementation guide declarations: {base_date} baseline vs. {as_of}",
        primary_heading="Declared",
    )
    return (
        f"<h2>Movement since the {base_date} baseline</h2>"
        f"<p>Payer-side declared implementation guide counts compared with the frozen "
        f"{base_date} pre-deadline receipt. Reachability changes (<code>not_retrieved</code>) are "
        "shown beside each row so vantage shifts are never mistaken for server changes. "
        f'<a href="/{BASELINE_DELTA_PATH}/">Open the full baseline delta tracker</a> '
        f'(or <a href="/{BASELINE_DELTA_API_PATH}">download JSON</a>).</p>'
        f"{table}"
    )


def _comparability_notes(delta: Mapping[str, Any]) -> str:
    comp = delta.get("comparability") or {}
    notes: list[str] = [str(comp.get("note", ""))]
    if comp.get("vantage_differs"):
        notes.append(
            f"Vantage difference: the baseline ran from {delta.get('baseline_vantage')} while "
            f"this build ran from {delta.get('current_vantage')}."
        )
    if comp.get("registry_size_changed"):
        reg = delta.get("registry_summary") or {}
        en = reg.get("enabled_endpoints") or {}
        notes.append(
            f"Registry size differs: baseline held {en.get('baseline')} endpoints; "
            f"this build holds {en.get('current')}."
        )
    items = "".join(f"<li>{_e(n)}</li>" for n in notes if n)
    return (
        '<div class="usa-alert usa-alert--warning"><div class="usa-alert__body">'
        '<h2 class="usa-alert__heading">Comparability limits (observational, not compliance)</h2>'
        f"<ul>{items}</ul></div></div>"
    )


def baseline_delta_page(delta: Mapping[str, Any], *, origin: str) -> Page:
    """Dedicated live tracker page at ``/baseline-delta/``."""
    base_date = str(delta.get("baseline_date", ""))
    as_of = str(delta.get("as_of", ""))
    reg = delta.get("registry_summary") or {}
    en = reg.get("enabled_endpoints") or {}
    ans = reg.get("answered") or {}
    digest = str(delta.get("baseline_manifest_digest", ""))
    archive_branch = str(delta.get("baseline_archive_branch", ""))

    ig_table = _metric_table(
        delta.get("payer_ig_readiness") or [],
        caption=f"Payer-side implementation guide declarations ({base_date} vs. {as_of})",
        primary_heading="Declared",
    )
    backend_table = _metric_table(
        delta.get("payer_app_to_server") or [],
        caption=f"Payer-side SMART Backend Services and Bulk Data declarations ({base_date} vs. {as_of})",
        primary_heading="Declared",
    )
    disc_table = _metric_table(
        delta.get("all_endpoints_discovery_diagnostics") or [],
        caption=f"All-endpoint discovery diagnostics ({base_date} vs. {as_of})",
        primary_heading="Verified",
    )

    body = f"""
<nav class="usa-breadcrumb" aria-label="Breadcrumbs"><ol class="usa-breadcrumb__list">
<li class="usa-breadcrumb__list-item">
<a href="/" class="usa-breadcrumb__link"><span>Home</span></a></li>
<li class="usa-breadcrumb__list-item">
<a href="/cms-0057-f/" class="usa-breadcrumb__link"><span>CMS-0057-F readiness</span></a></li>
<li class="usa-breadcrumb__list-item usa-current" aria-current="page">
<span>Changes since baseline</span></li>
</ol></nav>
<p class="eyebrow">Longitudinal baseline tracker</p>
<h1>Changes since the {_e(base_date)} baseline</h1>
<p class="lede">Live comparison of public FHIR discovery declarations on {_e(as_of)} against the
frozen {_e(base_date)} pre-CMS-0057-F baseline receipt. Every count comes from the two public
discovery documents alone; nothing here is a compliance determination.</p>
{_comparability_notes(delta)}
<h2>Run overview</h2>
<div class="usa-table-container--scrollable" tabindex="0">
<table class="usa-table usa-table--striped">
<caption>Registry and reachability summary</caption>
<thead><tr><th scope="col">Metric</th><th scope="col">Baseline ({_e(base_date)})</th>
<th scope="col">Current ({_e(as_of)})</th><th scope="col">Delta</th></tr></thead>
<tbody>
<tr><th scope="row">Enabled registry endpoints</th><td>{int(en.get("baseline", 0))}</td>
<td>{int(en.get("current", 0))}</td><td>{_delta_badge(int(en.get("delta", 0)))}</td></tr>
<tr><th scope="row">Answered /metadata on run</th><td>{int(ans.get("baseline", 0))}</td>
<td>{int(ans.get("current", 0))}</td><td>{_delta_badge(int(ans.get("delta", 0)))}</td></tr>
</tbody></table></div>
<h2>Payer implementation guide declarations</h2>
<p>Tracked across payer Patient Access and Provider Directory surfaces. See the full per-endpoint
breakdown on the <a href="/ig-readiness/">implementation guide readiness matrix</a>.</p>
{ig_table}
<h2>Payer app-to-server and Bulk Data declarations</h2>
<p>Tracked across the six SMART Backend Services and Bulk Data signals reported on
<a href="/cms-0057-f/">the CMS-0057-F readiness report</a>.</p>
{backend_table}
<h2>Discovery hygiene diagnostics (all endpoints)</h2>
<p>Passive header and cross-document checks across every listed endpoint (CORS, OAuth URI hygiene,
PKCE S256, R4 ResourceType hygiene, and HSTS).</p>
{disc_table}
<h2>Baseline provenance</h2>
<ul>
<li><strong>Baseline date:</strong> {_e(base_date)}</li>
<li><strong>Baseline vantage:</strong> <code>{_e(delta.get("baseline_vantage", ""))}</code></li>
<li><strong>Snapshot manifest digest:</strong> <code>{_e(digest or "not recorded")}</code></li>
<li><strong>Archive branch:</strong> <code>{_e(archive_branch or "not recorded")}</code></li>
<li><strong>Machine-readable delta:</strong> <a href="/{BASELINE_DELTA_API_PATH}"><code>/{BASELINE_DELTA_API_PATH}</code></a></li>
</ul>
"""
    return Page(
        path=BASELINE_DELTA_PATH,
        title=f"FHIR changes since {base_date} baseline",
        description=(
            f"Live delta of public FHIR implementation guide, Backend Services, and discovery "
            f"hygiene declarations on {as_of} compared to the frozen {base_date} baseline."
        ),
        body=body,
        priority="0.6",
    )
