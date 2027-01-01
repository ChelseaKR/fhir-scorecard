# Public payer FHIR endpoint discovery across all 50 US states, the District of Columbia, and national Medicare Advantage

Unified national census and pre–CMS-0057-F baseline completed 2026-12-31 across Waves eight
through nineteen. Evidence:
[`data/frames/qhp-landscape-py2026-individual-medical.csv`](../../data/frames/qhp-landscape-py2026-individual-medical.csv)
(30 HealthCare.gov states),
[`data/frames/sbe-qhp-puf-py2026-individual-medical.csv`](../../data/frames/sbe-qhp-puf-py2026-individual-medical.csv)
(20 non-California State-Based Exchange jurisdictions),
[`data/cohorts/california.json`](../../data/cohorts/california.json)
(Medi-Cal managed care plans and Covered California issuers),
[`data/frames/medicare-advantage-parent-orgs-2026-12.csv`](../../data/frames/medicare-advantage-parent-orgs-2026-12.csv)
(CMS December 2026 Part 422 Medicare Advantage parent organizations with `>= 100,000` enrollees),
[`data/registry.json`](../../data/registry.json) (`150` enabled endpoints),
[`data/baselines/2026-12-31-pre-cms-0057-f-baseline.json`](../../data/baselines/2026-12-31-pre-cms-0057-f-baseline.json),
and [`2026-12-31-fifty-state-plus-dc-fhir-census.json`](2026-12-31-fifty-state-plus-dc-fhir-census.json).
Every figure below is recomputed from committed artifacts by
[`tests/test_fifty_state_census_findings.py`](../../tests/test_fifty_state_census_findings.py).

![50-State + DC Public Payer FHIR Discovery Census](../assets/us-51-jurisdiction-fhir-map-2026.svg)

**What this is not.** Nothing in this document is a compliance determination, an audit, or a
statement about clinical care quality. Federal interoperability rules (CMS-9115-F: 42 CFR
422.119 and 422.120 for Medicare Advantage; 42 CFR 438.242 and 457.1233 for Medicaid and CHIP;
45 CFR 156.221 for federally-facilitated-exchange QHPs) require impacted payers to operate
standards-based FHIR R4 APIs, and require Medicare Advantage, Medicaid, and CHIP Provider
Directory APIs to be publicly accessible; they do **not** require an organization to print its
Patient Access base URL on a public webpage readable without creating a developer account, nor
does 45 CFR 156.221 reach State-Based Exchange QHP rosters on its own. An organization in the
"no public base URL found" population is violating no rule this project reads; its conformance
declarations are simply not independently verifiable by an unregistered observer. Automated CI
probing runs across three GitHub-hosted runner images on one network (`github-actions`), with
off-network `probes-<vantage>.json` artifacts (such as `davis-ca/residential`, used for the
2026-12-31 baseline run below) reconciled through `external-probes` whenever fresh within 36
hours ([`docs/independent-vantage.md`](../independent-vantage.md)); whenever no external probe
artifact is fresh, every published surface reports observations from one network.

## Headline: four fixed public frames kept statistically separate

Because the four public rosters carry different federal regulatory hooks and units of
observation, their denominators and 95% Wilson score intervals ([ADR 0010](../adr/0010-statistical-intervals-and-small-cell-suppression.md))
are published side by side and never pooled into a single blended percentage:

| Public payer frame (as of 2026-12-31) | Jurisdictions / scope | Roster orgs | Live-verified (`verified`) | Documented, unreachable | No public URL found | Not yet reviewed | Live-verified share (95% Wilson CI) |
|---|---|---:|---:|---:|---:|---:|---|
| Federal Marketplace (`qhp-landscape-py2026-individual-medical.csv`) | 30 FFE states | 176 | 94 | 9 | 73 | 0 | 53.4% (46.0% to 60.6%) |
| State-Based Exchanges (`sbe-qhp-puf-py2026-individual-medical.csv`) | 20 SBE jurisdictions | 131 | 63 | 8 | 60 | 0 | 48.1% (39.7% to 56.6%) |
| California combined (`california.json`: Medi-Cal + Covered CA) | 1 state (`CA`) | 27 | 8 | 0 | 19 | 0 | 29.6% (15.9% to 48.5%) |
| National Medicare Advantage (`medicare-advantage-parent-orgs-2026-12.csv`, `>= 100k` enrollees) | National (`33.04M` of `36.04M` enrollees, `91.68%`) | 32 | 19 | 2 | 11 | 0 | 59.4% (42.3% to 74.5%) |

*(Note on California's `0` in the documented-unreachable column: as recorded in
[`docs/SAMPLING-FRAME.md`](../SAMPLING-FRAME.md), California was curated before the
`publisher_documented` basis existed, so its four documented-unreachable plans are carried inside
its `19` dated exclusions rather than as `publisher_documented` registry rows.)*

Across all **50 US states and the District of Columbia** (`30 + 20 + 1 = 51` jurisdictions,
`176 + 131 + 27 = 334` state-program issuer records, `0` unreviewed) plus the **32** largest
national Medicare Advantage parent organizations (`52` curated cohorts in total), the graded
registry holds **`150` enabled endpoints** (`55` payer Patient
Access APIs, `53` payer Provider Directory APIs,
`27` provider and health-system APIs, `8` EHR vendor APIs, and
`7` reference servers; `126` `live_capability` and
`24` `publisher_documented`).

## Finding 1: State-Based Exchanges mirror the Federal Marketplace within five percentage points

![PY2026 State-Based Exchange Public FHIR Endpoint Census](../assets/sbe-marketplace-census-2026.svg)

Even though CMS-9115-F's QHP Patient Access prong (45 CFR 156.221) reaches issuers on the
federally-facilitated exchanges rather than State-Based Exchanges, **63 of 131** non-California
SBE state-issuer rows (**48.1%**, 95% Wilson CI `39.7%`
to `56.6%`) publish a live-verified FHIR base URL—within `5.3` percentage
points of the 30-state HealthCare.gov rate (**94 of 176**, **53.4%**, 95%
Wilson CI `46.0%` to `60.6%`), with heavily overlapping
confidence intervals. The driver is structural: national and multi-state carriers operating
Medicare Advantage or Medicaid managed care lines publish shared FHIR gateways across both FFE
and SBE states, and the same Provider Directory asymmetry appears on SBEs:

| Verified surface mix across the 63 verified SBE state-issuer rows | state-issuer rows |
|---|---:|
| Both Patient Access and Provider Directory answered with a CapabilityStatement | 14 |
| Patient Access only answered with a CapabilityStatement | 14 |
| Provider Directory only answered with a CapabilityStatement | 35 |

Unauthenticated browser inspection of client-rendered JavaScript developer portals in Wave 19
also showed why static HTML scraping undercounts `documented_unreachable` portals:
`developer.bluecrossma.com/interops-fhir` (Angular SPA) and `devportal.healthfirst.org/`
rendered production FHIR URLs (`api.bluecrossma.com/fhir/v4` and
`developer-portal-provider-directory-api.healthfirst.org`) in client-side DOM without login,
which then answered HTTP `404` and HTTP `400` (`MissingAuthenticationTokenException`) on
unauthenticated `/metadata`, moving both from `no_public_url_found` into
`documented_unreachable` (`8` SBE rows total). By contrast, browser inspection of Geisinger's
Salesforce portal (`/aeh/s/asset-catalog`) rendered `"There are no APIs in the portal."`
unauthenticated, confirming genuine login gating.

## Finding 2: Enrollment-weighted Medicare Advantage reach exceeds organization-count reach

CMS's December 2026 Monthly Enrollment by Contract PUF enumerates **36,043,400** Part 422
Medicare Advantage enrollees across **165** parent organizations (`Local CCP`, `Regional CCP`,
`PFFS`, and `MSA` contracts). The **32** parent organizations enrolling at least `100,000`
beneficiaries account for **33,042,927** enrollees (**91.68%** of all US Medicare Advantage
enrollment):

| Population on the December 2026 Medicare Advantage `>= 100k` frame | Parent orgs | Covered MA enrollees | Share of `33.04M` frame enrollees | Share of all `36.04M` US MA enrollees |
|---|---:|---:|---:|---:|
| Live-verified (`live_capability` endpoint in `data/registry.json`) | 19 | 29,342,136 | 88.80% | 81.41% |
| Documented, unreachable (`publisher_documented` only: HCSC & Healthfirst) | 2 | 1,278,197 | 3.87% | 3.55% |
| Reviewed, no unauthenticated production FHIR base URL printed | 11 | 2,422,594 | 7.33% | 6.72% |

Counting parent organizations gives **19 of 32**
(`59.4%`) with a live-verified public conformance document. Weighting
by covered human beings shifts the picture sharply: because the five largest Medicare Advantage
parents (`UnitedHealth Group`, `Humana`, `CVS Health / Aetna`, `Kaiser Permanente`, and
`Elevance Health`, totaling `24.70M` MA enrollees) plus mid-sized plans (`BCBSM`, `Centene`,
`Devoted Health`, `MHH Healthcare / MCS Classicare`, `Lifetime Healthcare`, `Aware / BCBSMN`,
`Corewell / Priority Health`, `Guidewell / Florida Blue`, `UPMC`, `CuraCor / BCBSNC`, `Clover
Health`, `Network Health`, `Henry Ford / HAP`, and `BCBS Alabama`) all expose at least one
live-answering public FHIR discovery surface, **81.41% of all US Medicare Advantage
beneficiaries (`29,342,136` of `36,043,400`)** sit under a parent organization with at least one
publicly verifiable FHIR endpoint (`84.95%` including `publisher_documented`).

*(Ethical boundary note: Devoted Health enters via its live Provider Directory host
`fhir.devoted.com`, whose `robots.txt` returns HTTP 404; its separate Patient Access host
`api.prod.devoted.com` answered HTTP 200 during curation and is deliberately held out of daily
automated probing because `api.prod.devoted.com/robots.txt` serves `Disallow: /`.)*

## Finding 3: Vanity domains hide a 3x platform concentration on payer surfaces

Published at `/platforms/` and `api/platforms.json`, comparing the `108` payer-side endpoints
(`55` Patient Access + `53` Provider Directory) across `concentration.py`'s two axes—registrable
`base_url` domain (`host`) versus declared `CapabilityStatement.software.name` (`platform`,
measured across the `72` payer endpoints whose `CapabilityStatement` was read on the
`2026-12-31` `davis-ca/residential` baseline run, keeping `18` documents omitting
`software.name` and `36` unretrieved payer endpoints strictly separate)—exposes the vanity-domain
illusion:

| Top named declared payer software (`CapabilityStatement.software.name`) | Payer endpoints | Distinct payer orgs |
|---|---:|---:|
| `1up FHIR Server` | 9 | 7 |
| `HAPI FHIR Server` | 9 | 8 |
| `provider-fhir-service` | 6 | 5 |
| `Epic` | 5 | 5 |
| `AmeriHealth Caritas` | 4 | 3 |
| `hos-fhir-server` | 3 | 3 |

| Top multi-organization payer hosting domains (`base_url` registrable domain) | Payer endpoints | Distinct payer orgs |
|---|---:|---:|
| `amerihealthcaritas.com` | 8 | 3 |
| `healthsparq.com` | 5 | 5 |
| `1up.health` | 3 | 2 |
| `elevancehealth.com` | 3 | 3 |
| `epichosted.com` | 3 | 2 |
| `safhir.io` | 3 | 2 |

On the host axis, `1up.health` appears on only **3** payer endpoints (`fallon-health` and
`mcs-classicare`), because five other payers front 1upHealth with custom vanity domains
(`api.bcbsnefhir.com`, `api.communitycarefhir.com`, `api.coxhealthplanfhir.com`,
`api.hpsmfhir.com`, `api.priorityfhir.com`). Reading `CapabilityStatement.software.name` lifts
`1up FHIR Server` **3x** to **9 endpoints across 7 payer organizations**, tied with `HAPI FHIR
Server` (**9 endpoints across 8 payer organizations**; an open-source server string that does
not by itself imply a single commercial operator).

## Finding 4: Pre–CMS-0057-F baseline (`2026-12-31`, eve of January 1, 2027)

Frozen in [`data/baselines/2026-12-31-pre-cms-0057-f-baseline.json`](../../data/baselines/2026-12-31-pre-cms-0057-f-baseline.json)
(with the full 304-file `fhir-scorecard snapshot` archive hashed by SHA-256) across all `150`
enabled endpoints (`114` reached live from `davis-ca/residential` on `2026-12-31`):

- **Healthcare IG declarations across `108` payer-side surfaces (`76` read, `1` unreadable, `31` not retrieved):**
  `CARIN Blue Button` declared on **27**, `FHIR Bulk Data ($export)` on **27**, `Da Vinci Drug Formulary` on **20**, and `Da Vinci PAS / PDex / CRD / DTR` on **18**—establishing the exact pre-deadline public-declaration baseline before CMS-0057-F's January 1, 2027 API compliance dates take effect.
- **Zero-extra-request discovery diagnostics across `150` surfaces (`114` `/metadata` read, `61` SMART discovery read):**
  - **PKCE (`pkce_s256`):** **49 of 61** readable SMART discovery documents declare `S256` (and exclude `plain`) in `code_challenge_methods_supported`; **11** omit the field; **1** is unreadable.
  - **R4 `ResourceType` hygiene (`r4_resource_type_hygiene`):** **103** R4/R4B CapabilityStatements declare exclusively valid HL7 `ResourceType` codes, while **2** production payer servers publish non-conformant resource type names in `rest.resource[].type`: `bcbsri-patient-access` (`24` pseudo-types such as `'AllergyIntolerance By Id'` and `'Patient By Id'`) and `paramount-interoperability` (`18` internal Aidbox engine tables such as `'CronJob'`, `'Hl7v2Config'`, and `'ProdRequestLog'`).
  - **Transport & browser launch (`hsts_header` & `cors_declaration_agreement`):** **85 of 114** reachable `/metadata` servers send `Strict-Transport-Security` with positive `max-age` (`27` omit HSTS; `2` send `max-age=0`), and **33** contradict their own `CapabilityStatement.rest.security.cors` boolean in live HTTP `Access-Control-Allow-Origin` headers.

## Complete 20-jurisdiction State-Based Exchange breakdown

*(The 30-state federal-marketplace table is published in
[`2026-12-31-national-marketplace-fhir-census.md`](2026-12-31-national-marketplace-fhir-census.md);
California's 27-organization breakdown is published in
[`2026-08-15-california-payer-cohort.md`](2026-08-15-california-payer-cohort.md).)*

| Jurisdiction | Frame orgs | Verified | Documented, unreachable | No public URL found | Not yet reviewed |
|---|---:|---:|---:|---:|---:|
| CO | 6 | 4 | 0 | 2 | 0 |
| CT | 3 | 1 | 0 | 2 | 0 |
| DC | 3 | 1 | 0 | 2 | 0 |
| GA | 9 | 7 | 0 | 2 | 0 |
| ID | 8 | 2 | 0 | 6 | 0 |
| IL | 7 | 4 | 1 | 2 | 0 |
| KY | 3 | 2 | 0 | 1 | 0 |
| MA | 8 | 2 | 1 | 5 | 0 |
| MD | 6 | 3 | 0 | 3 | 0 |
| ME | 4 | 1 | 0 | 3 | 0 |
| MN | 6 | 4 | 0 | 2 | 0 |
| NJ | 5 | 2 | 0 | 3 | 0 |
| NM | 4 | 1 | 1 | 2 | 0 |
| NV | 9 | 6 | 0 | 3 | 0 |
| NY | 12 | 5 | 3 | 4 | 0 |
| PA | 14 | 6 | 0 | 8 | 0 |
| RI | 2 | 1 | 0 | 1 | 0 |
| VA | 8 | 4 | 1 | 3 | 0 |
| VT | 2 | 1 | 0 | 1 | 0 |
| WA | 12 | 6 | 1 | 5 | 0 |

## Reproducing every figure

```bash
.venv/bin/python -m pytest tests/test_fifty_state_census_findings.py tests/test_platforms_and_map.py
```
