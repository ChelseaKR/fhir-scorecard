# 3. Secrets, the webhook, and every name the code expects

No value appears in this repository, in Terraform state or in a Lambda environment variable. The
three secrets are SSM `SecureString` parameters that the owner creates by hand and the Lambdas
read at run time.

## The three SSM secrets (region us-west-2, prefix `/fhir-scorecard/compliance-bundle`)

| Parameter name | Holds | Comes from | Created in |
| --- | --- | --- | --- |
| `/fhir-scorecard/compliance-bundle/stripe-restricted-key` | The `fhir-bundle-lambda` key, `rk_test_...` or `rk_live_...`. A key whose prefix is not `rk_<stripe_mode>_` reads as absent, so a full `sk_` key is refused | `01-second-stripe-account.md` | Step 3 of the order |
| `/fhir-scorecard/compliance-bundle/github-dispatch-token` | A fine-grained token: owner ChelseaKR, only repository `fhir-scorecard`, Actions read and write, one-year expiry | GitHub, Settings, Developer settings | Step 3 of the order |
| `/fhir-scorecard/compliance-bundle/stripe-webhook-secret` | The webhook's signing secret, `whsec_...` | The webhook endpoint page, after the endpoint exists | Step 5 of the order |

Create each with `aws ssm put-parameter --type SecureString --region us-west-2 --name <name>
--value "$V"`, reading `V` with `read -rs V` and running `unset V` afterward; the exact commands
are in `docs/compliance-bundle-owner-steps.md`, sections 4 and 6. Replace a value with
`--overwrite`. Put the token's expiry date on the owner's calendar: an expired token makes every
setup form answer "the build could not start" and nothing else says why.

While any of the three is missing, the setup Lambda refuses every checkout before it reads Stripe
(`common.payments_enabled`), and with `payments_enabled = "1"` the Terraform plan fails.

## The webhook

Stripe Dashboard, Developers, Webhooks, Add endpoint (it may sit under Workbench):

- URL: the `webhook_url` output, which is `<api_base>/webhook`
- Events: `checkout.session.completed` and `checkout.session.async_payment_succeeded`, and no others
- One endpoint per mode; the live endpoint gets its own signing secret. Events from the other
  mode are ignored.

## Repository variables and the role secret (GitHub, ChelseaKR/fhir-scorecard)

| Kind | Name | Value |
| --- | --- | --- |
| Variable | `ARTIFACTS_BUCKET` | output `artifacts_bucket` |
| Variable | `BUNDLE_API_BASE` | output `api_base` |
| Variable | `SES_FROM` | `reports@chelseakr.com`, which must equal `ses_from_address` in Terraform |
| Variable | `AWS_REGION` | `us-west-2` |
| Secret | `AWS_ROLE_ARN` | output `fulfillment_role_arn` |

## Terraform inputs (none is a secret)

`stripe_mode` (`test` or `live`), `stripe_price_ids` (exactly the keys `bundle_15` and
`bundle_100`, each blank or `price_...`, no id on two plans), `payments_enabled` (exactly `"0"` or
`"1"`), `ssm_prefix`, `ses_identity`, `ses_from_address`, `github_repo`, `allow_origin`,
`project`, `region`. `scripts/stripe-setup.sh` writes the first three.

## In `data/bundle/plan.json`

`setup_api_base` (the `api_base` output), each plan's `checkout_url` (the Payment Link URL), and
`paymentsAvailable`. The script writes the links; the owner sets the other two in a pull request.
