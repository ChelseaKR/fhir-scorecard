# Candidate log

Every probed base URL, verified or not, so curation work is visible and nobody re-probes a
known-dead guess. One `/metadata` request per candidate per probe date.

## 2026-08-04

| Candidate | Base URL | Outcome |
|---|---|---|
| CMS Blue Button 2.0 | api.bluebutton.cms.gov/v2/fhir | **Verified** → registry |
| CMS Blue Button 2.0 sandbox | sandbox.bluebutton.cms.gov/v2/fhir | Verified but redundant with production (same software); not listed |
| Humana | fhir.humana.com/api | **Verified** → registry |
| Humana sandbox | fhir.humana.com/sandbox/api | Rejected: HTTP 403 |
| Aetna public demo | vteapif1.aetna.com/fhirdemo/v1/patientaccess | **Verified** → registry (demo instance, labeled as such) |
| Cigna Patient Access | fhir.cigna.com/PatientAccess/v1 | **Verified** → registry |
| Cigna alt path | fhir.cigna.com/r4 | Rejected: HTTP 403 |
| Optum/UHC public (guess) | public.fhir.flex.optum.com/R4 | Rejected: URLError (name did not resolve) |
| Molina (guess) | fhir.molinahealthcare.com/fhir/r4 | Rejected: URLError |
| Centene (guess) | api.centene.com/fhir/r4 | Rejected: HTTP 404 |
| ONC Inferno reference | inferno.healthit.gov/reference-server/r4 | **Verified** → registry (reference) |
| Firely public | server.fire.ly | **Verified** → registry (reference) |

## 2026-08-05

Second wave. Candidates sourced from public payer developer-portal documentation rather than
guessed from company names, which improved the hit rate but still failed most of the time. That
ratio is the point of keeping this log: published base URLs go stale, sit behind gateways that
refuse unauthenticated discovery, or were never public.

| Candidate | Base URL | Outcome |
|---|---|---|
| BCBS Minnesota | preview-api.bluecrossmn.com/fhir | **Verified** → registry (preview environment, labeled) |
| HealthPartners | api-developerportal.healthpartners.com/interop/external/fhir | **Verified** → registry |
| Capital Blue Cross | patientaccess-api.capbluecross.com/r4 | Rejected: DNS did not resolve |
| Capital Blue Cross demo | patientaccess-api-demo.capbluecross.com/r4 | Rejected: DNS did not resolve |
| MVP Health Care | patientaccess.mvphealthcare.com/fhir/r4 | Rejected: DNS did not resolve |
| Anthem/Elevance | fhir.anthem.com/api/v1 | Rejected: DNS did not resolve |
| Kaiser Permanente | healthy.kaiserpermanente.org/fhir/r4 | Rejected: HTTP 410 Gone |
| UnitedHealthcare | public-fhir.uhc.com/R4 | Rejected: DNS did not resolve |
| Centene | production.api.centene.com/fhir/patientaccess/r4 | Rejected: DNS did not resolve |
| Health Alliance Plan | api.hap.org/fhir/r4 | Rejected: HTTP 404 |

Standing conclusion after two waves: 6 of 22 probed candidates expose an unauthenticated
CapabilityStatement. Many plans gate `/metadata` behind registration, which is permitted but
makes their conformance publicly unverifiable. That is itself a finding worth stating plainly
rather than a gap in this dataset.

## 2026-08-05 (third wave)

Widened past payers to the surfaces that anchor comparison: EHR vendor sandboxes and a federal
provider API. These are recorded under distinct `kind` values because a payer Patient Access API
and an EHR sandbox answer to different implementation guides; the report groups by kind and never
ranks across them.

| Candidate | Base URL | Outcome |
|---|---|---|
| VA Lighthouse (production) | api.va.gov/services/fhir/v0/r4 | **Verified** → registry (`provider`) |
| VA Lighthouse (sandbox) | sandbox-api.va.gov/services/fhir/v0/r4 | Verified but redundant with production (same software); not listed |
| Epic on FHIR sandbox | fhir.epic.com/interconnect-fhir-oauth/api/FHIR/R4 | **Verified** → registry (`ehr`) |
| Oracle Health (Cerner) open | fhir-open.cerner.com/r4/ec2458f2-… | **Verified** → registry (`ehr`) |
| Medplum public API | api.medplum.com/fhir/R4 | **Verified** → registry (`ehr`) |
| Acentra Health sandbox | sandbox.mhbapp.com/fhir/r4 | Rejected: HTTP 403 |
| Acentra alt host | api.mhbapp.com/fhir/r4 | Rejected: DNS did not resolve |
| Elevance TotalView | totalview.healthos.elevancehealth.com/fhir | Rejected: answered HTML, not a CapabilityStatement |
| Elevance TotalView /r4 | totalview.healthos.elevancehealth.com/fhir/r4 | Rejected: answered HTML, not a CapabilityStatement |
| Logica Health sandbox | api.logicahealth.org/fhirserver/open | Rejected: DNS did not resolve |

## 2026-08-05 (fourth wave) and a correction to the headline statistic

Probed ten Medicaid managed-care and regional plans using the URL pattern many payers follow
(`patientaccess.<company>.com/fhir/r4`), plus re-probes of two earlier failures. **All twelve
failed**, ten of them because the hostname does not resolve.

| Candidate | Outcome |
|---|---|
| Healthfirst NY, Molina, EmblemHealth, HCSC/BCBSIL, Wellcare, CareFirst, Premera, BCBS MA, Highmark, Point32Health | Rejected: DNS did not resolve (pattern guesses) |
| Kaiser Permanente (re-probe) | Rejected: HTTP 410 Gone, unchanged since 2026-08-05 wave 2 |
| Centene (re-probe) | Rejected: DNS did not resolve, unchanged |

**Correction.** Earlier waves reported "6 of 22 payer candidates verified." That number
conflated two different populations: endpoints whose base URL was **documented** on a public
developer portal, and endpoints whose URL I **guessed** from a naming pattern. A guessed hostname
that does not resolve says nothing about the payer; it says the guess was wrong. Reporting them
together inflates a claim about industry practice using my own failed guesses as evidence.

Corrected counts, payers only:

| Population | Probed | Verified |
|---|---|---|
| Base URL documented on a public developer portal | 10 | **6** |
| Base URL guessed from a naming pattern | 18 | **0** |

The defensible claim is the first row, and even that is small-N. The second row is a fact about
guessing, not about payers. The zero is still informative in one narrow sense: payer FHIR base
URLs are not predictable from company names, so any registry of them has to be curated from
documentation rather than generated.

## 2026-08-05 (fifth wave)

Targeted Provider Directory APIs, which sit under the same CMS interoperability rules but are
required to be reachable **without** authentication, plus additional reference servers.

| Candidate | Outcome |
|---|---|
| Cigna Provider Directory | **Verified** → registry (new kind `payer_provider_directory`) |
| Humana Provider Directory | Rejected: HTTP 400 |
| CMS MA Provider Directory, UnitedHealthcare, Centene, BCBS FEP directories | Rejected: DNS did not resolve |
| HAPI R5, Firely R5, SMART Health IT STU3 | **Verified but deliberately not listed** (see below) |
| CMS Blue Button sandbox | Verified but redundant with production; not listed |

**Three verified servers were held back, then admitted.** HAPI R5 (5.0.0), Firely R5 (5.0.0),
and SMART Health IT STU3 (3.0.1) all answered correctly, but transparency awarded points for
declaring R4, so grading them would have measured the wrong thing. Rather than add them for the
count, grading was made version-aware first: each entry declares `expects` and is checked against
that release. All three are now in the registry, graded on their own terms.

**Calibration found by this wave.** Provider Directory APIs must be publicly reachable, so the
SMART-discovery and OAuth findings would have penalized Cigna's directory for correctly having
no authorization surface. Those two findings are now reported as *not applicable* for that kind
and carry no points in either direction. A regression test pins it.

Next: source base URLs from CMS's own payer API listings and individual plan developer portals
rather than patterns; re-probe rejected payers quarterly, since a 404 today may be live later;
make grading FHIR-version-aware so R5 and STU3 servers can be graded on their own terms.

## 2026-08-07 (eighth wave): the California cohort

A different sourcing strategy from every wave before it. Earlier waves picked payers by size or by
whoever turned up, which makes the resulting counts uninterpretable: a hit rate over a set nobody
defined is not a rate. This wave started from two **public rosters** instead, so the denominator
exists before any probing does. DHCS publishes the Medi-Cal managed care plans by county, and
Covered California publishes its qualified health plan issuers. Deduplicated, and with the one
Medicare Advantage D-SNP that DHCS lists alongside the MCPs scoped out, that is **27
organizations**, seven of which run in both programs.

These endpoints are required by the federal CMS Interoperability and Patient Access rule
(CMS-9115-F). *Corrected 2026-10-01: that holds for the Medi-Cal managed care plans, through the
rule's Medicaid managed care prong. It does not hold by membership for the four organizations
that are here only as Covered California issuers (Sharp, Chinese Community Health Plan, Valley,
Western Health Advantage), because the qualified-health-plan prong reaches the
federally-facilitated exchanges and Covered California is state-based, as the ninth wave below
says.* That is the only obligation claimed anywhere in this work: California's Data
Exchange Framework runs through the DSA and QHIOs and requires none of these surfaces, and
CMS-0057-F's Provider Access, Payer-to-Payer, and Prior Authorization APIs are not required until
January 1, 2027 and are not graded.

**Eight of the 27 publish a base URL that answers. Eleven endpoints entered the registry.**

| Candidate | Base URL | Outcome |
|---|---|---|
| Inland Empire Health Plan Patient Access | fhir.iehp.org/fhir-request | **Verified** → registry (publisher `IEHP`) |
| Inland Empire Health Plan Provider Directory | fhir.iehp.org/provider-directory | **Verified** → registry |
| Sharp Health Plan Patient Access | shp-apis.sharphealthplan.com/patientaccess | **Verified** → registry (publisher `Sharp Health Plan`) |
| Sharp Health Plan Provider Directory | shp-apis.sharphealthplan.com/shpconformance/api | **Verified** → registry |
| Kaiser Permanente health plan | kpx-service-bus.kp.org/…/healthplankpxv1rc/FHIR/api | **Verified** → registry (publisher `Kaiser Permanente`) |
| Santa Clara Family Health Plan Patient Access | fhir.scfhp.com/baseR4 | **Verified** → registry |
| Santa Clara Family Health Plan Provider Directory | fhir.scfhp.com/providerAPI | **Verified** → registry |
| Health Plan of San Mateo | api.hpsmfhir.com/r4 | **Verified** → registry (vendor-attributed, see below) |
| L.A. Care Provider Directory | us107.ir4.edifecscloud.com/lac/fhir/pd/R4 | **Verified** → registry (anonymous document, see below) |
| Central California Alliance Provider Directory | us120.fhir.edifecsfedcloud.com/ccah/fhir/pd/R4 | **Verified** → registry (anonymous document) |
| Community Health Group Provider Directory | api-chgsd-prd.safhir.io/v1/api/provider-directory | **Verified** → registry (anonymous document) |
| Community Health Plan of Imperial Valley | production.api.centene.com/fhir/{patientaccess,providerdirectory} | Rejected: DNS did not resolve |
| Partnership HealthPlan | us120.fhir.edifecsfedcloud.com/php_pdfhir, /php_fhir | Rejected: Provider Directory 404; Patient Access answers 401, the credential gate the plan's own page documents (both unchanged 2026-10-01) |
| Kern Family Health Care | fastplusapi.khs-net.com:8080/{patient/paa,provider/pda}/r4 | Rejected: HTTP 404 |
| Health Plan of San Joaquin | us120.fhir.edifecsfedcloud.com/hpsj_fhir | Rejected: HTTP 401 (sandbox; production is a placeholder in the plan's own PDF) |
| Anthem Blue Cross (Elevance) | totalview.healthos.elevancehealth.com/…/AnthemBlueCross/… | Answered; **deliberately not listed** (see below) |
| Contra Costa Health Plan | icproxy.mycclink.org/…, plus an mPulse directory | Rejected: DNS did not resolve; directory unattributable |
| Blue Shield of CA, Health Net, CalViva, Molina, Alameda Alliance, CalOptima, SFHP, CenCal, Gold Coast, CCHP, Mountain Valley | none published | No base URL published to an unregistered visitor |
| Valley Health Plan, Western Health Advantage | none published | No developer documentation located at all |

### The attribution problem, in its sharpest form yet

The seventh wave found that a vendor-hosted multi-tenant directory describes the platform rather
than the tenant, and that `implementation.url` was the one field distinguishing two plans'
otherwise byte-identical documents. This wave found the next step down.

**Three of the eleven listed endpoints answer with a document that names nobody.** L.A. Care's and
the Alliance's directories both report `publisher: Not provided` and a generic `HAPI FHIR Server`
with an Edifecs build suffix, on an Edifecs-controlled host. Community Health Group's directory is
stranger still: it serves the Da Vinci PDex Plan-Net implementation guide's *own* CapabilityStatement
verbatim, `publisher: HL7 Financial Management Working Group`, canonical URL on hl7.org. Nothing in
any of the three is about the plan.

They are listed anyway, and the reason is a distinction the seventh wave did not have to draw.
Premera's directory was held out and then listed under Opala because only the **vendor's**
documentation connected the server to the plan. Here the **plan's own site** prints the base URL:
L.A. Care publishes it as its "PROD Base/Endpoint URL", the Alliance's own API documentation uses
resource URLs under it, Community Health Group publishes the capability-statement URL directly.
That is the plan putting its name behind an address, which is a claim by the organization the entry
names, and it is not the thing the rule forbids. The rule forbids attributing on a URL path
segment, and `lac`, `ccah` and `chgsd` are exactly the evidence not being used. Each entry's
verification record says outright that the conformance document does not name the plan.

### One endpoint answered and was held out, and the reason is new

Elevance publishes one production base URL per brand and gives "Anthem Blue Cross" its own row.
That URL answers with `publisher: Elevance Health, Inc`. It was fetched three times:

| Fetch | `implementation.url` brand |
|---|---|
| 1 | `AnthemBlueCrossBlueShield` |
| 2 | `AnthemBlueCross` |
| 3 | `Wellpoint` |

Same URL, three brands, documents otherwise identical apart from `id` and `date`. The seventh wave's
finding was that `implementation.url` is the only field that can distinguish tenants on a
multi-tenant platform. The finding here is worse: **on this platform that field is not stable across
requests to a fixed URL**, so it distinguishes nothing at all. A registry built by fetching
`/metadata` and reading the document would have attributed this endpoint to whichever brand the
server happened to name that second. It is recorded and not listed.

### What the roster-first method buys

The eight-of-27 figure means something the earlier hit rates could not, because the 27 was fixed by
DHCS and Covered California before any URL was probed. Two further things are worth stating plainly.

**The pattern is a vendor pattern, not a plan pattern.** Seven of the nineteen unlisted plans are on
one vendor's portal, which renders no endpoint content to an unregistered visitor. Three more route
to one corporate host that does not resolve. Whether a California resident can independently check
their plan's API turns mostly on which platform the plan bought, not on the plan's size or
diligence.

**Four plans publish an address that does not work**, which is a different and more specific finding
than publishing nothing: Imperial Valley, Partnership, Kern, and San Joaquin all print base URLs in
their own materials that return DNS failure, 404, or 401. Publishing no URL is permitted. Publishing
one that 404s is a defect in the public record, and it is only visible because the roster said to go
look.

One methodological note against ourselves. The first Kern probe failed at TLS, which reads exactly
like the Capital Blue Cross incident of 2026-08-05 and was nearly logged that way. It was not the
endpoint: this vantage's Python trust store lacks the Sectigo root Kern's server chains to. Re-probed
with a client that has it, the endpoint returns a plain 404. The lesson from that incident held up
the second time, in the opposite direction: a TLS error is a question, not an answer.

## 2026-08-19 (ninth wave): a re-verification pass, and a cohort drawn from a federal roster

Two different kinds of work on one date.

### Re-verification of the whole registry

The shipped verification dates ran from 2026-08-04 to 2026-08-07, so curation was two weeks old
while availability was being re-measured daily and published beside it. Every listed endpoint was
re-fetched once from the davis-ca residential vantage. **Twenty-nine of thirty answered** and now
carry a dated `verification.reverified` record naming what the document said today.

**One did not, and carries no re-verification record at all rather than a borrowed date.**
`capital-bluecross` failed TLS certificate verification from this vantage ("self-signed certificate
in certificate chain"), which is the same vantage-local interception that made this endpoint look
dead on 2026-08-05 and is not evidence about the endpoint. Its entry still says 2026-08-05, and its
page now says in words that it has not been re-checked since.

Two declarations had moved and are recorded rather than smoothed: Epic's sandbox from `Epic May
2026` to `Epic August 2026` (59 to 60 resource types), and HealthPartners' Azure backend from
`4.0.817` to `5.0.23`.

The quarterly re-probe of `data/rejected.json` ran the same day: **15 candidates, 0 now answer**,
every outcome unchanged in character since it was first recorded.

### The Texas marketplace cohort

The rule this wave followed is now written down in [`docs/SAMPLING-FRAME.md`](../docs/SAMPLING-FRAME.md).
The California cohort's roster is a state's own, and its federal hook is the Medicaid managed care
prong of CMS-9115-F, because Covered California is a state-based exchange while the
qualified-health-plan prong at 45 CFR 156.221 reaches issuers on the *federally-facilitated*
exchanges. Texas is one. So this wave takes the other prong, from the regulator's file rather than
any state page: **CMS/CCIIO's QHP Landscape PY2026 Individual Medical dataset, filtered to Texas.**
13,013 plan-county rows, 18 HIOS issuer IDs, **15 issuer organizations**, frozen 2026-08-19 before
any URL was probed. Texas HHSC's Medicaid managed care roster was considered for the same frame and
left out on a documentation ground: `hhs.texas.gov` returns 403 to automated retrieval, and a frame
a reader cannot reproduce is not a frame.

**Six of the 15 publish a base URL this project could verify from their own documentation. Nine
endpoints entered the registry, five of which answer.**

| Issuer | Outcome |
|---|---|
| UnitedHealthcare | **Verified** → registry: `flex.optum.com/fhirpublic/R4`, publisher `Optum`, 9 resource types |
| Wellpoint (Elevance) | **Listed, documented-unreachable**: the per-brand Patient Access base URL its own support document prints answers 401 |
| Wellpoint (Elevance) | **Verified** → registry: the shared Provider Directory base URL, publisher `Elevance Health, Inc`, listed under Elevance rather than a brand |
| Imperial Insurance Companies | **Verified** → registry: `members.imperialhealthplan.com/api/fhir`, and **listed, documented-unreachable**: `api.imperialhealthplan.com/fhir` from its own PDF refuses the TLS handshake |
| Blue Cross and Blue Shield of Texas (HCSC) | **Listed, documented-unreachable**: `api.hcsc.net`, printed as the Provider Directory "API endpoint base url", answers HTTP 500 at `/metadata` |
| Cigna Healthcare | Already listed from waves 1 and 5; re-fetched today. **Corrected**: the Provider Directory entry stood on `p-hi2.digitaledge.cigna.com/ProviderDirectory/v1`, which still answers, but Cigna's portal no longer prints it anywhere and its implementation guide prints `fhir.cigna.com/ProviderDirectory/v1` instead. Both were fetched today, both answered, and the entry moved to the address the organization publishes |
| Ambetter from Superior HealthPlan (Centene) | No base URL: both APIs deferred to a partner portal that shows an unregistered visitor a 1,128-byte shell |
| Baylor Scott & White Health Plan | No base URL: defers to its vendor's portal, and never mentions a Provider Directory API |
| CHRISTUS Health Plan | **Listed, documented-unreachable**: `christushealthplan.healthsparq.com/api/provider-fhir-service`, printed under the heading "Base FHIR Provider Directory URL", answers HTTP 404 at `/metadata`. Its Patient Access section names a different vendor and prints no address |
| Community First Health Plans | No base URL: names its vendor and the IGs, links only to vendor documentation |
| Community Health Choice | No base URL: its own portal calls the Provider Directory API "publicly available" and offers an unregistered visitor only Sign in and Sign up |
| Moda Health Plan | No base URL: prints one address, its vendor's developer portal |
| Molina Healthcare | No base URL: its own portal serves an anonymous visitor four **sandbox** APIs with relative paths, no host, and no production API at all |
| Oscar Insurance Company | No base URL: delegates to a vendor account; no Provider Directory page exists on its site |
| Sendero Health Plans | No base URL: its "learn more about API" link goes to a vendor **QA** host that answers 403, and credentials arrive by email after a compliance review |
| Harbor Health | **No documentation of any kind**: its complete sitemap contains no api, fhir, interop or developer URL; `/interoperability` and `/developers` both 404 |

### What the roster bought this time

**Three of the fifteen publish a Patient Access API base URL, and one of the three answers.**
Cigna's does; Wellpoint's returns 401 and Imperial's refuses the TLS handshake. The other twelve
route Patient Access through a registration gate and print no address, which the rule permits: it
requires the API, not a public address for it.

**The Provider Directory API is the surface where that permission does not apply**, since it is
required to be reachable *without* authentication. Six issuers publish a directory base URL and
**four of the six answer** (Cigna, UnitedHealthcare, Elevance, Imperial). Two do not: HCSC returns
HTTP 500, and CHRISTUS returns 404 behind a "public token" exchange its own page documents. Of the
nine issuers that publish no address at all, two describe their directory API in their own words as
public while printing nowhere to reach it.

**The vendor pattern from California repeated at national scale.** Eight of the nine unlisted
issuers hand developers to a portal - Centene's, Inovalon's twice, Edifecs', Azure API Management
twice, 1upHealth's and HealthTrio's - and none of those portals prints an endpoint to an
unregistered visitor. The ninth publishes nothing at all.

**Four of the nine listed endpoints are corporate, not brand- or state-level.** HCSC publishes one
directory address for five states' Blue Cross plans; Elevance publishes one for thirteen brands;
Cigna's two are corporate. For those issuers there is no Texas-specific address to grade, which is
a fact about the surface rather than a gap in this curation.

### A methodological note, in both directions

This vantage's TLS behavior is host-dependent and was checked rather than assumed, because a TLS
error is a question and not an answer. `capital-bluecross` and `bcbs.com` fail certificate
verification here and succeed with verification disabled: that is this network, and nothing about
those endpoints was recorded from it. `api.imperialhealthplan.com` fails the handshake *with
verification disabled too*, which is the server declining, and is recorded against the endpoint.
`api.hcsc.net` negotiates TLS 1.3 cleanly both ways and then returns 500 at `/metadata`.

Also recorded against ourselves: `https://flex.optum.com/fhirpublic`, which UnitedHealthcare's page
labels "Base request URL", answers 403, and `https://flex.optum.com/fhirpublic2025` answers 502.
The metadata URL the same page prints, one path segment deeper, is the one that works. Had this
wave taken the string labeled "base" and reported the 403, it would have published a false
statement about a live and conformant endpoint.

### A published finding changed under us

The 2026-08-15 "one URL, three brands" write-up rests on three fetches of an Elevance per-brand
Patient Access URL on 2026-08-07. Re-probed once today, that URL and the Wellpoint one beside it
both answer **401**: the per-brand paths are now authenticated and the rotating `implementation.url`
is no longer observable from outside. The write-up carries a dated re-check section saying so; the
original observation stands as what was seen on the day it was seen.

## 2026-08-19 (tenth wave): the Florida marketplace cohort

Same frame as the ninth wave's Texas cohort - CMS/CCIIO's QHP Landscape PY2026 Individual
Medical file, the regulator's own enumeration - filtered to Florida: 7,569 plan-county rows,
16 HIOS issuer IDs, 15 issuer organizations, frozen before any probe. The per-issuer roster is
committed at `data/cohorts/florida-marketplace.roster.csv`. One `/metadata` request per
candidate, plus a same-day independent re-probe of every address that produced a registry
entry, because every load-bearing claim below was measured twice before being written down.

| Candidate | Base URL | Outcome |
|---|---|---|
| Florida Blue CMS Interop Patient Access conformance | apigw.bcbsfl.com/interop/interop-developer-portal/cms/iop/v1/R4 | **Verified** → registry (HAPI 5.4.1.12_edfx, 24 resources) |
| Florida Blue CMS Interop Provider Directory conformance | apigw.bcbsfl.com/interop/interop-developer-portal/cms/iop/v1/pd/R4 | **Verified** → registry (serves the same clinical CapabilityStatement as the Patient Access route, not a Plan-Net one) |
| Florida Blue Provider Directory resource base | apigw.bcbsfl.com/interop/interop-developer-portal/emr/api/v1/fhir | Rejected: HTTP 404 at /metadata, on the base the portal calls an open access service; the conformance route above is listed instead |
| Florida Blue Patient Access member-data base | apigw.bcbsfl.com/interop/interop-developer-portal/emr/api/v1 | Rejected: HTTP 401 (OAuth-gated member data; conformance route listed instead) |
| Florida Blue Pharmacy API | apigw.bcbsfl.com/interop/interop-developer-portal/fhir/vendor/R4 | Rejected: HTTP 404 at /metadata |
| AvMed Patient Access | avmp.interop.avmed.com/api/v1/avmp | **Verified** → registry (HiPaaS; implementation names Sentara, the parent) |
| AvMed Provider Directory (documented) | avmp.interop.avmed.com/avmp/api/plannet | → registry as `publisher_documented`: HTTP 404 at the base its API documentation declares |
| AvMed provider conformance link | myfhir.avmed.org/provider | Rejected: the served certificate is AvMed's own and expired 2026-05-15, and behind it sits a 1,666-byte HTML maintenance page, not a CapabilityStatement |
| AmeriHealth Caritas Next (FLDS) | api-ext.amerihealthcaritas.com/FLDS/patient-api and /FLDS/provider-api | **Verified** → registry (both answer; implementation.url matches exactly) |
| AmeriHealth Caritas Next (FLEX) | api-ext.amerihealthcaritas.com/FLEX/... | Verified but redundant: byte-identical documents under a second plan ID with the identical label; not listed |
| AmeriHealth Caritas Next (KCHC) | api-ext.amerihealthcaritas.com/KCHC/... | Verified but redundant: same again under a third plan ID; not listed |
| 22 Health Patient Access | ccpcmsioapi.zeomega.com/t/ccpprd.com/fhir/r4 | **Verified** → registry (declares fhirVersion 4.0.0 and no software element) |
| 22 Health Provider Directory | ccpcmsioapi.zeomega.com/t/ccpprd.com/fhir/v1/ProviderDirectory | **Verified** → registry (unauthenticated, as the rule requires) |
| 22 Health Drug Formulary | ccpcmsioapi.zeomega.com/t/ccpprd.com/fhir/r4/DrugFormulary | Rejected: HTTP 404 at /metadata, printed in the same table as the two that answer |
| Health First (Epic directory row) | epicproxy.et1426.epichosted.com/FHIRProxyPRD/api/FHIR/R4 | Answers (Epic November 2025, 'Health First FHIR Server') and is **not listed**: the row is Epic's directory attribution by shared name, the issuer prints no base URL of its own, and a vendor row is the attribution this registry excludes |
| HealthTrio multi-tenant hosts (FHCP's vendor) | www.healthtrioconnect.com/fhirprovdir and /fhir | Not listed: the vendor's public OpenAPI specs print only tenantless multi-tenant hosts with no FHCP identifier, and the hosts answer 406 to `Accept: application/fhir+json` |

### What the second state bought

Florida is the largest HealthCare.gov market, and it inverts the Texas result. Texas: 6 of 15
organizations publish a verifiable base URL. Florida: 9 of 15 - and the two smallest issuers on
the roster are among the cleanest publishers. 22 Health, a brand-new Broward-county issuer,
prints three base URLs on its own page, two of which answer unauthenticated. AmeriHealth
Caritas Next answers on every published address. Meanwhile three national names - Oscar,
Molina, and Centene's Ambetter - publish nothing a stranger can reach in Florida, exactly as
they publish nothing in Texas, so the wall is corporate policy, not state implementation.

The failure inventory also gained two shapes the registry had not seen: a conformance endpoint
whose certificate expired three months ago in front of a maintenance page (AvMed), and an
issuer whose interoperability documentation itself sits behind a bot challenge that 403s every
scripted client (Health First) - the compliance page about public access is not publicly
readable by the tools that would check it. The Health First pages were read from same-day
Wayback Machine captures rather than skipped, and the exclusion says so.

## Wave eleven and twelve: Ohio and Wisconsin marketplace issuers (2026-09-04)

The two largest not-yet-reviewed states in the federal-marketplace frame, reviewed together:
Ohio's 11 issuer organizations (9,038 plan-county rows) and Wisconsin's 12 (2,651). Both rosters
are exact state slices of the committed frame, frozen before any URL was probed.

**Outcome: 18 endpoints added, 16 of the 23 organizations mapped to an endpoint.** Thirteen
answered an unauthenticated request; five are documented and did not, and are recorded on the
`publisher_documented` basis with what was observed. Every base URL was re-probed independently
after the review that found it, because two reviews in this wave hit proxy-cache mis-serves — one
fetch of one issuer's page returned a different Wisconsin issuer's page entirely. Nothing was
entered on a single fetch.

Wisconsin is the best-publishing state reviewed so far: 10 of 12 organizations map to an endpoint,
against Florida's 9 of 15, Texas's 6 of 15 and Ohio's 6 of 11.

Held out of the registry deliberately, both recorded as cohort exclusions with their evidence:

* **SummaCare (OH).** The vendor portal SummaCare names as its API documentation publishes a
  template, `https://apis.ssctech.com/interop-[Healthplan]/open/fhir/R4/`, plus a separate table
  mapping SummaCare to the abbreviation `summa`. Every component is the publisher's and the
  substitution rule is the publisher's own instruction, but the finished string appears nowhere.
  Assembling it here would be this project writing the URL. The assembled address was probed once
  for evidence and answered HTTP 401, on an API the same portal labels public.
* **Medica (WI).** Both base URLs are printed under their own section headings in a document
  Medica hosts, but the live file refuses every automated request and the version read was an
  Internet Archive capture from 2024-07-14. A two-year-old snapshot is not evidence about what is
  published today.

Three things this wave found about **already-published** records, none of them acted on here:

1. **The Texas and Florida Ambetter exclusions are probably wrong.** Both say reading a base URL
   "requires a Centene account" because the partner portal returns a 1,128-byte shell to an
   unregistered visitor. That shell is a single-page application, not a paywall: the portal's
   catalog is served unauthenticated, publishes a production Provider Directory endpoint marked
   visibility Public and authentication None, and that endpoint answers. Ohio's Ambetter row is
   recorded against it. Texas and Florida deserve a re-review on the same basis.
2. **CHRISTUS's registered base URL is correct and its documentation is what is short.** Three
   plans on the HealthSparq platform now appear here: MercyCare and Quartz both publish a base
   ending `/api/provider-fhir-service/v1/fhir` and both answer; CHRISTUS publishes the same path
   without the `/v1/fhir` segment and does not. CHRISTUS's own page, fetched 2026-09-04 and stamped
   "Last Updated 6/24/26", prints the short form, so the registry transcribed it faithfully. The
   registry is not changed. What is now knowable, and was not before, is *why* the documented
   address fails, which is the kind of thing a correction should tell an owner.
3. **Paramount's declaration is not stable across requests.** Three probes within one hour on
   2026-09-04 returned interop readiness 0, then 60, then 60. Recorded on the entry.

Four issuers in this wave document a Provider Directory API that a stranger cannot read: Medica
documents client-credentials for it, SummaCare's returns 401, Antidote gates it behind email
registration and approval, and Aspirus's gateway requires a subscription key. Their exclusion and
verification records say so individually; the pattern is noted here because it is the same finding
four times.

### A vantage split, measured (2026-09-04)

The first publish carrying the Ohio and Wisconsin endpoints produced the evidence phase 14 of
`ROADMAP.md` has been waiting for, and it was not sought deliberately.

`ambetter-centene-provider-directory` answered an unauthenticated request from a residential
vantage with a valid R4 CapabilityStatement, twice during curation and again after the publish.
All three GitHub-hosted probing vantages received **HTTP 403** in the same hour. That is the
shape of a source-address rule applied to one provider's address space: it hits ubuntu, macos and
windows identically, because they are three hosts on one network, and no amount of sampling
inside that network reveals it.

This is exactly the argument phase 14 makes for an independent vantage, which is marked blocked
because the project does not have one. It is no longer an argument from first principles; it is a
measurement, on a named endpoint, with both readings taken within an hour of each other.

Two consequences, both already handled and recorded here so the reasoning survives:

* The endpoint's published page says the right thing rather than the confident wrong thing. It
  reads "answered HTTP 403 from 3 of 3 vantages but returned no usable document: the endpoint is
  running and refusing this request, which is not the same as being unreachable." An endpoint
  that returns 403 completed DNS, TCP, TLS and HTTP; it is up and refusing, and the page says so
  instead of guessing at an outage.
* Its registry entry now states the split. A verification record reading "live CapabilityStatement
  retrieved" beside a page reading "not observed" is confusing without it, and the confusion is
  worth removing rather than explaining: the difference is the vantage, not the endpoint.

Nothing here is a claim about why Centene's edge refuses that address space. Rate limiting, bot
filtering and a deliberate allowlist all produce this result, and this project cannot tell them
apart from outside.

## Wave thirteen: eight states at once (2026-09-04)

Arizona, Michigan, Missouri, Oklahoma, Iowa, Kansas, Louisiana and North Carolina — 52 roster
organizations, reviewed together because most of them are companies this project had already
resolved. Sixteen reviews ran: fifteen on genuinely new organizations, and one cross-cutting
check establishing whether nine national carriers publish anything state-scoped that would
change an existing mapping.

**Outcome: 18 endpoints added, the registry reaches 81, and the frame review reaches 105 of 176
organizations across twelve of thirty states.**

The cross-cutting check is what made this wave cheap. UnitedHealthcare, Centene, Oscar, Anthem,
CHRISTUS, Imperial, Cigna and HCSC publish one national surface each, so 30-odd roster rows map
to endpoints already registered rather than to new ones. That is a finding, not an absence: a
registry listing one address under eight state names would misstate how many endpoints exist.
The Ambetter review is the strongest form of it — all eight state interoperability pages were
fetched and word-diffed, and they differ only in brand name and member phone number.

**AmeriHealth Caritas Next is the exception, and nearly slipped past.** Its Florida endpoints
were already registered, and the obvious assumption was that Louisiana and North Carolina would
map to them. They do not: the publisher's own table carries separate `LAEX` and `NCEX` rows, and
each of the four endpoints returns a *distinct* CapabilityStatement whose `implementation.url`
matches its own base. This project's own precedent for byte-identical endpoints — list one, not
three — was checked and found not to apply. Four entries added rather than a mapping reused.

Held out of the registry, both as cohort exclusions carrying their evidence:

* **Medica**, in all four states it sells in here. Both base URLs are printed under their own
  headings in a document Medica hosts, but every request for the live file returns a bot
  challenge, and the version read was a 2024 archive capture. Two independent reviews reached
  the same document and the same conclusion; the second recovered the document's current
  publisher URL, which is what a person with a browser would need to confirm it.
* **Mending Health (OK)**, which publishes a full Patient Access API notice naming every
  standard it supports and then releases the endpoint only by email. Recorded with its state
  supervision status, because that bears on any re-check.

Two things this wave established about method, both worth keeping:

**An archive capture is not evidence about today, demonstrated rather than argued.** The Kansas
review first read the only Internet Archive capture of the plan's developer portal and probed
the URLs printed there. Both failed, one with a 404. The live page had different paths. Probing
those produced a working endpoint. Had the capture been trusted, Kansas would have entered the
registry with a dead address — which is precisely why Medica is held out.

**Three endpoints in the registry return different declarations between requests.** Re-probing
every live claim before entry surfaced grade movement on interop readiness while reachability
held steady, which means one host served different profile declarations on different requests.
`bcbs-kansas-provider-directory`, `bluekc-provider-directory` and `paramount-interoperability`
each carry that on their verification record. No single probe's letter is the whole picture, and
the reconciliation now groups vantages by declaration precisely so a published run can say when
they disagree.

Two curator decisions are left open rather than made here. Arizona's roster name, *Imperial
Insurance Companies, Inc.*, does not appear on Imperial's portal, which names *Imperial Health
Plan of Arizona*; whether those are the same legal entity is a judgment about corporate
identity, not about what is published. And HCSC's five-state scope, recorded on 2026-08-19,
could not be re-read on this date because the page became script-rendered; the Oklahoma mapping
rests on that earlier reading plus the Oklahoma brand publishing nothing of its own.

## Wave fourteen: eight more states, and the first measurement of who is behind them (2026-09-13)

Eight rosters reviewed in one pass — Nebraska, Alabama, Alaska, Wyoming, West Virginia,
Delaware, Indiana and Mississippi — chosen because between them they are 28 of the frame's
then-71 unreviewed rows and because 12 of those 28 are carriers whose documentation earlier
waves had already read. The review reaches **133 of 176 organizations across 20 of 30 states**,
and the registry reaches **88 endpoints**.

Every base URL below was probed once, serially, from the davis-ca residential vantage using this
project's own fetcher and probe contract (`/metadata` only, no authentication).

| Candidate | Base URL | Outcome |
|---|---|---|
| BCBS Nebraska Patient Access | api.bcbsnefhir.com/r4 | **Verified** → registry. 144 resource types, 37 supportedProfile canonicals; publisher `1upHealth`, software `1up FHIR Server` |
| BCBS Alabama Patient Access (CARIN BB) | api-bcbsal-prd.safhir.io/v1/api/carin-bb | **Verified** → registry |
| BCBS Alabama Provider Directory | api-bcbsal-prd.safhir.io/v1/api/provider-directory | **Verified** → registry |
| Premera Patient Access | opala.tech/patient-access/premera/v1/fhir-r4 | **Verified** → registry; attributed through the link chain below |
| Premera Provider Directory | opala.tech/provdir/premera/v1/fhir-r4 | **Verified** → registry; base URL printed on premera.com |
| AmeriHealth Caritas Next, Delaware — Patient Access | api-ext.amerihealthcaritas.com/DEEX/patient-api | **Verified** → registry |
| AmeriHealth Caritas Next, Delaware — Provider Directory | api-ext.amerihealthcaritas.com/DEEX/provider-api | **Verified** → registry |

Nothing was guessed and nothing that failed was probed, because every address above came out of a
document that printed it. The reason this wave has no rejection rows is not that the hit rate
improved; it is that the failures happened one step earlier, in documents that print no address
at all.

**Three organizations publish developer documentation and no readable address.** Each is a cohort
exclusion carrying its own dated review:

* **Highmark**, reached from three roster rows — Blue Cross Blue Shield of Wyoming, Highmark Blue
  Cross Blue Shield West Virginia and Highmark Blue Cross Blue Shield Delaware. The Highmark
  Health Interoperability Developer Portal's API catalog is browsable without an account and
  lists a FHIR Provider Directory API and several Patient Access APIs by name, with separate
  registration codes for the Highmark Health Organization and the BCBS Wyoming Organization. Each
  API's detail page serves the labels `Host:` and `Base path:` with no values: the portal renders
  them client-side. Highmark's own member-facing interoperability page names five legal entities
  and prints no address either. **This is the one row in the wave a person with a browser could
  most likely move into the registry**, and it is worth three roster rows.
* **HMSA (Hawaii)**, which is *not* in a cohort here because the Hawaii roster was left for a
  later wave, recorded because the work was done: HMSA publishes Patient Access, Provider
  Directory and Formulary API documentation at `io-devportal.hmsa-services.com:8446`, and the
  OpenAPI documents served there carry paths (`/metadata`, `/Patient`, …) and **no `servers`
  block**, so no base URL is stated. Access is issued by email.
* **Moda Health**, whose interoperability page routes to an Edifecs-hosted developer portal at
  `fdp.edifecsfedcloud.com` scoped to `moda.health`; the portal returned nothing but its own
  heading to an automated client.

Medica, Molina and Oscar were re-reviewed on this date rather than carried over, and each reached
the same conclusion earlier waves recorded: Medica's document still answers HTTP 403 to an
automated client, Molina's portal still prints no address readable without registering, and
Oscar's page still prints none at all and still names no legal entity, state or HIOS id.

**Premera's attribution, checked in a browser on 2026-09-18.** Both endpoints are run by
Premera's vendor, and the CapabilityStatements name `Opala` as publisher. When this wave was
first written, `premera.com/visitor/developers` served an automated client a JavaScript shell,
so the half of `docs/SAMPLING-FRAME.md`'s rule that asks for the organization's own materials was
not met. A headless-browser render of that page on 2026-09-18, with its sections expanded, moved
both entries:

* **Provider Directory: the rule is met.** Under "Provider Directory API developer guide",
  Premera's own page prints `Base URL: https://opala.tech/provdir/premera/v1/fhir-r4/`, with
  example `Practitioner`, `Organization` and `HealthcareService` queries under the same address.
* **Patient Access: attributed by a link chain, not by a printed address.** Premera's page
  describes the Patient Access API (OpenID Connect over OAuth 2.0), names Opala as its
  "Interoperability partner", and sends developers to `www.opala.com/developer-toolkit-premera`
  and `developersupport@opala.com`. That link redirects to Opala's "Premera Dev Toolkit" page,
  which prints the Patient Access capability-statement address. Premera's page does not print
  the Patient Access base URL itself.

**What this wave measured that earlier waves did not: who is behind the endpoints.** Opala's
Provider Directory documentation prints two base URLs, one for Premera and one for Navitus, a
pharmacy benefit manager that is not on this frame and was therefore not probed and not listed —
the sampling-frame rule forbids adding an endpoint because probing found it. `safhir.io` now
carries three graded endpoints across two unrelated organizations (Blue Cross and Blue Shield of
Alabama, and Community Health Group San Diego, listed since August). Measured after this wave,
over the committed registry and a restored copy of the observation record:

* **Host axis:** 88 of 88 endpoints placed, 55 distinct registrable domains. The largest domain
  spanning more than one graded organization is `amerihealthcaritas.com` with **8 endpoints
  across 3 organizations**, and those three are state plans of one parent. The largest that spans
  organizations with no common parent is **3 endpoints** — `healthsparq.com`, `epichosted.com`
  and now `safhir.io`. Unchanged in kind from the 81-endpoint reading.
* **Declared-platform axis:** 76 of 88 endpoints have a document anyone has read; the other 12 are
  named rather than counted. The largest platform spanning several organizations is
  `HAPI FHIR Server` at **9 endpoints across 7 organizations**, then `Epic` at 6 across 6, then
  `1up FHIR Server`, which this wave moved from 5 across 4 to **6 across 5**.

Neither axis reaches 15 endpoints under one third party, which is the figure the monetization
question was said to turn on. The platform axis is the one that moved, and it is the one to
recompute next wave.

## Wave fifteen: vendor-level and payer-level additions from public lists and pages (2026-10-19)

The question this wave answered: can the registry grow past payers by reading **public lists
that vendors and plans publish themselves**, without grading individual hospitals, clinics or
practices? The rule applied is the one in `CONTRIBUTING.md`: the conformance document names the
organization, or the organization's own site prints the base URL, and never a vendor's say-so
about a customer. One `/metadata` request per candidate, sequential, with the project's
User-Agent, and no robots.txt on any listed host disallowed the path (the hosts that answered the
robots.txt request at all returned 403 or 404 error pages, not rules).

**Sources evaluated.**

| Source | What it lists | Verdict |
|---|---|---|
| Epic `open.epic.com/Endpoints/R4` | A FHIR Bundle of 478 customer organizations (hospitals, clinics and practices) with base URLs; no license or reuse terms stated; asks that the data be downloaded and re-hosted, not queried at runtime | Not added. Every row is a provider organization. Held for owner review in a separate candidate file; none is graded here |
| Oracle Health `oracle-samples/ignite-endpoints` | 2,638 Endpoint and Organization entries for Millennium patient access; copyright notice only, no license file; many rows are solo practitioners with home addresses | Not added and not probed. The conformance document does not name the tenant, so attribution would rest on the vendor's list, and the list names individuals |
| ONC CHPL service base URL lists (45 CFR 170.404(b)(2)) | Per-developer lists of certified API base URLs | Not used. The CHPL API answers `API key must be presented`, and obtaining a key means registering, which the project does not do. The ASTP page links the lists but publishes no license |
| NextGen customer file (`FhirServiceBaseBundle-R4`) | Per-practice endpoints | Not used. The vendor attaches confidentiality conditions to the download. Its public page's single shared Patient Access URL is used instead |
| Flexpa endpoint directory | About 91,000 endpoints, mostly individual providers; a commercial aggregator | Not used. Not the organization's own publication, and the directory is dominated by individual providers |
| HL7 public test-server list | Public FHIR test servers | Not retrievable: the page sits behind a human-verification challenge, which this project does not work around |
| Payer and vendor developer pages | One organization's own printed base URL | Used. This is the only source that meets the attribution rule |

**Probed 26, answered 19 with a CapabilityStatement, added 11.** Of the 19, eight were left out
as redundant, out of kind, not attributable, or not gradable by this project's probe; the other
seven did not answer (below).

| Candidate | Base URL | Outcome |
|---|---|---|
| Excellus BlueCross BlueShield | fhir.excellusbcbs.com/fhir/api | **Verified** → registry (`payer`; one base serves Patient Access and Public Access) |
| UPMC Health Plan | apis.upmchp.com/FHIR/R4 | **Verified** → registry (`payer`) |
| Independence Blue Cross Patient Access | eapics.ibx.com/patient/v1/fhir | Not listed. Answers a CapabilityStatement with `Accept: application/fhir+json`, but the project's probe sends `application/fhir+json, application/json;q=0.9` and receives HTTP 400, so it would publish as *not observed*. Held for owner decision |
| Independence Blue Cross Provider Directory | eapics.ibx.com/provider/v1/fhir | Not listed, same reason as the Patient Access row. Held for owner decision |
| Independence Blue Cross Formulary | eapics.ibx.com/formulary/v1/fhir | Answers; not listed (a formulary is not a kind this registry grades) |
| Health Alliance Plan Patient Access | fhir-r4.api.hap.org | **Verified** → registry. The 2026-08-05 rejection was `api.hap.org/fhir/r4`, a guessed path; this address is the one the plan prints |
| BCBS Minnesota (production) | api.bluecrossmn.com/fhir | **Verified** → registry; the preview environment was already listed |
| MedStar Family Choice Provider Directory | fite.prd.medstar.abacusinsights.ai/provider-directory | **Verified** → registry; the document names an HL7 working group, not MedStar, so the entry says it rests on the plan's own page |
| San Bernardino County Behavioral Health Provider Directory | fhir.netsmartcloud.com/payer/provider-directory/v2/eb7b73e0-… | **Verified** → registry; the document names Netsmart, so the entry says it rests on the county's own page |
| Netsmart shared US Core endpoint | fhir.netsmartcloud.com/uscore/v1 | Answers; not listed. Two counties print the same address, and the document names the vendor but only the counties' pages connect it to anyone |
| NextGen Enterprise shared Patient Access R4 | fhir.nextgen.com/nge/prod/fhir-api-r4/fhir/r4 | **Verified** → registry (`ehr`) |
| Elation Health (production) | fhir.elationemr.com/fhir | **Verified** → registry (`ehr`) |
| Elation Health (sandbox) | sandbox.fhir.elationemr.com/fhir | Answers; not listed, redundant with production (same software) |
| Veradigm EHR R4 sandbox | fhir.fhirpoint.open.allscripts.com/fhirroute/fhir/CP00101 | **Verified** → registry (`ehr`) |
| Practice Fusion (FollowMyHealth patient apps) | api.practicefusion.com/fhir/fmh/r4/v1/0f4bdecd-… | **Verified** → registry (`ehr`) |
| Practice Fusion (Patient Fusion patient apps) | api.patientfusion.com/fhir/r4/v1/b930bc01-… | **Verified** → registry (`ehr`) |
| Practice Fusion (system apps) | api.practicefusion.com/fhir/r4/v1/0f4bdecd-… | Answers; not listed, same tenant and software as the first |
| athenahealth (production and preview) | api.platform.athenahealth.com/fhir/r4 | Answers, and the document names athenahealth, but no page of the vendor's that prints the address could be retrieved (the developer portal is a script-rendered page). Not listed until a person confirms the vendor's own page |
| eClinicalWorks open sandbox (guess) | fhir.eclinicalworks.com/ecwopendev | Rejected: HTTP 200 that is not a CapabilityStatement; also a guess, not a printed address |
| PacificSource Provider Directory and Patient Access | api.apim.pacificsource.com/fhir/{provider,patient}/R4 | Rejected: HTTP 404 on both addresses the plan prints |
| BlueCross BlueShield of South Carolina Patient Access | api.bcbssc.com/interoperability/patient-access | Rejected: HTTP 401 on `/metadata` |
| Partnership HealthPlan of California Provider Directory | us120.fhir.edifecsfedcloud.com/php_pdfhir | Rejected: HTTP 404, unchanged from the California cohort review |
| University of Utah Health Plans Provider Directory | hearth.med.utah.edu:8446/uuhp | Not concluded: TLS certificate verification failed from this vantage, which says nothing yet about the endpoint |
| University of Utah Health Plans Patient Access | webproxyprd.med.utah.edu/FHIRMyChart/api/FHIR/DSTU2 | Not listed: the plan prints a DSTU2 base, and `/metadata` did not return a CapabilityStatement |

**What did not fit.** HMSA, Regence, BlueCross BlueShield of Tennessee, Sanford Health Plan,
Select Health, Medica and others on the 43-organization unreviewed frame were looked for. Their
pages either print no base URL (addresses are emailed after registration), or send developers to a
vendor portal. That is a dated reading of those pages, not a finding about the plans, and the 43
organizations remain **not yet reviewed**: this wave added registry entries on their merits and
did not create cohorts, so no cohort rate moved.

## Wave sixteen: twenty-six large health systems, attributed by their own conformance documents (2026-10-19)

The question this wave answered: wave fifteen held Epic's public endpoint list
(`open.epic.com/Endpoints/R4`) because every row is a provider organization and the list is a
vendor's say-so about its customers. The owner then approved 29 named large health systems from
that list, and no others. The list supplied **addresses**. It is not the basis for naming anyone:
an entry is here because the CapabilityStatement the system's own server returned says, in
`implementation.description`, whose server it is. That is the attribution rule in
`CONTRIBUTING.md` applied to a provider organization, and it is why the other 449 rows on the list
were not touched.

**Selection.** One entry per system (Kaiser Permanente and Providence run several regional
endpoints; one each was approved), multi-hospital or major academic, spread across regions, plus
two public safety-net systems. Four groups, as approved: national and multi-state systems (8),
academic medical centers (12), large regional systems (7), and public and safety-net systems (2);
the added entries are 7, 12, 5 and 2 of them.

**Method.** Re-probed fresh on 2026-10-19 before adding, since the earlier probe was taken the same
day but the state of a server can change in hours. For each host: `GET /robots.txt` once,
`GET [base]/metadata`, `GET [base]/.well-known/smart-configuration`; sequential, one request at a
time per host, about one and a half seconds between requests, the project's fetcher and
User-Agent, no authentication. The repository documents no robots policy for FHIR hosts, so this
note records what each returned: **no host served a robots.txt with rules.** The responses were
HTTP 404 (13 of the 26 added hosts), 403 (5), 503 (7) and 401 (1), which are error pages and not rules, so
nothing was held on that ground. A robots.txt that disallowed the metadata path would have held
the host, and none did. Mass General Brigham's `/metadata` dropped the connection once, then
answered on the next request.

**Probed 29, answered a CapabilityStatement naming the organization 26, added 26.** Three did not
conclude (below). Each added entry is `provider`, `live_capability`, FHIR 4.0.1, 59 resource types
on software `Epic`, with a SMART configuration that also answered.

| Candidate | Base URL | Outcome |
|---|---|---|
| Kaiser Permanente - California - Southern | fhir.kp.org/service/ptnt_care/EpicEdiFhirRoutingSvc/v2014... | **Verified** → registry (`provider`; `kaiser-permanente-california-southern-fhir`) |
| Providence Health & Services - Washington/Montana | haikuwa.providence.org/fhirproxy/api/FHIR/R4 | **Verified** → registry (`provider`; `providence-health-and-services-washington-montana-fhir`) |
| Trinity Health | epic-ext.trinity-health.org/FHIR/api/FHIR/R4 | **Verified** → registry (`provider`; `trinity-health-fhir`) |
| AdventHealth | mobile.adventhealth.com/oauth2-PRD/api/FHIR/R4 | Not concluded: TLS certificate verification failed from this vantage on both attempts (the served chain leads to a Sectigo root that this trust store did not accept); not listed, and says nothing yet about the endpoint |
| Atrium Health | epicproxy.et0905.epichosted.com/FHIRProxy/api/FHIR/R4 | **Verified** → registry (`provider`; `atrium-health-fhir`) |
| Sutter Health | apiservices.sutterhealth.org/ifs/api/FHIR/R4 | **Verified** → registry (`provider`; `sutter-health-fhir`) |
| Baylor Scott & White | epicproxy.bswhealth.org/FHIR-PRD/BSW/api/FHIR/R4 | **Verified** → registry (`provider`; `baylor-scott-and-white-fhir`) |
| Texas Health Resources | epproxy.texashealth.org/FHIR/api/FHIR/R4 | **Verified** → registry (`provider`; `texas-health-resources-fhir`) |
| Cleveland Clinic | api.ccf.org/mu/api/FHIR/R4 | **Verified** → registry (`provider`; `cleveland-clinic-fhir`) |
| Mass General Brigham | ws-interconnect-fhir.partners.org/Interconnect-FHIR-MU-PR... | **Verified** → registry (`provider`; `mass-general-brigham-fhir`) |
| Johns Hopkins Medicine | epicproxy.et0842.epichosted.com/FHIRProxyPRD/api/FHIR/R4 | **Verified** → registry (`provider`; `johns-hopkins-medicine-fhir`) |
| Michigan Medicine | mcproxyprd.med.umich.edu/FHIR-PRD/api/FHIR/R4 | **Verified** → registry (`provider`; `michigan-medicine-fhir`) |
| Duke Health | health-apis.duke.edu/FHIR/api/FHIR/R4 | **Verified** → registry (`provider`; `duke-health-fhir`) |
| UCSF Health | unified-api.ucsf.edu/clinical/apex/api/FHIR/R4 | **Verified** → registry (`provider`; `ucsf-health-fhir`) |
| Stanford Health Care | sfd.stanfordmed.org/FHIR/api/FHIR/R4 | **Verified** → registry (`provider`; `stanford-health-care-fhir`) |
| UW Medicine (Washington) | fhir.epic.medical.washington.edu/FHIR-Proxy/api/FHIR/R4 | **Verified** → registry (`provider`; `uw-medicine-washington-fhir`) |
| Vanderbilt | arr01.service.vumc.org/FHIR-PRD/api/FHIR/R4 | **Verified** → registry (`provider`; `vanderbilt-university-medical-center-fhir`) |
| NYU Langone Medical Center | epicfhir.nyumc.org/FHIRPRD/api/FHIR/R4 | **Verified** → registry (`provider`; `nyu-langone-medical-center-fhir`) |
| Mount Sinai Health System | epicsoapproxyprd.mountsinai.org/FHIR-PRD/api/FHIR/R4 | **Verified** → registry (`provider`; `mount-sinai-health-system-fhir`) |
| Yale New Haven Health System | patientfhirapis.ynhh.org/pff/api/FHIR/R4 | **Verified** → registry (`provider`; `yale-new-haven-health-system-fhir`) |
| Cedars-Sinai Health System | cslinkmobile.csmc.edu/fhirproxy/api/FHIR/R4 | Not concluded: TLS certificate verification failed from this vantage on both attempts (the served chain leads to a Sectigo root that this trust store did not accept); not listed, and says nothing yet about the endpoint |
| Houston Methodist | epicproxy.et0922.epichosted.com/FHIRProxy/api/FHIR/R4 | **Verified** → registry (`provider`; `houston-methodist-fhir`) |
| Ochsner Health System | myc.ochsner.org/FHIR/api/FHIR/R4 | **Verified** → registry (`provider`; `ochsner-health-system-fhir`) |
| OhioHealth | ccpintconfg.ohiohealth.com/Interconnect-PRD-MUAPI/api/FHI... | **Verified** → registry (`provider`; `ohiohealth-fhir`) |
| Sanford Health | eprescribe.sanfordhealth.org/FHIR/api/FHIR/R4 | **Verified** → registry (`provider`; `sanford-health-fhir`) |
| Geisinger | geisapi.geisinger.edu/FHIR_PROD/api/FHIR/R4 | **Verified** → registry (`provider`; `geisinger-fhir`) |
| Henry Ford Health System | fhir.hfhs.org/FHIRProxy/api/FHIR/R4 | Not concluded: TLS certificate verification failed from this vantage on both attempts (the served chain leads to a Sectigo root that this trust store did not accept); not listed, and says nothing yet about the endpoint |
| Parkland | pmh-vmhaiku-01.pmh.org/FHIR/api/FHIR/R4 | **Verified** → registry (`provider`; `parkland-fhir`) |
| NYC Health + Hospitals | epicproxypda.nychhc.org/FHIRProxy/api/FHIR/R4 | **Verified** → registry (`provider`; `nyc-health-plus-hospitals-fhir`) |

**Names.** Entries are named as Epic's list names them, plus "FHIR API". Two differ: Vanderbilt is
listed as "Vanderbilt University Medical Center", which is the name its own document carries and
which removes the ambiguity with the university. Kaiser Permanente's `provider` entry is the
Southern California regional endpoint and is a different surface from the existing Kaiser
Permanente Health Plan payer entry; the two are not merged into one organization page.

**Held, not rejected.** AdventHealth, Cedars-Sinai and Henry Ford failed certificate verification
from this vantage twice, with a handshake that completes when verification is off. Per
`docs/SAMPLING-FRAME.md` that is a question about the prober's trust store, so no entry is written
and nothing is recorded against these systems. They can be added after a retrieval from a vantage
whose trust store accepts the served chain.

## Wave seventeen: completing the remaining ten federal-marketplace states (2026-12-31)

The remaining 10 federally-facilitated-exchange states on the PY2026 QHP Landscape Individual
Medical frame (`AR`, `HI`, `MT`, `ND`, `NH`, `OR`, `SC`, `SD`, `TN`, `UT`; 43 state-issuer rows)
had their per-state rosters frozen into `data/cohorts/<state>-marketplace.roster.csv` before any
URL was probed, and every organization's official interoperability or developer page was retrieved
from the `davis-ca` residential vantage on 2026-12-31.

**Added 6 registry entries (`1` `live_capability`, `5` `publisher_documented`), bringing the
registry to 131 endpoints and completing 30 of 30 states (176 of 176 state-issuer rows).**

| Candidate | Base URL | Outcome |
|---|---|---|
| PacificSource Provider Directory (HTML page URL) | api.apim.pacificsource.com/ProviderDirectory | **Verified** → registry (`payer_provider_directory`, `live_capability`; FHIR 4.0.1, 11 resource types). Printed on PacificSource's HTML developer instructions page; the sibling OpenAPI YAML path (`/fhir/provider/R4`) still returns HTTP 404 and remains in `data/rejected.json` |
| PacificSource Patient Access | api.apim.pacificsource.com/fhir/patient/R4 | **Listed** → registry (`payer`, `publisher_documented`; HTTP 404 on `/metadata`), promoted from `data/rejected.json` as Montana and Oregon entered curation |
| BCBS of North Dakota Patient Access | apim.bcbsnd.com/external/R4/cms/patientaccessapi | **Listed** → registry (`payer`, `publisher_documented`; HTTP 401 on `/metadata`), printed on `devportal.bcbsnd.com/apis/6994e8de9b4373b9ad15679b` |
| BCBS of North Dakota Provider Directory | apim.bcbsnd.com/external/fhir/v4/providers | **Listed** → registry (`payer_provider_directory`, `publisher_documented`; HTTP 401 on `/metadata`), printed on `devportal.bcbsnd.com/apis/providerdirectory-api` |
| BCBS of South Carolina Patient Access | api.bcbssc.com/interoperability/patient-access | **Listed** → registry (`payer`, `publisher_documented`; HTTP 401 on `/metadata`), promoted from `data/rejected.json` |
| BCBS of South Carolina Provider Directory | api.bcbssc.com/interoperability/provider-directory | **Listed** → registry (`payer_provider_directory`, `publisher_documented`; HTTP 401 on `/metadata`; publisher documentation states authentication is required) |
| Providence Health Plan OHP Medicaid Directory | fhir.phtech.com/php/provider/v1/fhir | Answers HTTP 200 (HAPI FHIR 8.6.1, 8 resource types), not attributed to `oregon-marketplace` because Providence's page explicitly labels it `Medicaid Provider Directory API` under Health Share / Providence OHP rather than an individual-market QHP surface |

## Wave eighteen: completing all twenty remaining State-Based Exchange jurisdictions (2026-12-31)

With California (`/california/`) and all 30 HealthCare.gov states complete, the remaining 20 US
jurisdictions (`CO`, `CT`, `DC`, `GA`, `ID`, `IL`, `KY`, `MA`, `MD`, `ME`, `MN`, `NJ`, `NM`,
`NV`, `NY`, `PA`, `RI`, `VA`, `VT`, `WA`) operate State-Based Exchanges (SBEs). Their PY2026
individual-market medical issuer denominator (`131` state-issuer organizations, `131` 5-digit
HIOS Issuer IDs across `20` jurisdictions) was frozen before any URL was probed by joining CMS/
CCIIO's official PY2026 State-Based Exchange QHP Public Use Files (`MARKET COVERAGE = Individual`,
`DENTAL ONLY PLAN = No`) to CMS's PY2026 Unified Rate Review Worksheet 1 PUF on HIOS Issuer ID,
committed at `data/frames/sbe-qhp-puf-py2026-individual-medical.csv` and per-state
`data/cohorts/<state>-sbe.sbe-roster.csv`. Because 45 CFR 156.221 reaches QHPs on the
federally-facilitated exchanges rather than State-Based Exchanges, every SBE cohort member
carries `"obligation_basis": "none-through-this-roster"`, and the SBE census is tracked on its
own surface (`/sbe-coverage/` and `api/sbe-coverage.json`) rather than pooled into `/coverage/`.

**Added 13 registry entries (`8` `live_capability`, `5` `publisher_documented`), bringing the
registry to 144 enabled endpoints (`122` `live_capability`, `22` `publisher_documented`) and
extending curated cohort coverage to all 50 US states and the District of Columbia (`51` cohorts,
`334` state-program roster organizations).**

| Candidate | Base URL | Outcome |
|---|---|---|
| MVP Health Care Patient Access | api.mvphealthcare.com/patientfhirapi | **Verified** → registry (`payer`, `live_capability`; FHIR 4.0.1, 25 resource types, publisher `MVP Healthcare`), serving NY and VT |
| MVP Health Care Provider Directory | api.mvphealthcare.com/provdirfhirapi | **Verified** → registry (`payer_provider_directory`, `live_capability`; FHIR 4.0.1, 8 Plan-Net resource types), serving NY and VT |
| MVP Health Care Drug Formulary | api.mvphealthcare.com/formularyfhirapi | Not listed: printed on the same page, out of kind (formulary is not a registry kind) |
| Fallon Health Provider Directory | gateway.1up.health/v1/fallon-health/r4/public | **Verified** → registry (`payer_provider_directory`, `live_capability`; FHIR 4.0.1, 144 resource types on `1up FHIR Server`), attributed from five resource links on `fallonhealth.org/about/privacy` |
| BCBS of Rhode Island Patient Access | api.bcbsri.com/PatientAccessAPI/fhir | **Verified** → registry (`payer`, `live_capability`; FHIR 4.0.1, 45 resource entries, publisher `BCBSRI`), printed in BCBSRI's `Patient-Access-API-2026-10-27.pdf` |
| BCBS of Rhode Island Provider Directory | transmitapi.goperspecta.com/v2/bcbsri | **Verified** → registry (`payer_provider_directory`, `live_capability`; FHIR 4.0.1, 7 Plan-Net resource types, software `BCBSRI FHIR Plan-Net Server`), printed in `BCBSRI_FHIR_Technical_Documentation_v2.2.pdf` |
| St. Luke's Health Plan Provider Directory | developer.stlukeshealthplan.org/api/FHIR | **Verified** → registry (`payer_provider_directory`, `live_capability`; FHIR 4.0.1, 7 Plan-Net resource types, publisher `St. Luke's Health Plan`; `robots.txt` explicitly declares `Allow: /api/FHIR/`) |
| Jefferson Health Plans Patient Access | smilercdr.healthpartnersplans.com/fhir-request-apps | **Verified** → registry (`payer`, `live_capability`; FHIR 4.0.1, 22 resource types on `Smile CDR` + HTTP 200 SMART discovery), serving both PA Jefferson entities |
| Jefferson Health Plans Provider Directory | providerfhirapi.healthpartnersplans.com | **Verified** → registry (`payer_provider_directory`, `live_capability`; FHIR 4.0.1, 8 Plan-Net resource types on `Smile CDR`), serving both PA Jefferson entities |
| Community Health Plan of Washington Patient Access | cdr-prd-chpw.smilecdr.com/member-fhir | **Listed** → registry (`payer`, `publisher_documented`; HTTP 502 on `/metadata` and SMART discovery; `robots.txt` HTTP 502) |
| Community Health Plan of Washington Provider Directory | chpw-prd-prvdr.smilecdr.com/endpoint-fhir-rest | Held, not listed: `/metadata` answered HTTP 200 (`Smile CDR`, 8 Plan-Net resources), but `chpw-prd-prvdr.smilecdr.com/robots.txt` served HTTP 200 with `User-agent: *` / `Disallow: /`, which holds the host under the Wave 16 rule |
| CDPHP Provider Directory | cdphpfhir.healthsparq.com/api/provider-fhir-service | **Listed** → registry (`payer_provider_directory`, `publisher_documented`; HTTP 404 on `/metadata`), printed on `cdphp.com/interoperability/app-developers` |
| CDPHP Drug Formulary | api.cdphpfhir.com/r4/public | Not listed: CDPHP prints `List` and `MedicationKnowledge` endpoints here specifically for its Formulary API (out of kind) and routes Patient Access registration to 1upHealth without printing a Patient Access base URL |
| Independent Health Provider Directory | ihfhir.healthsparq.com/api/provider-fhir-service | **Listed** → registry (`payer_provider_directory`, `publisher_documented`; HTTP 404 on `/metadata`), printed on Independent Health's Interop API Developer page |
| Sentara Health Plans Patient Access | shpp.interop.sentara.com/api/v1/shpp | **Listed** → registry (`payer`, `publisher_documented`; HTTP 500 on `/metadata`), printed in Sentara's App Developer Guide PDF |
| Sentara Health Plans Provider Directory | shpp.interop.sentara.com/shpp/api/plannet | **Listed** → registry (`payer_provider_directory`, `publisher_documented`; HTTP 404 on `/metadata`), printed on Sentara's Machine Readable Data page |

## Wave nineteen: client-rendered JS portals and the national Medicare Advantage enrollment frame (2026-12-31)

Two additions on one date:

1. **Unauthenticated browser DOM inspection of client-rendered SBE developer portals** (`Blue Cross Blue Shield of Massachusetts`, `Healthfirst`, and `Geisinger Health Plan`), checking whether JavaScript SPAs that serve empty HTML shells to `urllib` render production FHIR R4 base URLs publicly without logging in. Two did (`BCBS Massachusetts` Patient Access and `Healthfirst` Provider Directory) and entered `data/registry.json` as `publisher_documented`, upgrading both `massachusetts-sbe.json` and `new-york-sbe.json`; `Geisinger`'s `/aeh/s/asset-catalog` rendered `"There are no APIs in the portal."` when unauthenticated, confirming login gating.
2. **National Medicare Advantage parent-organization frame (`>= 100,000` Part 422 enrollees)**, drawn from CMS's December 2026 Monthly Enrollment by Contract Public Use File (`Monthly_Report_By_Contract_2026_12.csv`: `36,043,400` Part 422 Medicare Advantage beneficiaries across `165` parent organizations under `Local CCP`, `Regional CCP`, `PFFS`, and `MSA` contracts) and frozen at `data/frames/medicare-advantage-parent-orgs-2026-12.csv` (`32` parent organizations covering `33,042,927` beneficiaries — `91.68%` of all US Medicare Advantage enrollment) before any new URL was probed. Twenty-six of the 32 parents were already covered by `data/registry.json` or existing state reviews; retrieving the remaining six parents' official developer pages surfaced four live-answering surfaces across three parents (`Devoted Health`, `MHH Healthcare / MCS Classicare`, and `Clover Health`), of which four entered `data/registry.json` as `live_capability` and one host (`api.prod.devoted.com`) was held under `robots.txt` `Disallow: /`.

**Added 6 registry entries (`4` `live_capability`, `2` `publisher_documented`), bringing the registry to 150 enabled endpoints (`126` `live_capability`, `24` `publisher_documented`) across 52 curated cohorts (`366` total cohort member records across all 50 US states, DC, and national Medicare Advantage).**

| Candidate | Base URL | Outcome |
|---|---|---|
| BCBS of Massachusetts Patient Access | api.bluecrossma.com/fhir/v4 | **Listed** → registry (`payer`, `publisher_documented`; HTTP 404 on `/metadata` and SMART discovery), rendered without login on `developer.bluecrossma.com/interops-fhir` under *Getting the Access Token for Production Integration* |
| Healthfirst Provider Directory | developer-portal-provider-directory-api.healthfirst.org | **Listed** → registry (`payer_provider_directory`, `publisher_documented`; HTTP 400 `MissingAuthenticationTokenException` on `/metadata`), rendered without login on `devportal.healthfirst.org/` under *Provider Directory API → Endpoint* |
| Devoted Health Provider Directory | fhir.devoted.com/fhir | **Verified** → registry (`payer_provider_directory`, `live_capability`; FHIR 4.0.1, 15 resource types on `HAPI FHIR Server` 8.12.0; `robots.txt` HTTP 404), printed on `devoted.com/developers/provider-directory-api` |
| Devoted Health Patient Access | api.prod.devoted.com/fhir | Held, not listed: `/metadata` and SMART discovery answered HTTP 200 (`publisher: Devoted Health, Inc.`, 23 resource types), printed on `devoted.com/developers/patient-access-api`, but `api.prod.devoted.com/robots.txt` served HTTP 200 with `User-agent: *` / `Disallow: /`, which holds the host under the Wave 16 rule |
| MCS Classicare Patient Access | gateway.1up.health/v1/mcs/r4 | **Verified** → registry (`payer`, `live_capability`; FHIR 4.0.1, 144 resource types on `1up FHIR Server`), printed on `mcsclassicare.com/en/Pages/InteroperabilityDeveloper.aspx` |
| MCS Classicare Provider Directory | gateway.1up.health/v1/mcs/r4/public | **Verified** → registry (`payer_provider_directory`, `live_capability`; FHIR 4.0.1, 144 resource types on `1up FHIR Server`), printed on `mcsclassicare.com/en/Pages/InteroperabilityDeveloper.aspx` |
| Clover Health Patient Access | interop-api.cloverhealth.com/fhir/patient-access | **Verified** → registry (`payer`, `live_capability`; FHIR 4.3.0, 10 resource types, `Counterpart Health FHIR API`, + HTTP 200 SMART discovery), printed on `cloverhealth.com/developers` |

