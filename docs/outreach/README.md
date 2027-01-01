# External Adoption & Community Launch Kit

Ready-to-use, non-adversarial announcements and inquiry notes backed by the committed data in
[`data/frames/qhp-landscape-py2026-individual-medical.csv`](../../data/frames/qhp-landscape-py2026-individual-medical.csv),
[`data/cohorts/`](../../data/cohorts/), [`data/registry.json`](../../data/registry.json), and
[`docs/findings/2026-12-31-national-marketplace-fhir-census.md`](../findings/2026-12-31-national-marketplace-fhir-census.md).

Every quantitative claim in this kit is checked against the committed registry and cohort files by
[`tests/test_outreach_evidence.py`](../../tests/test_outreach_evidence.py) so outreach copy never
drifts from the dataset.

## Ground rules for external communication

1. **Observability, never compliance.** Never describe an organization as "non-compliant" or
   "failing CMS-9115-F." 45 CFR 156.221 does not require an issuer to print its production FHIR
   base URL on an unauthenticated webpage; what this project measures is whether an outside party
   can verify public conformance without entering a business or registration relationship first.
2. **State the two-document boundary.** Every probe requests only `GET [base]/metadata` and
   `GET [base]/.well-known/smart-configuration` over HTTPS — no patient data, no credentials, no
   synthetic registration.
3. **Name the network vantage.** Automated daily runs reconcile three GitHub-hosted runner images
   on one provider network, with off-network `probes-<vantage>.json` ingestion supported via
   `fhir-scorecard probe` (`docs/independent-vantage.md`).
4. **Lead with `/claim/`.** Every payer-facing note invites corrections or additions via
   <https://chelseakr.github.io/fhir-scorecard/claim/> and offers immediate updates with full provenance.

---

## 1. HL7 FHIR Zulip (`chat.fhir.org` — `#implementers`, `#smart`, `#davinci pdex-plan-net`)

**Subject:** Open-source PY2026 HealthCare.gov FHIR Discovery Census (30 states, 176 issuers) + CLI/CI grader

Hi everyone — sharing an open-source, dependency-free observability tool and completed national
dataset for public FHIR R4 discovery surfaces (`[base]/metadata` and
`[base]/.well-known/smart-configuration`):

- **Live observatory & dataset:** <https://chelseakr.github.io/fhir-scorecard/> (`dataset.csv`, `api/coverage.json`, Atom feeds)
- **National census brief:** `docs/findings/2026-12-31-national-marketplace-fhir-census.md`
- **Source & PyPI CLI (`Apache-2.0`):** <https://github.com/ChelseaKR/fhir-scorecard> (`uvx --from fhir-scorecard fhir-scorecard check <base-url>`)

### What we found across all 30 HealthCare.gov states (PY2026 QHP Landscape)

We froze all **176 state-issuer organizations across 30 federally-facilitated-exchange states**
from CMS's PY2026 QHP Landscape Individual Medical file and reviewed every issuer's public
developer/interoperability documentation by hand (`0` unreviewed):

- **94 of 176** (`53.4%`, 95% Wilson score interval `46.0%` to `60.6%`) publish a base URL from
  which an unauthenticated `CapabilityStatement` was retrieved.
- **9 of 176** publish a base URL in their own materials that did not answer (`401`, `404`, or
  `500`), retained in the registry as `publisher_documented` so public gateway behaviors stay
  observable.
- **73 of 176** publish no base URL readable without developer registration or partner onboarding.
- **Surface asymmetry:** **81 of 176** state-issuer rows expose a live-verified Provider Directory
  `/metadata` document, whereas only **40 of 176** expose an unauthenticated Patient Access
  `/metadata` document (**54 of the 94** verified rows are verified *solely* through their
  Provider Directory surface).

### Technical diagnostics for server operators

Alongside deterministic capability/profile checks cited to retained FHIR R4 and SMART passages,
`fhir-scorecard check` runs zero-extra-request discovery diagnostics on the two responses it
already fetches:

- Browser-launch `Access-Control-Allow-Origin` verification on `/metadata` and
  `/.well-known/smart-configuration`, cross-checked against `CapabilityStatement.rest.security.cors`
- Cross-document OAuth `authorize` / `token` URI consistency between `/metadata` and SMART
  discovery, plus HTTPS/host hygiene
- SMART Backend Services (`private_key_jwt`, `client_credentials`, `system/` scopes) and Bulk Data
  `$export` declaration reporting (`/cms-0057-f/`)

Corrections, missing public base URLs, and feedback on the grading rubric are very welcome via
<https://chelseakr.github.io/fhir-scorecard/claim/> or GitHub issues.

---

## 2. Health Policy & Health-Services Research Pitch (*Health Affairs Forefront* / Academic Brief)

**Working Title:** *Half of HealthCare.gov Insurers Expose a Publicly Verifiable FHIR Endpoint — and Most That Do Expose Only Their Provider Directory*

**Pitch Summary (150 words):**

Federal interoperability rules under CMS-9115-F and the upcoming 2027 CMS-0057-F mandates rely on
HL7 FHIR APIs to give patients and authorized applications standardized access to claims, clinical
data, and provider directories. Yet no federal monitor tracks payer FHIR endpoints the way ONC's
Lantern project monitors certified EHR endpoints on the provider side.

Using CMS's Plan Year 2026 QHP Landscape Individual Medical file as a fixed census denominator
(**176 state-issuer organizations across all 30 HealthCare.gov states**, representing **97,082
plan-county rows** and **183 HIOS issuer IDs**), we conducted a complete manual review of every
issuer's public interoperability documentation (`0` unreviewed). While **94 of 176** state-issuer
rows (`53.4%`, 95% Wilson CI `46.0%`–`60.6%`) publish a live-answering FHIR base URL, **54 of
those 94** answer only for Provider Directory while gating Patient Access base URLs behind partner
portals; only **40 of 176** expose an unauthenticated Patient Access capability statement. Another
**9** print broken or credential-gated `/metadata` URLs, and **73** withhold base URLs behind
registration. All underlying data, exclusion citations, and verification code are openly published
at <https://chelseakr.github.io/fhir-scorecard/coverage/>.

---

## 3. Constructive Payer Developer-Relations Verification Note

**Subject:** Verifying [Organization Name]'s public FHIR R4 listing on chelseakr.github.io/fhir-scorecard

Hello [Organization Name] Interoperability / Developer Relations team,

I maintain `fhir-scorecard` (<https://chelseakr.github.io/fhir-scorecard/>), an independent open-source observatory
 covering **150 public FHIR endpoints** across **52 curated cohorts** covering all 50 US states,
the District of Columbia, and national Medicare Advantage (California's Medi-Cal / Covered
California plans, all 30 HealthCare.gov states, all 20 State-Based Exchange jurisdictions for Plan
Year 2026, and the 32 Medicare Advantage parent organizations enrolling at least 100,000
beneficiaries).

The tool touches **zero patient data and performs no authentication** — it makes at most two
unauthenticated `GET` requests (`[base]/metadata` and `[base]/.well-known/smart-configuration`)
and publishes a free, printable engineering report for each listed surface showing exact FHIR R4 /
SMART specification citations, CORS/OAuth discovery consistency, and CMS-0057-F Backend Services /
Bulk Data declarations.

- **If your organization is currently listed under "no public base URL found" or
  "publisher-documented, did not answer":** that is a dated record of what an unregistered visitor
  could read on your public developer page, never a compliance claim. If you publish an
  unauthenticated production FHIR R4 `/metadata` URL that our review missed (or if an API gateway
  WAF rule blocks GitHub Actions runner IPs while allowing residential traffic), you can submit or
  update it directly at <https://chelseakr.github.io/fhir-scorecard/claim/>.
- **To run the exact same check privately in your own CI pipeline before release:**
  `uvx --from fhir-scorecard fhir-scorecard check https://your-fhir-base-url --kind payer`

Thank you for your work on public healthcare interoperability, and please reach out via the claim
form or repository issues if any attribution detail should be updated.
