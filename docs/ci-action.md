# CI Action: check your own FHIR endpoint before it ships

Run the same grading this project publishes against **one** FHIR base URL inside a GitHub
Actions workflow, and fail the build when the endpoint's public discovery documents fall below
a grade you choose.

This is written for the operator of the endpoint being checked. Point it at your own base URL
in your own CI and catch a CapabilityStatement regression before it reaches anyone. The action
publishes nothing, writes to no shared record, and reads only the two documents this project
already reads: `/metadata` and `/.well-known/smart-configuration`. It never authenticates and
never touches patient data.

## What it does, and what it is not

It performs one request for each of the two documents from one runner, grades what came back
against [the published method](https://chelseakr.github.io/fhir-scorecard/how-we-grade/), and
exits non-zero if a threshold you set was not met.

It is not an audit, a compliance determination, or a statement about care quality. It describes
what a public document declared on one day, from one host on one network. A grade is comparable
within a `kind` only; the action never compares your endpoint to anyone else's, and there is no
input that would let it.

## Quick start

```yaml
name: FHIR endpoint check
on:
  pull_request:
  schedule:
    - cron: "0 8 * * *"

jobs:
  fhir:
    runs-on: ubuntu-latest
    steps:
      - uses: ChelseaKR/fhir-scorecard@v0.3.0
        with:
          base-url: https://fhir.example.org/r4
          name: Example Health
          kind: payer
          min-grade: B
```

Pin a **release tag**, never `@main`. `v0.3.0` is the current release; `v0.2.0` (2026-09-07)
and `v0.1.0` (2026-08-16) came before it. Each is a signed, annotated tag on
a commit that is an ancestor of `main`, built and attested by
[`.github/workflows/release.yml`](../.github/workflows/release.yml), with the matching
[CHANGELOG](../CHANGELOG.md) section as its notes.

Pinning the tag's **commit SHA** is stricter still, and it is what this project asks of its own
dependencies: a tag can be moved, a SHA cannot. `uses: ChelseaKR/fhir-scorecard@<sha> # v0.3.0`
keeps the version readable while pinning the tree. Either way you are pinning a version that
exists; that was not true before 2026-08-16, and this page used to say so.

## Inputs

| Input | Required | Default | Meaning |
|-------|----------|---------|---------|
| `base-url` | no* | | Single FHIR base URL. HTTPS only; the two discovery paths are appended. (*Provide either `base-url` or `registry`.) |
| `registry` | no* | | Path to an operator's multi-endpoint JSON registry (same shape as `data/registry.json` minus verification blocks). Mutually exclusive with `base-url`. |
| `min-grade` | no | _(skip)_ | Fail if the measured grade is below this letter: A, B, C, D, or F. |
| `name` | no | the host | Display name in the report (single-endpoint mode). |
| `kind` | no | `reference` | `reference`, `payer`, `payer_provider_directory`, `ehr`, or `provider`. Selects the interop expectations; grades are comparable within a kind only. |
| `expects` | no | `r4` | Declared-intent release the CapabilityStatement should carry: `stu3`, `r4`, or `r5`. A deliberately-R5 server is not marked down for not being R4. |
| `json` | no | runner temp file | Path for the complete result artifact. |
| `sarif` | no | _(skip)_ | Path to write SARIF 2.1.0 findings (uploadable to GitHub Code Scanning). |
| `junit` | no | _(skip)_ | Path to write JUnit XML testcases (one testsuite per kind; unreached endpoints are `skipped`). |
| `baseline-json` | no | _(skip)_ | Path to a prior `result-json` artifact to diff against via `fhir-scorecard diff`. |
| `fail-on-regression` | no | `false` | When `true` alongside `baseline-json`, exit 1 if any previously declared resource, interaction, profile, or passing check regressed. |
| `summary` | no | `true` | Write a plain-language result to the job summary. |
| `python-version` | no | `3.12` | Python used to run the bundled checker. |

Leave `min-grade` blank and `fail-on-regression` false and the step is informational: it reports
what it saw and always passes.

## Exit codes

The check is also a plain CLI (`fhir-scorecard check <base-url>`), and the action passes its
status straight through.

| Code | Meaning |
|------|---------|
| `0` | The check ran, and every threshold (and optional regression check) the caller set was met. With no threshold set, this is the outcome whatever the grade was. |
| `1` | A threshold or regression check the caller set was not met. Only ever produced by a gate the caller asked for. |
| `2` | Input error: a non-HTTPS base URL, missing/conflicting `base-url` and `registry`, an unknown `kind` or `expects`, an unwritable result path. Never a statement about the endpoint. |

The distinction in the last two rows is the point. Elsewhere in this project a finding is data
and never an exit code, because a run that observes something about a document someone else
published has not failed. A threshold is different: the caller supplied it, about their own
endpoint, and asked to be told.

## An endpoint that was not reached

If no document came back, the grade is the string `not observed`, never `F`. `F` means the
endpoint answered and what it published scored below the D threshold; `not observed` means this
run has nothing to say about what it publishes.

With `min-grade` set, a `not observed` result **fails** the step, because the threshold could
not be evaluated and a gate that cannot be evaluated must not report a pass. The annotation says
that in those words and does not report a letter. With no `min-grade`, it passes and simply
reports what happened.

## Outputs

| Output | Meaning |
|--------|---------|
| `grade` | `A`–`F`, or the string `not observed`. Do not compare `not observed` against a letter. |
| `observed` | `true` when the run retrieved the documents and produced a letter. |
| `reachable` | `true` when the endpoint answered this run's request for `/metadata`. |
| `passed` | `true` when the check ran and every threshold (and optional regression check) was met. |
| `result-json` | Path to the complete result, written **before** the threshold is applied, so it survives a failing gate. Beside the graded card it carries `app_to_server`: what the endpoint's own documents declare about SMART Backend Services and Bulk Data, observed and never graded. The job summary renders it. |
| `sarif-file` | Path to the SARIF 2.1.0 file when `sarif` was requested; empty otherwise. |
| `junit-file` | Path to the JUnit XML file when `junit` was requested; empty otherwise. |
| `regressions` | Number of spec-cited regressions found against `baseline-json`; empty when no baseline was supplied. |

```yaml
      - id: fhir
        uses: ChelseaKR/fhir-scorecard@v0.3.0
        with:
          registry: ci/endpoints.json
          min-grade: B
          json: artifacts/fhir-check.json
          sarif: artifacts/fhir.sarif
          junit: artifacts/fhir-junit.xml
          baseline-json: ci/last-release-result.json
          fail-on-regression: "true"

      - if: always()
        uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: ${{ steps.fhir.outputs.sarif-file }}

      - if: always()
        uses: actions/upload-artifact@v4
        with:
          name: fhir-check
          path: artifacts/
```

`if: always()` keeps the evidence and SARIF findings for the run that failed, which is the run you
want them for.

## How it runs

A composite action: set up Python, create a virtualenv under the runner's temporary directory,
and install the checker bundled with this action release. The distribution has no runtime
dependencies, so nothing is resolved at run time and the code that runs is the code at the ref
you pinned. Release archives carry only the action runtime, not the curated registry, the
cohort files, or the captured fixtures.

## What it deliberately does not do

- **No history.** One observation is not a record of one, so the result carries no availability
  percentage, no first-seen date, and no drift events. Those come from the daily multi-vantage
  run that publishes the site.
- **No registry entry.** Every endpoint on the published site carries a record of how and when
  it was verified, and who it may be attributed to. A check has no such record to make, so it
  names the host you gave it and nothing else.
- **No publication.** Nothing is written to `data/`, no page is rendered, and no result reaches
  the site or the dataset.
