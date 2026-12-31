# What 176 HealthCare.gov issuers across all 30 federal-marketplace states publish about their FHIR endpoints

National census completed 2026-12-31 across Waves nine through seventeen. Evidence:
[`data/frames/qhp-landscape-py2026-individual-medical.csv`](../../data/frames/qhp-landscape-py2026-individual-medical.csv)
for the CMS Plan Year 2026 federal-marketplace denominator;
[`data/cohorts/`](../../data/cohorts/) for the thirty per-state rosters, reviews, and sources;
[`data/registry.json`](../../data/registry.json) for the verified and publisher-documented
endpoints; and
[`2026-12-31-national-marketplace-fhir-census.json`](2026-12-31-national-marketplace-fhir-census.json)
beside this file for the derived summary tables. Every figure in this document is recomputed
from those committed files by
[`tests/test_national_census_findings.py`](../../tests/test_national_census_findings.py), which
fails the build if any number here drifts from the underlying data.

![PY2026 Federal Marketplace Public FHIR Endpoint Census](../assets/national-marketplace-census-2026.svg)

**What this is not.** Nothing below is a compliance determination. Every organization on this
frame sells an individual-market qualified health plan on HealthCare.gov for Plan Year 2026 and
is therefore in scope for the federal CMS Interoperability and Patient Access rule's QHP prong
(CMS-9115-F, 45 CFR 156.221). That regulation requires an issuer to implement and maintain a
standards-based Patient Access API; it does not require the issuer to print its production FHIR
base URL on a webpage an unregistered visitor can read without creating a developer account or
completing partner onboarding. An issuer in the "no public base URL found" population is
therefore **not** failing any rule this project reads; its conformance surface is simply not
checkable by an outside observer without entering a business or registration relationship first.
No issuer is ranked on care quality, and no compliance verdict is asserted or implied.

## Headline: the complete 30-state denominator

The CMS/CCIIO QHP Landscape PY2026 Individual Medical file enumerates **97,082 plan-county
rows**, **183 HIOS issuer IDs**, and **176 state-issuer organizations across 30
federally-facilitated-exchange states**. All 30 states and all 176 state-issuer rows have now
been reviewed by hand, one issuer developer portal at a time, with **0 organizations not yet
reviewed**.

Each of the 176 state-issuer rows falls into one of four mutually exclusive populations that
are never added together:

| Population on the PY2026 federal-marketplace frame | state-issuer rows | note |
|---|---:|---|
| Verified (`verified`): publishes a base URL a CapabilityStatement was retrieved from | 94 | 53.4% of 176 (95% Wilson score interval: 46.0% to 60.6%) |
| Documented, unreachable (`documented_unreachable`): publishes a base URL in its own materials that did not answer | 9 | kept in `data/registry.json` as `publisher_documented` so public failures remain visible |
| Reviewed, no public base URL (`no_public_url_found`): documentation reviewed, no unauthenticated base URL printed | 73 | 69 `portal_reviewed`, 4 `not_located` |
| Not yet reviewed (`not_yet_reviewed`): backlog marker, never attributed to an issuer | 0 | all 30 states completed 2026-12-31 |

Because the 176 rows constitute the entire PY2026 federal-marketplace individual-medical
universe (`N = 176`, `n = 176`), the 95% Wilson score interval (`46.0%` to `60.6%`,
[ADR 0010](../adr/0010-statistical-intervals-and-small-cell-suppression.md)) reflects the
superpopulation binomial uncertainty around an underlying publishing propensity rather than
unreviewed sampling error within PY2026.

## Method, join discipline, and network limits

**The join key is `(state_code, issuer_name)`, never `issuer_name` alone.** CMS regulates and
enumerates marketplace participation at the state-issuer level. A national carrier selling on
HealthCare.gov in nineteen states occupies nineteen rows on the frame, and corporate siblings
within a state (such as Florida Blue and Florida Blue HMO, or Cigna Healthcare and Cigna
Healthcare of Florida) are listed separately by CMS and checked separately against their own
published documentation.

**Strict two-document public boundary.** During curation, a person locates and reads each
issuer's public interoperability or developer webpage. Candidate FHIR base URLs found in the
issuer's own materials are probed exclusively at `[base]/metadata` and
`[base]/.well-known/smart-configuration` over HTTPS, without credentials, developer
registration, or CAPTCHA circumvention. Guessed hostnames are prohibited (`docs/SAMPLING-FRAME.md`
records an early 0-for-18 guessed-hostname control that established why URL guessing produces
noise rather than a registry).

**Scheduled probing runs from one network today.** On the daily automated build, every enabled
registry entry is probed from three GitHub-hosted runner images (Ubuntu, macOS, Windows) that
share one network provider's address space. Reconciling three hosts on one network catches
host-local trust-store faults, and `vantage.py` supports ingesting off-network `probes-*.json`
artifacts (`fhir-scorecard probe`, [`docs/independent-vantage.md`](../independent-vantage.md))
to flag whole-network WAF splits automatically, but until an external host reports continuously
every published surface states plainly that automated probing comes from one network.

## Finding 1: Provider Directory surfaces carry more than half of the verified headline

45 CFR 156.221 — the QHP rule that puts all 176 rows in frame — is a **Patient Access API**
section; the federal mandate for an *unauthenticated* Provider Directory API sits in the
Medicare Advantage, Medicaid, and CHIP sections (42 CFR 422.120, 438.242, 457.1233), which many
of these issuers also operate. Separating the 94 verified state-issuer rows by *which* API
surface answered reveals an asymmetric public landscape:

| Verified surface mix across the 94 verified state-issuer rows | state-issuer rows |
|---|---:|
| Both Patient Access and Provider Directory answered with a CapabilityStatement | 27 |
| Patient Access only answered with a CapabilityStatement | 13 |
| Provider Directory only answered with a CapabilityStatement | 54 |

Only **40 of 176** state-issuer rows (`27 + 13`) expose a Patient Access base URL from which an
unregistered observer can retrieve `/metadata` (`16` additional rows print a Patient Access URL
that declined or failed the unauthenticated probe, most commonly with HTTP 401 behind an API
gateway or client-ID header, and `120` print none). By contrast, **81 of 176** rows (`27 + 54`)
expose a live-verified Provider Directory `/metadata` document.

More than half of the verified population (**54 of 94 rows**) enters the verified column solely
because its Provider Directory answers in the open while its Patient Access base URL sits
behind partner registration (for example, UnitedHealthcare's Optum portal across 19 state rows
and Centene/Ambetter's partner portal across 18 state rows).

## Finding 2: 68 distinct endpoints serve 103 included state-issuer rows

Across all 30 marketplace cohorts, **103 state-issuer rows** (`94` verified plus `9`
documented-unreachable) point to **68 distinct registry endpoints**:

| Distinct marketplace endpoints cited across 30 state cohorts | endpoints |
|---|---:|
| Total distinct endpoints cited by marketplace cohorts | 68 |
| Payer Patient Access endpoints (`payer`) | 34 |
| Payer Provider Directory endpoints (`payer_provider_directory`) | 34 |
| Verified from a retrieved CapabilityStatement (`live_capability`) | 51 |
| Listed from issuer documentation, unreachable on curation date (`publisher_documented`) | 17 |
| Shared across two or more state-issuer rows | 22 |

Multi-state consolidation concentrates public observability onto a handful of shared gateways:
`unitedhealthcare-provider-directory` backs **19** state-issuer rows,
`ambetter-centene-provider-directory` backs **18**, `cigna-patientaccess` and
`cigna-provider-directory` each back **8**, `elevance-shared-provider-directory` backs **7**,
`elevance-anthem-bcbs-patient-access` backs **5**, and CareSource's two endpoints each back
**4**. When `ambetter-centene-provider-directory` returned HTTP 403 to all three CI runners on
one network while answering HTTP 200 from a residential connection (recorded in
`data/CANDIDATES.md`, Wave eleven), that single address-space rule affected 18 state-issuer
listings at once.

## Finding 3: nine documented-unreachable rows and seventy-three portal-gated rows are opposite operational states

The **9** `documented_unreachable` state-issuer rows (`AZ` Blue Cross Blue Shield of Arizona,
`LA` and `TX` CHRISTUS Health Plan, `MT`/`OK`/`TX` HCSC Blue Cross divisions, `ND` Blue Cross
Blue Shield of North Dakota, `SC` BlueCross BlueShield of South Carolina, and `WI` Aspirus
Health Plan) publish explicit production FHIR base URLs on public pages that returned HTTP
`401`, `404`, or `500` to an unauthenticated `/metadata` request. Keeping all 17
`publisher_documented` endpoints in `data/registry.json` rather than pruning them preserves the
distinction between:

1. **Anauthentication-gated `/metadata` endpoint (`401`)**: FHIR R4 defines `GET [base]/metadata`
   as the capability discovery surface a client reads *before* knowing where OAuth authorization
   and token endpoints live, so gating `/metadata` itself behind OAuth credentials creates a
   bootstrapping catch-22 for dynamic clients while proving the gateway exists.
2. **A broken or stale published route (`404` / `500` / DNS)**: the issuer did the transparency
   work of publishing a base URL in the open, and the route behind that documentation no longer
   serves a conformance document.

Meanwhile, for **69 of the 73** `no_public_url_found` rows (`portal_reviewed`), a person
retrieved the issuer's live interoperability or developer portal and confirmed that base URLs
are withheld behind developer sign-in, manual application approval, or vendor portal
registration (such as Safhir, Edifecs, Mulesoft Anypoint, Azure APIM developer sign-in, or
1upHealth client portals). Only **4 of 73** rows (`not_located`) lacked a locatable public
developer portal altogether.

## Complete 30-state breakdown

| State | Frame orgs | Verified | Documented, unreachable | No public URL found | Not yet reviewed |
|---|---:|---:|---:|---:|---:|
| AK | 2 | 1 | 0 | 1 | 0 |
| AL | 4 | 3 | 0 | 1 | 0 |
| AR | 4 | 1 | 0 | 3 | 0 |
| AZ | 7 | 4 | 1 | 2 | 0 |
| DE | 3 | 2 | 0 | 1 | 0 |
| FL | 15 | 9 | 0 | 6 | 0 |
| HI | 2 | 1 | 0 | 1 | 0 |
| IA | 6 | 3 | 0 | 3 | 0 |
| IN | 5 | 5 | 0 | 0 | 0 |
| KS | 6 | 4 | 0 | 2 | 0 |
| LA | 6 | 4 | 1 | 1 | 0 |
| MI | 7 | 5 | 0 | 2 | 0 |
| MO | 7 | 5 | 0 | 2 | 0 |
| MS | 5 | 3 | 0 | 2 | 0 |
| MT | 3 | 1 | 1 | 1 | 0 |
| NC | 6 | 5 | 0 | 1 | 0 |
| ND | 3 | 0 | 1 | 2 | 0 |
| NE | 5 | 3 | 0 | 2 | 0 |
| NH | 4 | 2 | 0 | 2 | 0 |
| OH | 11 | 6 | 0 | 5 | 0 |
| OK | 7 | 3 | 1 | 3 | 0 |
| OR | 6 | 2 | 0 | 4 | 0 |
| SC | 6 | 2 | 1 | 3 | 0 |
| SD | 3 | 1 | 0 | 2 | 0 |
| TN | 6 | 3 | 0 | 3 | 0 |
| TX | 15 | 4 | 2 | 9 | 0 |
| UT | 6 | 1 | 0 | 5 | 0 |
| WI | 12 | 9 | 1 | 2 | 0 |
| WV | 2 | 1 | 0 | 1 | 0 |
| WY | 2 | 1 | 0 | 1 | 0 |

Per-state percentages are deliberately omitted for individual states below the 20-organization
small-cell suppression threshold ([ADR 0010](../adr/0010-statistical-intervals-and-small-cell-suppression.md)),
because a 95% Wilson interval on a 2- to 15-issuer state spans more than forty percentage
points. Across the national 176-row denominator, variation is wide: Indiana's 5 issuers all
publish a live-verified surface (`5 of 5`), Florida and Wisconsin reach `9 of 15` and `9 of 12`,
Texas reaches `4 of 15` with `2` documented-unreachable, and North Dakota has `0 of 3` live-verified
(`1` documented behind HTTP 401, `2` portal-gated).

## Reproducing every figure

```bash
.venv/bin/python -m pytest tests/test_national_census_findings.py tests/test_findings_evidence.py
```

And to build the full `/coverage/` page and `api/coverage.json` payload offline:

```bash
.venv/bin/fhir-scorecard grade --offline \
  --fixtures tests/fixtures --registry data/registry.json \
  --cohorts data/cohorts --out .cache/census-site
```

## Corrections welcome

A review that found no public URL is a dated record of what was readable on the issuer's
public pages, never proof that none exists elsewhere. Any issuer or developer-relations team can
submit a new or corrected base URL through [`/claim/`](https://chelseakr.github.io/fhir-scorecard/claim/), and
verified updates are recorded with full provenance in `data/registry.json` and
`data/cohorts/`.
