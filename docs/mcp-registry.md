# MCP registry listing

Last verified: 2026-10-19. Recheck when `server.json` changes, when a release is
cut, and before any `mcp-publisher publish`. The registry's schema and rules move;
the sources are listed at the end.

## Status

Prepared in the 0.3.0 release, not yet live. Until the upload described below
happens, `https://pypi.org/pypi/fhir-scorecard/json` answers 404 (checked
2026-10-19) and the registry has no entry. Nothing in this repository should say
otherwise before the upload exists; the README and the other docs still give the
`uvx --from git+...` install, which works today.

## Where the server is distributed

`fhir-scorecard mcp --site <dir>` is a subcommand of the `fhir-scorecard`
package. It speaks MCP over stdio and reads the dataset files under
`<dir>/api/`. `<dir>` is a site built by `fhir-scorecard grade`; the dataset is
not bundled in the package. Today it is distributed as:

- a signed `vX.Y.Z` tag, installable with
  `uvx --from "git+https://github.com/ChelseaKR/fhir-scorecard@v0.3.0" fhir-scorecard mcp --site <dir>`
- the sdist and wheel attached, with build provenance, to the GitHub Release for
  that tag (`.github/workflows/release.yml`)

After the PyPI upload it is also `uvx fhir-scorecard mcp --site <dir>`.

## What `server.json` says

- `name` is `io.github.ChelseaKR/fhir-scorecard`, spelled exactly as the GitHub
  login. The registry's namespace check is case-sensitive
  (modelcontextprotocol/registry#689); an earlier lower-case spelling would have
  been refused. `SERVER_INFO` in `src/fhir_scorecard/mcp.py` and the README
  marker carry the same spelling.
- `packages[]` has one entry: `registryType: pypi`, identifier `fhir-scorecard`,
  at the version `pyproject.toml` declares, run with `uvx`, over stdio, with the
  `mcp` subcommand as a positional `packageArguments` entry (arguments for the
  program; `runtimeArguments` are flags for the runner) and `--site` defaulting
  to `site`.
- `version` and `packages[0].version` move with every release.
  `tests/test_mcp_registry_manifest.py` holds them to `pyproject.toml`, and
  `.github/workflows/pypi-publish.yml` refuses to build if they disagree with
  the tag.

The registry checks the package on PyPI at publish time, and a client that reads
the entry tries to install it. So the manifest is submitted to the registry after
the upload exists, and not before.

Check `server.json` after any edit:

```bash
curl -sSfo /tmp/server.schema.json \
  https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json
uv run --no-project --with jsonschema python -c '
import json, sys
from jsonschema import Draft7Validator
schema = json.load(open("/tmp/server.schema.json"))
doc = json.load(open("server.json"))
errors = list(Draft7Validator(schema).iter_errors(doc))
for e in errors:
    print(list(e.path), e.message)
sys.exit(1 if errors else 0)'
```

## Order of operations for a release

1. **PyPI project, once.** Register a pending Trusted Publisher on pypi.org for
   project `fhir-scorecard`: owner `ChelseaKR`, repository `fhir-scorecard`,
   workflow `pypi-publish.yml`, environment `pypi`. In the repository, create the
   `pypi` environment with a required reviewer; the workflow's build job fails
   without one, because an environment with no protection rule is not a gate.
2. **Tag.** Sign and push `vX.Y.Z` at the merged release commit, then dispatch
   `release.yml` with it (gates, build provenance, GitHub Release).
3. **PyPI.** Dispatch `pypi-publish.yml` with the same tag and approve the
   deployment. The workflow verifies the tag again, rebuilds, checks the wheel
   (`twine check --strict`, the marker below, a smoke test), uploads, and reads
   the release back from PyPI to compare digests.
4. **Registry.** From a checkout of the tag, with `mcp-publisher` installed:
   `mcp-publisher login github` as the `ChelseaKR` account, then
   `mcp-publisher publish`. The registry finds
   `<!-- mcp-name: io.github.ChelseaKR/fhir-scorecard -->` in the PyPI
   description (the README carries it) to confirm the package belongs to this
   server name.
5. **Record it.** Once the upload and the listing exist, update the install
   wording in the README and docs to lead with `uvx fhir-scorecard`.

## Sources

- `https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json`
- `docs/reference/server-json/` and `docs/modelcontextprotocol-io/package-types.mdx`
  in `github.com/modelcontextprotocol/registry`, read 2026-10-17
- the `ChelseaKR/gtfs-scorecard` listing flow (`docs/mcp.md`,
  `.github/workflows/pypi-publish.yml`), which this mirrors
