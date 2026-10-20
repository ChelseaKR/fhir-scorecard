"""``server.json``, the README marker, ``SERVER_INFO`` and the publish workflow name one thing.

The MCP registry installs a server from a PyPI package and proves the package is ours by
finding ``mcp-name: <server name>`` in the PyPI description. Its namespace check is
case-sensitive, so ``io.github.chelseakr/...`` is refused for the GitHub login ``ChelseaKR``.
Every one of those facts lives in a different file, and a release that gets one wrong fails at
``mcp-publisher publish``, after the upload that cannot be undone. This module compares the
files while the fix is still a commit.

Not checked here, because it needs the network: that the upload exists, and the registry's own
schema (``docs/mcp-registry.md`` has the command).
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

from fhir_scorecard.mcp import SERVER_INFO

ROOT = Path(__file__).resolve().parents[1]
OWNER = "ChelseaKR"


def _manifest() -> dict[str, Any]:
    return json.loads((ROOT / "server.json").read_text(encoding="utf-8"))


def _project() -> dict[str, Any]:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        return dict(tomllib.load(handle)["project"])


def _marker_names(readme: str) -> list[str]:
    return re.findall(r"<!--\s*mcp-name:\s*(\S+)\s*-->", readme)


def _pypi_package_problems(doc: dict[str, Any], project: dict[str, Any]) -> list[str]:
    """What is wrong with the manifest's PyPI entry; empty means it matches the project."""
    problems: list[str] = []
    entries = [p for p in doc.get("packages", []) if p.get("registryType") == "pypi"]
    if len(entries) != 1:
        return [f"expected exactly one pypi package, found {len(entries)}"]
    entry = entries[0]
    if entry.get("identifier") != project["name"]:
        problems.append(f"identifier {entry.get('identifier')!r} is not {project['name']!r}")
    if entry.get("version") != project["version"]:
        problems.append(f"package version {entry.get('version')!r} != {project['version']!r}")
    if doc.get("version") != project["version"]:
        problems.append(f"manifest version {doc.get('version')!r} != {project['version']!r}")
    return problems


def test_the_manifest_lists_the_pypi_package_at_the_packaged_version() -> None:
    assert _pypi_package_problems(_manifest(), _project()) == []


def test_a_package_version_that_drifted_from_the_project_is_reported() -> None:
    """Negative control: the comparison above fails when the manifest is stale."""
    stale = _manifest()
    stale["packages"][0]["version"] = "0.0.1"
    stale["version"] = "0.0.1"
    problems = _pypi_package_problems(stale, _project())
    assert len(problems) == 2, problems


def test_a_manifest_with_no_pypi_package_is_reported() -> None:
    """Negative control: dropping ``packages`` must not read as a match."""
    bare = _manifest()
    del bare["packages"]
    assert _pypi_package_problems(bare, _project()) != []


def test_the_server_name_uses_the_github_login_case() -> None:
    name = _manifest()["name"]
    assert name == f"io.github.{OWNER}/{_project()['name']}", name


def test_the_mcp_server_reports_the_registry_name() -> None:
    assert SERVER_INFO["name"] == _manifest()["name"]


def test_the_readme_carries_the_marker_the_registry_looks_for() -> None:
    """The README is the PyPI description (``readme`` in pyproject.toml)."""
    assert _project()["readme"] == "README.md"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert _marker_names(readme) == [_manifest()["name"]]


def test_a_marker_in_the_wrong_case_is_not_accepted() -> None:
    """Negative control: the lower-case spelling the registry refuses must not pass."""
    wrong = "<!-- mcp-name: io.github.chelseakr/fhir-scorecard -->"
    assert _marker_names(wrong) != [_manifest()["name"]]


def test_the_publish_workflow_is_dispatch_only_and_trusted_publishing() -> None:
    text = (ROOT / ".github" / "workflows" / "pypi-publish.yml").read_text(encoding="utf-8")
    body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert re.search(r"(?m)^on:\n  workflow_dispatch:\n", body)
    assert "push:" not in body.split("jobs:")[0], "a tag push must not publish to PyPI"
    assert "pypa/gh-action-pypi-publish@" in body
    assert "id-token: write" in body
    assert "environment:\n      name: pypi" in body
    for stored_secret in ("PYPI_API_TOKEN", "TWINE_PASSWORD", "password:"):
        assert stored_secret not in body, f"{stored_secret} suggests a stored upload credential"


def test_only_the_publish_job_can_mint_the_oidc_token() -> None:
    text = (ROOT / ".github" / "workflows" / "pypi-publish.yml").read_text(encoding="utf-8")
    assert text.count("id-token: write") == 1
    publish = text.split("\n  publish:\n", 1)[1].split("\n  verify:\n", 1)[0]
    assert "id-token: write" in publish
