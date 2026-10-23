# 1. The second Stripe account, click by click

Menu names below are the ones `docs/compliance-bundle-owner-steps.md` uses. Stripe renames and
moves Dashboard menus (webhooks and API keys have been moving under Workbench), so treat each
label as a pointer and not a guarantee; this pack was written without access to the Dashboard and
the labels were not checked against it.

## Create the account

1. Sign in to the Stripe Dashboard with the login that owns gtfs-scorecard's account.
2. Open the account menu at the top left and choose **New account**.
3. Name it `FHIR Scorecard`. Choose the country the business is in and finish the short form.
4. Stay in test mode. Activation (business details, bank account, identity) can wait until
   `04-open-the-tier.md`, but start it early because Stripe's review is not instant.

## Public details and policies (once; applies to test and live)

Settings, then Business, then Public details:

1. Public business name: `FHIR Scorecard`
2. Statement descriptor: `FHIR SCORECARD`
3. Support email: the address buyers' replies should reach
4. Website: `https://fhir.chelseakr.com`
5. Terms of service: `https://fhir.chelseakr.com/bundle/trust/`. Set this before creating the
   Payment Links: their consent box links to this account-level value.
6. Privacy policy: `https://fhir.chelseakr.com/privacy/`

Settings, then Business, then Customer emails: turn on **Successful payments** and **Refunds**.
Under your own profile's communication preferences, turn on the email for successful payments;
at this volume that email is the order monitor.

Settings, then Payments, then Payment methods: leave cards (with Apple Pay, Google Pay and Link)
on and delayed methods such as ACH Direct Debit off.

Tax: decide with a tax advisor before live mode. Leave automatic tax off until an active
registration exists. This pack does not decide it.

## Create the objects (test mode)

The definitions are in `stripe-objects.json`. Two ways:

**With the script (recommended; it is the tested path).**

1. Developers, then API keys, then **Create restricted key**. Name `fhir-setup-temp`. Set
   Products to Write, Prices to Write, Payment Links to Write, and everything else to None.
2. Copy the `rk_test_...` value into a shell variable without echoing it, run
   `scripts/stripe-setup.sh --dry-run` and read the two plans and prices it prints, then run
   `scripts/stripe-setup.sh`, then unset the variable. The exact commands are in
   `docs/compliance-bundle-owner-steps.md`, section 2.
3. Delete `fhir-setup-temp` (Developers, API keys, the key, Delete).

**By hand.** Product catalog, Add product: the name and description in `stripe-objects.json`.
Add the two prices as one-time USD, $249.00 and $499.00, with nicknames `bundle_15` and
`bundle_100`. Then Payment links, Create: one link per price with quantity 1, "Don't show
confirmation page" and the redirect URL from the file, Terms of service collection set to
required, and the custom submit-button text from the file. Add metadata `plan` with the plan key.
Copy each price id (`price_...`) for `terraform.tfvars` and each link URL for `plan.json`; the
script writes both for you and a hand setup has to. A hand setup is untested by this repository.

## The Lambda's key

Create a second restricted key, `fhir-bundle-lambda`, with Checkout Sessions set to Read and
everything else None. Keep the value for `03-secrets-and-names.md`. Line items are part of
Checkout Sessions, so that one permission covers both reads the setup route makes.

## Repeat in live mode

After activation, switch to live mode and repeat the object creation and both keys. Live and test
price ids differ, and `stripe_mode` in `terraform.tfvars` must match the key in SSM: a test key
under `stripe_mode = "live"`, or the reverse, is refused by the Lambda.
