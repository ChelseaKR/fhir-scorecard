# 4. Opening the tier: the single flag flip

The flip is one value: `"paymentsAvailable": false` becomes `true` in `data/bundle/plan.json`.
Nothing else changes in that pull request except `setup_api_base` if it was not already set. Do
not start until everything in `README.md`'s order of work before step 8 is done in both modes:
live price ids in `terraform.tfvars`, `stripe_mode = "live"`, `payments_enabled = "1"`
applied, live keys and live webhook secret in SSM, live Payment Links in `plan.json`.

## What must already be true (the page fails closed otherwise)

`site.bundle_offers` sells nothing unless `paymentsAvailable` is exactly `true`, `setup_api_base`
is the deployed API, the currency is three capital letters, and each plan has a positive price and
a `checkout_url` that is a Stripe Payment Link. A plan missing any of these is not shown, and the
page keeps saying "This tier is not open yet" when no plan qualifies.

## Run these first, on the branch that holds the flip

1. The contract and page tests, with the flag set to `true` on that branch:

   `.venv/bin/python -m pytest tests/test_compliance_bundle_contract.py tests/test_site_bundle_pages.py -q`

   The test `test_an_open_tier_sells_every_plan_and_never_through_a_test_mode_link` is skipped
   while the flag is false and runs once it is true. It fails if any `checkout_url` still contains
   `/test_` or if either plan is not on sale. A skip in the output means the flag was not true on
   that branch; do not proceed on a skip.
2. The whole gate, `make verify`, exit 0, with no "gate FAILED" line anywhere in the log.
3. Render the page and read the result. From the repository root, with the flag true on the branch:

   `.venv/bin/python -c "import json,pathlib;from fhir_scorecard.site import bundle_page;p=json.loads(pathlib.Path('data/bundle/plan.json').read_text());b=bundle_page('https://fhir.chelseakr.com',p).body;print(b.count('data-bundle-plan'),'not open yet' in b,'$249' in b,'$499' in b)"`

   Expect `2 False True True`. With the flag still false the same command prints `0 True False
   False`.
4. Terraform has `payments_enabled = "1"` applied against the live price ids (the plan was clean),
   and `terraform output api_base` equals `setup_api_base` in the file.
5. One more test-mode walk-through of `docs/compliance-bundle-owner-steps.md`, section 9, if
   anything in Terraform or the Lambdas changed since the last one.

## Flip, deploy, check

1. Open the pull request with the one-value change, merge it on green.
2. A merge to main does not redeploy the site. Run
   `gh workflow run pages.yml -R ChelseaKR/fhir-scorecard --ref main`.
3. Open `https://fhir.chelseakr.com/bundle/`: two prices, two Buy links, no "not open yet" notice.
4. Buy `bundle_15` once with the owner's own card, walk the setup form to the delivered email, and
   refund it from the Dashboard (about $7.52 is kept by Stripe on a $249 card payment). That one
   purchase is the only proof that the live key, live webhook and live Payment Links agree.
5. In GA4, mark `view_item` and `begin_checkout` as key events (section 13 of the checklist). They
   fire only while a plan is on sale (ADR 0007).

## If any check fails

Do not merge the flip. If it is already merged, go straight to `05-rollback.md`, first step.
