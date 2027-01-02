# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). The site and dataset at
<https://fhir.chelseakr.com/> are still republished daily from `main` and are
not versioned by these entries; what a version names is the composite GitHub Action and the
distribution behind it, which consumers pin by tag
(see `docs/adr/0002-release-versioning-applies-action-export.md`).

## [Unreleased]

Merged changes land here until the next tag.

### Added

- **Live pre- vs. post–CMS-0057-F baseline delta tracker (`/baseline-delta/`,
  `api/baseline-delta.json`), machine-readable IG matrix API (`api/ig-readiness.json`),
  progressive-enhancement UX (`/compare/`, table search/filtering, interactive map readout),
  expanded MCP server (10 tools + resources + prompts), and upgraded GitHub Action.**
  - *Baseline delta tracker (`baseline_delta.py`):* Automatically compares each site build against
    the frozen `2026-12-31` pre–CMS-0057-F baseline receipt across payer implementation guide
    declarations, SMART Backend Services / Bulk Data signals, and all-endpoint discovery
    diagnostics, printing `not_retrieved` deltas and vantage/registry-size caveats beside every
    row so reachability shifts are never mistaken for server changes. Embedded as a summary table
    on `/ig-readiness/` and published in full at `/baseline-delta/` and `/api/baseline-delta.json`.
  - *Progressive-enhancement site UX (`assets/site-enhance.js`, `site.py`, `coverage.py`):* Added a
    zero-dependency vanilla JS layer (within the 655,360-byte shared asset budget) providing
    instant row filtering on large tables, hover/focus readouts on the 51-jurisdiction US map, and
    a shareable side-by-side endpoint comparison page at `/compare/` reading static
    `/api/endpoint/<id>.json` records.
  - *Expanded MCP server (`mcp.py`):* Added five read-only observatory tools (`get_coverage`,
    `get_platform_concentration`, `get_ig_readiness`, `get_endpoint_history`,
    `get_baseline_delta`), closed-whitelist `resources/list` + `resources/read` (`fhir-scorecard://`
    URIs), grounded `prompts/list` + `prompts/get` templates (`endpoint-review`,
    `cms-0057-f-brief`), and updated `grading_method` limits to reflect the 50-state + DC +
    Medicare Advantage frames.
  - *Composite GitHub Action (`action.yml`, `action/render_result.py`, `docs/ci-action.md`):*
    Added multi-endpoint `registry` mode, `sarif` (SARIF 2.1.0 for GitHub Code Scanning) and
    `junit` XML outputs, and `baseline-json` / `fail-on-regression` diff gating powered by
    `fhir-scorecard diff`.
- **National Medicare Advantage enrollment frame (`/medicare-advantage/`), client-rendered JS
  portal verification (Wave nineteen), platform concentration report (`/platforms/`), 51-state US
  coverage map (`/map/`), PKCE/R4-hygiene/HSTS discovery diagnostics, Zenodo metadata, and
  `2026-12-31` pre–CMS-0057-F baseline.**
  - *Wave nineteen & Medicare Advantage frame:* Frozen CMS's December 2026 Monthly Enrollment by
    Contract PUF (`Monthly_Report_By_Contract_2026_12.csv`, Part 422 Medicare Advantage contracts)
    at `>= 100,000` enrolled beneficiaries (`data/frames/medicare-advantage-parent-orgs-2026-12.csv`:
    `32` parent organizations covering `33,042,927` of `36,043,400` US MA enrollees, `91.68%`),
    added `data/cohorts/medicare-advantage.json` (`19` live-verified parents covering `29,342,136`
    enrollees — `81.41%` of all US MA enrollment, `2` `publisher_documented`, `11` excluded), and
    inspected client-rendered JavaScript portals in an unauthenticated browser. Added `6` registry
    endpoints (`4` `live_capability`: `devoted-health-provider-directory`,
    `mcs-classicare-patient-access`, `mcs-classicare-provider-directory`,
    `clover-health-patient-access`; `2` `publisher_documented`: `bcbsma-patient-access`,
    `healthfirst-provider-directory`), bringing `data/registry.json` to **150** enabled endpoints
    (**126** `live_capability`, **24** `publisher_documented`) across **52** curated cohorts.
  - *Discovery diagnostics (`discovery.py`, `capability.py`, `fetch.py`):* Added passive
    `Strict-Transport-Security` header capture and three ungraded, corpus-cited discovery checks
    (`pkce_s256` on `code_challenge_methods_supported`, `r4_resource_type_hygiene` against the
    148 FHIR R4 `ResourceType` codes and 12 R4B additions, and `hsts_header`), catching non-R4
    pseudo-types (`bcbsri-patient-access`) and leaked engine tables (`paramount-interoperability`)
    in the wild without touching grades or `scorecards.json`.
  - *Platform concentration & 51-jurisdiction US SVG map:* Published `/platforms/` and
    `api/platforms.json` (`platforms.py`), `/map/` and
    `docs/assets/us-51-jurisdiction-fhir-map-2026.svg` (`coverage.us_map_svg`), the unified
    national findings brief (`docs/findings/2026-12-31-fifty-state-plus-dc-fhir-census.md` +
    `.json`), `.zenodo.json`, `scripts/publish-external-probe.sh`, and the pre–CMS-0057-F baseline
    receipt (`data/baselines/2026-12-31-pre-cms-0057-f-baseline.json`).
- **Expanded curated cohort coverage to all 50 US states and the District of Columbia (Wave
  eighteen: 20 State-Based Exchange jurisdictions, 131 state-issuer organizations, 13 registry
  endpoints, `/sbe-coverage/`).** Joined CMS/CCIIO's PY2026 State-Based Exchange QHP Public Use
  Files (`Individual`, non-dental) on 5-digit HIOS Issuer ID to CMS's PY2026 Unified Rate Review
  Worksheet 1 PUF (`data/frames/sbe-qhp-puf-py2026-individual-medical.csv`), freezing per-state
  `.sbe-roster.csv` slices and curating 20 `/<state>-sbe/` cohorts across `CO`, `CT`, `DC`,
  `GA`, `ID`, `IL`, `KY`, `MA`, `MD`, `ME`, `MN`, `NJ`, `NM`, `NV`, `NY`, `PA`, `RI`, `VA`,
  `VT`, and `WA` (`63` verified — `48.1%`, 95% Wilson CI `39.7%`–`56.6%`, `6`
  documented-unreachable, `62` reviewed with no public base URL, `0` not yet reviewed). Added 8
  `live_capability` endpoints (`mvp-patient-access`, `mvp-provider-directory`,
  `fallon-health-provider-directory`, `bcbsri-patient-access`, `bcbsri-provider-directory`,
  `stlukes-health-plan-provider-directory`, `jefferson-health-plans-patient-access`,
  `jefferson-health-plans-provider-directory`) and 5 `publisher_documented` endpoints
  (`chpw-patient-access`, `cdphp-provider-directory`, `independent-health-provider-directory`,
  `sentara-patient-access`, `sentara-provider-directory`), bringing `data/registry.json` to
  **144** enabled endpoints (**122** `live_capability`, **22** `publisher_documented`) across
  **51** curated cohorts (**334** state-program roster organizations) and publishing
  `/sbe-coverage/` + `api/sbe-coverage.json` separately from `/coverage/`.
- **Completed 100% of the PY2026 Federal Marketplace census (Wave seventeen: 10 states, 43
  state-issuer organizations, 6 registry endpoints) and published the national findings brief.**
  Added committed rosters and reviews for Arkansas, Hawaii, Montana, New Hampshire, North
  Dakota, Oregon, South Carolina, South Dakota, Tennessee and Utah (`data/cohorts/`), reaching
  **30 of 30 HealthCare.gov states** and **176 of 176 state-issuer rows** (`0` not yet
  reviewed: `94` verified, `9` documented-unreachable, `73` reviewed with no public base URL).
  Added `pacificsource-provider-directory` (`live_capability`) and five `publisher_documented`
  surfaces (`pacificsource-patient-access`, `bcbsnd-patient-access`, `bcbsnd-provider-directory`,
  `bcbssc-patient-access`, `bcbssc-provider-directory`), bringing `data/registry.json` to **131**
  endpoints (**114** `live_capability`, **17** `publisher_documented`) across **31** curated
  cohorts. Published `docs/findings/2026-12-31-national-marketplace-fhir-census.md` (`.json`),
  deterministic zero-JS SVG comparison charts on `/coverage/` and in `README.md`
  (`docs/assets/national-marketplace-census-2026.svg`), and `docs/outreach/README.md`.
- **Statistical uncertainty and small-cell suppression across published shares (ADR 0010).**
  Wired `statistics.estimate_proportion` (95% Wilson score confidence intervals with optional
  finite-population correction) into `/coverage/`, `api/coverage.json`, cohort hit-rate cards
  (`ORG_SHARE_SUPPRESSION_THRESHOLD = 20`), `/availability/`, and `api/history/<id>.json`
  (`MIN_OBSERVATIONS_TO_REPORT = 14`), suppressing bare percentages below the stated floors.
- **Zero-extra-request CORS and cross-document OAuth discovery diagnostics (`discovery.py`).**
  `fetch.py` now passively captures `Access-Control-Allow-Origin` response headers on the two
  existing discovery GETs without adding any network requests or request headers. Endpoint pages,
  `api/endpoint/<id>.json`, and `fhir-scorecard check` report five
  ungraded, corpus-cited checks (`metadata_cors`, `smart_cors`, `cors_declaration_agreement`,
  `oauth_uri_hygiene`, `cross_document_oauth_agreement`) across seven distinct observation
  states without altering `scorecards.json` or any grade.
- **Independent off-network vantage pipeline (`fhir-scorecard probe`) and whole-network split
  detector (`NetworkSplit`).** Added `fhir-scorecard probe` with UTC `generated_at` timestamps,
  36-hour freshness and `github-actions` namespace-spoofing guards
  (`vantage.external_probe_rejection`), `external-probes` git-branch restoration in `pages.yml`,
  whole-network WAF disagreement detection (`vantage.compute_network_split`, exported on
  `api/endpoint/<id>.json` and `api/index.json`), and an operator guide with a macOS `launchd`
  template (`docs/independent-vantage.md`).

### Changed

- **The compliance report bundle's top tier covers up to 150 endpoints, up from 100.** Wave
  eighteen moved the payer-side registry (`payer` + `payer_provider_directory`) to 102 endpoints,
  past the 100-endpoint ceiling; renamed `bundle_100` to `bundle_150` across `bundle.py`,
  `site.py`, `plan.json`, `bundle-setup.js`, `infra/compliance-bundle/`, `scripts/stripe-setup.sh`,
  and `docs/tier-owner-pack/stripe-objects.json` while `paymentsAvailable` remains `false`.
- **Grade-history recording is enabled by default behind a non-destructive kill-switch
  (ADR 0008).** `pages.yml` now records `grade-history.json` on `capability-history` by default
  on the publishing job unless `GRADE_HISTORY_RECORDING` is set to `'false'` or a manual
  dispatch clears `record_grade_history`, preserving the existing ledger whenever paused.
  `/over-time/` renders recorded letter movements from `grade-history.json` in a dedicated
  section while `data/history.json` remains untouched.
- **Locked dev-toolchain security update (`uv.lock`).** Upgraded transitive dev dependencies
  `filelock` (`3.32.3` to `4.7.0`), `msgpack` (`1.2.1` to `1.2.4`), and `cachecontrol`
  (`0.14.4` to `0.15.0`) to clear `pip-audit --strict` advisories; runtime dependencies remain
  empty (`dependencies = []`).
- **The sitemap lists pages only, and dates the ones it can.** The 147 Atom `feed.xml` files
  are no longer sitemap entries (they stay on disk, stay linked through `rel="alternate"`, and
  robots rules are unchanged); `audit-site` now reports a feed or any other non-HTML file in
  the sitemap instead of requiring feeds there. Pages that are made of recorded data carry a
  `<lastmod>` taken from the latest recorded observation (or the retrieval date a
  declared-capabilities page prints), never the build clock; pages with no data date carry
  none, and `audit-site` also reports a `lastmod` that is not a real date or lies in the
  future. Two builds of the same data write a byte-identical sitemap.

### Added

- **Grade-history recording, built and off.** `pages.yml` can now restore `grade-history.json`
  from the `capability-history` branch, pass `--grade-history` to the publishing run only, and
  persist the file in the same commit, behind `RECORD_GRADE_HISTORY`. It is true only when the
  repository variable `GRADE_HISTORY_RECORDING` is `true` or a manual run ticks
  `record_grade_history` (default unticked), so merging this changes nothing live. Switching it
  off carries the existing record forward. Steps, what is stored and a size estimate (assumed):
  `docs/grade-history-recording.md`.
- **An owner pack for opening the paid tier (`docs/tier-owner-pack/`).** Click-by-click setup of
  a second Stripe account, the product, prices, Payment Links and webhook as `stripe-objects.json`,
  the 28 Terraform resources and the order to apply them, the three SSM secrets and every other
  name the code expects, the checks before flipping `paymentsAvailable`, and a rollback. Nothing
  in it has been applied, and `paymentsAvailable` is still false.
- **Twenty-six large health systems in the Provider and health system APIs kind.** Kaiser
  Permanente (Southern California), Providence (Washington and Montana), Trinity Health, Atrium
  Health, Sutter Health, Baylor Scott & White, Texas Health Resources, Cleveland Clinic, Mass
  General Brigham, Johns Hopkins Medicine, Michigan Medicine, Duke Health, UCSF Health, Stanford
  Health Care, UW Medicine, Vanderbilt University Medical Center, NYU Langone, Mount Sinai, Yale
  New Haven Health System, Houston Methodist, Ochsner Health System, OhioHealth, Sanford Health,
  Geisinger, Parkland and NYC Health + Hospitals. The addresses came from Epic's public endpoint
  list; the attribution did not. Each entry rests on its own server's CapabilityStatement, whose
  `implementation.description` names the organization, and each was re-probed with the two
  discovery requests on 2026-10-19 before it was added. The registry holds 125 endpoints, and the
  Provider kind goes from one entry to 27. Three of the 29 approved systems (AdventHealth,
  Cedars-Sinai and Henry Ford) failed certificate verification from this vantage and are not
  listed, which is a statement about the prober's trust store and not about them.
  `docs/SAMPLING-FRAME.md` says how these entries were sourced and how a named organization asks
  for a correction or removal; `data/CANDIDATES.md` (wave sixteen) records every row.
- **Eleven registry entries from organizations' own published base URLs.** Four payer Patient
  Access APIs (Excellus BlueCross BlueShield, UPMC Health Plan, Health Alliance Plan, and BCBS
  Minnesota's production environment), two payer Provider Directory APIs (MedStar Family Choice
  and San Bernardino County Behavioral Health) and five EHR vendor endpoints (NextGen, Elation,
  Veradigm, and two from Practice Fusion). Each was retrieved on 2026-10-19 with the two
  discovery requests, and each verification record says whether the conformance document or the
  organization's own page named the organization.
  The registry holds 99 endpoints. No individual hospital, clinic or practice was added, and
  vendor customer lists (Epic, Oracle Health, NextGen) were not used as a source for entries;
  `data/CANDIDATES.md` (wave fifteen) records what each source was and why.

### Changed

- **ADR 0008 (grade history) is accepted, 2026-10-22, and recording is still off.** The ADR, the
  README row and the roadmap paragraph now say accepted instead of proposed. The wiring is in
  `pages.yml` behind the repository variable `GRADE_HISTORY_RECORDING`, which defaults to off, so
  no grade is recorded until the variable is set.
- **Search-result copy for three endpoint pages, and a test that holds the limit.** The BCBS
  Michigan provider directory, Epic sandbox and Oracle Health (Cerner) pages now have titles
  of 60 characters or fewer and descriptions of 155 or fewer, with the grade filled in from the
  page's own data. The BCBS page also says, once and without a link, that its grade is for the
  developer FHIR API and not the member provider search, and the availability page defines
  "FHIR endpoint" in one sentence. The suffix rule now drops " | FHIR Scorecard" from any title
  that would pass 60 characters with it (it was 70), so some titles of 44 to 53 characters
  lose the suffix. No grade, score or method changed. `tests/test_page_titles.py` fails on an
  over-long title or description, a duplicate title, or a grade in a title that differs from
  the page's grade; pages already over a limit are named there and the list can only shrink.

- **The compliance report bundle's top tier covers up to 100 endpoints, up from 70.** The plan key
  is renamed `bundle_70` to `bundle_100`; the price stays $499 and the tier stays closed
  (`paymentsAvailable` is still false). No Stripe price existed, so none was migrated.
- **The readiness report's statements about the rule were read against the rule text.** The
  claims about which APIs CMS-0057-F adds and when are marked as checked against Federal Register
  document 2024-00895 on 2026-10-22. The compliance date now reads as the rule does (January 1,
  2027, or the rating period or plan year beginning on or after it), the January 1, 2026
  operational provisions are stated, and a sentence in `docs/compliance-bundle-plan.md` that
  listed the Provider Directory API among the additions is corrected.
- **The EHR kind is labeled "EHR vendor APIs and sandboxes".** Four of the new entries are
  production endpoints that a vendor prints for patient-facing apps, so "sandboxes" no longer
  described the group.
- **The install wording leads with PyPI, because 0.3.0 is there.** The v0.3.0 run of
  `pypi-publish.yml` (run 39371014052, 2026-10-20) uploaded `fhir-scorecard` 0.3.0 and read it
  back, and the MCP Registry lists `io.github.ChelseaKR/fhir-scorecard` 0.3.0 as active with the
  package `fhir-scorecard`. `server.json` records `pypi_first_upload: "0.3.0"` under `_meta`,
  `README.md` gains an Install section and `docs/mcp-registry.md` drops "prepared, not yet live",
  both keeping the tag and checkout installs for code that is not released yet.
  `tests/test_mcp_registry_manifest.py` now fails if the record is removed or the not-published
  wording returns.

### Fixed

- The landing page's dot map no longer runs past the right edge of its panel. A row with many endpoints (the 40 payer patient access APIs) wrapped nowhere and pushed its dots beyond the dark panel, and each row's count landed at a different horizontal position. The dot track now wraps and the dot column is capped at its share of the row, so rows of any length stay inside the panel and the counts line up. `tests/test_signal_map_layout.py` pins both rules.


## [0.3.0] - 2026-10-19

Thirty-eight commits since `v0.2.0`. The distribution now has a path to PyPI and to the MCP
registry: a publish workflow, a `server.json` that names the PyPI package, and a registry name
spelled the way the registry compares it. The site gained a CMS-0057-F readiness report, an
opt-in grade history, per-endpoint reports, resource and interaction pages, Atom feeds, and a
GA4 loader with a `/privacy/` page; the Fixed list corrects cohort and status wording that
claimed more than the record supports.

### Added

- **A PyPI publish workflow (`.github/workflows/pypi-publish.yml`).** Dispatched with an existing
  signed `vX.Y.Z` tag, like `release.yml`, and never fired by a tag push. It re-runs the shared
  tag authorization, the `make verify` gate and the secret scan at the authorized commit, then
  builds the sdist and wheel and checks that the tag, `pyproject.toml` and `server.json` name one
  version and that `server.json` lists this package on PyPI. It runs `twine check --strict`,
  confirms the registry's `mcp-name` marker is in the wheel's description, and smoke-tests the
  installed wheel (the CLI and an MCP `initialize` over stdio). The build job refuses to continue
  unless the `pypi` environment has a required reviewer; the publish job runs in that
  environment, holds the one OIDC permission, and uploads with Trusted Publishing, so no token
  is stored. A last job reads the release back from PyPI and compares file digests. The
  distribution is `fhir-scorecard`, which the project's name already is; nothing is on PyPI
  until the maintainer registers the pending publisher and approves the run.
- **`server.json` lists the PyPI package (`packages[]`), and `README.md` carries the registry's
  `mcp-name` marker.** The marker is how the registry confirms the PyPI project belongs to the
  server name, and the README is the PyPI description. `tests/test_mcp_registry_manifest.py`
  holds the manifest, the marker, `SERVER_INFO`, the package version and the publish workflow to
  one another, with a negative control for each comparison.
- Site search markup from a 2026-10-19 audit: a `BreadcrumbList` on every endpoint page that mirrors
  the visible breadcrumb, a `WebSite` on the home page, and a branded `404.html` (noindex, no
  canonical, not in the sitemap) in place of GitHub's default page. The endpoint `WebAPI` names the
  organization that runs the API as its provider instead of repeating the API's own name, and
  omits the property when no organization is on record. A title longer than 54 characters no
  longer gets the " | FHIR Scorecard" suffix, which pushed the endpoint name out of view.

- **A CMS-0057-F readiness report at `/cms-0057-f/` (ADR 0009).** Per payer-side endpoint, what
  its `/metadata` and SMART discovery documents declare about SMART Backend Services and Bulk Data,
  counted in five states that are never merged, plus a grouping by the software name the
  CapabilityStatement declares (`src/fhir_scorecard/readiness.py`). Not a grade, not a
  compliance determination, and no grade or weight elsewhere moves. Statements about the
  regulation are a closed list, each tied to words in this repository and marked unverified
  against the rule text, which the repository does not cite. Linked from the home page.
- **An opt-in, append-only record of the letter each run published, and a `grade_change` field
  (ADR 0008, proposed).** `grade --grade-history PATH` keeps one dated row per endpoint per run
  in a file of its own (`src/fhir_scorecard/grade_history.py`), schema-versioned, deterministic,
  and idempotent for a same-day re-run. With it, `api/endpoint/<id>.json` gains `grade_change`
  (`first_recorded`, `unchanged`, `changed` with a direction, or `not_observed_this_run`),
  `api/index.json` entries gain a compact copy, and `api/grade-history/<id>.json` lists the
  rows. A run that observed nothing is skipped when looking back and is never a fall. Without
  the flag nothing is read, written or published, so output is unchanged, and the daily
  workflow does not pass it. `data/history.json` still retains no grade.
- **OpenSSF Scorecard (`.github/workflows/scorecard.yml`).** Runs on every push to `main`, weekly
  and on dispatch, uploads its SARIF to code scanning beside CodeQL, and publishes to the public
  Scorecard API that the new README badge reads. Closes the Scorecard half of the ROADMAP's
  supply-chain item; signed dataset releases remain open.
- **Google Analytics 4 on the HTML pages, and a `/privacy/` page that says what it records
  (ADR 0006).** Per the owner's 2026-09-17 decision to run GA4 on every public site in the
  portfolio. `src/fhir_scorecard/analytics.py` holds the measurement ID (`G-5XE50LHZDJ`) and an
  inline loader that `site._shell` puts in every page's `<head>`. It loads nothing off
  `fhir.chelseakr.com`, so no local, test or CI build contacts Google, and nothing under Global
  Privacy Control, Do Not Track, or the new footer "Opt out of analytics" control, which is
  remembered in `localStorage` under `fhir-scorecard:analytics-opt-out`. Google signals and ad
  personalization are off, the three advertising consent settings are denied everywhere, and
  `analytics_storage` is denied by default in the EEA, the UK and Switzerland (cookieless pings
  there) and granted elsewhere. The data files, feeds, API tree and badges carry no script.
  This reverses the site's earlier "no analytics, no tracking" position; README,
  `docs/RESPONSIBLE-TECH-AUDITS.md` §C and the entity-report entry below were changed to match.
  `tests/test_analytics.py` runs the loader in Node and holds each guard with a negative control.

- **Why an endpoint did not answer is counted, not only stated (#117).** The endpoint page,
  `dataset.csv` and `api/endpoint/<id>.json` already published the condition each unreached
  endpoint ended in: 15 of the 15 endpoints no vantage reached on the 2026-09-13 publish. No
  surface *counted* it. `/coverage/` published its documented-unreachable population as one
  figure (6 organizations) and every cohort page published one "answered on this run" number, so
  an endpoint that answered HTTP 401 and an endpoint whose certificate does not verify were the
  same finding about a named organization.

  `/coverage/` now breaks that population down by the condition each listed surface was observed
  in on the publishing run. Recomputed against the 2026-09-13 publish, the 6 organizations list 7
  surfaces: 1 answered and declined the request, 4 answered with something that was not the
  document, 2 produced no answer. Cohort pages carry the same split within each category, which
  reaches 14 of the 15; the fifteenth belongs to no cohort and no frame row, and its condition
  stays on its own page. Conditions are counted over surfaces, never added to each other, and
  `coverage.subtotal` refuses any total spanning "declined" and "no document".

  **No reading is chosen.** Every heading describes what was observed and never why. Whether
  requiring credentials is a finding about the organization stays open, because
  `data/CANDIDATES.md` and `docs/SAMPLING-FRAME.md` §4 still disagree about a 401.

  **The record keeps the condition.** A `history.json` observation for a day an endpoint did not
  answer now carries its reconciled failure kinds; `/history/<id>/` and its JSON publish the kinds
  and the condition as separate fields; `/over-time/` reports an endpoint moving from one
  condition to another. Observations recorded before this carry no condition, say so, and can
  neither start nor end a move. No grade moves.

- **A free single-endpoint report, at `/endpoint/<id>/report/`.** The endpoint page answers
  "what is this endpoint's grade". This answers the question the organization responsible for
  the endpoint asks about itself: what did you observe, what did you *not* observe, and what
  would we have to change? One report per graded endpoint, linked from the endpoint page it
  describes, in the sitemap, indexable, built to print, and free - no paywall, no email gate,
  no sign-up. (It carries the site-wide Google Analytics loader added above, like every page.)

  **It carries the three states rather than flattening them.** Every check is published as one
  of: it ran, it was asked from every reporting vantage and answered by none, or it was never
  asked because nothing was retrieved for it to read. A dimension with no score says which of
  those produced the silence and, where part of its scale went unmeasured, how many of its
  points that was. Nothing renders an absence as a number.

  **The action list is built from observed findings only.** Ranked by the points each change
  would recover, each item naming the document element to populate, quoting the observation it
  came from, and linking the method and the spec clause. An endpoint no vantage reached is
  offered nothing at all, because a to-do list derived from an absence is the #135 defect with
  a larger blast radius - and `tests/test_entity_report.py` holds that against the rendered
  page, not against the object behind it.

  **Both vantage numbers travel with the reachability claim**: how many vantages reached it,
  how many reported, and how many networks those sit on, with every vantage's own row beneath.
  An endpoint reached from 1 of 3 is a different fact from one reached from 3 of 3, and hosts
  on one provider's network are one network's view sampled several times.

  **What this deliberately does not add:** a counter of its own for how many reports are read.
  When this shipped the site had no analytics at all; the site-wide GA4 page views added above
  now cover the report like any other page, and the report adds no event of its own. The demand
  signal is still an inbound request, and `/claim/` is that channel; the report links to it.

- **The interval arithmetic a published share needs, wired to nothing (#103).** The cohort,
  coverage and availability pages publish shares as counts over fixed denominators. They carry
  no uncertainty and no floor. `statistics.py` is the arithmetic that would attach both:
  a Wilson score interval at 95%, published as `method="wilson-score"`, with an optional
  finite-population correction and the clamp that keeps an interval containing its own point
  estimate. Ported from `mrf-honest`'s ADR 0007 so two published proportions in this portfolio
  mean the same thing, and narrowed to what this project can use.

  **No published figure moves, because nothing calls it yet.** Two of the three things needed to
  wire it are the maintainer's: the small-cell threshold, which is a statement about what this
  site refuses to say about *named organizations* rather than a number to copy from a sibling
  project; and four new published columns in `dataset.csv` and `api/`. So the module has **no
  default threshold** - `estimate_proportion` cannot be called without one - and every entry
  point returns either a `Proportion` carrying its own denominator and interval or a `Refusal`
  carrying the reason there is no number. There is no third outcome and no bare `float`.

- **What an endpoint declares about app-to-server access, observed and never graded (#97).**
  The two documents this project retrieves say more than the graded dimensions read.
  The SMART discovery document declares how a client may authenticate at the token
  endpoint, and which grant types, capability codes and scopes exist. The
  CapabilityStatement declares operations and the guides it instantiates. Whether an app
  can get a token without a phone call is exactly what those fields say. Six questions
  are now answered from the two documents on the endpoint page, in
  `api/endpoint/<id>.json`, in `check`'s terminal report and result JSON, and in the
  Action's job summary. The published `scorecards.json` does not change shape.

  - **Five answers, never two:** declared; not listed; not declared because the field is
    absent; unreadable; not retrieved. `token_endpoint_auth_methods_supported` is OPTIONAL
    in the retained SMART page, so a document without it has refused nothing.
  - **Measured over the live probes of 2026-09-10.** 34 of 81 endpoints served a readable
    SMART document. 14 declare `private_key_jwt`, 16 the `client_credentials` grant, 10
    `client-confidential-asymmetric`, and 5 a `system/` scope. 17 of 68
    CapabilityStatements declare an `export` operation and 14 instantiate the Bulk Data
    guide. A second reader of the raw JSON agrees with every count.
  - **`{}` is not "not an object".** Six live endpoints serve an empty JSON object as their
    SMART document. It now carries a true reason and is answered "field absent". It still
    grades exactly as before, as an unusable document.
  - **A document asked for and not served is not "unreadable".** `SMART_NOT_SERVED` replaces
    `parse_smart(b"")` on the two paths where a vantage requested the document and got
    nothing. It grades identically: a test holds the interop dimension byte-identical across
    all three fixtures and all five kinds.

  Not built, and both are the maintainer's: grading any of this (the issue's `S1`-`S4`
  family and its weights), and retaining the Bulk Data Access guide in `corpus/`. Until it
  is retained, the `export` question cites the retained CapabilityStatement page's
  definition of `rest.operation` instead of a quoted passage from that guide.

- **What a cohort's listed endpoints declare, counted within a category (#102).** Each
  cohort page links one census page per category it lists, at
  `/<cohort>/capabilities/<kind>/`. For every resource the listed endpoints declare, the
  page counts how many of them declare it and each interaction on it, from the same
  facts the endpoint pages and the grades are built from.

  - **Three populations, one denominator.** Every count is "n of D", where D is the
    endpoints with a readable declaration on the run, including any CapabilityStatement
    that declares nothing, because it was read. Endpoints whose document could not be read
    or was not retrieved are counted and named beside the census, never folded in: an
    endpoint nobody read has not declared an absence of anything.
  - **Within a category, never across one,** the rule the grades already keep.
  - **Counts, not percentages.** On the live record some categories in a state have one
    readable declaration, and "1 of 1" is what was observed. Whether to attach intervals
    and a small-cell floor is #103's decision, and nothing here takes a position on it.
  - **No code dropped.** R4's nine type-level interaction codes each get a column, and any
    other code a document declares is listed with its count.
  - Two plans on one surface count once, the same rule the cohort page's own count now
    keeps.

  Measured over the live declarations and the thirteen shipped cohorts: 25 census pages,
  none needing a second page, the largest 33,578 bytes against the 65,536-byte budget.

- **Each endpoint's declared resource and interaction matrix, as pages and as data (#102).**
  The capability transparency dimension grades whether a CapabilityStatement says what its
  server runs. The declaration itself was retrieved on every run and published nowhere. It is
  now `/endpoint/<id>/capabilities/` and `api/capabilities/<id>.json`, documented by
  `capabilities.schema.json`, and served by a new `declared_capabilities` MCP tool. This is an
  observation of what a publisher said, dated and hashed. Nothing listed is requested or
  exercised, and nothing on it is graded: a test strips every search parameter and operation
  from the three captured documents and asserts no dimension score and no field of the drift
  fingerprint moves.

  - **Four states.** Not retrieved, retrieved and unreadable, declares nothing, and declares
    something. The first two publish `null` rows and counts and a sentence, never an empty
    table or zeros. `capability.CapabilityFacts` already separated them with `observed`, and
    an empty matrix would have said "declares nothing" about all of them.
  - **One reader.** The page is grouped from the same flat rows the data carries, and those
    are built from the facts the grade was built from. The facts are kept at the point where
    grading has them, never re-parsed from a body. The expected counts in the tests are
    computed from the raw JSON by code that shares nothing with the extraction.
  - **Split by resource, never truncated.** Measured over the 68 documents the live probes
    retrieved on 2026-09-10, one row per (resource, interaction, parameter, operation), which
    is the issue's page shape, ran from a median of 599 rows to 6,755. That put even the
    median page past the 65,536-byte budget. The page carries one row per resource instead:
    51 of 68 fit on one page, 17 run to more, 86 pages in all, the largest 49,692 bytes. A
    page break never falls inside a resource. A resource too large for a page by itself is
    written with counts and says so, and every name stays in the data, so no third party can
    declare its way past the weight gate and stop the site publishing.
  - **`api/capabilities/`, not the issue's `api/endpoint/<id>/capabilities.json`.**
    `snapshot._collect` walks `api/endpoint` recursively, so that path would have put 14.2 MB
    into every dated snapshot without anyone deciding it. A test fails if a snapshot ever
    starts carrying the declarations.
  - **Both numbers, again.** A document that repeats a code on one resource declares it once
    and wrote it twice. The data publishes `interaction_entries_declared` beside
    `interaction_rows`, and entries that could not be read are counted, never listed and
    never silently dropped.

  The per-cohort aggregate the issue also asks for is its own change, the entry above.

- **Atom feeds of the observation record (#101).** The record has held a declaration
  timeline and an availability history for a month, and the only way to learn about
  either was to open the page. `fhir_scorecard.feeds` renders the same events as Atom
  1.0: `/feed.xml` site-wide, `/endpoint/<id>/feed.xml` per endpoint, and
  `/<cohort>/feed.xml` per cohort, written from the same `history.json` the pages are
  built from and reaching no network. Four entry kinds, kept apart exactly as the pages
  keep them: an endpoint entering the record, a declaration change, a **return** to a
  declaration already on record rendered as a return, and a move between answered and
  did not answer.

  Four properties are the reason the module exists rather than a template:

  - **No clock.** A feed is a pure function of the records and the origin. An entry
    carries the date the record holds; nothing in the module reads the time, so a
    rebuild from an unchanged record is byte-identical and republishes nothing.
  - **Ids are the tuple, not the address.** `tag:` URIs over
    `(endpoint_id, kind, date, digest)`, deliberately not derived from `--origin` — an
    id that moved when the site moved would look to every subscriber like a fresh copy
    of the whole history. The digest covers the event's content and not the endpoint's
    display name, so tidying a registry name republishes nothing and correcting a
    recorded fact does.
  - **Both numbers, on every feed.** Each states how many events it carries out of how
    many the record holds, and over what window. The site feed is capped at the newest
    100 and says so; a capped feed that did not would be a truncated dataset published
    as a complete one.
  - **Empty is a file that says why.** An endpoint with no recorded event gets a feed
    with zero entries and a sentence naming which of the two reasons applies — no
    observation at all, or observations and no event — rather than a 404.

  One thing the issue asked for is not built, and the absence is the finding: it asked
  for a transition into or out of "not observed" **with the vantages named**. An
  observation in `history.json` is `{"date", "up"}`, across all 1,617 entries the live
  record holds, so the vantages are not there to name. Availability entries say what
  the record says and state that it retains the reconciled answer only.

  `audit-site` grew the feed half of the site contract, with the same one-defect-per-test
  discipline the rest of it has: a feed the sitemap does not list, a feed that is not
  readable as Atom, an entry missing something Atom requires, two entries sharing an id,
  and an entry linking at a path the build did not write. Feeds are discovered by the
  Atom namespace rather than by a filename, and every `href` a page points feed
  autodiscovery at must be one of the feeds found, so a generator that stopped writing
  feeds cannot leave the audit examining nothing and reporting clean.

  Found by the new duplicate-id rule before anything was published: two member
  organizations of `florida-marketplace` (Cigna, Florida Blue) and two of
  `michigan-marketplace` (BCBS Michigan, Blue Care Network) each point at one shared
  published surface, so a cohort feed built per member reported one declaration change
  twice. Cohort feeds count an endpoint once. The cohort *page* still lists a row per
  member, which is right, because the row is about the plan.

### Changed

- **The MCP server name is `io.github.ChelseaKR/fhir-scorecard`, matching the GitHub login's
  case.** It was lower case in `server.json` and in `SERVER_INFO`, and the registry's namespace
  check is case-sensitive (modelcontextprotocol/registry#689, the same finding recorded for
  `gtfs-scorecard`). A client reading `serverInfo.name` now sees the registry spelling.
  `docs/mcp-registry.md` describes the listing as prepared, with the order it has to happen in.
- **Version statements move together to 0.3.0:** `pyproject.toml`, `__init__.py`,
  `CITATION.cff`, the README Status line, `server.json`, the pinned refs in `docs/ci-action.md`,
  and `uv.lock`.

### Fixed

- **The California cohort claimed a CMS-9115-F obligation for every member, and four are not
  obliged by membership.** `data/cohorts/california.json`, the 2026-08-15 findings write-up,
  the README and the eighth-wave log said every organization in the cohort is required by
  CMS-9115-F (85 FR 25510) to run these APIs. The rule reaches Medicaid managed care plans
  (42 CFR 438.242(b)(5)-(6)) and QHP issuers on the *federally-facilitated* exchanges
  (45 CFR 156.221); Covered California is state-based, as `docs/SAMPLING-FRAME.md` already
  said. Sharp Health Plan, Chinese Community Health Plan, Valley Health Plan and Western Health
  Advantage are on the Covered California list alone. The wording now claims the obligation
  for the Medi-Cal plans only, and each member carries an optional, validated
  `obligation_basis` (`medicaid-managed-care`, `qhp-federally-facilitated-exchange`, or
  `none-through-this-roster`, the last being a statement about the roster and not the
  organization). No member, count or classification changed.

- **Partnership HealthPlan's Patient Access 401 was described as "neither answers".** A 401 is
  an answer: the plan's own developer page says the production Patient Access API "is secure
  and requires an account with credentials to access". The member's reason now says the
  Provider Directory returns 404 and Patient Access answers but requires credentials, matching
  how Florida Blue's OAuth-gated 401 is described. Both URLs were re-checked on 2026-10-01
  (HTTP status only, no credentials) with unchanged results. The member stays
  `documented_unreachable` on the strength of the Provider Directory 404.

- **`live-integrity` read a merge as a publishing failure for six hours a day.** The
  sentinel compares the live site with `main`. `grade-and-publish` runs at 14:17 UTC and
  the sentinel at 20:07, so a change to a checked input merged in between is on `main` and
  not yet on the site: a 5h50m window every day, 24% of the clock and the working part of
  it, in which the two legitimately differ and the check called it a failure.

  It had 16 recorded runs and exactly one red, 2026-09-07, and that red was this: #120
  added the `failure_kinds` column at 16:24 UTC, after that day's 14:27 publish. The
  09-08 publish resolved it and the 09-08 run was green. One of one failures was a false
  alarm, which is how a sentinel teaches people to dismiss it — and the next red will look
  identical. It recurred on 2026-09-12 with #140 changing `assets/site.css` at 19:39, and
  went unrecorded only because a republish was dispatched by hand.

  The comparison was never the problem. `tools/verify_live_site.py` recomputes the expected
  bytes from the committed inputs on every run, so the digest has no false-positive mode of
  its own; the reference *timestamp* was the bug, not the reference *bytes*. Nothing is
  compared less, and "compare findings rather than a digest" was rejected for that reason:
  it would cost the asset-level precision that makes this check worth having.

  Two conditions are now told apart, using data both sides already held — the `generated_at`
  the freshness bound already parses, and the committer date of the newest commit touching
  a checked input:

  | condition | verdict |
  |---|---|
  | the publish ran after the commit and the bytes still differ | red, exactly as before |
  | no publish has run since the commit | pending publish: named, annotated, not a failure |

  The freshness bound is deliberately outside that split. A site past `--max-age-hours`
  fails whether or not a change is waiting for it, so a publish that had silently stopped
  cannot be excused by the next merge — which is the one failure that bound exists to catch.
  `tests/test_live_integrity_pending_publish.py` asserts that as its own case rather than
  only asserting the new pass.

  The dated paths are derived rather than listed from memory: they are the two files the
  check reads from disk plus the source of every `fhir_scorecard` module it imports, and a
  test fails if an import arrives without its file. `registry.py` joins the set that way —
  it is what turns `data/registry.json` into the endpoint identities being compared.

  `live-integrity.yml` now checks out full history, and that is load-bearing rather than
  tidy. A shallow clone grafts its oldest fetched commit into a parentless root, so at the
  default `fetch-depth: 1` every file in the tree reads as having been added at HEAD: the
  inputs would date to the newest commit on `main` whatever it touched, and *any* difference
  would be excused as a publish that had not run yet. The tool refuses a parentless answer
  for exactly that reason and keeps the difference red, so a shallow checkout cannot blunt
  the check — it only loses the distinction.

- **A cohort endpoint two plans publish through was counted twice.**
  `site.cohort_page` counted `(member, endpoint)` rows and labeled the result
  "endpoints listed", so an endpoint two member organizations both point at was
  counted twice, in that number and in "answered on this run" beside it. Measured
  against the live site and the live `dataset.csv` on 2026-09-10:

  | page | was | is |
  |---|---|---|
  | `/florida-marketplace/` | 17 endpoints listed, 15 answered | 13 endpoints listed, 11 answered |
  | `/michigan-marketplace/` | 6 endpoints listed, 4 answered | 5 endpoints listed, 3 answered |

  The curation is right and unchanged: `florida-marketplace` records Cigna
  Healthcare and Cigna Healthcare of Florida as two member organizations pointing
  at one published surface, and Florida Blue and Florida Blue HMO likewise;
  `michigan-marketplace` has one such pair in BCBS Michigan and Blue Care Network.
  Two legal entities answering the rule through one server is a fact about the
  roster, not an error in it.

  "Endpoints listed" counts endpoints, and the listings now have a labeled number
  of their own — `plan listings`, printed on the two cohorts where it differs from
  the endpoint count, beside the sentence saying why. The word in the label is
  "endpoints", the table under it is headed "Listed endpoints", and the number
  beside it counts probes, so reading one as listings and the other as endpoints
  would publish a ratio ("11 of 17") whose halves count different things — and the
  page's own description prints exactly that ratio.

  The table still carries a row per member, because the row is about the plan and
  a reader looking for their own plan has to find it. No other surface was
  affected: `coverage.classify` counts organizations, and every other consumer is
  keyed by endpoint. Found by the duplicate-entry-id rule the Atom feeds added,
  before anything was published.

  `test_every_shipped_cohort_publishes_the_counts_its_own_curation_implies` derives
  both figures from `data/cohorts/*.json` for all thirteen cohorts rather than
  pinning 13 and 5 as literals, and asserts underneath that at least one shipped
  cohort still exercises the rule — without that floor, editing the shared surfaces
  out of the roster would leave every assertion comparing a number with itself.


- **The pin gate read 1 of the 40 action references this repository runs.** The
  README's Security and Supply-Chain row says Actions are pinned to full commit
  SHAs. `tests/test_ci_action.py` held `action.yml` to that with its own copy of
  the 40-hex pattern, and nothing read `.github/workflows` at all. Measured
  2026-09-09: **39 of 40** references were ungated, including the ones in the
  jobs that publish the site, create a release, and write the history branch.
  All 40 are pinned today, so this is a claim nothing was holding rather than a
  live defect, and the gate is what was missing.

  The assertion now lives once, in
  `tests/test_workflow_shell_safety.py::test_every_action_reference_this_repository_runs_is_pinned_to_a_commit`,
  over the same file set the shell-safety checks already read, so a workflow
  added to one universe cannot be absent from the other. It carries three
  floors — a total reference count, a count outside `action.yml`, and a
  requirement that `action.yml` itself contributes one — because a pin scan
  that has stopped finding references reports the same clean result as one that
  read every file. `test_ci_action.py` keeps the premise the wide gate cannot
  check for itself, that `action.yml` references anything at all, and no longer
  compiles a second copy of the pattern.

  Comment lines are excluded, and that is load-bearing: `release.yml` explains
  the shipped interface in prose containing `uses: ChelseaKR/fhir-scorecard@vX.Y.Z`,
  a deliberately unpinned example of how a consumer writes the reference. A raw
  text scan reports the release workflow as unpinned over a line GitHub never
  executes. A second test pins that exclusion against the live file, so if the
  sentence is ever reworded away the filter stops exempting anything and says so.

## [0.2.0] - 2026-09-07

One hundred and fifteen commits since `v0.1.0`. The verb surface a consumer
pins grew — `claim`, `reverify`, and a `check` that grades an operator's whole
roster rather than one endpoint — and a run of fixes closed the same defect in
several places: a check the run could not make was raising the grade, a vantage
that reported no latency was read as the fastest one there is, and an
observation nobody made was counted as a day the endpoint answered. A
duplicated `timeout-minutes:` key had also made the release workflow
undispatchable since 2026-09-04; that is fixed here, with a strict-loader gate
so a repeated key cannot reach `main` again.

### Added

- **`fhir-scorecard claim` reads an add-endpoint submission; the issue form has been
  collecting one and nothing has ever read it.** The verb takes the rendered issue body,
  retrieves the same two discovery documents every other verb retrieves, compares the
  publisher against the submitted organization by the rule `reverify` already uses, and
  writes a proposal file and the text of an issue comment. It edits no registry, opens no
  pull request, and merges nothing.

  The submitted base URL is the only URL in this project chosen by an unauthenticated
  stranger, so the address boundary runs **before anything is requested**: `https` only, no
  credentials in the URL, not already a discovery path, and every address the host resolves
  to must be public — one loopback, private, link-local or reserved address disqualifies the
  host even when others are public, and a name that will not resolve is refused rather than
  attempted. `tests/test_intake.py` drives the whole verb with a fetcher that fails the run
  if it is called, so "nothing was requested" is asserted rather than assumed.

  Two limits are deliberate and are published rather than worked around. **The submitted
  documentation page is not retrieved** — reading it would mean requesting a page that is not
  one of the two discovery documents, which is an open decision on #118 — so it is carried
  through unchecked and recorded as *not retrieved*, and no proposed `verification` block
  rests on it. And **a claim whose CapabilityStatement was not retrieved proposes nothing at
  all**, because the other basis, `publisher_documented`, is defined by that same unread page.
  This is `reverify`'s rule one step earlier: a date nobody earned is never written, and an
  entry nobody observed is never proposed.

- **An availability observation nobody made was counted as one, and in the flattering
  direction.** `data/history.json` holds a rolling window of `{"date": ..., "up": ...}`
  entries, and both readers of it asked for truthiness: `drift._record_observation`
  counted `o.get("up")` and `archive.records` read `bool(item.get("up"))`. Every
  non-empty string is truthy in Python, so an entry carrying `"up": "false"` counted
  as a **day the endpoint answered** and raised a published availability percentage
  about a named healthcare organization; an entry with no verdict at all counted as a
  day it did not answer, which is a recorded outage no run ever observed.

  This is the coercion #116 removed from `vantage.probe_entry_failure`, one file over.
  It has not fired: `_record_observation` writes a real string and a real bool, so
  every entry this project has written is readable, and no published rate is affected.

  Both readers are now one, `drift.readable_observations`, and an entry that is not a
  measurement is dropped from **the numerator and the denominator both** -- because
  dropping it from the numerator alone would turn an unreadable record into a recorded
  outage. `MIN_OBSERVATIONS_TO_REPORT` is what stops that shrinking a window into a
  flattering one: a record that loses enough entries falls under the floor and
  publishes counts rather than a rate.

- **"Unreachable" was one label doing duty for several very different facts** (#117).
  `fetch.describe_error` already told a hostname that does not resolve apart from a
  certificate that does not verify, a timeout, a refused connection and a refused
  redirect -- and then flattened all of it into one free-text sentence and one
  boolean. A payer that gates `/metadata` behind registration and a payer whose
  public record is broken published identically, and nothing counted either
  population.

  `FetchResult` now carries `failure_kind` from a closed vocabulary:
  `authentication_required`, `forbidden`, `not_found`, `dns`, `tls`, `timeout`,
  `connection_refused`, `server_error`, `redirect_refused`, `unclassified`. The
  sentence is unchanged byte for byte -- `describe_error` reads the second half of a
  single ladder that returns both, so a classifier and a describer cannot drift apart
  on the first branch somebody adds to one of them.

  `unclassified` is a real member and is published as itself. A 415, a 429 or a 400 is
  an answer this project has no label for and gets that one, not the nearest-looking
  label; so does an unrecognized kind arriving in a probe file written by a vantage
  this project does not operate.

  `Consensus.failure_kinds` reconciles them under the rule the rest of the module
  already follows. Three vantages reporting three conditions is a disagreement, and it
  is published as all three -- in the data and in the sentence the endpoint page shows
  -- rather than resolved to whichever came first. One vantage reaching leaves it
  empty: a working endpoint belongs to no failure population, which is the 2026-08-05
  asymmetry one level down.

  Carried into `dataset.csv` (space-separated), `api/endpoint/<id>.json` (a JSON
  array) and the MCP `endpoint` tool, so an assistant asked about an endpoint graded
  *not observed* can say which of the two conditions it is in.

  **It decides nothing.** `data/CANDIDATES.md` calls a 401 "permitted but makes their
  conformance publicly unverifiable"; `docs/SAMPLING-FRAME.md` section 4 calls it "a
  defect in the public record". Both are defensible and they are not the same claim.
  This change makes the two populations countable and adds no wording that settles
  which reading is right -- no `/coverage/` copy, and no sentence anywhere about a
  payer having chosen anything.

  **No grade moved.** `tests/test_failure_kinds.py` pins every fixture endpoint's
  letter and three dimension scores as literals read off `main` at 6235d71, and states
  in terms that all three fixtures are reachable -- so the pin holds the invariance and
  is not evidence the classification works.

- `_verify_message` reads `verify_message` and `reason` defensively when describing a
  certificate failure. Both are set whenever the `ssl` module raises, so no run has hit
  this; the describing path runs inside an `except` block, and an `AttributeError`
  there would end the run for every endpoint after it.

- **`fhir-scorecard check --registry`, for an operator with more than one endpoint,
  with `--junit` and `--sarif`.** `check` graded one base URL, so a payer with
  Patient Access, a provider directory and a sandbox scripted around the single
  form. The registry file is the same shape as `data/registry.json` minus the
  verification blocks: an operator checking endpoints they already run publishes no
  attribution, so there is no verification claim to record, and a `verification`
  block is refused rather than ignored so nobody writes a record nothing reads.
  Each entry may carry its own `min_grade`, overriding the run-wide one. Nothing
  under `data/` is read or written, and grading is unchanged: the registry path
  calls the same grader the single-endpoint check does.

  `--junit` writes a testsuite per kind and a testcase per endpoint and dimension;
  `--sarif` writes SARIF 2.1.0 with one result per finding, each carrying the
  specification passage it cites and a rule catalog derived from the run rather
  than hand-kept. Neither carries a timestamp, so two runs over the same documents
  produce the same bytes.

  The severity contract is the load-bearing part, and it is easy to get wrong in a
  new renderer. A `Finding` that was never made carries `ok=False`, because a
  boolean has no third value; `observed` is what says whether the check ran. A
  renderer that read `ok` alone would report every check this run could not make as
  a check the endpoint failed, which is the defect that once moved a published
  letter from F to D, arriving by a new route. So an unmade check is a `skipped`
  testcase naming the vantage and a SARIF `note` with severity `not observed`, and
  a dimension that is partly measured names only the checks that actually failed
  while stating separately that the picture is incomplete.

  An endpoint this run did not reach is reported as not measured throughout rather
  than as a failure, on the ground `gate.py` already states: an unreachable
  endpoint is a fact about the network path as much as about the endpoint, and a
  build that goes red for it is blaming the endpoint for the runner. The exit code
  still answers only the thresholds the caller set, as the single-endpoint check
  does. The run's summary counts graded and unreached endpoints separately, so a
  run that reached nothing cannot print a clean-looking roll-up over no
  measurement; `--min-grade F` is the documented way to make an unreached registry
  fail on purpose, since a threshold cannot be evaluated without a grade.

- **`fhir-scorecard diff`, which says what changed rather than that something did.**
  `drift.py` records that a declaration moved and which fingerprint keys moved
  with it, which is the right detail for a timeline and the wrong detail for the
  person who has to act on it: `resource_count: 26 -> 25` does not say which
  resource left. The verb takes two artifacts, works out what they are from their
  content rather than their filename, and prints the difference in words with the
  spec clause beside each line, so a removed interaction reads as
  `Coverage search-type: interaction no longer declared`. Each side may be a
  retrieved CapabilityStatement, a SMART discovery document, a `scorecards.json`,
  or a probe artifact. `--format json` for machines. It requests nothing, stores
  nothing, and exits 0 whatever it finds; `--fail-on-regression` is the operator's
  opt-in, and it is narrow on purpose.

  Three things it refuses to say, each of them a version of publishing an absence
  as a measurement. A document that could not be read diffs as unreadable against
  anything, carrying the reason and no field-level claims at all, because
  comparing an unreadable document's empty facts against a good document's would
  report every resource as withdrawn by a server that is still serving them; the
  invariant is enforced in `DiffReport` itself, which refuses to hold changes when
  it is not comparable. A key absent on both sides is never mentioned. And two
  artifacts recorded from different vantages are reported as exactly that, with
  `vantage.reconcile` named, never as a change the endpoint made. In the same
  spirit a dimension that stopped publishing a score is reported as not comparable
  rather than as a fall, and does not trip `--fail-on-regression`, because calling
  a lost measurement a regression is the defect `grading.letter` was rewritten to
  stop making.

  `drift._diff` is now `drift.fingerprint_changes` and the verb calls it, so there
  is one implementation of "what moved between two fingerprints" and the recorded
  timeline and the verb cannot drift apart; a test asserts they are the same
  object rather than two copies that agree today. `CapabilityFacts` gained
  `resource_interactions`, which is what lets a diff name the resource that lost
  `search-type`. It is deliberately not part of the drift fingerprint: that field
  list is explicit, and widening it would rewrite what every stored observation
  means.

- **A share card on every page, and a rule that keeps it honest.** A technical
  SEO audit found the site publishing `og:title`, `og:description`, `og:type`
  and `og:url` and no `twitter:card`, so a link shared anywhere on X rendered
  as a bare URL rather than as the page's own title and description. Every page
  now also carries `og:site_name`, `og:locale`, `twitter:card`,
  `twitter:title` and `twitter:description`, all from `_shell`, so the whole
  site gained them at once.

  The audit gained `SOCIAL_CARD_INCOMPLETE` with them. A card is copy this site
  publishes and never rereads, so the rule is not that a page must have one but
  that a page declaring any of it declares all of it, and that its title,
  description and url are the page's own rather than a second set written for a
  card. Demonstrated firing by deleting one tag, by replacing a description with
  copy the page does not carry, and by pointing a card at another page.

- **Organization pages publish the organization they are about.**
  `audit.REQUIRED_JSONLD_FIELDS` had promised an `Organization` contract since
  the site contract was written, and no page had ever emitted one, so the
  promise was unkept and unkeepable: no page could fail a rule about a type no
  page carried. `/org/<slug>/` now carries an `Organization` block with the two
  properties already visible on it, the registry's name for the organization and
  the address the page answers on. No grade, rating or review appears in it: a
  grade is an observation of a surface, not a property of a company.

  The fixture registry is three endpoints from three different organizations, so
  it built no org page and the new tests would have had nothing to read. A
  fixture derives one by copying an endpoint's captured discovery documents under
  a second id whose name shares the organization prefix, which is the shape the
  real registry has.

- **Dated dataset snapshots (ROADMAP phase 13).** `fhir-scorecard snapshot <site> --out <dir>
  --date <date>` copies a build's machine-readable dataset - `dataset.csv`,
  `dataset.schema.json`, `scorecards.json`, `api/index.json`, and the per-endpoint and
  per-history API files - into a dated directory with a manifest recording every file's size and
  SHA-256. Not the pages: a page is a rendering that changes when the templates do, and the
  dataset is what somebody would cite. Two builds of one site are byte-identical, a dated
  directory is written once rather than overwritten, and a dataset file the build did not carry
  is named in the manifest's `missing` list rather than silently skipped.
  `fhir-scorecard verify-snapshot <dir>` checks a snapshot against its manifest in both
  directions and fails on a changed byte, a changed length, a deleted file, a file added after
  the fact, and a manifest that is missing, unreadable, or records nothing. The manifest is
  plain JSON of relative path to size and digest, checkable with `sha256sum`. **Signing and
  tagging remain a maintainer action and are deliberately not automated**: releases here are cut
  only from an SSH-signed annotated tag verified against `.github/allowed_signers`, and a
  workflow that published an unsigned snapshot would be a release path skipping the control
  every other release passes.

- **The conformance-over-time report (ROADMAP phase 12).** `/over-time/` partitions the
  observation record by calendar month and reports, for each: who was observed, who entered the
  record, who answered every check and who missed at least one, what changed in what they
  declare, and what they returned to. It is recomputed on every publish and stores nothing, so
  it is regenerable byte for byte from the record, which a test asserts. A month with no
  declaration change says so rather than printing an empty table, and an endpoint not observed
  in a month appears in neither the answered-every-check column nor the missed-one column,
  because folding it into the second would report this project's own gap as the endpoint's.
  Two halves stay open on purpose and both are stated on the page: the narrative front door is
  a piece of writing and is not generated, and the report cannot say whether grades moved
  because `history.json` has never retained a grade. A test asserts that the committed history
  genuinely holds no grade, so the limitation fails the build if it ever stops being true.

- **The coverage tracker (ROADMAP phase 11).** `/coverage/` assigns every one of the 176
  state-issuer organizations on CMS's QHP Landscape PY2026 Individual Medical frame to exactly
  one of four populations and never adds two of them together: publishes a base URL a
  CapabilityStatement was retrieved from (13), publishes one that did not answer (2), was
  reviewed and publishes none a stranger could read (15), and not yet reviewed (146). The
  fourth is a fact about this project's progress, never about an issuer, and the rule is
  enforced rather than trusted: `coverage.publishing_rate` raises if handed a set containing an
  unreviewed organization instead of dividing by it. Frame rows are joined on
  `(state, issuer name)`, read from the committed cohort roster CSVs, because the frame's unit
  is a state-issuer: joining on the issuer name alone credited 23 states with a review that
  only Texas and Florida received. `CohortMember` gains `roster_name`, the join key, kept
  verbatim as the roster's publisher prints it. A build with no frame omits the page and its
  link entirely rather than publishing zero in every population.

- **The availability page (ROADMAP phase 10, ADR 0005).** `/availability/` orders the endpoints
  with at least `drift.MIN_OBSERVATIONS_TO_REPORT` recorded observations by measured answered
  share, within each registry kind and never across one, and names the endpoints below the
  floor with their counts and how many more observations each needs. The floor is applied per
  endpoint rather than across the registry, because the roadmap's registry-wide condition never
  arrives: each curation wave adds endpoints at zero observations and resets it. The exclusion
  is measured on both sides rather than asserted - 30 of 45 endpoints above the floor on the
  live record on 2026-08-27, and every one of the 19 endpoints in the committed seed below it,
  which a test asserts against the committed file. A below-floor endpoint is never given a
  share and never given a position; with nothing above the floor the page says nothing is
  ordered yet rather than ranking a two-day record. Position is a property of the table and is
  not stored on a record, so an endpoint that leaves the table takes no position with it.

- **The declaration timeline (ROADMAP phase 9).** Each observation record now shows when the
  endpoint changed what it declares and what changed, dated and in the order `history.json`
  recorded it, with the count on the archive index and the same data in
  `api/history/<id>.json` as `declaration_changes`. Declarations an endpoint has returned to
  are a separate section and a separate JSON array, `declaration_returns`, carrying how many
  times and over what window; they are never merged into the changes, because a consumer that
  concatenated them would read one backend alternating as nine releases. An endpoint that has
  never changed says so, and an endpoint that has never been observed says *that* instead,
  because "nothing changed" over no observations is a claim made from no evidence. An event
  with no date is dropped rather than dated "unknown": a timeline row that cannot say when is
  filling space.

- **The observation record, made browsable (ROADMAP phase 8).** `/history/` publishes what the
  `capability-history` branch has been accruing since 2026-08-05 and nothing derived beyond
  counting: an index with the window the record covers, one page per endpoint listing every
  observation with its date and whether the endpoint answered, and `api/history/<id>.json`
  beside each. Two refusals are enforced in `fhir_scorecard.archive` rather than left to the
  templates. An endpoint with no observations says so and renders no table, no zero and no
  percent. A rate is published only at or above `drift.MIN_OBSERVATIONS_TO_REPORT`, which is
  fourteen; below it the raw counts appear with how many more observations the record needs,
  and `answered_percent` in the JSON is `null` rather than `0`, so a consumer cannot read
  "not enough observations" as a real zero. The index names the below-floor population instead
  of dropping it, because an endpoint missing from a table reads as an endpoint nobody watched.
  A record written by a fixture run is labeled as such on the page.

- **Accessibility and transfer-size budgets as merge gates (ROADMAP phase 7, ADR 0004).**
  `fhir_scorecard.accessibility` runs twelve mechanical rules over every built page. Eight
  name the WCAG 2.2 Level A success criterion they implement: language of page (SC 3.1.1),
  page titled (SC 2.4.2), a top-level heading (SC 1.3.1), alt text present on every image
  (SC 1.1.1), an accessible name on every control and link (SC 4.1.2, SC 2.4.4), and id
  references and same-page fragments that resolve (SC 1.3.1, SC 2.4.1). The other four are
  this project's own rule rather than a criterion and say so in the text of the finding:
  unique page titles, no duplicated id, no skipped heading level, and a main landmark. The
  last two are worth checking on a site generated from one template set, and neither is a
  Level A requirement - SC 1.3.1 is satisfied by structure that is programmatically
  determined however the heading levels are numbered, and SC 2.4.1 Bypass Blocks is satisfied
  by a skip link to any target - so neither wears a criterion number. `fhir_scorecard.weight` enforces two transfer-size
  budgets, one on each page's own bytes and one on the subresources more than one page links,
  counted once; both numbers were measured from the published site on 2026-08-27 rather than
  chosen. Both families run inside `audit-site`, so both gate a merge and a publish.
  ADR 0004 records why a Lighthouse score is not the gate - it is a weighted average of a
  moving rule set, it is not deterministic, and it needs a browser and an npm toolchain in a
  package with no runtime dependencies - and lists what a browser would catch that this cannot:
  contrast as rendered, focus order, visible focus, computed ARIA roles, reflow, and whether an
  accessible name is any good. The assistive-technology review stays open;
  `docs/RESPONSIBLE-TECH-AUDITS.md` section E now says which half of it this closed.

- **The site contract, and a gate that enforces it (ROADMAP phase 6).**
  `fhir-scorecard audit-site <dir> [--origin]` reads a built site and reports every way it
  breaks the properties this project publishes about it: a page the sitemap omits, a sitemap
  entry no file answers, a sitemap entry off this origin, a missing or duplicated or
  misaddressed canonical, structured data that does not parse or omits a field this site
  promises for its `@type`, a link or subresource pointing at a path the build never wrote,
  a page no path of internal links reaches, and a `robots.txt` that does not name this
  sitemap. Twelve codes, each documented in `audit.FINDING_CODES`, each with a test that
  builds a real site, breaks exactly that property, and asserts the rule fires. The publish
  workflow runs it against the real build before the artifact is uploaded, so a site that
  fails the contract is not deployed; the deploy job depends on the job that audits.

### Fixed

- **The MCP server told every client it was version `0.1.0`, and would have gone on saying
  so.** `mcp.SERVER_INFO` carried a hand-typed `"version": "0.1.0"` literal — correct on the
  day it was written, and the one version statement in this repository that nothing compared
  to `pyproject.toml`. `__version__`, `CITATION.cff` and the README's Status line are each
  gated against the packaging metadata; `serverInfo` was not, so this bump would have shipped
  a server introducing itself as the previous release, with no way for a client to tell. It
  now derives from `__version__`, and `test_initialize_reports_the_packaged_version` reads
  `pyproject.toml` directly, so a future change that stops deriving it is caught rather than
  a change that merely re-copies the literal.

- **A vantage that reported no latency was read as the fastest one there is.**
  `vantage.load_probe_files` read the field as `int(entry.get("elapsed_ms") or 0)`, so an
  entry carrying no `elapsed_ms` -- or `null`, or a string, or a float -- arrived as
  **0 ms**. `reconcile` puts every reachable probe's `elapsed_ms` into a median, and
  `grading` bands that median at 3000 ms and 8000 ms for R2 (40 points, 20, or 0). Zero is
  below every band, so a latency nobody recorded was not merely wrong: it was the best
  possible reading, it pulled the median down, and it pushed the grade up. Absence
  published as a measurement, in the direction that flatters the endpoint.

  The same function read reachability as `bool(entry.get("reachable"))`. Every non-empty
  string is truthy in Python, so an entry carrying `"reachable": "false"` -- what a
  hand-written file, or a writer in a language that stringifies its JSON booleans,
  produces -- counted as reached.

  **Neither has fired yet, and both were about to become live.** `write_probes` serializes
  a dataclass, so every probe file this project has written carries a real boolean and a
  real integer, and every current grade is unaffected. The path that activates them is #100
  and #86: a vantage this project does not operate, posting a probe file for the publishing
  run to admit. A file from a foreign writer is exactly the input those two coercions were
  waiting for, and it would have arrived at a published grade rather than at an error.

  `probe_entry_failure` now decides whether an entry is a measurement at all, and an entry
  that is not one is skipped -- under the rule the loader already stated for whole files:
  losing one vantage degrades the consensus, it does not abort the run. An endpoint that
  loses every vantage this way is *not observed*, which this project renders as itself and
  never as unreachable or as a zero. Each skip is printed to stderr, because a probe that
  vanished silently is indistinguishable from one that was never sent.

  Every refusing branch is exercised directly rather than only through a broken file, and
  the parametrized table includes `elapsed_ms: true`, which is an `int` in Python and would
  have passed a bare `isinstance(value, int)` as 1 ms. Two pre-existing refusals in the same
  loader -- a file whose top level is not an object, an entry that is not an object -- had
  no test and now have one.

- **The conformance-over-time report presented the limits of its own window as facts about the
  endpoints.** Both edges of the window were unstated, and both read as findings.

  The far edge: the months come out of `record.observations`, which `drift` bounds at 120 -
  roughly four months of daily runs - while `first_seen` is written once and never advances.
  After enough runs every endpoint's first sighting falls permanently outside the retained
  window, and every section renders *"No endpoint entered the record this month"*. Each of those
  sentences is true of its month; the run of them reads as though nothing ever joined this
  project. The page now counts the endpoints that entered before the earliest month it covers
  and says so, in the report summary and in the qualified sentence itself, so a reader meets the
  reason where they meet the empty section. Where the window still reaches every first sighting
  the count is zero and nothing extra is printed, which is asserted from that side too.

  The near edge: the last month covered runs only to the most recent observation on the record,
  so its counts were a part of a month set beside whole ones with nothing saying which. The page
  now names that date. Both figures come from the record and not from a clock -
  `test_the_report_reads_no_clock` parses the module and fails on a `datetime`/`time` import or a
  `now`/`today` call - which is what keeps the report regenerable byte-for-byte.

- **The guard on the report's grade claim only looked one level deep.**
  `test_the_committed_history_really_does_not_retain_a_grade` is the whole basis for the page
  saying it cannot report grade movement, and it scanned top-level entry keys only. A grade
  written inside `fingerprint` - the one place in the file that already holds per-run declared
  facts, and so the likeliest place for one to arrive - passed it. Measured by planting
  `fingerprint.grade` in a copy of the committed history: the old scan found nothing, the
  recursive scan finds it. The guard now walks the whole structure and asserts it reached the
  nested entries, so it cannot pass by looking at less than it claims to.

- **`ROADMAP.md` phase 12 promised three things the report does not ship.** *"Which endpoints
  changed grade"*, *"what the graded population looked like at the start of the window"* and
  *"what share of the registry was observable throughout"* were still written as delivered. The
  first two cannot be computed from a record that has never retained a grade, which the page
  states plainly; the third names a period a bounded rolling window stops covering. Phase 12 now
  records what ships and what does not, and why, rather than leaving the roadmap claiming more
  than the page.

- **The Bedrock default named a model this project has never been able to invoke.**
  `DEFAULT_BEDROCK_MODEL` was `global.anthropic.claude-sonnet-5`, and the AWS account these evals
  run on is not entitled to Sonnet 5 on Bedrock: `InvokeModel` returns `AccessDeniedException`
  while the entitlement API reports the model AUTHORIZED, so entitlement can only be established
  by invoking, never by querying. Anyone taking the Bedrock path without an explicit
  `FHIR_AI_MODEL` got a 403 - and Bedrock is the path this project's own evals take. The single
  recorded run in `evals/ai/results/` is on `global.anthropic.claude-sonnet-4-6`, which is now
  the default; the README's example no longer needs to override it.

  The Anthropic API default stays `claude-sonnet-5`. **The two are deliberately different and
  reconciling them is the mistake**: raising Bedrock to match breaks it again, and lowering the
  Anthropic default holds a third-party deployer with ordinary API access back a model generation
  for an entitlement problem that is not theirs. The reason is in the module docstring beside
  both constants, and `test_the_two_providers_default_to_different_models_on_purpose` pins both
  so a tidy-up fails the build. A second test checks the Bedrock default against the committed
  eval results, so it stays a model something has actually completed a call on.

- **A return whose dates the record does not hold was published as though it had them.** The
  refusal that drops an undated declaration *change* rather than dating it `unknown` was
  one-sided: it was never applied to returns. `drift._apply_alternation_rule` rebuilds a log
  written before the alternation rule, and where it cannot re-derive a date from the record it
  writes the literal string `unknown` into `first_return`, `last_return` or `state_first_seen`.
  Both readers checked `isinstance(value, str)`, which that sentinel passes, so the endpoint page
  could render *"unknown to unknown: returned 9 times to a declaration first observed unknown"* -
  a window and a count, with no window behind either. `drift._alternation_lines` had a second
  route to the same place: it formatted the fields through `dict.get`, so a key that was missing
  altogether printed as the literal `None`, on a line rendered verbatim on the endpoint page and
  in the single-file report.

  `drift.UNDATED` names the sentinel and `drift.undated` is now the only way anything reads these
  fields, so the writer and the readers cannot disagree about its spelling. A missing key, a
  non-string and the sentinel are one fact - this record cannot say when - and a return whose
  window is not on the record is dropped, exactly as an undated event has always been.
  `state_first_seen` is treated as the detail it is rather than as the window, for the reason a
  change with no detail still keeps its date: it becomes `None`, the page says the record does
  not date that first sighting, and `api/history/<id>.json` carries `null`. It used to default to
  the string `"an earlier run"` - a phrase this project supplied and then rendered as *"first
  observed an earlier run"*, which reads as something that was observed.

  Latent rather than live: neither `data/history.json` nor the 2026-09-01 state of
  `capability-history` holds a sentinel or a missing field in any of its alternation records, so
  nothing wrong has been published. It is reachable from a legacy-shaped entry, which is the
  only input `_apply_alternation_rule` runs on at all.

- **An endpoint that has never once answered was told its declaration had not changed.** The
  declaration timeline's empty case keyed on whether any observation existed, not on whether
  any observation *answered*. A declaration only exists on a run where the endpoint answered,
  so an endpoint probed daily that never answered has no fingerprint on the record, no events,
  and an empty timeline for a reason that has nothing to do with its publisher. Five of the
  forty-five endpoints in the live record are in exactly that state - 8 to 10 observations,
  zero answered, no `fingerprint` key at all - and five record pages would each have carried a
  claim about a publisher's declaration drawn from zero successful reads of it. There are three
  empty timelines, not two, and each now says which one it is. Same invariant as *"an endpoint
  that answered with nothing was published as though it had never answered"*: the absence of a
  measurement is never a measurement of stability.

- **The coverage tracker published one state's review under another state's heading.** Frame
  rows are joined on `(state, issuer name)`, but that key was applied only to whether a row
  counted as reviewed; the member whose prose got published was looked up by `roster_name`
  alone, across every cohort at once. Three roster names sit in both the Texas and the Florida
  cohort - Cigna Healthcare, Molina Healthcare, UnitedHealthcare - and `load_cohort_dir` sorts
  by filename, so `texas-marketplace.json` loaded last and won all three. Molina Healthcare's
  two exclusion reasons are findings about two different developer portals, and Florida's row
  published Texas's while Florida's own finding went nowhere. The lookup is now keyed on the
  pair on both sides, and `read_reviewed_rows_by_cohort` keeps each roster's rows attributed to
  the cohort that reviewed them, so a member can only ever answer for its own cohort's rows.
  The four population counts, the state table and the 13-of-30 rate are unchanged; what changes
  is which review each row publishes.

- **Two accessibility rules cited a WCAG criterion that does not require them.**
  `A11Y_HEADING_LEVEL_SKIPPED` cited SC 1.3.1 and `A11Y_NO_MAIN_LANDMARK` cited SC 1.3.1 and
  SC 2.4.1. SC 1.3.1 Info and Relationships asks that structure conveyed through presentation
  be programmatically determined, which an h1 followed by an h3 already is; SC 2.4.1 Bypass
  Blocks asks for a mechanism that bypasses repeated blocks, which a skip link provides
  whatever it points at. No Level A criterion requires sequential heading levels or a `main`
  landmark, and axe-core tags both of the equivalent rules `best-practice` rather than
  `wcag2a`. Both rules are worth running on a site generated from one template set, where each
  is a generator defect, so both are kept and both now declare themselves this project's own
  rule the way unique page titles and duplicate ids already did. **Eight** of the twelve name a
  criterion; **four** are this project's own, and a test pins the split so a description string
  cannot drift back. No rule's logic changed and no finding changed; only what each cites.
  `README.md`, `CHANGELOG.md`, `ROADMAP.md`, ADR 0004, `pages.yml` and
  `docs/RESPONSIBLE-TECH-AUDITS.md` corrected to match.

- **Twelve organization pages were published, listed in the sitemap, and linked from nowhere.**
  `/org/<slug>/` pages are built for every organization with more than one surface, and no
  page on the site carried a link to one: confirmed on the live site, whose sitemap lists
  twelve of them while the home, category, endpoint, cohort and method pages contain zero
  `href="/org/`. A crawler that follows links never reached them, which is the definition of
  the orphan the roadmap asked to rule out. An endpoint belonging to a multi-surface
  organization now carries that organization in its breadcrumb, so every organization page is
  reachable from each of its own endpoints. Found by the new audit on its first run against a
  site containing an organization page.

- **AI narration outside the graded path (ADR 0003, 2026-08-21).** `fhir-scorecard narrate
  --endpoint <id> [--language es]` explains one published scorecard in plain language. The
  grade and findings are inputs the model cannot change; it is shown only passages from the
  specification page each finding cites, every claim must quote them verbatim, and
  `fhir_scorecard.ai.corpus` verifies each quote against the retained copy before the claim is
  shown, withholding and counting the rest. The prompt forbids characterizing the organization
  or naming regulators, and the output label says what the verification does and does not
  establish. `corpus/SOURCES.json` retains the four cited HL7 pages (FHIR R4 `http.html` and
  `capabilitystatement.html`, SMART App Launch conformance, US Core home; CC0) with hashes and
  retrieval dates. The `anthropic` SDK arrives as an optional `ai` extra that only this layer
  imports; `make sync` and `make audit` cover it. The MCP server gains one deterministic tool,
  `cited_passages`, returning each finding with the verbatim passages of its cited page; it
  still calls no model. `python -m fhir_scorecard.ai.eval` measures grounding; the recorded
  run on Amazon Bedrock `global.anthropic.claude-sonnet-4-6` over all 19 published scorecards
  produced 138 claims, 138 shown with verified citations, 0 withheld
  (`evals/ai/results/`). A verified citation proves the passage exists, not that the sentence
  reads it correctly; no person has reviewed the prompt or the Spanish output. `README.md` and
  `docs/RESPONSIBLE-TECH-AUDITS.md` now say that grading, the site, the Action, and the MCP
  tools call no model, rather than that the project has "no LLM or model component".

### Changed

- **`narrate` refuses, before calling the model, a record that offers nothing to cite
  (#47).** Every claim must cite an offered passage, so a record with no graded dimensions, no
  findings, or findings whose cited page the corpus does not retain could only produce claims
  that are all withheld; Gauntlet observed exactly that on 2026-08-22, with 802 input tokens
  spent per language to show nothing. `narrate()` now returns a `Narration` with
  `status: not_narrated`, the reason (`no dimensions`, `no findings`, or `no passages
  offered`), `model_called: false`, and zero tokens, and the CLI prints that outcome. The eval
  records such records under `not_narrated` with `records_not_narrated` in the summary and
  keeps them out of the grounding fractions, since zero claims generated is the absence of a
  narration, not a perfectly grounded one. `tests/fixtures/ai/not-narratable.json` holds the
  three shapes, the first being the record Gauntlet submitted.

- **The site is styled by the U.S. Web Design System, vendored and served same-origin.**
  USWDS 3.14.0 - the stylesheet, its fonts and icons, and the two scripts its header needs -
  ships inside the package (`src/fhir_scorecard/assets/uswds/`, provenance and trim rule in its
  `VERSION.txt`) and the build copies it to `/assets/`, so the pages adopt the design system in
  full while remaining what they were: static HTML with no third-party subresource. Header,
  navigation, footer, tables, buttons, breadcrumbs, alerts and the summary box are USWDS
  components; the domain visualizations nobody's design system has - grade marks, the signal
  map, dimension meters - keep their own small stylesheet written in USWDS design-token values.
  Because the system is best known from federal sites, the footer of every page now states in
  words that this is an independent open-source project and not a government website. The
  600-line inline stylesheet is gone; pages link two same-origin files instead.
- **The canonical origin is <https://fhir.chelseakr.com/>.** The site had lived at
  `chelseakr.github.io/fhir-scorecard`, a project path under a shared user domain, which made
  the canonical URLs a hosting detail rather than a name the project controls. The DNS record,
  the GitHub Pages domain with its certificate issued, and HTTPS enforcement all exist as of
  2026-08-19; GitHub redirects every old URL to the new origin, so nothing published breaks.
  The site build's default origin, the daily workflow's `--origin`, `CITATION.cff`, the issue
  template links and the living docs now print the new origin. Dated findings and ADRs keep the
  URLs they were written with - they are records of what was said on a day, and the redirect
  keeps them live.

### Fixed

- **Internal links follow the hosting shape instead of hardcoding one.** Every internal href
  and src was written with a literal `/fhir-scorecard/` prefix - correct for exactly one
  hosting shape, the GitHub project page, and wrong the moment the site started serving at the
  root of `fhir.chelseakr.com`, where every internal link pointed at a path that exists only on
  the old host. Links are now written site-root-relative, and an origin that carries a path
  gets it prepended mechanically at render time, so both shapes render correctly and a test
  pins each. Absolute URLs (the GitHub repo links) are never rewritten. When a server answers
  `/metadata` with HTTP 200 and a body that is not a CapabilityStatement — an `OperationOutcome`,
  a sign-in page from an authenticating gateway, a search `Bundle`, an empty body — the two checks
  that read a CapabilityStatement (I1 profiles, I3 declared security) used to run anyway, against
  a parse result whose fields were dataclass defaults, and publish "no profile canonical declared
  in rest.resource.supportedProfile, rest.resource.profile, instantiates, imports, or meta.profile"
  and "no OAuth security service declared". I1's message names five elements as checked; none of
  them existed to check. Both rendered on the endpoint page beside a spec citation under a named
  organization, which is the exact shape of claim the project forbids itself and had already
  removed once, for unreachable endpoints, in the v0.1.0 line. `grade_transparency` had always
  handled the same input honestly with a single T0 finding; `grade_interop` now does the same with
  **I0**, which carries exactly the points I1 and the applicable I3 would have carried. **No
  dimension score and no letter changes**, in either direction, for any input: this corrects what
  the site says, never what it scores. SMART discovery is a separate retrieval and is still graded
  on its own evidence, so an endpoint whose CapabilityStatement is unreadable still gets credit for
  a SMART document it does publish. No endpoint in the current registry returns such a body, so
  nothing published today changes; the registry grows one payer developer portal at a time, and
  the shape is ordinary enough that it would have arrived.


- **One flapping endpoint no longer eats the drift log.** Measured on the published history at
  2026-08-19: 27 capability-change events across 30 endpoints, of which
  `la-care-provider-directory` held 8 - `software_version` moving between `5.4.1.13_edfx` and
  `5.4.1.11_edfx` and back, on 08-08 (twice), 08-11, 08-12, 08-13, 08-14, 08-15 and 08-16. That is
  one hostname in front of two backends, the same phenomenon as the "one URL, three brands"
  finding, and every event after the first carried no information while publishing "L.A. Care
  changed its declared capability" every other day. The event window holds 20, so roughly twelve
  more alternations would have evicted every genuine capability change this endpoint ever makes.
  Drift now distinguishes *advancing* to a declaration never served before, which is an event,
  from *returning* to one already on record, which is counted and dated once as an alternation and
  never appended again. `medplum`'s 13 real forward releases (5.1.27 through 5.1.30) are untouched,
  which is the test that matters: the distinction is returning versus advancing, not "changes a
  lot" versus "changes a little". A log written before the rule is rebuilt under it on its first
  run, by re-deriving the earlier fingerprints from the event lines themselves - each carries both
  sides of its transition - so la-care's 8 events become 1 event plus 7 counted returns without
  anything being invented. An event whose earlier state cannot be re-derived stops the walk and is
  left exactly as recorded.
- **A two-week-old registry check no longer reads as a fresh one.** `verification.date` was the
  only date an entry carried, so an endpoint curated once and never looked at again was
  indistinguishable on the page from one re-checked that morning. Re-checks are now their own
  dated record (`verification.reverified`), the curation date is preserved, and an entry with no
  re-check block says so in words on its page rather than by omission.
- **The probe contract is now enforced on redirects, not only on the first request.** `README.md`,
  `SECURITY.md`, `docs/RESPONSIBLE-TECH-AUDITS.md` and the site's own "what we do to your servers"
  panel all promise that this project never authenticates, never requests patient data, and never
  probes beyond `/metadata` and `/.well-known/smart-configuration`. Nothing enforced that.
  `fetch_json` built a stock `urllib.request.build_opener()`, whose `HTTPRedirectHandler` follows
  a server's `Location` wherever it points: a graded endpoint answering `/metadata` with
  `302 Location: /Patient?_count=50` would have had that request issued, its body read and parsed
  as a CapabilityStatement, fingerprinted into the availability history, and uploaded as a probe
  artifact. The same handler follows an `https` to `http` downgrade and copies every request
  header onto the plaintext hop, so "HTTPS is enforced before any connection is attempted (fail
  closed)" covered the first hop only. `DiscoveryRedirectHandler` now refuses any redirect target
  that is not one of the two discovery paths over HTTPS, and caps the hop budget at 3 rather than
  urllib's 10. A refusal is reported as a retrieval error with its reason, so the endpoint is
  published as `not observed` rather than graded on a document nobody should have fetched.
- **The landing page no longer contradicts itself about an endpoint that answered with nothing.**
  "Not observed" and "did not answer" are nearly the same set and are not the same set: an
  endpoint that answers `/metadata` with an empty body, or that a peer vantage reached without
  retrieving the document, is reachable and still has nothing to grade. The headline counted all
  ungraded endpoints as non-answering, so a single such endpoint produced the sentence "1 is how
  many answered /metadata ... 1 was not observed on this run and is not counted as answering",
  about itself, in one breath. The two reasons are now reported separately and the second says
  what actually happened.
- **`make lint`, `make format` and `make typecheck` now cover the code that ships.**
  `action/render_result.py` runs on a consumer's runner on every
  `uses: ChelseaKR/fhir-scorecard@<tag>`, and all three targets were scoped to `src` and `tests`,
  so they printed "All checks passed!" and "Success: no issues found" without opening it. Nothing
  was wrong with the file; the gates could not have said so either way.
- **The ROADMAP argues from the registry it actually has** (#25). Its governing-constraint
  section built the whole sequencing argument on 19 endpoints and a seven-of-nine payer anecdote
  while the registry it plans for had grown past both. Every figure in that section is now
  measured from the committed data - 45 endpoints, three cohorts, 23 of 57 roster organizations
  publishing a verifiable base URL, a 176-organization national frame with 30 reviewed - the
  section says where its numbers come from, and `tests/test_plan_evidence.py` recomputes each
  one from `data/` so the next drift fails the build instead of waiting for a reader. The same
  test pins the README's cohort and status figures, which were previously checked by hand.

### Added

- **A third cohort, and the largest so far to publish: the Florida marketplace issuers** at
  `/florida-marketplace/`. Same frame as Texas - CMS/CCIIO's QHP Landscape PY2026 Individual
  Medical file, the qualified-health-plan prong of CMS-9115-F at 45 CFR 156.221 - filtered to
  the largest HealthCare.gov state: 7,569 plan-county rows, 16 HIOS issuer IDs, **15 issuer
  organizations**, frozen 2026-08-19 before any URL was probed. **Nine of the fifteen publish a
  base URL this project could verify from the organization's own documentation**, inverting the
  Texas result (six of fifteen), and the pattern inverts expectations too: a brand-new
  one-county issuer prints three base URLs in the open while Oscar, Molina and Centene's
  Ambetter publish nothing a stranger can reach, in Florida exactly as in Texas. Eight endpoints
  entered the registry (37 becomes 45), seven on a retrieved CapabilityStatement and one -
  AvMed's Provider Directory, published at two addresses of which one 404s and the other sits
  behind AvMed's own certificate that expired 2026-05-15 - as `publisher_documented`, graded
  daily and published as `not observed` rather than dropped. Two failure shapes are new to the
  registry: an expired certificate in front of a maintenance page, and an issuer (Health First)
  whose interoperability documentation itself answers HTTP 403 to every scripted client, so the
  pages were read from same-day Wayback captures and the exclusion says so.
- **The sampling frame goes national, and the denominator is now committed data.** The QHP
  Landscape file enumerates the whole federally-facilitated marketplace, so the frame it backs
  is national: 176 state-issuer organizations across 30 states, committed verbatim at
  `data/frames/qhp-landscape-py2026-individual-medical.csv`, of which the two marketplace
  cohorts have reviewed 30. The unreviewed 146 are carried as *not yet reviewed* - a fact about
  this project's progress, never rendered as "publishes nothing". Per-cohort rosters are
  committed beside the cohorts (`texas-marketplace.roster.csv`, `florida-marketplace.roster.csv`),
  every cohort member now carries the exact `roster_name` CMS prints so the member-to-roster tie
  is mechanical, and `tests/test_plan_evidence.py` recomputes the frame arithmetic, the roster
  totals the prose cites (13,013/18/15 for Texas, 7,569/16/15 for Florida), and the
  member-to-roster correspondence in both directions.
- **T0 and I0 are defined on the methodology page.** Every finding code renders as a link to
  `/how-we-grade/#<code>`, and T0 has been emitted since v0.1 with no entry there, so it linked to
  an anchor that did not exist. Both are documented now, and a test drives grading over a matrix
  that reaches every branch and asserts that the set of codes the grader can emit is exactly the
  set the page defines — in both directions, so an undocumented code and a documented check that
  no longer runs each fail the build.

- **A second cohort, drawn from a federal roster: the Texas marketplace issuers** at
  `/texas-marketplace/`. California's exchange is state-based, so the California cohort's federal
  hook is the Medicaid managed care prong of CMS-9115-F; the qualified-health-plan prong at
  45 CFR 156.221 reaches issuers on the *federally-facilitated* exchanges, and Texas is one. The
  roster is CMS/CCIIO's own QHP Landscape PY2026 Individual Medical dataset filtered to Texas -
  13,013 plan-county rows, 18 HIOS issuer IDs, **15 issuer organizations**, frozen 2026-08-19
  before any URL was probed. Six publish a base URL this project could verify from their own
  documentation; nine endpoints entered the registry and five of them answer. Three of the fifteen
  publish a **Patient Access** base URL and one of the three answers a stranger; six publish a
  **Provider Directory** base URL - the surface the rule requires to be reachable *without*
  authentication - and four of the six answer, while one returns HTTP 500 and one returns 404
  behind a token exchange its own page documents.
- **`cigna-provider-directory` now stands on the address Cigna publishes.** The entry carried
  `p-hi2.digitaledge.cigna.com/ProviderDirectory/v1` from the 2026-08-05 wave. That address still
  answers, but Cigna's developer portal no longer prints it anywhere - it survives only as an
  unused token-substitution value inside the portal's JavaScript bundle - and the Provider
  Directory implementation guide prints `fhir.cigna.com/ProviderDirectory/v1` instead. Both were
  fetched on 2026-08-19 and both answered; the entry follows what the organization publishes.
- **Every registry entry re-verified, and the one that was not says so.** Curation dates ran
  2026-08-04 to 08-07 while availability was published daily beside them. 29 of 30 answered a
  re-fetch on 2026-08-19 and carry a dated re-check record; `capital-bluecross` failed TLS
  certificate verification from this vantage - the same vantage-local interception as 2026-08-05 -
  and carries no re-check record rather than a borrowed date. The quarterly re-probe of
  `data/rejected.json` ran the same day: 15 candidates, 0 now answer.
- **`docs/SAMPLING-FRAME.md`**: the rule that decides which organizations this project goes
  looking for, written down before the looking. Every cohort's membership comes from a public
  roster published by somebody else, retrieved on a stated date, and fixed before any base URL is
  probed; members that publish nothing are carried as exclusions; members that publish an address
  that does not work are a different finding from members that publish nothing. It also records
  what was considered and rejected as a roster, including the guessed-hostname method that
  produced 0 verified endpoints out of 18 probes and a hit rate that meant nothing.
- **A registry entry may now be listed on the organization's own publication of a base URL that
  did not answer.** `verification.basis` is `live_capability` (a conformance document was
  retrieved) or `publisher_documented` (the organization publishes this base URL in its own
  materials and the document was not retrievable on that date). The second requires `source` and
  `observed` - where the address was published and what the probe actually saw - and the loader
  refuses it without them. Such an endpoint is graded every day like any other and publishes as
  `not observed` rather than `F`. Listing it is the point: a registry that drops the endpoints
  that fail publishes a cohort pruned of exactly the failures this project exists to detect, and
  an entry that stays listed keeps being probed from every vantage and can be corrected, which an
  entry that was dropped cannot.
- `drift_alternations` on the endpoint API payload and the endpoint page, kept out of
  `drift_events` so a consumer counting capability changes counts changes. Dataset
  `schema_version` moves to 2, which also adds the `verification_basis` and `reverified_date`
  columns to `dataset.csv`.
- `tests/test_alternation.py`: the la-care and medplum event logs reproduced verbatim from the
  published history, because the rule has to tell them apart and the only convincing evidence that
  it does is the data that motivated it.
- `tests/test_probe_contract.py`: the never-authenticate, never-touch-patient-data,
  never-leave-the-two-paths promise as tests that can fail. Two of them run the real fetcher
  against a loopback HTTP server that records which requests actually arrived, because an
  assertion about a request that was *not* made is worth little unless something was listening.
  One test pins the stock-opener behavior that was replaced, so the delta stays documented.
- `tests/test_shipped_code_is_gated.py`: reads the Makefile, `pyproject.toml` and the pre-commit
  config and fails if any Python file in the archive a consumer downloads falls outside them.

## [0.1.0] - 2026-08-16

First release. The previously-untagged `[0.1.0]` section dated 2026-08-05 and everything
since have been folded together here: the milestone tag of that date was local, was never
pushed, and produced no artifact, so `0.1.0` had never named anything a consumer could
obtain. This is the first tag that does.

### Added

- Deterministic grading of public FHIR discovery surfaces (`/metadata` and
  `/.well-known/smart-configuration`) with letter grades, spec-cited findings, and fail-closed
  handling of unreachable endpoints.
- Curated, live-verified endpoint registry spanning payers, providers, EHR vendors, and
  reference servers, with a rejected-candidates log and a quarterly recheck workflow.
- Indexable site pages per endpoint, organization, and category, plus a methodology page,
  sitemap, and structured data.
- Dataset exports (`dataset.csv`, `dataset.schema.json`), a static JSON API, and a complete
  `scorecards.json` payload.
- Read-only MCP server over the published dataset files.
- Multi-vantage probing with cross-vantage reconciliation, capability drift tracking, and
  daily availability history.
- CI verify gate (ruff with security rules, mypy strict, pytest with a branch-coverage floor)
  and daily grade-and-publish workflow to GitHub Pages.
- **A single-endpoint check and the composite GitHub Action that packages it** (`fhir-scorecard
  check`, `gate.py`, `action.yml`, `action/render_result.py`,
  [docs/ci-action.md](docs/ci-action.md)). It grades one FHIR base URL from its own two public
  discovery documents and, when the caller sets `--min-grade`, exits non-zero below it. The
  intended user is the operator of the endpoint being checked, gating their own build; the
  command publishes nothing, opens no history, renders no page, and reads nothing under `data/`.
  Registry-free on purpose: every listed endpoint carries a record of how and when it was
  verified and who it may be attributed to, a one-off check has no such record to make, and
  synthesizing one would put a verification claim in the artifact that nobody performed. So the
  result names the host the caller supplied and nothing else, and it claims no availability,
  because one observation is not a record of one.
- **Exit codes, documented for the first time and pinned by a test.** `0` ran and met every
  threshold the caller set, `1` a threshold the caller set was not met, `2` input error. `1` is
  new to this project and is reachable only through a threshold somebody asked for: a finding
  about a document remains data everywhere else. An endpoint no vantage reached stays
  `not observed` in the artifact, the Action outputs, the job summary, and the annotation, and
  fails a set threshold on the stated ground that the threshold could not be evaluated rather
  than by being scored an `F`.
- **Two gates on the Action itself.** `tests/test_ci_action.py` drives a deliberately bad input
  through the same code path the Action calls and asserts the non-zero exit, then drives the
  Action's own shell contract against a host reserved never to resolve and asserts that the
  result renderer still runs and the step still exits `1`. `test_workflow_shell_safety.py` now
  scans `action.yml` alongside the workflows, because its shell block runs on a consumer's
  runner, which is the one place a missing `pipefail` would fail quietly in someone else's
  build. A `.gitattributes` export bound keeps the archive a consumer downloads on every
  `uses:` to the Action runtime rather than the curated registry, cohorts, and fixtures.

- **Curated cohorts** (`cohort.py`, `data/cohorts/`), a named view over the registry whose
  membership comes from a public roster rather than from whatever was easy to find. Each member
  either points at registry endpoints or carries an exclusion with a reason, a review record, a
  date, and a source; the loader refuses a member that carries neither or both, and refuses any
  endpoint reference the registry does not stand behind. A cohort file that fails validation fails
  the build rather than publishing a membership list with members quietly missing.
- **The California payer cohort** at `/california/`, the first one. Membership is the DHCS Medi-Cal
  managed care plan roster plus the Covered California qualified health plan issuer list,
  deduplicated to **27 organizations**, seven of which run in both programs. **Eight published a
  base URL this project verified from their own documentation, on the dates recorded in the
  registry; 11 endpoints entered it.** How many of those answer on a given day is a separate,
  measured number, published beside the curated one. The other nineteen are listed with the
  reason they could not be, because for a cohort whose membership is public and finite, the gap is
  the finding. Every endpoint here is required by the federal CMS Interoperability and Patient
  Access rule (CMS-9115-F); the page says so, and says equally plainly that publishing a base URL
  where an unregistered visitor can read it is not required by that rule, that California's Data
  Exchange Framework requires none of these surfaces, and that CMS-0057-F is not in force until
  2027 and is not graded.
- **Eleven California payer endpoints** in the registry (19 → 30): Patient Access and Provider
  Directory APIs for Inland Empire Health Plan, Sharp Health Plan and Santa Clara Family Health
  Plan; Patient Access for Kaiser Permanente's health plan and Health Plan of San Mateo; Provider
  Directory for L.A. Care, Central California Alliance for Health, and Community Health Group.
- **The attribution rule gets a second leg, stated rather than assumed.** Three of the eleven answer
  with a document that names nobody: two report `publisher: Not provided` on a vendor-controlled
  host, and Community Health Group's serves the Da Vinci Plan-Net implementation guide's own
  CapabilityStatement verbatim, publisher `HL7 Financial Management Working Group`. They are listed
  because the **plan's own site** publishes the base URL, which is the organization putting its name
  behind the address. That is different from the Opala case, where only the vendor connected server
  to plan, and it is still not attribution from a URL path segment, which remains forbidden. Each
  verification record says outright that the conformance document does not name the plan.
- **A finding that makes the multi-tenant problem worse than previously recorded.** Elevance
  publishes one production base URL per brand. Three consecutive fetches of the Anthem Blue Cross
  URL returned documents identical apart from `id` and `date` whose `implementation.url` named
  `AnthemBlueCrossBlueShield`, then `AnthemBlueCross`, then `Wellpoint`. `implementation.url` was
  the one field that could distinguish tenants on a multi-tenant platform; on this platform it is
  not stable across requests to a fixed URL, so it distinguishes nothing. The endpoint answered and
  is deliberately **not listed**.
- **Seven newly documented rejections** in `data/rejected.json`, so the quarterly re-probe covers
  them: the Centene corporate host that three California plans document and that does not resolve,
  Partnership HealthPlan's two production URLs (404 and 401), Kern Family Health Care's two (404),
  and Health Plan of San Joaquin's (401). These are publisher-documented addresses that do not
  work, which is a different finding from publishing nothing.
- **`docs/findings/`, and the first two write-ups in it.**
  `2026-08-15-california-payer-cohort.md` publishes what the California curation review of
  2026-08-07 found: 8 of 27 organizations listed, 19 not, and the 19 split four ways rather
  than counted as one number, because "publishes nothing" and "publishes a URL that returns
  404" are different results. `2026-08-15-anthem-multi-tenant-attribution.md` writes up the
  three-brands-one-URL observation on its own, as a limit on what any outside observer can
  establish about a multi-tenant payer platform. Both refuse a compliance reading explicitly.
- **The outcome classification the write-up counts from**
  (`docs/findings/2026-08-15-california-payer-cohort.json`). The cohort file records how far a
  review went (`basis`) and what it found (`reason`, free text), and free text cannot be
  counted; `ROADMAP.md` phase 5 requires the "documented but unreachable" and "no public URL
  found" populations to be counted separately and never merged. Each record carries the
  verbatim clause of the committed reason that decided its outcome. Assigned by reading what
  was already committed: no endpoint was probed and no review record was changed.
- **`tests/test_findings_evidence.py`**, which recomputes every published figure from
  `data/cohorts/california.json`, `data/registry.json` and the classification, so a number in a
  findings document cannot drift from its evidence. It also fails the build if a write-up names
  an organization that is not on the roster, if it claims more probing independence than three
  runners on one provider's network support, or if it uses a regulator's word.
- Portfolio standards conformance pass: security scanning workflow (CodeQL SAST plus a
  full-history gitleaks secret scan), Dependabot configuration, `uv.lock`, `.python-version`,
  pre-commit configuration, CODEOWNERS, ADR log (`docs/adr/`), i18n declaration
  (`docs/I18N.md`), responsible-tech audit record (`docs/RESPONSIBLE-TECH-AUDITS.md`), this
  CHANGELOG, and a Standards Conformance section in the README.
- **A hardened release pipeline, because exporting the Action made this repository a
  dependency** (`.github/workflows/release.yml`, `.github/allowed_signers`). It is
  `workflow_dispatch` against an already-existing tag, never a trigger on tag push: pushing a
  tag is not a review. The shared `ChelseaKR/.github` authorize workflow verifies the tag is
  annotated, stable SemVer, SSH-signed by a principal listed in-tree, and on a commit that is an
  ancestor of `main`; `make verify` and the full-history gitleaks scan then re-run at that
  commit rather than the pull request's earlier checkmark being taken as evidence; every job
  asserts that the tree it checked out is that commit before it does anything with it, so the
  release path cannot test one tree and ship another; the build is
  cache-free, carries a SLSA provenance attestation, and is attached to a GitHub Release whose
  notes are this file's matching section. Tag, `pyproject.toml` and `CHANGELOG.md` versions must
  agree or the release fails, and three tests now catch that disagreement on the pull request
  instead of on the release run.

### Fixed

- **Three named AUTO gates were documented and never ran** (#26).
  - **CQ-04, formatting.** `make lint` was `ruff check src tests` and nothing else, so
    `ruff format --check` never ran. `make format` runs it now and is part of `make verify`.
    Turning it on reformatted 28 of 31 files, and it needed the standard's own `ignore = ["E501"]`,
    because `ruff format` cannot split a string literal and four of them land past column 100.
    The select set is now the standard's pinned list exactly, which added `W` and `SIM`; both
    were already clean.
  - **CQ-11, dependency audit.** Nothing checked this dependency set for known vulnerabilities,
    anywhere. `make audit` exports the locked set and runs `pip-audit --strict` over it, and
    `security.yml` runs the same target on push, PR and the weekly schedule. `--strict` so a
    dependency that could not be audited fails rather than being skipped past. No `|| true`.
    First run: no known vulnerabilities.
  - **CQ-27**, dev dependencies moved from `[project.optional-dependencies]` to a PEP 735
    `[dependency-groups]` group, so the linters and type-checker cannot ship as an extra.
- **CQ-09: the committed lockfile was decorative, and the standard's own remedy would have left
  it that way** (#26). `verify.yml` installed with `pip install -e '.[dev]'`, which re-resolves
  from PyPI and ignores `uv.lock` entirely, so the lockfile could drift indefinitely and the
  toolchain gating a merge was never the one the lockfile described. CI now installs with
  `make sync`.
  - That target runs **`uv sync --locked`, not `uv sync --frozen`**, and `make verify` now
    opens with a `lock-check` target running `uv lock --check --offline`. The control text says
    `--frozen` and calls it a lockfile-drift check; measured here on uv 0.12.1, it is not one.
    Against a deliberately drifted `pyproject.toml`: `uv lock --check --offline` exits 1,
    `uv sync --locked` exits 1, and `uv sync --frozen` exits **0** having installed the stale
    set, because `--frozen` means install from the lock without consulting the manifest. A
    drift check that passes on a drifted lock is not a check.
  - `lock-check` is deliberately the **first** prerequisite of `verify`: a later target that
    resolved dependencies would repair the lockfile it was meant to be checked against and
    then pass. It writes nothing and reaches no network. Nothing in this repository invokes a
    bare `uv run`, which performs exactly that implicit repair.
- **The quarterly re-probe reported "nothing revived" for every way it could fail.**
  `recheck.yml` ran `fhir-scorecard recheck | tee report.txt` under the default `bash -e`
  shell, which sets `-e` but not `pipefail`, so the pipeline's exit status was tee's and was
  always 0. A crashed re-probe left a truncated `report.txt`, `grep -q "NOW ANSWERS"` found
  nothing in it, the step set `revived=false`, and the workflow went green having checked
  nothing. `recheck` returns 2 when it cannot load `data/rejected.json`, and that 2 was
  discarded the same way: a malformed candidate file would have reported no revivals every
  quarter, indefinitely, which is precisely the rot the workflow's own comment says it exists
  to prevent. Every multi-line `run:` block now declares `shell: bash` and opens with
  `set -euo pipefail`, including the gitleaks step, whose checksum verification is also a
  pipeline.
  - `tests/test_workflow_shell_safety.py` fails the build if a `run: |` block omits either.
    It also asserts it found workflows and blocks to check, because a scan over nothing
    passes trivially and that is the same class of bug.
- **The README's offline command named a directory that did not exist** (#6). `tests/fixtures`
  was in the Quick start and in no commit, so `--offline --fixtures tests/fixtures` failed to load
  a fixture for every endpoint, exited 0, wrote a complete site in which every named organization
  was ungraded, and appended a `{"up": false}` observation for all thirty of them to the real
  `data/history.json`, on a date that had none.
  - **The fixtures exist now**: real `/metadata` and SMART documents captured 2026-08-14 from CMS
    Blue Button 2.0, the ONC Inferno reference server, and the Oracle Health open sandbox, with a
    `tests/fixtures/README.md` recording where each came from, when, what it exercises, and how to
    refresh it. They are the parser's first test against documents real servers publish rather
    than against hand-written ones, and Oracle's missing SMART document is part of the capture:
    the live server answers 404 there, so I2 fails offline exactly as it does in production.
    `tests/fixtures/registry.json` lists those three, so the documented command grades a complete
    registry rather than a registry of missing files.
  - **`--offline` chooses scratch paths.** Without an explicit `--history` it writes to
    `.cache/offline-history.json`, and without an explicit `--cohorts` it loads none, because the
    shipped cohorts reference registry ids a fixture registry does not carry.
  - **The mode guard can fire on the committed file.** `ensure_mode()` refuses to mix fixture and
    live observations in one history file, and `data/history.json` now carries the `_meta` stamp it
    compares against, which a file predating the guard could not. There is deliberately no
    override: the fix is a scratch path, which is now the default.
- **I1 said "no recognized interoperability profiles declared" after reading one element** (#5).
  `capability.py` collected profile strings from `rest[].resource[].supportedProfile` and nothing
  else, and the failure message was an absolute claim worth 40 of 100 interop points. It now reads
  every element R4 gives a server to declare conformance in — `rest.resource.supportedProfile`,
  `rest.resource.profile` (including an STU3-shaped `{"reference": ...}`), `instantiates`,
  `imports`, and `meta.profile` — and the message names the element a declaration was found in, or
  names all five when none carries one. Where declarations exist but none is US Core, CARIN or Da
  Vinci, it says how many were found and where, rather than that none exist.
  - Measured while writing this (one `/metadata` request each, 2026-08-14): **CMS Blue Button 2.0
    declares `rest.resource.profile` on all three of its resources**, an element the parser had
    never read. The values are base FHIR StructureDefinitions, so its I1 stays negative — but it
    is now a negative that was earned by looking. **Aetna** declares no profile canonical anywhere,
    which the old message was right about and overstated.
  - New **I4**, worth zero points in either direction and shown only when I1 finds no declaration:
    when `implementation.description`, `title` or `name` names US Core, CARIN or Da Vinci in prose,
    the card says so and says that adding `rest.resource.supportedProfile` entries would make the
    claim machine-readable. `implementation_description` was parsed on every run and read by
    nothing; it is the field Aetna's own registry entry was verified from.
  - Findings worth no points now render as neutral notes rather than as a ✓ or a ✗, which also
    fixes the Provider Directory "not applicable" findings reading as passes.
  - The drift fingerprint still counts `supportedProfile` alone, so widening what I1 reads does not
    report a capability change no server made.
- **Headline numbers now count what their words say they count** (#4). "Answering" was doing two
  jobs: on the cohort page it came from the curation files (a count of rows somebody wrote down,
  in the present tense, on a page regenerated daily), and the endpoint count it sat beside came
  from the registry. Every published headline now says which kind of number it is:
  - The landing page reads **"N endpoints listed"** and **"N answered on this run"**, with a
    sentence underneath saying exactly that one is a registry count and the other is a probe
    result, plus how many endpoints were not observed and therefore not counted as answering.
  - The cohort page publishes four figures rather than three: organizations reviewed, those that
    published a base URL this project could verify (a dated curation record, said in those words),
    endpoints listed, and **how many of those answered on the run that generated the page**. The
    listed count is now derived from the graded cards rather than from ids in the curation file,
    so it can never exceed the rows in the table beneath it.
  - `api/index.json` carries `endpoints_listed` and `answered_on_this_run` beside the existing
    `count`, so the distinction survives into the dataset a citation would use.
- **An unreachable endpoint published four findings about what the payer had not published**
  (#2). `capital-bluecross` on 2026-08-05 is the measured case: R1 named the cause as ours
  ("likely a vantage-local interception, not an endpoint fault") and the four findings beneath it
  said the CapabilityStatement was unparseable, that no interoperability profiles were declared,
  that SMART discovery was absent, and that no OAuth security service was declared, each with a
  spec citation. `data/history.json` in this repository recorded 37 declared profiles, 28 resource
  types and OAuth declared for that endpoint on that date. All four were false, produced by
  `parse_capability(b"")` being read downstream as a fact about the server rather than as no data.
  - `CapabilityFacts` and `SmartFacts` now carry `observed`, which separates a document that
    arrived and could not be parsed (an observation of the endpoint) from a document that was
    never retrieved (an observation of nothing). Only the first is graded.
  - A dimension nobody could observe carries `score=None`, not 0, and exactly one neutral finding
    (`NR`) that says nothing was retrieved. The site draws no bar, the CSV leaves the cell empty,
    and `/how-we-grade/` documents `NR`.
- **`F` meant two opposite things, and the site rendered both with one sentence about a network**
  (#2). `letter()` returned `F` for an endpoint nobody could reach and for a reachable endpoint
  scoring below 60, and every `F` on the site read "could not be reached from this vantage point"
  — which was a sentence about this project's network printed under a card whose own reachability
  score was 100. Now: an unreachable or undocumented run publishes the status **`not observed`**,
  with a sentence keyed on what actually happened, and `F` publishes "answers publicly, and what
  it declares falls short across the graded checks". The badge for a not-observed endpoint says
  so instead of stamping an F on it, `dataset.schema.json` documents the new value and says which
  of the two is a statement about the endpoint, and the MCP `grading_method` tool tells an
  assistant not to characterize a not-observed record as a low grade.
- **One vantage was counted twice, and three runner images were described as several networks**
  (#3). The publishing job made its own live probe under `github-actions/ubuntu-latest` and then
  merged the artifact written under the same label, and `reconcile()` did not dedupe: every card
  published "reachable from all 4 vantage(s)" on days when three vantages reported, R2 called it a
  median across four, and ubuntu's latency carried double weight in a median whose bands are 3s
  and 8s. Three fixes, none of which is a deletion of the claim:
  - `collapse_by_vantage()` reduces duplicate labels to one observation before anything is counted
    or averaged, so a vantage counts once whatever the merge contains.
  - `Consensus` now carries `networks` alongside `vantages`, derived from the `<network>/<host>`
    label convention, and every published sentence uses it. What CI has is three GitHub-hosted
    runner images on one provider's network: three hosts, one network. The site, README, SECURITY
    and the responsible-tech record now say that in those words, and a run where every vantage
    failed publishes "not reached from that network on that day, and this run cannot separate that
    from an endpoint being down" instead of "unreachable from all 3 vantage(s)". A genuinely
    independent vantage is named in ROADMAP as what would let the wording change.
  - `grade --from-probes` grades the documents the probing runs retrieved and makes no request of
    its own, which removes the duplicate at its source and takes a quarter off every endpoint's
    daily request count.
- **The published request budget understated a working day by more than an order of magnitude**
  (#3). "At most two unauthenticated GET requests per run" was true per run and read as a daily
  promise to payer operations staff; the publish workflow also triggered on every push to `main`,
  and on 2026-08-05 it ran fifteen times, so each registry endpoint took roughly 48 requests that
  day. Publishing is now scheduled and manual only, the publishing run probes nothing, and
  `/claim/`, the README and SECURITY.md state the per-day figure a payer's ops team would actually
  measure: at most six requests per endpoint on a scheduled day.
- **Organization pages were named after whichever endpoint came first**, so "Cigna Patient Access
  API" headed a page that also lists Cigna's provider directory. The heading is now the leading
  words all of the group's endpoints share. Latent until now; the California cohort tripled the
  number of organizations with more than one surface, which made it visible. URLs and slugs are
  unchanged and a test pins that.
- **Tests ran from the repository root, so relative CLI defaults reached the real curation files.**
  An offline run against a fixture registry loaded the shipped cohort and failed on endpoint ids
  the fixture registry does not have, and a run without `--history` would have appended fixture
  observations to the live availability record. Every test now runs from a throwaway directory.

### Changed

- **Release & Versioning went from N/A to applies, and ADR 0001 is superseded by
  [ADR 0002](docs/adr/0002-release-versioning-applies-action-export.md).** ADR 0001 declared the
  standard N/A on the stated ground that, among other things, "no reusable action is exported."
  Merging the composite Action made that clause false the same day, and ADR 0001's own
  "Revisit if" section had already named the consequence. A consumer's `uses:
  ChelseaKR/fhir-scorecard@<ref>` downloads this repository's tree and `pip install`s it into
  their build, which is a version-pinned dependency by construction. ADR 0001 is marked
  superseded rather than edited: it was correct on the facts it had. The README's Standards
  Conformance row and `docs/ci-action.md`, which told consumers no release tag existed, follow.
- A first probe of Kern Family Health Care's endpoints failed at TLS and was nearly logged as an
  endpoint fault, which is the Capital Blue Cross error of 2026-08-05 in a new costume. It was this
  vantage: the Python trust store here lacks the Sectigo root that server chains to. Re-probed with
  a client that carries the root, the endpoint returns a plain 404, which is what the candidate log
  and `rejected.json` record. The 404 is the endpoint's; the TLS failure was ours.
- Raised dev tooling floors: `ruff>=0.15` (was `>=0.6`) and `mypy>=1.18` (was `>=1.11`). The
  `make verify` gate passes unchanged under ruff 0.16.2 and mypy 2.3.0.
