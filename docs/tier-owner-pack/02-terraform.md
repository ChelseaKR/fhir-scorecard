# 2. The Terraform: what it is and the order to run it

Read from `infra/compliance-bundle/main.tf` and `backend.tf`. Terraform was not run to write this
page: no `init`, `plan`, `apply` or `validate`, and no AWS call of any kind. "Expect" lines below
are what the code implies, not what a plan printed.

## Before the first command

- The state bucket `fhir-scorecard-tfstate-ckr` (us-west-2) must exist, with versioning on. Terraform
  does not create it; `docs/compliance-bundle-owner-steps.md`, section 4, has the two commands.
- The account must already hold a GitHub OIDC identity provider for
  `https://token.actions.githubusercontent.com` (gtfs-scorecard's Terraform created one) and an
  SES identity `chelseakr.com` out of the sandbox. The module reads the provider and builds the SES
  ARN; it creates neither. **Not determined:** which AWS account and profile the owner applies this
  in. The module's comments say the shared account that already holds those two; if the product
  should live in its own member account, the provider and the SES identity must exist there, and
  the backend bucket name in `backend.tf` changes.
- `scripts/stripe-setup.sh` writes `infra/compliance-bundle/terraform.tfvars` with `stripe_mode`,
  both price ids and `payments_enabled = "0"`. Keep that file out of git.

## The 28 resources

| # | Resource | What it is |
| --- | --- | --- |
| 1 | `terraform_data.commercial_gate_guard` | Holds two preconditions: with payments on, no price id may be blank; the SES from-address must sit on the SES identity |
| 2 | `aws_s3_bucket.artifacts` | The private bucket `fhir-scorecard-compliance-bundles-<account id>` for orders and archives |
| 3 | `aws_s3_bucket_ownership_controls.artifacts` | Bucket-owner-enforced, so no ACLs |
| 4 | `aws_s3_bucket_public_access_block.artifacts` | All four public-access blocks on |
| 5 | `aws_s3_bucket_server_side_encryption_configuration.artifacts` | AES256 at rest |
| 6 | `aws_s3_bucket_lifecycle_configuration.artifacts` | Expire `compliance-bundles/` and `compliance-requests/` after 30 days; abort incomplete uploads after 1 day |
| 7 | `aws_s3_bucket_policy.artifacts` | Deny any request that is not over TLS |
| 8 | `aws_dynamodb_table.subscriptions` | `fhir-scorecard-compliance-bundle-subscriptions`, on demand; dormant until refresh plans are sold |
| 9 | `aws_dynamodb_table.bundles` | `fhir-scorecard-compliance-bundle-bundles`, on demand, TTL on `expires_at`, point-in-time recovery; holds capability rows, `session#` claims and `checkout#` notes |
| 10 | `aws_iam_role.lambda` | Execution role both Lambdas assume |
| 11 | `aws_iam_role_policy_attachment.logs` | The AWS managed basic-execution (CloudWatch Logs) policy |
| 12 | `aws_iam_role_policy.lambda` | Table access, read archives, write orders, and `ssm:GetParameter` on exactly the three secret ARNs |
| 13 | `aws_cloudwatch_log_group.setup` | Setup Lambda logs, 90 days |
| 14 | `aws_cloudwatch_log_group.webhook` | Webhook Lambda logs, 90 days |
| 15 | `aws_lambda_function.setup` | Python 3.12, 256 MB, 30 s; serves `POST /setup` and `GET /download/{bundle_id}` |
| 16 | `aws_lambda_function.webhook` | Python 3.12, 256 MB, 15 s; serves `POST /webhook` |
| 17 | `aws_apigatewayv2_api.api` | The HTTP API `fhir-scorecard-compliance-bundle` |
| 18 | `aws_apigatewayv2_integration.setup` | API to setup Lambda |
| 19 | `aws_apigatewayv2_integration.webhook` | API to webhook Lambda |
| 20 | `aws_apigatewayv2_route.setup` | `POST /setup` |
| 21 | `aws_apigatewayv2_route.setup_options` | `OPTIONS /setup` (CORS preflight) |
| 22 | `aws_apigatewayv2_route.download` | `GET /download/{bundle_id}` |
| 23 | `aws_apigatewayv2_route.webhook` | `POST /webhook` |
| 24 | `aws_apigatewayv2_stage.default` | The `$default` stage, auto-deploy, throttled at 10 requests a second, burst 20 |
| 25 | `aws_lambda_permission.setup` | Lets API Gateway invoke the setup Lambda |
| 26 | `aws_lambda_permission.webhook` | Lets API Gateway invoke the webhook Lambda |
| 27 | `aws_iam_role.fulfillment` | The role `compliance-bundle.yml` assumes by GitHub OIDC, trusted for `repo:ChelseaKR/fhir-scorecard:ref:refs/heads/main` only |
| 28 | `aws_iam_role_policy.fulfillment` | Read orders, write archives, and send SES mail only from `reports@chelseakr.com` |

Read, not created: the caller identity, the GitHub OIDC provider, and (only when
`payments_enabled = "1"`) the three SSM parameters, read without decryption so their values never
enter state. The package build directory (`infra/compliance-bundle/build`) is zipped by an
`archive_file` data source.

Outputs the later steps need: `api_base`, `webhook_url`, `artifacts_bucket`,
`fulfillment_role_arn`, `ssm_parameter_names`.

## Order

Terraform orders the 28 resources itself from references; the order that matters is yours.

1. Build the package: `scripts/build-lambda-package.sh infra/compliance-bundle`. It must run
   before any plan, and it refuses a package holding a binary for the wrong platform.
2. `terraform -chdir=infra/compliance-bundle init`.
3. With `payments_enabled = "0"` (the script's default): `terraform plan -out=tfplan`. Expect
   28 to add, 0 to change, 0 to destroy, which is what the existing checklist records. Stop if
   it says anything else.
4. `terraform apply tfplan`, then `terraform output`.
5. Create the Stripe webhook against `webhook_url` and the third SSM secret
   (`03-secrets-and-names.md`), and set the repository variables.
6. Test-mode walk-through (`docs/compliance-bundle-owner-steps.md`, section 9). For it,
   set `payments_enabled = "1"` and apply: the plan fails if any of the three SSM parameters is
   missing, or any price id is blank. That failure is the gate working.
7. Going live: set `stripe_mode = "live"` and the live price ids in `terraform.tfvars`, replace
   the two Stripe secrets in SSM, and apply again. Expect only in-place changes to the two
   Lambdas' environment (`STRIPE_MODE`, `STRIPE_PRICE_IDS`, `PAYMENTS_ENABLED`) and no
   destroys. This expectation is from reading the code and has not been checked by a plan.

`tfplan` and `terraform.tfvars` stay local and out of git.
