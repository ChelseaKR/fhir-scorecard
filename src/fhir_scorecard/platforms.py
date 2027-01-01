"""Published platform and registrable-host concentration report (/platforms/ and api/platforms.json).

Wires :mod:`fhir_scorecard.concentration`'s two-axis measurement into an indexable page and a
machine-readable JSON export without making any new network request or mutating any grade.

Three invariants inherited directly from :mod:`fhir_scorecard.concentration`:

1. Both axes travel together: ``host`` (registrable domain of ``base_url``) and ``platform``
   (declared ``CapabilityStatement.software.name``). Neither axis alone tells the truth: vanity
   hostnames hide shared platforms on the host axis, and open-source server software looks
   identical to a hosted vendor service on the platform axis.
2. Three states stay strictly apart on the platform axis: a readable document naming software, a
   readable document omitting ``software.name`` (:data:`DECLARED_NO_SOFTWARE`, which never ranks
   as an intermediary), and an endpoint for which no readable CapabilityStatement has been
   observed (:attr:`Concentration.unmeasured`).
3. No commercial relationship is inferred from a ``software.name`` string. Seven organizations
   declaring ``HAPI FHIR Server`` may run seven independent self-hosted deployments; the tables
   report the exact footprints and leave interpretation to the reader.
"""

from __future__ import annotations

import html
import json
from collections.abc import Mapping, Sequence
from typing import Any

from fhir_scorecard.capability import CapabilityFacts
from fhir_scorecard.concentration import (
    DECLARED_NO_SOFTWARE,
    Concentration,
    Footprint,
    by_host,
    by_platform,
    fingerprints_from_history,
)
from fhir_scorecard.registry import Endpoint
from fhir_scorecard.site import Page, json_ld

PLATFORMS_PATH = "platforms"
PLATFORMS_API_PATH = "api/platforms.json"
PAYER_KINDS: frozenset[str] = frozenset({"payer", "payer_provider_directory"})


def merged_fingerprints(
    history: Mapping[str, Any] | None,
    declared: Mapping[str, CapabilityFacts],
) -> dict[str, Mapping[str, object]]:
    """Combine historical capability fingerprints with documents parsed on this run.

    Only documents that were actually retrieved and parsed as a ``CapabilityStatement`` enter
    the mapping. Unretrieved or unparseable endpoints stay absent so :func:`by_platform` places
    them in ``unmeasured`` rather than :data:`DECLARED_NO_SOFTWARE`.
    """
    merged: dict[str, Mapping[str, object]] = dict(fingerprints_from_history(history or {}))
    for endpoint_id, facts in declared.items():
        if facts.observed and facts.parsed and facts.resource_type_ok:
            merged[endpoint_id] = {"software_name": facts.software_name}
    return merged


def _slice_pair(
    endpoints: Sequence[Endpoint],
    fingerprints: Mapping[str, Mapping[str, object]],
) -> tuple[Concentration, Concentration]:
    return by_host(endpoints), by_platform(endpoints, fingerprints)


def platforms_json(
    endpoints: Sequence[Endpoint],
    *,
    history: Mapping[str, Any] | None,
    declared: Mapping[str, CapabilityFacts],
    generated_at: str,
    origin: str,
) -> str:
    """Machine-readable two-axis concentration report across all endpoints and payer endpoints."""
    fps = merged_fingerprints(history, declared)
    all_host, all_platform = _slice_pair(endpoints, fps)
    payer_eps = [e for e in endpoints if e.kind in PAYER_KINDS]
    payer_host, payer_platform = _slice_pair(payer_eps, fps)
    return (
        json.dumps(
            {
                "generated_at": generated_at,
                "url": f"{origin.rstrip('/')}/{PLATFORMS_PATH}/",
                "note": (
                    "Two-axis concentration over listed endpoints: registrable base_url domain "
                    "(host) and declared CapabilityStatement.software.name (platform). Declared "
                    "software names identify software, not necessarily a hosted vendor "
                    "intermediary; documents omitting software.name and endpoints with no read "
                    "CapabilityStatement are kept separate."
                ),
                "payer_endpoints": {
                    "host": payer_host.as_dict(),
                    "platform": payer_platform.as_dict(),
                },
                "all_endpoints": {
                    "host": all_host.as_dict(),
                    "platform": all_platform.as_dict(),
                },
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


def _bars_svg(platform: Concentration, host: Concentration) -> str:
    top_plat = [f for f in platform.footprints if f.names_a_party][:6]
    top_host = [f for f in host.footprints if f.serves_several_organizations][:4]
    rows: list[tuple[str, int, int, str]] = [
        (f"Platform: {f.key[:28]}", f.endpoints, len(f.organizations), "#1d4ed8") for f in top_plat
    ] + [(f"Domain: {f.key[:30]}", f.endpoints, len(f.organizations), "#0f766e") for f in top_host]
    if not rows:
        return ""
    denom = max(platform.endpoints_in_registry, 1)
    height = 76 + len(rows) * 30
    bars = []
    for idx, (label, ep_count, org_count, color) in enumerate(rows):
        y = 58 + idx * 30
        w = max(4, round(270 * ep_count / denom))
        bars.append(
            f'<text x="16" y="{y + 13}" fill="#0f172a" font-size="12" font-weight="600">'
            f"{html.escape(label)}</text>"
            f'<rect x="250" y="{y}" width="270" height="17" rx="4" fill="#e2e8f0"/>'
            f'<rect x="250" y="{y}" width="{w}" height="17" rx="4" fill="{color}"/>'
            f'<text x="530" y="{y + 13}" fill="#0f172a" font-size="12" font-weight="700">'
            f"{ep_count} ep / {org_count} orgs</text>"
        )
    summary = (
        f"Top declared software platforms and shared registrable domains across "
        f"{platform.endpoints_in_registry} endpoints ({platform.endpoints_measured} with a "
        "read CapabilityStatement)."
    )
    return (
        f'<svg viewBox="0 0 700 {height}" role="img" aria-label="{html.escape(summary)}" '
        'style="max-width:100%;height:auto;margin:0.75rem 0 1.25rem;" '
        'font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif">'
        f'<rect x="1" y="1" width="698" height="{height - 2}" rx="8" fill="#f8fafc" '
        'stroke="#cbd5e1"/>'
        '<text x="16" y="26" fill="#0f172a" font-size="14.5" font-weight="700">'
        "Largest declared software platforms and shared registrable domains</text>"
        '<text x="16" y="44" fill="#475569" font-size="11.5">'
        f"Measured over {platform.endpoints_measured} of {platform.endpoints_in_registry} "
        "endpoints on the platform axis, and all base_url domains on the host axis</text>"
        f"{''.join(bars)}</svg>"
    )


def _sample_links(endpoint_ids: tuple[str, ...], limit: int = 3) -> str:
    shown = [
        f'<a href="/endpoint/{html.escape(eid)}/"><code>{html.escape(eid)}</code></a>'
        for eid in endpoint_ids[:limit]
    ]
    extra = len(endpoint_ids) - limit
    tail = f" +{extra} more" if extra > 0 else ""
    return ", ".join(shown) + tail


def _footprint_rows(footprints: Sequence[Footprint], *, only_shared_or_top: bool = False) -> str:
    selected = [
        f
        for idx, f in enumerate(footprints)
        if not only_shared_or_top or f.serves_several_organizations or f.endpoints >= 2 or idx < 12
    ]
    rows = []
    for fp in selected:
        kind_note = (
            "multi-org"
            if fp.could_be_an_intermediary
            else ("no software named" if fp.key == DECLARED_NO_SOFTWARE else "single-org")
        )
        rows.append(
            f'<tr><th scope="row"><code>{html.escape(fp.key)}</code></th>'
            f"<td>{fp.endpoints}</td>"
            f"<td>{len(fp.organizations)}</td>"
            f"<td>{html.escape(kind_note)}</td>"
            f"<td>{_sample_links(fp.endpoint_ids)}</td></tr>"
        )
    return "".join(rows) or '<tr><td colspan="5">No footprints measured on this slice.</td></tr>'


def _axis_table(
    conc: Concentration,
    *,
    caption: str,
    key_heading: str,
    region_label: str,
    compact_hosts: bool = False,
) -> str:
    unmeasured_note = (
        f"<p><strong>Not placed ({len(conc.unmeasured)}, no CapabilityStatement read yet):</strong> "
        f"{_sample_links(conc.unmeasured, limit=10)}.</p>"
        if conc.unmeasured
        else "<p>Every endpoint in this slice was placed on this axis.</p>"
    )
    largest = conc.largest_shared
    largest_line = (
        f"Largest multi-organization named party: <code>{html.escape(largest.key)}</code> "
        f"({largest.endpoints} endpoints across {len(largest.organizations)} organizations)."
        if largest is not None
        else "No named party spans more than one organization in this slice."
    )
    return (
        f"<p>{conc.endpoints_measured} of {conc.endpoints_in_registry} endpoints placed across "
        f"{len(conc.footprints)} distinct entries. {largest_line}</p>"
        f'<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        f'aria-label="{html.escape(region_label)}">'
        f'<table class="usa-table usa-table--striped"><caption>{html.escape(caption)}</caption>'
        f'<thead><tr><th scope="col">{html.escape(key_heading)}</th>'
        '<th scope="col">Endpoints</th><th scope="col">Organizations</th>'
        '<th scope="col">Scope</th><th scope="col">Sample endpoints</th></tr></thead>'
        f"<tbody>{_footprint_rows(conc.footprints, only_shared_or_top=compact_hosts)}</tbody>"
        f"</table></div>{unmeasured_note}"
    )


def platforms_page(
    endpoints: Sequence[Endpoint],
    *,
    history: Mapping[str, Any] | None,
    declared: Mapping[str, CapabilityFacts],
    as_of: str,
    origin: str,
) -> Page:
    """Indexable HTML report at ``/platforms/``."""
    fps = merged_fingerprints(history, declared)
    all_host, all_platform = _slice_pair(endpoints, fps)
    payer_eps = [e for e in endpoints if e.kind in PAYER_KINDS]
    payer_host, payer_platform = _slice_pair(payer_eps, fps)
    chart = _bars_svg(all_platform, payer_host)
    dataset_ld = json_ld(
        {
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "FHIR endpoint platform and host concentration",
            "description": (
                "Two-axis concentration census of publicly listed FHIR endpoints by registrable "
                "base_url domain and declared CapabilityStatement software.name."
            ),
            "url": f"{origin.rstrip('/')}/{PLATFORMS_PATH}/",
            "license": "https://www.apache.org/licenses/LICENSE-2.0",
            "distribution": [
                {
                    "@type": "DataDownload",
                    "encodingFormat": "application/json",
                    "contentUrl": f"{origin.rstrip('/')}/{PLATFORMS_API_PATH}",
                }
            ],
            "isAccessibleForFree": True,
        }
    )
    body = f"""
<nav class="usa-breadcrumb" aria-label="Breadcrumbs"><ol class="usa-breadcrumb__list">
<li class="usa-breadcrumb__list-item">
<a href="/" class="usa-breadcrumb__link"><span>Home</span></a></li>
<li class="usa-breadcrumb__list-item usa-current" aria-current="page">
<span>Platform and host concentration</span></li>
</ol></nav>
<p class="eyebrow">Infrastructure concentration</p>
<h1>Who hosts and powers the public FHIR discovery surface</h1>
<p class="lede">How many listed endpoints share one registrable domain or one declared
<code>CapabilityStatement.software.name</code> across {len(payer_eps)} payer-side surfaces and
{len(endpoints)} total registry endpoints. Data from the run of {html.escape(as_of)};
machine-readable export at <a href="/{PLATFORMS_API_PATH}"><code>/{PLATFORMS_API_PATH}</code></a>.</p>
<div class="usa-alert usa-alert--info"><div class="usa-alert__body">
<h2 class="usa-alert__heading">Why two axes are published together, and what neither claims</h2>
<p class="usa-alert__text">The <strong>host axis</strong> groups every endpoint's
<code>base_url</code> by registrable domain (complete, but blind to platforms behind payer vanity
domains). The <strong>declared-platform axis</strong> reads
<code>CapabilityStatement.software.name</code> (sees through vanity domains, while keeping
documents that omit <code>software.name</code> strictly separate from endpoints with no read
CapabilityStatement). A declared software string such as <code>HAPI FHIR Server</code> or
<code>Smile CDR</code> identifies software, not necessarily a commercial service intermediary.</p>
</div></div>
{chart}
<h2>Payer-side endpoints ({len(payer_eps)} Patient Access and Provider Directory surfaces)</h2>
<h3>Declared software platform (<code>CapabilityStatement.software.name</code>)</h3>
{_axis_table(payer_platform, caption="Payer-side endpoints grouped by declared CapabilityStatement.software.name", key_heading="Declared software.name", region_label="Payer-side declared software platforms")}
<h3>Registrable hosting domain (<code>base_url</code>)</h3>
{_axis_table(payer_host, caption="Payer-side endpoints grouped by registrable base_url domain (shared and top hosts)", key_heading="Registrable domain", region_label="Payer-side registrable domains", compact_hosts=True)}
<h2>All registry endpoints ({len(endpoints)} surfaces across all five categories)</h2>
<h3>Declared software platform across all categories</h3>
{_axis_table(all_platform, caption="All registry endpoints grouped by declared CapabilityStatement.software.name", key_heading="Declared software.name", region_label="All registry declared software platforms")}
<h3>Shared registrable hosting domains across all categories</h3>
{_axis_table(all_host, caption="Registrable domains serving multiple endpoints or organizations across the full registry", key_heading="Registrable domain", region_label="All registry shared registrable domains", compact_hosts=True)}
{dataset_ld}
"""
    return Page(
        path=PLATFORMS_PATH,
        title="FHIR platform and host concentration report",
        description=(
            f"Registrable-domain and declared-software concentration across {len(payer_eps)} "
            f"payer FHIR surfaces and {len(endpoints)} total registry endpoints."
        ),
        body=body,
        priority="0.7",
    )
