# Opening the paid tier: the owner pack

Everything in this folder is a step only the owner takes. Nothing here has been run. No Stripe
object exists for this product, no AWS resource with "fhir" in its name exists, and the three SSM
secrets do not exist. The repository cannot charge anyone while `paymentsAvailable` is `false` in
`data/bundle/plan.json`, and this pack never changes that value: flipping it is the last step,
in `04-open-the-tier.md`.

Decisions this pack assumes, both made 2026-10-22:

- **Account.** The tier opens with a second Stripe account under the owner's existing login, not
  on gtfs-scorecard's account. The reasoning is in `docs/compliance-bundle-owner-steps.md`,
  section 0.
- **Prices and cap.** $249 for up to 15 endpoints and $499 for up to 100. The plan keys are
  `bundle_15` and `bundle_100`. The cap was raised from 70 before any price existed, because a
  Stripe price's plan cannot be changed afterward.

This pack adds to `docs/compliance-bundle-owner-steps.md` and does not replace it. That checklist
stays the step-by-step record of the commands; this folder adds the click-by-click account setup,
the object definitions as data, a resource-by-resource reading of the Terraform, one table of
every secret and name, the check to run before the flag flip, and a rollback.

| File | What it holds |
| --- | --- |
| `01-second-stripe-account.md` | Create the account and set it up, click by click |
| `stripe-objects.json` | The product, two prices, two Payment Links, two restricted keys and the webhook, exactly as the script creates them |
| `02-terraform.md` | The 28 resources, what each is, and the plan and apply order |
| `03-secrets-and-names.md` | The three SSM secrets, the webhook, the repository variables, and every name the code expects |
| `04-open-the-tier.md` | The single flag flip, and the checks to run first |
| `05-rollback.md` | How to close the tier, undo each stage, and what cannot be undone |

## Order of work

1. `01-second-stripe-account.md`, steps 1 to 4 (account, settings; activation can wait).
2. Test mode: create the objects in `stripe-objects.json` (run `scripts/stripe-setup.sh`, or by
   hand), then the two restricted keys.
3. `03-secrets-and-names.md`: the GitHub token and the first two SSM secrets.
4. `02-terraform.md`: build, init, plan, apply with payments off.
5. Webhook, then the third secret, then the repository variables
   (`03-secrets-and-names.md`).
6. Test-mode purchase end to end (`docs/compliance-bundle-owner-steps.md`, section 9).
7. Live mode: the same objects again, live keys, the live webhook, `payments_enabled = "1"` and
   an apply.
8. `04-open-the-tier.md`: the checks, then the one-line flag flip, then one live purchase,
   refunded.

Every step before 8 is reversible and none of them can take a payment: the page shows no price
and no Buy link until all of `paymentsAvailable`, `setup_api_base` and both `checkout_url`
values are present (`site.bundle_offers`).

## Timing

The 2026-12-15 target (owner decision A) leaves the owner about two to three hours of account
steps and a Stripe activation. Activation (business details, bank account, identity) can take
longer than the clicking; start step 1 and the activation form first.
