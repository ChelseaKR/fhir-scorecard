# fhir-scorecard

[![CI](https://github.com/ChelseaKR/fhir-scorecard/actions/workflows/verify.yml/badge.svg)](https://github.com/ChelseaKR/fhir-scorecard/actions/workflows/verify.yml)
[![PyPI](https://img.shields.io/pypi/v/fhir-scorecard.svg)](https://pypi.org/project/fhir-scorecard/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/ChelseaKR/fhir-scorecard/badge)](https://scorecard.dev/viewer/?uri=github.com/ChelseaKR/fhir-scorecard)

**A plain-language operational scorecard for publicly observable FHIR
(Fast Healthcare Interoperability Resources) endpoints.**

**Live site: [chelseakr.github.io/fhir-scorecard](https://chelseakr.github.io/fhir-scorecard/)** - every endpoint in the registry
rescored daily, each grade with the findings and spec citations behind it, plus the machine-readable
[dataset](https://chelseakr.github.io/fhir-scorecard/dataset.csv), [API](https://chelseakr.github.io/fhir-scorecard/api/),
[50-state + DC coverage map](https://chelseakr.github.io/fhir-scorecard/map/),
[platform concentration report](https://chelseakr.github.io/fhir-scorecard/platforms/),
[IG readiness matrix](https://chelseakr.github.io/fhir-scorecard/ig-readiness/),
[pre- vs. post–CMS-0057-F baseline delta tracker](https://chelseakr.github.io/fhir-scorecard/baseline-delta/),
and [side-by-side endpoint comparison](https://chelseakr.github.io/fhir-scorecard/compare/).
Published by `.github/workflows/pages.yml`; `tools/verify_live_site.py` fails if what is
served stops matching what this checkout builds, unless no publish has run since the change,
which it reports as pending rather than as a fault.

> **Jump to:** [Architecture](#architecture-and-operational-scale) · [Field findings](#field-findings) · [Install](#install) · [Quick start & CI](#quick-start) · [Methodology](#what-it-grades) · [MCP & Data API](#use-the-data) · [Status](#status)

CMS interoperability rules require regulated payers to stand up FHIR R4 APIs (Patient Access,
Provider Directory, and, under CMS-0057-F, more to come). Whether those endpoints are *actually
reachable, honestly documented, and interop-ready* is publicly observable today, and nobody grades
it in language a non-engineer can act on. This project does for FHIR endpoints what transit
data-quality tooling did for GTFS feeds: fetch what is public, run deterministic checks, and
publish a letter grade with a short, prioritized list of findings and spec citations.

```console
$ uvx --from fhir-scorecard fhir-scorecard check https://fhir.example.org/r4 --kind payer --min-grade B
fhir.example.org: grade B (reachability 100, transparency 92, interop 78)
  [pass] R1  /metadata answered HTTP 200 over HTTPS (184 ms)        [hl7.org/fhir/R4/http.html]
  [pass] T1  CapabilityStatement declares FHIR 4.0.1 and 18 resources [hl7.org/fhir/R4/capabilitystatement.html]
  [miss] I2  /.well-known/smart-configuration returned HTTP 404      [hl7.org/fhir/smart-app-launch/conformance.html]
  [diag] PKCE S256: not retrieved · CORS: * · HSTS: max-age=31536000
```

## Architecture and operational scale

```mermaid
flowchart LR
    M["3-Vantage GitHub Runner Matrix + Off-Network Probes"] --> R["Consensus & Split Reconciler (vantage.py)"]
    R --> G["Deterministic Spec-Cited Grader, IG Readiness & CORS/OAuth Diagnostics"]
    G --> H["capability-history Drift, Availability & Grade Ledger Branch"]
    G --> S["Static Public Observatory and Citable CSV / JSON API"]
    S --> P["Read-Only MCP Server (stdio JSON-RPC 2.0)"]
```

| Operational boundary | Enforced invariant |
|---|---|
| **Registry scale** | `150` enabled endpoints across `5` categories (`55` Payer Patient Access APIs, `53` Payer Provider Directory APIs, `27` Provider APIs, `8` EHR vendor APIs, `7` reference servers) and `52` curated cohorts covering all `50` US states, the District of Columbia, and national Medicare Advantage (`91.68%` of US Part 422 MA enrollment) |
| **Discovery requests** | `2` unauthenticated GET discovery paths per endpoint (`[base]/metadata` and `[base]/.well-known/smart-configuration`); redirect-guarded ceiling of `8` GETs/run and `24`/day across `3` probing vantages (`0` probes during publish) |
| **Zero PHI / zero auth** | Zero patient data, zero authentication headers or cookies, HTTPS enforced on every hop, and fail-closed redirect confinement (`DiscoveryRedirectHandler`) |
| **IG & discovery diagnostics** | Ungraded detection across `CapabilityStatement`, SMART discovery, and HTTP headers for Da Vinci Drug Formulary, Da Vinci PAS / PDex / CRD / DTR, CARIN Blue Button, FHIR Bulk Data (`$export` and SMART `system/` Backend Services), browser-launch CORS headers, cross-document OAuth URI consistency, PKCE (`S256`), FHIR R4 `ResourceType` hygiene, and HSTS (`Strict-Transport-Security`) |
| **Publishing gates** | `12` mechanical accessibility checks (`7` WCAG 2.2 Level A + `5` project rules), `2` transfer-weight budgets (`65,536` B per page, `655,360` B shared assets), site-contract and cross-surface grade audits, 95% Wilson score intervals with small-cell suppression, and `95%` branch-coverage floor |

## Field findings

Every figure below is computed directly from committed artifacts in this repository (`data/registry.json`, `data/cohorts/`, `data/frames/`, `data/history.json`, and `tests/fixtures/`) and gated by `tests/test_field_findings.py`, `tests/test_national_census_findings.py`, and `tests/test_fifty_state_census_findings.py` so no count or claim can drift silently.

![50-State + DC Public Payer FHIR Discovery Census](docs/assets/us-51-jurisdiction-fhir-map-2026.svg)

![PY2026 Federal Marketplace Public FHIR Endpoint Census](docs/assets/national-marketplace-census-2026.svg)

- **Registry and national frame coverage (`data/registry.json`, `data/cohorts/`, `data/frames/`):** `150` enabled endpoints (`55` `payer`, `53` `payer_provider_directory`, `27` `provider`, `8` `ehr`, `7` `reference`), of which `126` were verified from a retrieved live `CapabilityStatement` (`live_capability`) and `24` are listed from the organization's own published materials where the base URL did not answer (`publisher_documented`). Across the `176` state-issuer organizations in the PY2026 HealthCare.gov individual-market frame (`30` FFE states), `30` marketplace cohorts have reviewed `176` organizations (`94` verified live — `53.4%`, 95% Wilson score interval `46.0%` to `60.6%`; `9` documented unreachable; `73` publishing no public base URL to an unregistered visitor) and `0` remain explicitly marked not yet reviewed (see the [national census findings brief](docs/findings/2026-12-31-national-marketplace-fhir-census.md) and [`/coverage/`](https://chelseakr.github.io/fhir-scorecard/coverage/)). Across the `131` state-issuer organizations in the PY2026 State-Based Exchange individual-market frame (`20` non-California SBE jurisdictions), `20` SBE cohorts have reviewed `131` organizations (`63` verified live — `48.1%`, 95% Wilson score interval `39.7%` to `56.6%`; `8` documented unreachable; `60` publishing no public base URL) and `0` are not yet reviewed ([`/sbe-coverage/`](https://chelseakr.github.io/fhir-scorecard/sbe-coverage/)). Across the `32` national Medicare Advantage parent organizations enrolling at least `100,000` Part 422 beneficiaries in CMS's December 2026 Monthly Enrollment by Contract PUF (`33,042,927` of `36,043,400` US MA enrollees, `91.68%`), `19` publish a live-verified public FHIR endpoint covering `29,342,136` enrollees (`81.41%` of all US MA enrollment), `2` are documented unreachable, and `11` publish no unauthenticated production base URL ([`/medicare-advantage/`](https://chelseakr.github.io/fhir-scorecard/medicare-advantage/) and the [unified 50-state + DC + Medicare Advantage brief](docs/findings/2026-12-31-fifty-state-plus-dc-fhir-census.md)). Together with California's `27`-organization payer cohort, curated rosters cover all `50` US states, the District of Columbia, and national Medicare Advantage (`52` cohorts, `334` state-program roster organizations plus `32` national Medicare Advantage parent organizations).
- **Seed availability and capability-drift history (`data/history.json`, observations `2026-08-05` to `2026-08-07`):** Across the `2026-08-05` to `2026-08-07` seed window covering `19` endpoints and `38` recorded checks (`38` of `38` answering `/metadata`), `2` surfaces recorded `3` forward software-version drift events (`cms-blue-button-2` moving `2.259.0 -> 2.260.0` on `2026-08-07`; `medplum` advancing `5.1.27-042f741 -> 5.1.28-9e40e9c -> 5.1.28-cc10540` across `2026-08-05` and `2026-08-07`). In those `2026-08-07` fingerprints, `5` of `19` surfaces declare `0` `rest.resource.supportedProfile` canonicals and `8` of `19` omit `software.name` or `software.version`.
- **Dated production discovery captures (`tests/fixtures/`, captured `2026-08-14` and `2026-09-12`; dated fixture snapshots, not live claims about today):**
  - `oracle-health-open` (captured `2026-08-14`): answers `/metadata` with a `42`-resource R4 `CapabilityStatement` (`48` `supportedProfile` canonicals, `1` `instantiates` canonical, `6` operations) while returning HTTP `404` on `/.well-known/smart-configuration` and omitting OAuth security declarations (`declares_oauth_security: false`).
  - `cms-blue-button-2` (captured `2026-08-14`): serves a deliberately narrow `3`-resource surface (`Coverage`, `ExplanationOfBenefit`, `Patient`, `3/3` documenting interactions) that places `3` base FHIR `StructureDefinition` canonicals in singular `rest.resource.profile` (`0` in `rest.resource.supportedProfile`) while referencing CARIN Blue Button (`C4BB-Coverage`) only inside `_profile` search-parameter prose documentation.
  - `inferno-reference` (captured `2026-08-14`): declares US Core and FHIR Bulk Data (`hl7.fhir.uv.bulkdata`) in both `instantiates` and `implementationGuide` across `26` resources, exposes server-level `$export`, and advertises SMART Backend Services (`private_key_jwt`, `client_credentials`, `client-confidential-asymmetric`, and `system/` scopes).
  - `aspirus-patient-access` and `bcbs-arizona-patient-access` (captured `2026-09-12` across `3` GitHub-hosted runner vantages): capture unauthenticated discovery refusals (`failure_kind: tls` with no HTTP response vs `failure_kind: forbidden` HTTP `403`), demonstrating why unreached endpoints publish as `not observed` with their condition rather than `F`.

## Install

[`fhir-scorecard`](https://pypi.org/project/fhir-scorecard/) 0.3.0 is on PyPI, and the MCP
Registry lists `io.github.ChelseaKR/fhir-scorecard` 0.3.0 with that package. Run the command-line
tool without cloning anything:

```bash
uvx --from fhir-scorecard fhir-scorecard --help
pip install fhir-scorecard
```

To serve a built site's dataset to an assistant over MCP, run `uvx fhir-scorecard mcp --site site`
(see the MCP paragraph under [Use the data](#use-the-data)). The checkout below is for contributors
and for running code on `main` that is not released yet.

## Quick start

```bash
make sync                         # uv sync --locked: exactly the toolchain uv.lock pins
make verify                       # lock check, lint, format, strict typecheck, tests + coverage floor, audit
.venv/bin/fhir-scorecard grade --registry data/registry.json --out site/
```

Offline mode (no network) grades the discovery documents captured under `tests/fixtures/`, which
are real `/metadata` and SMART documents with a capture date on them, not hand-written examples:

```bash
.venv/bin/fhir-scorecard grade --offline \
  --fixtures tests/fixtures --registry tests/fixtures/registry.json --out .cache/offline-site
```

An offline run writes its availability history to `.cache/` unless you name a path, and refuses
to write into a history file a live run wrote. Fixture observations in the real availability
record would report a day nobody measured. See `tests/fixtures/README.md` for what each capture
covers and how to refresh one.

Check a single endpoint without the registry, the history, or the site. Nothing is published and
nothing under `data/` is written or read:

```bash
.venv/bin/fhir-scorecard check https://fhir.example.org/r4 --kind payer --min-grade B
```

With a `--min-grade` the command exits 1 when the measured grade is below it, which makes it a
build gate for the operator of the endpoint being checked. Without one it reports what it saw
and exits 0, because a finding about a published document is data, not a failure of the program
that read it. An endpoint no vantage reached is reported as `not observed`, never as `F`; with a
threshold set that fails the gate, on the stated ground that the threshold could not be
evaluated. The same command is packaged as a composite GitHub Action in `action.yml` —
see [docs/ci-action.md](docs/ci-action.md).

An operator with several endpoints — a payer with Patient Access, a provider directory and a
sandbox — can check them in one run by pointing `check` at their own list:

```bash
.venv/bin/fhir-scorecard check --registry operator.json \
  --junit fhir-junit.xml --sarif fhir.sarif --min-grade B
```

The file is the same shape as `data/registry.json` minus the verification blocks. An operator
checking endpoints they already run publishes no attribution, so there is no verification claim
to record, and a `verification` block is refused rather than ignored. Each entry may carry its
own `min_grade`, which overrides the run-wide one, so a sandbox and a production API can sit in
one file and be held to different bars:

```json
{
  "endpoints": [
    {"id": "patient-access", "name": "Patient Access", "kind": "payer",
     "base_url": "https://fhir.example.org/r4", "min_grade": "B"},
    {"id": "sandbox", "name": "Sandbox", "kind": "payer",
     "base_url": "https://sandbox.example.org/r4"}
  ]
}
```

`--junit` writes a testsuite per kind and a testcase per endpoint and dimension; `--sarif`
writes SARIF 2.1.0 with one result per finding, each carrying the specification passage it
cites. Neither carries a timestamp, so two runs over the same documents produce the same bytes
and a diff between yesterday's artifact and today's is a change in the endpoints.

**An endpoint this run did not reach is reported as not measured, never as a failure.** Its
testcases are `skipped` naming the vantage, its SARIF results are `note` with a severity of
`not observed`, and the run's summary counts it separately from the endpoints that were graded,
so a run that reached nothing cannot summarize as a clean one. The exit code still answers only
the thresholds you set, exactly as the single-endpoint check does: an unreachable endpoint is a
fact about the network path between your runner and it as much as about the endpoint, and a
build that goes red for that is blaming the endpoint for the runner. To make an unreached
registry fail on purpose, pass `--min-grade F` — a threshold cannot be evaluated without a
grade, so it fails.

## What it observes, and what it never touches

Everything graded here is **public, unauthenticated surface**:

- `[base]/metadata` , the FHIR CapabilityStatement every server must expose
- `[base]/.well-known/smart-configuration` , SMART on FHIR discovery

This project **never accesses patient data, never authenticates, and never probes beyond the
public discovery surface**. Two documents per endpoint per probing run, an identifying
User-Agent with a contact address, HTTPS only, and conservative timeouts. HTTPS and the two-path
scope hold on every hop: a redirect is followed only when it still names one of those two paths
over HTTPS, on any host, because a stock `urllib` opener would happily have taken `/metadata` to
a patient search or onto a plaintext connection. That is a tested property, not a claim:
`tests/test_probe_contract.py` runs the real fetcher against a loopback server and fails if the
second request is ever made. The site is rebuilt on a schedule and on demand, never on a commit,
so a scheduled day normally costs an endpoint six requests: two documents from each of three
probing runs, and none from the run that publishes. Following a redirect costs another GET, so
the published ceiling is four requests per document, eight per endpoint per run, and 24 per
endpoint per scheduled day.

## Where it measures from

Every published grade reconciles probes from more than one vantage (`vantage.py`), on a
deliberately asymmetric rule: **one vantage reaching an endpoint proves it is reachable; one
vantage failing proves nothing.** That rule exists because a live payer endpoint was once
recorded as dead when a middlebox on the probing network intercepted TLS.

What the vantages are, precisely: **three GitHub-hosted runner images** (Ubuntu, macOS, Windows).
They are three hosts on one provider's network, not three independent networks, and nothing this
project publishes calls them that. Three hosts catch a fault local to one host or one TLS trust
store, which is the failure that prompted the mechanism. They cannot catch a source-address rule,
bot filter, geo rule, or rate limit applied to that provider's address space, because such a rule
reaches all three at once. A run where every vantage failed is therefore published as *not
reached from that network on that day*, with the reason, rather than as an endpoint being down.

Each vantage counts once. The publishing run makes no probe of its own and grades the documents
the probing runs retrieved (`--from-probes`); before that it re-probed under a label one artifact
already carried, and every card reported four vantages when three had reported. An off-network
runner can contribute an authenticated, freshness-checked `probes-<vantage>.json` via
`fhir-scorecard probe` and the `external-probes` branch ([docs/independent-vantage.md](docs/independent-vantage.md)),
with whole-network WAF/address-space disagreements surfaced automatically as `network_split`;
whenever a build holds probes from only one provider network, the published wording stays
"one network."

## What it grades

| Dimension | What it asks |
|---|---|
| **Reachability** | Does `/metadata` answer, over HTTPS, with HTTP 2xx, in reasonable time? Whether what came back is a CapabilityStatement is a separate question, asked under transparency |
| **Capability transparency** | Does the CapabilityStatement say what the server runs (FHIR version, software, resources, interactions), or is it boilerplate? |
| **Interop readiness** | Are US Core / CARIN / Da Vinci canonicals declared in any of the five conformance elements R4 defines (`rest.resource.supportedProfile`, `rest.resource.profile`, `instantiates`, `imports`, `meta.profile`)? Is SMART discovery present? Is OAuth security declared? |

Grades are deterministic. Every finding carries a citation to the FHIR R4 or SMART App Launch
spec, and every finding describes a document this project actually retrieved.

An endpoint no vantage could reach is published as **not observed**, with the reason and the
vantages that tried, and is not graded: its content dimensions carry no score, and the checks
that read a CapabilityStatement do not run. It never drops out of the dataset, and it never
acquires findings about what its publisher did not publish. `F` means the opposite and only the
opposite: the endpoint answered, and what it declares falls short across the checks. The two used
to share a letter, and the site rendered both with one sentence about a network.

Between them sits a third case that real servers produce often: `/metadata` answers with HTTP 200
and the body is not a CapabilityStatement — an `OperationOutcome`, a sign-in page from an
authenticating gateway, a search `Bundle`. That endpoint is reachable and it is graded, because
answering that path with that document is a fact about it. But the checks that read *fields inside*
a CapabilityStatement have nothing to read, so they report the parse failure once (`T0`, `I0`) and
carry the weight they always carried, rather than reporting the parser's empty defaults as things
the publisher declined to declare. Same score, no invented claim.

## How this relates to Inferno and Lantern

- **Inferno** (ONC) is a conformance *test kit* run against a server you control, primarily for
  certification. This project runs no test suites and asserts no certification status; it grades
  the public operational surface of endpoints in the wild.
- **Lantern** (ONC) monitors FHIR endpoints of *certified EHRs* on the provider side. This
  project's target registry is the payer side, which has no equivalent public monitor.

Complementary, not competing. If you need conformance testing, use Inferno.

## Registry honesty

`data/registry.json` ships with a small set of **live-verified public reference servers** so the
tool is runnable out of the box. Payer endpoints are added only after live verification (fetch the
CapabilityStatement, confirm the publisher matches the claimed organization, record the method and
date in the entry). Unverified entries are never shipped. See `CONTRIBUTING.md`.

Attribution follows the publisher's own words and never a URL path segment. Where a vendor runs a
multi-tenant payer platform the conformance document often names the vendor, or nobody at all, and
attribution then rests on the **plan** publishing the base URL on its own site, which the entry's
verification record says outright. Where only a vendor or a path segment connects a server to a
plan, the endpoint is excluded instead.

An entry records **on what basis** it is listed and **when it was last checked**, as two separate
facts a machine can read:

- `verification.basis` is `live_capability` when a conformance document was retrieved, or
  `publisher_documented` when the organization publishes this base URL in its own materials and the
  document was not retrievable on that date. The second requires the `source` that printed the URL
  and what the probe `observed`, and such an endpoint publishes as `not observed` rather than `F`.
  It is listed on purpose: **an unreachable endpoint is a finding, not a reason to drop it**, and a
  registry pruned of its failures hides exactly what this project exists to detect.
- `verification.reverified` is a later dated re-check, never an overwrite of the curation date. An
  entry with no re-check block has not been re-checked, and its page says so in words. A stale date
  must not be able to read as a fresh one.

Re-checking used to be entirely manual. `fhir-scorecard reverify` does the retrieval and leaves
the judgment where it belongs:

```console
# Re-check every entry nobody has looked at in 90 days. Writes a proposal, edits nothing.
fhir-scorecard reverify --older-than 90d --out reverify-2026-09-06.json

# Read it, set "accepted": true on the rows whose attribution you have confirmed, then:
fhir-scorecard reverify --apply reverify-2026-09-06.json
```

Three properties hold it to the rule above:

- An entry whose document was **not observed** gets a row saying so and **no proposed block at
  all**, so there is nothing `--apply` could write. Marking such a row accepted is refused with
  the reason, rather than skipped quietly; a skipped row reports success for a date that was
  never earned.
- Outcomes are `match`, `unconfirmed` and `not_observed`. There is deliberately no "mismatch":
  a vendor-hosted platform that does not repeat the plan's name is the ordinary case, not
  evidence against the entry, and the verb has no standing to say otherwise.
- `--apply` with nothing accepted writes no byte, and `--apply` reaches no network. Producing a
  proposal and applying one are separate runs because the decision between them is a person's.

### Reading an inbound claim

The add-endpoint issue form collects exactly what an entry needs. `fhir-scorecard claim` reads
one submission, retrieves the same two discovery documents every other verb retrieves, and
writes a proposal plus the text of a comment. It edits no registry and opens no pull request.

```console
# The rendered issue body in a file; the registry is opened read-only, to refuse a duplicate.
fhir-scorecard claim issue-body.md --out claim-2026-09-07.json --comment-out comment.md
```

The submitted base URL is the one URL in this project that an unauthenticated stranger chooses,
so the boundary runs before anything is requested: the scheme must be `https`, the URL must
carry no credentials and must not already be a discovery path, and **every address the host
resolves to must be public** — one loopback, private, link-local or reserved address disqualifies
the host even when others are public, and a name that will not resolve is refused rather than
attempted. The tests drive the whole verb with a fetcher that fails the run if it is called at
all, so "nothing was requested" is asserted rather than assumed.

Two limits are deliberate and are stated in the output rather than worked around:

- **The submitted documentation page is not retrieved.** It is the evidence that the publisher is
  who the claim says, and reading it would mean requesting a page that is not one of the two
  discovery documents — a different activity from the one this README describes, and an open
  decision recorded on [#118](https://github.com/ChelseaKR/fhir-scorecard/issues/118). Until it
  is settled the URL is carried through unchecked and published as *not retrieved*, in those
  words, and no proposed `verification` block rests on it. The scope sentence above therefore
  still holds exactly as written.
- **A claim whose CapabilityStatement was not retrieved proposes nothing at all.** The other
  basis, `publisher_documented`, is defined by that documentation page, so an unretrievable claim
  cannot honestly reach either basis. It gets a comment naming what happened and no entry.

A document that does not repeat the submitted organization's name is `attribution_review`, not a
rejection and never a "mismatch" — the same vocabulary and the same comparison `reverify` uses.
Where an accepted claim belongs, `data/registry.json` or `data/CANDIDATES.md`, is the maintainer's
open call; the proposal takes no side on it.

## Cohorts and the sampling frame

A cohort is a named view over the registry whose membership comes from a **public roster** rather
than from whatever was easy to find, which is what lets a hit rate mean anything: the denominator is
fixed before any probing starts. Every member either points at registry endpoints or carries an
exclusion with a reason, a review record, a date, and a source, so the plans that publish nothing
discoverable are part of the published result rather than an absence in it.

The rule that decides which organizations get looked for at all is written down in
[docs/SAMPLING-FRAME.md](docs/SAMPLING-FRAME.md), including what was considered and rejected as a
roster - among them the guessed-hostname method that produced 0 verified endpoints out of 18
probes and a hit rate that meant nothing.

The first is the **California payer cohort** at `/california/`: the Medi-Cal managed care plans DHCS
lists plus the Covered California qualified health plan issuers, deduplicated to 27 organizations.
Eight publish a base URL this project verified from their own documentation, on the dates in
`data/registry.json`; how many of those endpoints answered on any given day is a separate number,
measured by the run that generated the page and printed beside the curated one. For the
Medi-Cal managed care plans, those APIs are required to exist by the federal CMS
Interoperability and Patient Access rule (CMS-9115-F), through its Medicaid managed care prong,
which is the only obligation this project claims about them. The four members that are on the
Covered California list alone are not obliged by that membership, because the rule's
qualified-health-plan prong reaches the federally-facilitated exchanges (more on that below);
each member's `obligation_basis` in the cohort file says which case it is. The rule does not require a plan to print its base URL where an unregistered
visitor can read it; California's Data Exchange Framework runs through the DSA and QHIOs and
requires none of these surfaces; and CMS-0057-F's additional APIs are not in force until 2027 and
are not graded.

The second is the **Texas marketplace issuer cohort** at `/texas-marketplace/`, and it exists
because California's exchange is state-based. CMS-9115-F's qualified-health-plan prong
(45 CFR 156.221) reaches issuers on the *federally-facilitated* exchanges, so this cohort takes that
prong from the regulator's own file: every issuer selling an individual-market QHP on HealthCare.gov
in Texas for 2026, as enumerated by CMS/CCIIO's QHP Landscape PY2026 Individual Medical dataset -
13,013 plan-county rows, 18 HIOS issuer IDs, **15 issuer organizations**, frozen before any URL was
probed. Six publish a base URL this project could verify from their own documentation. Three of the
fifteen publish a Patient Access base URL and one of the three answers a stranger; six publish a
Provider Directory base URL and four of the six answer.

One attribution this cohort should not make, and used to: the unauthenticated-provider-directory
duty is not this prong's. 45 CFR 156.221 is a Patient Access API section and says nothing about a
provider directory; the API that must answer *without* authentication is
[42 CFR 422.120](https://www.law.cornell.edu/cfr/text/42/422.120), which reaches Medicare
Advantage organizations, with parallel provisions for Medicaid and CHIP. Several of these issuers
run MA plans too, so a directory endpoint one of them publishes may well exist for that reason.
This project measures the public surface either way and does not decide which obligation, if any,
a given endpoint answers to.

The third is the **Florida marketplace issuer cohort** at `/florida-marketplace/`: the same federal
prong in the largest HealthCare.gov state. From the same CMS file - 7,569 plan-county rows, 16 HIOS
issuer IDs, **15 issuer organizations**, frozen before any URL was probed, with the per-issuer
roster committed beside the cohort as `florida-marketplace.roster.csv`. Nine of the fifteen publish
a base URL this project could verify from the organization's own documentation, which inverts the
Texas result, and the smallest issuers are among the cleanest publishers: a brand-new one-county
plan prints its base URLs in the open while three national names publish nothing a stranger can
reach. The frame behind the thirty marketplace cohorts is national - 176 state-issuer organizations
across 30 federally-facilitated-exchange states, committed under `data/frames/` - of which those
cohorts have reviewed 176; the other 0 are *not yet reviewed*, a statement about this
project's progress that is never rendered as "publishes nothing"
(see [docs/SAMPLING-FRAME.md](docs/SAMPLING-FRAME.md)). Beside it, the remaining twenty US
jurisdictions operating State-Based Exchanges (`data/frames/sbe-qhp-puf-py2026-individual-medical.csv`,
131 state-issuer organizations across 20 jurisdictions) are curated in twenty `/<state>-sbe/`
cohorts (with `0` not yet reviewed) and tracked separately at `/sbe-coverage/`, because 45 CFR
156.221 reaches only the federally-facilitated exchanges.

## Findings

`docs/findings/` holds dated write-ups of what pointing this tool at real endpoints produced,
with the evidence beside each one and every published figure recomputed from that evidence by
`tests/test_findings_evidence.py`, `tests/test_national_census_findings.py`, and
`tests/test_fifty_state_census_findings.py` rather than typed.

- [Public payer FHIR endpoint discovery across all 50 US states, the District of Columbia, and national Medicare Advantage](docs/findings/2026-12-31-fifty-state-plus-dc-fhir-census.md)
  (unified census and pre–CMS-0057-F baseline completed 2026-12-31): covers all 51 US
  jurisdictions across three statistically separate state/exchange frames (`176` FFE + `131` SBE +
  `27` California) alongside all `32` Medicare Advantage parent organizations enrolling `>= 100k`
  Part 422 beneficiaries (`91.68%` of US MA enrollment, where `81.41%` of all US MA enrollees sit
  under a live-verified publisher), two-axis platform concentration (`/platforms/`), and the
  `2026-12-31` pre–CMS-0057-F baseline.
- [What 176 HealthCare.gov issuers across all 30 federal-marketplace states publish about their FHIR endpoints](docs/findings/2026-12-31-national-marketplace-fhir-census.md)
  (national census completed 2026-12-31): all 30 states and 176 state-issuer organizations on
  CMS's PY2026 HealthCare.gov frame reviewed (`0` not yet reviewed). 94 (`53.4%`, 95% Wilson
  interval `46.0%` to `60.6%`) publish a live-verified FHIR base URL, 9 publish a base URL that
  did not answer, and 73 publish no base URL readable without registration — with Provider
  Directory surfaces carrying 54 of the 94 verified rows by themselves.
- [What 27 California health plans publish about their FHIR endpoints](docs/findings/2026-08-15-california-payer-cohort.md)
  (curation review of 2026-08-07): 8 of 27 organizations on a public roster publish a base URL
  this project could verify. The other 19 are split four ways rather than counted as one
  number, because a plan publishing nothing and a plan publishing a URL that returns 404 are
  different results.
- [One URL, three brands](docs/findings/2026-08-15-anthem-multi-tenant-attribution.md): three
  consecutive requests to one payer's documented base URL returned CapabilityStatements naming
  three different brands, and what that means for anyone building a payer endpoint registry.
  Re-checked 2026-08-19: that URL now answers 401, so the rotation is no longer observable from
  outside, while the shared Provider Directory address in the same document still answers and is
  stable. The re-check is a dated section on the write-up, not an edit to what was seen on 08-07.

None of the three is a compliance determination, and all three say so.

## The site

Every endpoint, organization, category, and cohort gets its own indexable page with a canonical URL,
description, and structured data, plus a sitemap and a methodology page that every finding links
into. Each endpoint also gets a **single-endpoint report** at `/endpoint/<id>/report/`, linked from
the endpoint page: what this project observed, what it did not observe and which of the two kinds of
nothing that was, every reporting vantage's own result, and what a publisher would change to score
better, ranked by the points each change would recover. It is free, unauthenticated, indexable, and
built to print; nothing about it is behind a sign-in and no action is ever listed for a check that
did not run. Every endpoint's observation record is browsable at `/history/`: an index saying what window
the record covers and how many endpoints are still below the reporting floor, and one page per
endpoint listing every observation with its date and whether the endpoint answered. An endpoint
with no observations says so; it does not render a zero. No rate is published below fourteen
observations, on the same ground the grades use: a percentage off two data points is noise
dressed as a metric.

`/over-time/` reports what changed across the record, one section per calendar month, computed
on every publish from the observation record and stored nowhere. It says who was observed, who
answered every check, and what changed in what they declare. `history.json` retains availability
and a capability fingerprint and has never retained a grade, so deriving a grade from it would
invent a measurement nobody took; when the separate `grade-history.json` ledger
([ADR 0008](docs/adr/0008-grade-history.md)) holds recorded runs across two dates, `/over-time/`
reports those recorded letter movements in a dedicated section without touching `history.json`.

`/coverage/` answers the question the frame was built for: how much of the federal marketplace
has a publicly checkable FHIR endpoint at all. Every one of the 176 state-issuer organizations
lands in exactly one of four populations, and no two of them are ever added together: publishes
a base URL a conformance document was retrieved from (94), publishes one that did not answer
(9), was reviewed and publishes none a stranger can read (73), and not yet reviewed (0). The
fourth is a fact about this project's progress, never about an issuer, and `publishing_rate`
raises rather than compute a rate over a set that contains one. Published shares carry a 95%
Wilson score confidence interval with a 20-organization small-cell suppression floor
([ADR 0010](docs/adr/0010-statistical-intervals-and-small-cell-suppression.md)), also exported at
`api/coverage.json`. `/sbe-coverage/` (`api/sbe-coverage.json`) applies the identical
four-population classification across the 20 non-California State-Based Exchange jurisdictions
(131 state-issuer organizations: 63 verified, 8 documented-unreachable, 60 with no public base
URL found, and 0 not yet reviewed), kept separate from `/coverage/` so the federal-exchange prong
and state-based exchanges are never silently pooled, while `/map/` renders a zero-JS clickable
tile map across all 50 states and DC and `/platforms/` (`api/platforms.json`) reports two-axis
registrable-domain and declared-software concentration.

`/availability/` orders the endpoints that have enough recorded observations to state a share,
within each kind and never across one, and names the endpoints that do not with their counts
and how many more observations each needs. On the live record on 2026-08-27 that is 30
endpoints ordered and 15 named. A position orders one measurement - whether a public address
answered a request for its `/metadata` document, from three hosts on one provider's network,
over the recorded window - and the page says so where the numbers are. It is not a
service-level measurement and not a statement about an organization.

`/cms-0057-f/` is a readiness report for payers and API vendors, built on every publish from
observations the run already holds. For each payer-side endpoint it prints what the two public
files declare about SMART Backend Services and Bulk Data (the app-to-server block on the endpoint
page), counted per question in five states that are never merged: declared, not listed, absent,
could not be read, not retrieved. It also groups the endpoints by the software name their
CapabilityStatement declares. It is not a grade and not a compliance determination, it changes no
grade, and it does not grade the APIs CMS-0057-F adds, which are not in force yet. Every sentence
it says about the regulation is a closed list in `src/fhir_scorecard/readiness.py`, each with the
words in this repository that support it. The statements about what the rule adds and when were
read against the Federal Register text (document 2024-00895) on 2026-10-22 and are marked so;
the rule text itself is not retained here
([ADR 0009](docs/adr/0009-readiness-report-regulatory-statements.md)).

Each record also carries the endpoint's declaration timeline: every recorded change to what its
CapabilityStatement says about itself, dated and in order, with the declarations it has *gone
back to* listed separately and counted rather than repeated. One hostname in front of two
backends produces a return every time a probe lands on the other one, and listing those as
releases would bury the releases that are real.

Any of that can be subscribed to rather than visited. `/feed.xml` carries every event the
record holds across every endpoint, `/endpoint/<id>/feed.xml` carries one endpoint's, and
`/<cohort>/feed.xml` carries a cohort's, as Atom 1.0 files rebuilt from the same
`history.json` the pages are built from. No accounts, no email, no service. Four kinds of
entry, never merged: an endpoint entering the record, a declaration change, a *return* to a
declaration already on record marked as a return, and a move between answered and did not
answer. Every entry carries the date the record holds and never the build's, and its id is a
function of `(endpoint_id, kind, date, digest)` rather than of the address the site is served
from, so a rebuild republishes nothing and a hosting change republishes nothing. Every feed
states how many events it carries out of how many the record holds and over what window: the
site feed is capped at the newest 100 and says so, because a truncated dataset published as a
complete one is the defect this project is organized against. An endpoint with no recorded
event gets a feed with zero entries and a sentence saying which of the two reasons applies,
not a 404. Two things a feed will not say: it reports no grade, because the record retains
none; and an availability entry names no vantage, because an observation in the record is a
date and a reconciled answer and the vantages behind it were never retained.

Each endpoint is also published as what its CapabilityStatement *declares*, not only as a
grade. `/endpoint/<id>/capabilities/` lists every declared resource with its interactions,
search parameters, operations and declared profiles, and `api/capabilities/<id>.json` carries
the same declaration as flat rows, documented by `capabilities.schema.json`. It answers "does
this payer support `Coverage` search by `patient`?" from a document this project already
retrieves, and the page says where the table is that a declaration is not a test: nothing
listed was requested or exercised, and none of it is graded. Four states are kept apart: no
document was retrieved on this run, a document arrived and could not be read, a
CapabilityStatement declares nothing, and one declares something. The first two publish
`null` rows and a sentence, never an empty table. Pages are split by resource and never
truncated. Over the 68 documents the live probes retrieved on 2026-09-10, 51 fit on one page
and 17 run to more, 86 pages in all, the largest 49,692 bytes against the 65,536-byte budget.
A resource too large for a page by itself is written with counts, and every name stays in the
data. The declarations are not in the dated snapshot, because `snapshot` copies `api/endpoint`
and these live in `api/capabilities`. What a signed dated release carries is the maintainer's
decision.

Each cohort page also links a census of what its listed endpoints declare, one page per
category: how many of the endpoints with a readable declaration name each resource, and each
interaction on it. The counts are out of that number and never percentages, because a
category in one state can have a single readable declaration. Endpoints whose document was
not read on the run are named beside the count and never folded into it. An endpoint nobody
read has not declared an absence of `Patient`. Two plans that publish through one server
count as one endpoint, and an interaction code outside R4's nine is listed with its count
rather than dropped.

Each endpoint page also says what its two documents declare about **app-to-server** access,
the fields SMART Backend Services and Bulk Data run on. It asks whether the token endpoint
accepts `private_key_jwt`, whether the `client_credentials` grant, the
`client-confidential-asymmetric` capability and any `system/` scope are declared, and whether
the CapabilityStatement declares an `export` operation or instantiates the Bulk Data Access
guide. None of it is graded. Five answers are kept apart: declared; not listed; not
declared because the field is absent; unreadable; and not retrieved. The field-absent answer
matters most, because `token_endpoint_auth_methods_supported` is OPTIONAL, so its absence is
not a refusal. Beside it, each endpoint page and `api/endpoint/<id>.json` also carry
`discovery_diagnostics` — five zero-extra-request checks over the already-fetched responses for
browser-launch `Access-Control-Allow-Origin` headers on `/metadata` and SMART discovery,
agreement with `CapabilityStatement.rest.security.cors`, HTTPS/host hygiene on declared OAuth
URIs, and cross-document authorization/token URI consistency between `/metadata` and
`/.well-known/smart-configuration`, all ungraded and cited to retained corpus passages. The same
blocks appear in `check`'s terminal report and result JSON; the published `scorecards.json` does
not change shape.

What the site promises about itself is checked rather than asserted. `fhir-scorecard
audit-site site/` reads a built directory and reports every page the sitemap omits, every
sitemap entry no file answers, every missing or misaddressed canonical, every structured-data
block that does not parse or omits a field this site promises, every sitemap `lastmod` that
is not a real date or lies in the future, every internal link pointing at
a path the build never wrote, every page no path of internal links reaches, and every way a
feed breaks its own contract - listed in the sitemap (which lists pages only), not readable as
Atom, two entries
sharing an id, an entry linking at a path the build did not write, or a page pointing feed
autodiscovery at something that is not a feed. The same command
also runs twelve mechanical accessibility rules - seven naming the WCAG 2.2 Level A criterion
they implement, five saying plainly that they are this project's own rule and not a criterion -
and two transfer-size budgets. A fourth family checks the published *grades*: that every grade
is one the grader can produce, that no dimension carries a score for a check no vantage was able
to make, that the CSV, the per-endpoint JSON, the API index and `scorecards.json` publish the
same letter for the same endpoint, and that the page a reader opens shows what the data for that
endpoint says. It decides nothing about whether a grade is *right*, which is the grader's
business; it decides that what was published is a shape the grader can produce and that every
surface agrees. The publish workflow runs all four families before
the artifact is uploaded, so a site that fails any of them is not deployed. Its first run against a site carrying an organization page found twelve published,
sitemapped `/org/` pages that nothing on the site linked to.

The pages are styled with the [U.S. Web Design System](https://designsystem.digital.gov/),
vendored at a pinned version and served from the site's own origin rather than a CDN; this is an
independent open-source project, not a government website, and the site's own footer says so on
every page.

**Analytics.** The HTML pages use Google Analytics 4 to count visits
([ADR 0006](docs/adr/0006-google-analytics-4.md)); `/privacy/` on the site says what it records.
The loader in `src/fhir_scorecard/analytics.py` runs only on `chelseakr.github.io`, never in a
local, test or CI build, and loads nothing when the browser sends Global Privacy Control or Do Not
Track or the visitor has used the footer's "Opt out of analytics" control. Google signals and ad
personalization are off, the advertising consent settings are denied everywhere, and analytics
storage is denied by default in the EEA, the UK and Switzerland, where Google still receives
cookieless pings. Page addresses are sent without their query string. The compliance bundle
pages also record three purchase steps (plans shown, checkout followed, purchase returned), each
carrying only a plan and its price, and a hashed order number for the purchase
([ADR 0007](docs/adr/0007-bundle-conversion-events.md)). The data files, feeds, API tree and
badges carry no script. Setting `GA4_MEASUREMENT_ID` to `""` removes GA from every page on the
next publish. See [ROADMAP.md](ROADMAP.md) for what a production public service still needs and,
more importantly, for the constraint that governs it: search traffic scales with registry size,
and registry size is gated on payers publishing base URLs.

## Use the data

| Artifact | What it is |
|---|---|
| `dataset.csv` | One row per endpoint, flat, with a documented schema |
| `api/index.json` counts | `endpoints_listed` is how many endpoints the registry carries and the run graded; `answered_on_this_run` is how many answered a probe during it. Never one standing in for the other |
| `dataset.schema.json` | Column names, types, and meanings |
| `api/index.json` | Every endpoint with links to its detail and its page |
| `api/endpoint/<id>.json` | Full scorecard: dimensions, findings, citations, drift, `network_split`, `app_to_server`, `ig_readiness`, and `discovery_diagnostics` (eight zero-extra-request checks: CORS headers and agreement, OAuth URI hygiene and cross-document agreement, PKCE `S256`, R4 `ResourceType` hygiene, and HSTS), observed and never graded |
| `api/platforms.json` | Two-axis concentration report across payer-side and all listed endpoints: registrable `base_url` domain (`host`) and declared `CapabilityStatement.software.name` (`platform`), keeping documents omitting `software.name` and unretrieved endpoints apart |
| `api/coverage.json`, `api/sbe-coverage.json` | Machine-readable federal-marketplace (`30` HealthCare.gov states, `176` state-issuer rows) and State-Based Exchange (`20` SBE jurisdictions, `131` state-issuer rows) coverage censuses and per-jurisdiction populations, with 95% Wilson score intervals and 20-organization small-cell suppression ([ADR 0010](docs/adr/0010-statistical-intervals-and-small-cell-suppression.md)) |
| `api/history/<id>.json` | Every recorded observation for one endpoint, with its date and whether it answered, plus its declaration timeline and `answered_estimate` (95% Wilson interval at or above the 14-observation floor; `answered_percent` is `null`, never `0`, below it, and `declaration_returns` is never merged into `declaration_changes`) |
| `scorecards.json` | The complete graded payload in one file |
| `feed.xml` | Atom 1.0 feed of every recorded event, newest 100, with the count it carries out of the count the record holds |
| `endpoint/<id>/feed.xml` | The same for one endpoint, uncapped. Also `<cohort>/feed.xml` per cohort. `api/index.json` names every feed this build wrote, and never one it did not |
| `endpoint/<id>/capabilities/` | Every resource the endpoint's CapabilityStatement declares, with its interactions, search parameters, operations and profile count. Split by resource on the largest declarations, never truncated |
| `api/capabilities/<id>.json` | The same declaration as flat rows (`resource`, `interaction`, `search_parameter`, `operation`, `profile`), with the retrieval date and the document's SHA-256. `rows` is `null` where nothing could be read and `[]` only where a CapabilityStatement declares nothing. Documented by `capabilities.schema.json` |
| `api/endpoint/<id>.json` `grade_change`, `api/grade-history/<id>.json` | **Enabled by default on the daily publish** ([ADR 0008](docs/adr/0008-grade-history.md), enabled 2026-12-31 behind the non-destructive kill-switch `GRADE_HISTORY_RECORDING`; setting `GRADE_HISTORY_RECORDING=false` pauses recording while preserving the existing ledger). A run given `--grade-history PATH` keeps an append-only record of the letter each run published and writes these. `grade_change` says whether this run's letter is `first_recorded`, `unchanged`, `changed` (with a direction) or `not_observed_this_run`, and which earlier run it was compared against. A run that observed nothing is skipped when looking back and is never read as a fall. The key is absent, not `null`, on a run that kept no record |
| `badge/<id>.svg` | Embeddable current-grade badge linking back to the endpoint evidence |

A dated copy of the dataset, with a manifest a reader can check with `sha256sum`:

```bash
fhir-scorecard snapshot site/ --out snapshots/2026-08-27 --date 2026-08-27
fhir-scorecard verify-snapshot snapshots/2026-08-27
```

The snapshot holds the machine-readable files and not the pages, because a page is a rendering
that changes when the templates do and the dataset is what somebody would cite. Two builds of
one site produce byte-identical output. `verify-snapshot` fails on a changed byte, a changed
length, a deleted file, a file added after the fact, and a manifest that is missing, unreadable,
or records nothing. Signing and tagging a snapshot as a release is deliberately not automated:
releases here are cut only from an SSH-signed tag verified against `.github/allowed_signers`,
and a path that published an unsigned artifact would skip that control.

What changed between two of those, or between two retrieved documents, is `diff`:

```bash
fhir-scorecard diff yesterday/metadata.json today/metadata.json
fhir-scorecard diff yesterday/scorecards.json today/scorecards.json --format json
```

It reads what it is given, requests nothing, and stores nothing. Each side may be a retrieved
CapabilityStatement, a SMART discovery document, a `scorecards.json`, or a probe artifact; what
they are is decided from their content rather than their filename. A removed interaction reads as
`Coverage search-type: interaction no longer declared`, with the R4 clause beside it, rather than
as a fingerprint that moved. The same inputs always produce the same words.

Three things it will not say. A document that could not be read diffs as unreadable against
anything, with no field-level claims at all, because an unreadable response is not a server
withdrawing what it is still serving. A key absent on both sides is never mentioned. And two
artifacts recorded from different vantages are reported as exactly that, never as a change the
endpoint made, because reconciling vantages is `vantage.reconcile`'s rule and subtraction is not
a substitute for it. The fingerprint half of the comparison is the same function the declaration
timeline records with, so the timeline and the verb cannot disagree.

`--fail-on-regression` exits 1 when the later side no longer has something the earlier side had:
a resource, an interaction, a declared profile, or a check that used to pass. It is opt-in
because it is an operator's policy rather than this tool's judgment, and it is deliberately
narrow. An addition never trips it. Neither does a dimension that stopped publishing a score,
which is reported as not comparable rather than as a fall, because treating a lost measurement as
a fall would score an absence. Nor does a document this run could not read.

A read-only MCP server exposes the same data to an assistant:

```bash
uvx fhir-scorecard mcp --site site
```

`--site` is a directory written by `fhir-scorecard grade`; the dataset is not bundled in the
package. From a checkout, `fhir-scorecard mcp --site site` starts the same server.

It reads only the published dataset files. There is deliberately no tool that probes an endpoint:
a model deciding to fetch arbitrary URLs is a much larger security surface than one reading a
file this project already publishes. It exposes ten strictly read-only tools (`list_endpoints`,
`get_endpoint`, `cited_passages`, `declared_capabilities`, `get_endpoint_history`, `get_coverage`,
`get_platform_concentration`, `get_ig_readiness`, `get_baseline_delta`, and `grading_method`),
closed-whitelist `resources/list` + `resources/read` (`fhir-scorecard://` URIs), and grounded
`prompts/list` + `prompts/get` templates (`endpoint-review`, `cms-0057-f-brief`). Its
`grading_method` tool returns the documented limits, so an assistant can be told what the numbers
do not mean. Its `cited_passages` tool returns, for one endpoint, each finding with the verbatim
passages of the specification page it cites, quoted from the copies retained under
[`corpus/`](corpus/SOURCES.json); no model is called, and an assistant that explains a grade can
quote the specification rather than recall it. Its `declared_capabilities` tool returns one
endpoint's published declaration (#102) exactly as `api/capabilities/<id>.json` serves it,
including the state that says when there was no readable declaration at all.

The one command that does call a model is `narrate`
([ADR 0003](docs/adr/0003-ai-narration-outside-the-graded-path.md)):

```bash
uv sync --all-extras                                     # adds the `ai` extra: the public anthropic SDK
FHIR_AI_PROVIDER=bedrock fhir-scorecard narrate --endpoint cms-blue-button-2 --language es
```

`FHIR_AI_MODEL` overrides the model; each provider's default is one that provider can actually
be asked for, and they are deliberately not the same. The Anthropic API defaults to
`claude-sonnet-5`. Bedrock defaults to `global.anthropic.claude-sonnet-4-6`, because the AWS
account this project's evals run on is not entitled to Sonnet 5 there - `InvokeModel` returns
`AccessDeniedException` while the entitlement API reports the model AUTHORIZED, so entitlement
can only be established by invoking. The recorded runs in `evals/ai/results/` are all on the
Bedrock default.

It explains one published scorecard in plain language. The grade and findings are inputs it
cannot change; every sentence it prints quotes a passage of the cited page that was verified
against the retained copy, and a sentence whose quote does not verify is withheld and counted.
The output is labeled AI-generated, describes what the endpoint published rather than the
organization, and is not on the site. A record that offers no passage a claim could cite (no
graded dimensions, no findings, or findings whose cited page is not retained) is refused before
the model is called: the result is `status: not_narrated` with the reason, `model_called:
false`, and zero tokens, rather than a narration whose every claim was withheld.
`python -m fhir_scorecard.ai.eval` measures the grounding rate; the recorded runs are in
`evals/ai/results/`, and refused records are counted there as `records_not_narrated`, outside
the grounding fractions.

## Status

v0.3.0, the version this tree declares and the one a consumer pins; it is on
[PyPI](https://pypi.org/project/fhir-scorecard/0.3.0/). Changes
merged after a tag are collected under Unreleased in
[CHANGELOG.md](CHANGELOG.md); what a version names is the composite
GitHub Action and the distribution behind it, not the daily site rebuild. One hundred and fifty
endpoints across payers, payer provider directories, large health systems, a federal provider
API, EHR vendor endpoints, and reference servers, in fifty-two curated cohorts (California payers,
the national Medicare Advantage parent-organization cohort,
the federal-marketplace issuers of Alabama, Alaska, Arizona, Arkansas, Delaware, Florida, Hawaii,
Indiana, Iowa, Kansas, Louisiana, Michigan, Mississippi, Missouri, Montana, Nebraska, New
Hampshire, North Carolina, North Dakota, Ohio, Oklahoma, Oregon, South Carolina, South Dakota,
Tennessee, Texas, Utah, West Virginia, Wisconsin and Wyoming, and the State-Based Exchange
issuers of Colorado, Connecticut, District of Columbia, Georgia, Idaho, Illinois, Kentucky,
Maine, Maryland, Massachusetts, Minnesota, Nevada, New Jersey, New Mexico, New York,
Pennsylvania, Rhode Island, Vermont, Virginia and Washington). One hundred and twenty-six were
verified from a retrieved conformance document; twenty-four are listed on the organization's own
publication of a base URL that does not answer, which is a finding about the public record rather
than a gap in this one. Registry
curation continues one roster at a time - see [docs/SAMPLING-FRAME.md](docs/SAMPLING-FRAME.md) -
because payer base URLs are not predictable from company names. Grades are observational snapshots of public surfaces, not audits,
rankings of care quality, or statements about any organization's compliance.

## Provenance

Personal open-source project, built on personal time and equipment, unaffiliated with any employer
or client, past or present. Built with AI assistance (Claude Code); every change passes the
`make verify` gate (ruff lint and format checks with security rules, mypy strict, pytest with a
branch-coverage floor, and a pip-audit of the locked dependency set).

License: Apache-2.0.

## Standards Conformance

Per the portfolio standards set. N/A rows are backed by a committed declaration or ADR; there
are no blank rows and no silent skips.

| Standard | State |
|---|---|
| Code Quality | Applies: `make verify` gates every change and CI runs that exact target (`ruff check` + `ruff format --check` on the standard's pinned select set, mypy strict, pytest with a 95% branch-coverage floor, `pip-audit --strict` over the locked set). `make verify` opens with `uv lock --check --offline` and `make sync` installs with `uv sync --locked`, so a lockfile drifted from `pyproject.toml` fails the build rather than being installed around (`--frozen`, which the control text names, does not compare the two at all); `.python-version` and `.pre-commit-config.yaml` pin the rest of the toolchain. Dev dependencies are a PEP 735 `[dependency-groups]` group, never an installable extra |
| Security & Supply-Chain | Applies: Actions pinned to full commit SHAs, scoped workflow permissions, CodeQL + full-history gitleaks + a pip-audit of the locked dependency set, all three on push, PR and a weekly schedule (`.github/workflows/security.yml`), OpenSSF Scorecard on every push to `main` and weekly, published to the public Scorecard API and uploaded to code scanning (`.github/workflows/scorecard.yml`), Dependabot for uv and github-actions - `uv`, because `pip` does not read the PEP 735 `[dependency-groups]` block that is this project's whole dependency surface, and had produced zero pull requests in the three and a half weeks it was configured. No `\|\| true` and nothing muted: the audit blocks |
| CI/CD | Applies: `verify.yml` runs the same `make verify` gate as local, and the `protect-main` ruleset requires it on `main`. `verify` is the only *required* check, so the CodeQL, gitleaks and pip-audit jobs in `security.yml` report on a pull request without blocking it; a red one is a decision for the reviewer rather than a closed gate |
| Observability | Applies (scoped): scheduled batch publisher, not a hosted runtime; run health is visible in Actions, and availability/drift history accrues on the `capability-history` branch, one commit per day on which something changed (the copy on `main` is the seed the first run started from, and is no longer updated) |
| Accessibility | Applies: static semantic HTML pages, with twelve mechanical rules (`fhir_scorecard.accessibility`) gating every merge and every publish. Seven name the WCAG 2.2 Level A success criterion they implement; the other five say in the text of the finding that they are this project's own rule and not a criterion, because no Level A criterion requires unique page titles, unique ids, a top-level heading, sequential heading levels, or a main landmark. [ADR 0004](docs/adr/0004-accessibility-and-weight-gates-without-a-browser.md) records why a Lighthouse score is not the gate and lists what a browser would catch that a static reader cannot: contrast as rendered, focus order and visible focus, computed ARIA roles, reflow. The formal assistive-technology review is still not performed and is still open (`docs/RESPONSIBLE-TECH-AUDITS.md` E) |
| Internationalization | N/A: findings quote English normative spec text for a specialist audience; no civic public-service workflow. `docs/I18N.md` |
| AI Evaluation | Applies to the optional narration layer only ([ADR 0003](docs/adr/0003-ai-narration-outside-the-graded-path.md)): grading, the site, the Action, and the MCP server's tools call no model; `fhir-scorecard narrate` explains a published scorecard with claims that must quote the retained copies of the cited specification pages (`corpus/`), withholding any claim whose quote does not verify; `evals/ai/results/` records the measured grounding rate with provider, model, prompt version, date, and commit. A verified citation proves the passage exists, not that the sentence reads it correctly; no person has reviewed the prompt or the Spanish output |
| Documentation | Applies: README, ROADMAP, CONTRIBUTING, SECURITY, CHANGELOG, CITATION.cff, ADRs (`docs/adr/`) |
| Quality & Metrics | Applies: deterministic findings tied to cited spec text; coverage floor enforced in CI; drift tracked across runs |
| Release & Versioning | Applies: the composite Action in `action.yml` is consumed as `ChelseaKR/fhir-scorecard@<tag>`, so a tag is a shipped interface. Releases are cut by dispatching `.github/workflows/release.yml` with an existing SSH-signed annotated SemVer tag; the shared authorize workflow verifies the signature against `.github/allowed_signers` and that the commit is an ancestor of `main`, `make verify` and the full-history secret scan re-run at that commit, and the build is attested (SLSA provenance) and attached to a GitHub Release whose notes are the matching CHANGELOG section. Tag, `pyproject.toml` and CHANGELOG versions must agree or the release fails. `docs/adr/0002-release-versioning-applies-action-export.md` supersedes `docs/adr/0001-release-versioning-na.md`; the site and dataset are still published daily from `main` and are not what a version names |
| Performance | Applies (scoped): the published pages are deterministically generated static HTML styled by the U.S. Web Design System, vendored into the package at a pinned version (`src/fhir_scorecard/assets/uswds/VERSION.txt`) and served from the site's own origin - stylesheets, scripts, fonts, and icons included. The one third-party subresource is Google Analytics' `gtag.js`, which the inline loader requests only on the production host and never under GPC, DNT or the footer opt-out ([ADR 0006](docs/adr/0006-google-analytics-4.md)); it is outside both budgets, which count bytes this build writes. The only other images are same-origin badge SVGs the build writes. Two transfer-size budgets are enforced (`fhir_scorecard.weight`), one on each page's own bytes and one on the subresources more than one page links, both measured from the published site rather than chosen. No timing budget is enforced and none is claimed: there is no server-side surface to load-test, and a wall-clock number from a CI runner is a fact about the runner |
| AI Development Measurement | Applies: no tool-usage counter is collected and none gates a merge. `make verify` and `.github/workflows/security.yml` are what a change clears regardless of how it was authored |
| Incident Response | Applies: no incident to date. Vulnerabilities go through the path in [SECURITY.md](SECURITY.md); a wrong or unwanted listing goes through the remove-or-dispute issue template and is corrected without the reporter proving anything first. A postmortem will be committed under `docs/incidents/` when there is one to write |
| Data Governance | Applies: the only data the probes collect is the response to two unauthenticated GET requests against public FHIR discovery paths, at a rate stated in [SECURITY.md](SECURITY.md); no authentication, no patient data, no path beyond those two. Registry provenance and the rejected-candidate log are committed under `data/`, and every published payload names its source. Reading the site is measured separately, by Google Analytics 4 on the HTML pages only, with the retention (14 months), opt-outs and regional defaults stated on `/privacy/` and in [ADR 0006](docs/adr/0006-google-analytics-4.md) |
| Responsible-Tech Framework | Applies: `docs/RESPONSIBLE-TECH-AUDITS.md` (ethics, bias, privacy, transparency, accessibility, security declarations) |

## Support

This is independent, unpaid work. If it has been useful to you, you can
<a href='https://ko-fi.com/T6T6GMYTU' target='_blank'><img height='36' style='border:0px;height:36px;' src='https://storage.ko-fi.com/cdn/kofi6.png?v=6' border='0' alt='Buy Me a Coffee at ko-fi.com' /></a>

<!-- mcp-name: io.github.ChelseaKR/fhir-scorecard -->
