"""Tests for the independent off-network vantage pipeline, freshness guard, and network splits."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from fhir_scorecard import cli
from fhir_scorecard.vantage import (
    VantageProbe,
    compute_network_split,
    external_probe_rejection,
    load_probe_files,
    reconcile,
    write_probes,
)

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
NOW = dt.datetime(2026, 12, 31, 14, 0, 0, tzinfo=dt.UTC)


def _probe(
    vantage: str, reachable: bool, *, status: int | None = None, failure_kind: str | None = None
) -> VantageProbe:
    return VantageProbe(
        vantage=vantage,
        reachable=reachable,
        elapsed_ms=140 if reachable else 0,
        error=None if reachable else f"HTTP {status or 'err'}",
        capability='{"resourceType":"CapabilityStatement","fhirVersion":"4.0.1"}'
        if reachable
        else None,
        status=200 if reachable else status,
        failure_kind=None if reachable else failure_kind,
        smart_requested=True,
    )


def test_cloud_blocked_vs_residential_open_produces_a_network_split() -> None:
    """The Ambetter shape: 3/3 GitHub runners get HTTP 403 while residential gets HTTP 200."""
    probes = [
        _probe("github-actions/ubuntu-latest", False, status=403, failure_kind="forbidden"),
        _probe("github-actions/macos-latest", False, status=403, failure_kind="forbidden"),
        _probe("github-actions/windows-latest", False, status=403, failure_kind="forbidden"),
        _probe("davis-ca/residential", True),
    ]
    consensus = reconcile(probes)
    assert consensus.reachable
    assert consensus.network_split is not None
    assert consensus.network_split.reached_networks == ("davis-ca",)
    assert consensus.network_split.failed_networks == ("github-actions",)
    assert consensus.network_split.as_dict()["failed_conditions_by_network"] == {
        "github-actions": ["forbidden"]
    }


def test_within_network_host_blip_is_not_a_network_split() -> None:
    """One runner failing while sibling runners on the same network succeed is a host fault, not a network split."""
    probes = [
        _probe("github-actions/ubuntu-latest", True),
        _probe("github-actions/macos-latest", False, status=503, failure_kind="server_error"),
        _probe("davis-ca/residential", True),
    ]
    assert compute_network_split(probes) is None
    assert reconcile(probes).network_split is None


def test_single_network_disagreement_is_never_a_network_split() -> None:
    probes = [
        _probe("github-actions/ubuntu-latest", True),
        _probe("github-actions/windows-latest", False, failure_kind="timeout"),
    ]
    assert compute_network_split(probes) is None


def test_external_probe_freshness_and_namespace_guards(tmp_path: Path) -> None:
    fresh = tmp_path / "probes-davis.json"
    write_probes(
        fresh,
        "davis-ca/residential",
        {"cms-blue-button-2": _probe("davis-ca/residential", True)},
        generated_at="2026-12-31T13:45:00Z",
    )
    assert external_probe_rejection(fresh, max_age_hours=36.0, now=NOW) is None

    # Stale probe (> 36h old) is refused.
    stale = tmp_path / "probes-stale.json"
    write_probes(
        stale,
        "davis-ca/residential",
        {"cms-blue-button-2": _probe("davis-ca/residential", True)},
        generated_at="2026-12-28T00:00:00Z",
    )
    reason = external_probe_rejection(stale, max_age_hours=36.0, now=NOW)
    assert reason is not None and "stale" in reason

    # Future timestamp (> 5m ahead) is refused.
    future = tmp_path / "probes-future.json"
    write_probes(
        future,
        "davis-ca/residential",
        {"cms-blue-button-2": _probe("davis-ca/residential", True)},
        generated_at="2026-12-31T15:00:00Z",
    )
    reason = external_probe_rejection(future, max_age_hours=36.0, now=NOW)
    assert reason is not None and "future" in reason

    # Missing timestamp is refused.
    unstamped = tmp_path / "probes-unstamped.json"
    write_probes(
        unstamped,
        "davis-ca/residential",
        {"cms-blue-button-2": _probe("davis-ca/residential", True)},
    )
    reason = external_probe_rejection(unstamped, max_age_hours=36.0, now=NOW)
    assert reason is not None and "generated_at" in reason

    # Spoofing github-actions/* at envelope or entry level is refused.
    spoof_top = tmp_path / "probes-spoof-top.json"
    write_probes(
        spoof_top,
        "github-actions/ubuntu-latest",
        {"cms-blue-button-2": _probe("github-actions/ubuntu-latest", True)},
        generated_at="2026-12-31T13:45:00Z",
    )
    reason = external_probe_rejection(spoof_top, max_age_hours=36.0, now=NOW)
    assert reason is not None and "reserved network" in reason

    spoof_entry = tmp_path / "probes-spoof-entry.json"
    write_probes(
        spoof_entry,
        "davis-ca/residential",
        {"cms-blue-button-2": _probe("github-actions/ubuntu-latest", True)},
        generated_at="2026-12-31T13:45:00Z",
    )
    reason = external_probe_rejection(spoof_entry, max_age_hours=36.0, now=NOW)
    assert reason is not None and "reserved network" in reason


def test_cli_probe_subcommand_and_multi_network_dataset_export(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ext_file = tmp_path / "probes-davis.json"
    assert (
        cli.main(
            [
                "probe",
                "--offline",
                "--fixtures",
                str(FIXTURES),
                "--registry",
                str(FIXTURES / "registry.json"),
                "--vantage",
                "davis-ca/residential",
                "--out",
                str(ext_file),
            ]
        )
        == 0
    )
    assert "probed 5 endpoints from davis-ca/residential" in capsys.readouterr().out
    assert external_probe_rejection(ext_file, max_age_hours=36.0) is None
    loaded = load_probe_files([ext_file])
    assert "cms-blue-button-2" in loaded

    # Simulate a CI probe file where cms-blue-button-2 got 403 while davis-ca/residential reached it.
    ci_file = tmp_path / "probes-ci.json"
    write_probes(
        ci_file,
        "github-actions/ubuntu-latest",
        {
            "cms-blue-button-2": _probe(
                "github-actions/ubuntu-latest", False, status=403, failure_kind="forbidden"
            )
        },
        generated_at="2026-12-31T14:00:00Z",
    )
    site_dir = tmp_path / "site"
    assert (
        cli.main(
            [
                "grade",
                "--registry",
                str(FIXTURES / "registry.json"),
                "--out",
                str(site_dir),
                "--history",
                str(tmp_path / "history.json"),
                "--from-probes",
                "--probes-in",
                str(ci_file),
                str(ext_file),
            ]
        )
        == 0
    )
    idx = json.loads((site_dir / "api" / "index.json").read_text())
    assert idx["networks_reporting"] == ["davis-ca", "github-actions"]
    assert idx["network_splits_count"] == 1
    ep = json.loads((site_dir / "api" / "endpoint" / "cms-blue-button-2.json").read_text())
    assert ep["network_split"]["reached_networks"] == ["davis-ca"]
    assert ep["network_split"]["failed_networks"] == ["github-actions"]
