"""Tests for /platforms/, api/platforms.json, /map/, and the 51-jurisdiction US SVG map."""

from __future__ import annotations

import json
from pathlib import Path
from xml.etree import ElementTree

from fhir_scorecard.capability import NO_CAPABILITY_RETRIEVED, parse_capability
from fhir_scorecard.cohort import load_cohort_dir
from fhir_scorecard.concentration import DECLARED_NO_SOFTWARE
from fhir_scorecard.coverage import (
    SBE_ROSTER_SUFFIX,
    US_MAP_PATH,
    US_TILE_GRID,
    classify,
    map_page,
    read_frame,
    read_reviewed_rows_by_cohort,
    us_map_svg,
)
from fhir_scorecard.platforms import (
    PLATFORMS_API_PATH,
    PLATFORMS_PATH,
    merged_fingerprints,
    platforms_json,
    platforms_page,
)
from fhir_scorecard.registry import Endpoint, load_registry
from fhir_scorecard.site import DEFAULT_ORIGIN

ROOT = Path(__file__).resolve().parent.parent


def _ep(eid: str, name: str, base_url: str, kind: str = "payer") -> Endpoint:
    return Endpoint(
        endpoint_id=eid,
        name=name,
        kind=kind,
        base_url=base_url,
        verified_method="fixture",
        verified_date="2026-12-31",
    )


def test_merged_fingerprints_preserves_three_state_platform_discipline() -> None:
    named_cap = parse_capability(
        json.dumps(
            {
                "resourceType": "CapabilityStatement",
                "fhirVersion": "4.0.1",
                "software": {"name": "1up FHIR Server"},
            }
        ).encode()
    )
    unnamed_cap = parse_capability(
        json.dumps({"resourceType": "CapabilityStatement", "fhirVersion": "4.0.1"}).encode()
    )
    bad_cap = parse_capability(b"not-json")

    fps = merged_fingerprints(
        history={"hist-only": {"fingerprint": {"software_name": "Smile CDR"}}},
        declared={
            "named": named_cap,
            "unnamed": unnamed_cap,
            "unretrieved": NO_CAPABILITY_RETRIEVED,
            "unreadable": bad_cap,
        },
    )
    assert set(fps) == {"hist-only", "named", "unnamed"}
    assert fps["named"]["software_name"] == "1up FHIR Server"
    assert fps["unnamed"]["software_name"] is None

    eps = [
        _ep("hist-only", "Payer H", "https://h.payer.org/fhir"),
        _ep("named", "Payer N", "https://n.payer.org/fhir"),
        _ep("unnamed", "Payer U", "https://u.payer.org/fhir"),
        _ep("unretrieved", "Payer X", "https://x.payer.org/fhir"),
        _ep("unreadable", "Payer B", "https://b.payer.org/fhir"),
    ]
    payload = json.loads(
        platforms_json(
            eps,
            history={"hist-only": {"fingerprint": {"software_name": "Smile CDR"}}},
            declared={
                "named": named_cap,
                "unnamed": unnamed_cap,
                "unretrieved": NO_CAPABILITY_RETRIEVED,
                "unreadable": bad_cap,
            },
            generated_at="2026-12-31 00:00 UTC",
            origin=DEFAULT_ORIGIN,
        )
    )
    payer_plat = payload["payer_endpoints"]["platform"]
    assert payer_plat["endpoints_in_registry"] == 5
    assert payer_plat["endpoints_measured"] == 3
    assert payer_plat["unmeasured"] == ["unreadable", "unretrieved"]
    keys = {f["key"] for f in payer_plat["footprints"]}
    assert keys == {"1up FHIR Server", "Smile CDR", DECLARED_NO_SOFTWARE}

    pg = platforms_page(
        eps,
        history={"hist-only": {"fingerprint": {"software_name": "Smile CDR"}}},
        declared={
            "named": named_cap,
            "unnamed": unnamed_cap,
            "unretrieved": NO_CAPABILITY_RETRIEVED,
            "unreadable": bad_cap,
        },
        as_of="2026-12-31",
        origin=DEFAULT_ORIGIN,
    )
    assert pg.path == PLATFORMS_PATH
    assert PLATFORMS_API_PATH in pg.body
    assert "Not placed (2, no CapabilityStatement read yet)" in pg.body


def test_51_jurisdiction_us_svg_map_matches_committed_asset_and_a11y_rules() -> None:
    assert len(US_TILE_GRID) == 51
    assert len(set(US_TILE_GRID.values())) == 51

    eps = [e for e in load_registry(ROOT / "data" / "registry.json") if e.enabled]
    cohorts = load_cohort_dir(ROOT / "data" / "cohorts", frozenset(e.endpoint_id for e in eps))
    ffe = classify(
        read_frame(ROOT / "data" / "frames" / "qhp-landscape-py2026-individual-medical.csv"),
        cohorts,
        eps,
        read_reviewed_rows_by_cohort(ROOT / "data" / "cohorts"),
    )
    sbe = classify(
        read_frame(ROOT / "data" / "frames" / "sbe-qhp-puf-py2026-individual-medical.csv"),
        cohorts,
        eps,
        read_reviewed_rows_by_cohort(ROOT / "data" / "cohorts", suffix=SBE_ROSTER_SUFFIX),
    )

    inline_svg = us_map_svg(ffe, sbe, cohorts, standalone=False)
    assert "<title" not in inline_svg
    assert 'role="img"' in inline_svg
    assert inline_svg.count("<a href=") == 51

    standalone_svg = us_map_svg(ffe, sbe, cohorts, standalone=True)
    assert "<a href=" not in standalone_svg
    ElementTree.fromstring(standalone_svg)
    committed = (ROOT / "docs" / "assets" / "us-51-jurisdiction-fhir-map-2026.svg").read_text(
        encoding="utf-8"
    )
    assert committed.strip() == standalone_svg.strip()

    pg = map_page(ffe, sbe, cohorts, DEFAULT_ORIGIN)
    assert pg is not None
    assert pg.path == US_MAP_PATH
    assert "<title" not in pg.body

    # Incomplete frame returns empty map rather than a partial 50-state grid
    assert us_map_svg([], sbe, cohorts) == ""
    assert map_page([], sbe, cohorts, DEFAULT_ORIGIN) is None
