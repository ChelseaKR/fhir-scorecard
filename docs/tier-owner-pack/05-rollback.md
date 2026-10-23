# 5. Rollback

Each stage can be undone, and the first undo is the cheapest and the one to reach for.

## Close the tier (seconds to minutes; use this first)

1. In `data/bundle/plan.json` set `"paymentsAvailable": false`. Open a pull request, merge it,
   then run `gh workflow run pages.yml -R ChelseaKR/fhir-scorecard --ref main`. A merge alone does
   not redeploy. After the deploy the page shows no price and no link again.
2. Set `payments_enabled = "0"` in `infra/compliance-bundle/terraform.tfvars` and apply. The setup
   route then answers 503 and builds nothing, whatever else is configured. This also protects
   anyone who still has an old Payment Link URL.
3. A buyer who already paid and has not received an archive: re-run the build with
   `gh workflow run compliance-bundle.yml -R ChelseaKR/fhir-scorecard --ref main -f
   order_ref=<the order_ref in the failed run's summary>`, or refund from the Dashboard. The
   promise on the site is a full refund on request within 30 days and whenever an archive has not
   arrived within two business days.

## Stop Stripe from taking money

- Payment Links: open each, then Deactivate. The old URL then shows an inactive notice.
- Prices: archive both (a price cannot be deleted once used). Archiving does not touch past
  payments.
- Keys: delete `fhir-bundle-lambda`, and `fhir-setup-temp` if it still exists.
- Webhook: disable or delete the endpoint.

## Take the AWS side down (only if abandoning the tier)

1. Close the tier first (above).
2. Empty the artifacts bucket (objects expire in 30 days on their own, but Terraform does not set
   `force_destroy`, so `destroy` fails on a non-empty bucket).
3. `terraform -chdir=infra/compliance-bundle destroy`, after reading the plan: it should list the
   28 resources and nothing else. The `bundles` table has point-in-time recovery; destroying it
   discards the idempotency claims for past orders.
4. Delete the three SSM parameters, which Terraform does not manage, and the repository variables
   and secret from `03-secrets-and-names.md`.
5. The state bucket `fhir-scorecard-tfstate-ckr` and the shared OIDC provider and SES identity are
   not this module's to remove.

## What cannot be undone

- A Stripe price's plan, amount and currency are fixed once created. A changed price or cap needs
  new price objects and a new `terraform.tfvars`. This is why the cap was raised before any price
  existed.
- A refunded card payment still costs the fee Stripe keeps.
- An archive already emailed stays valid until its 30-day link expires; the download route is the
  only way to it, and closing the tier does not revoke a link already sent.
- Reverting the cap from 100 back to 70 after prices exist would also leave `bundle_100`'s price
  object selling a smaller product than its label; do not.
