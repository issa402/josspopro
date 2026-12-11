# Deploy the ZenGuide report pilot from a Mac

This Terraform stack runs the same Python reporting code you use locally. Its output is an aggregate Excel workbook in a private S3 bucket. The dashboard dataset and BI integration remain future work.

```text
Manual invocation or EventBridge Scheduler → Lambda (aws_handler.lambda_handler)
                                                 ├─ read existing Secrets Manager JWT
                                                 ├─ fetch ZenGuide pages and count events
                                                 ├─ write the Excel report to KMS-encrypted S3
                                                 └─ send execution logs to CloudWatch
```

Read the [Terraform source walkthrough](../docs/terraform-line-by-line.md) alongside the [Python source walkthrough](../docs/python-line-by-line.md). Commands below assume you started in the repo root in Mac Terminal.

## 1. Practice without AWS credentials

Install Terraform and check `terraform version`. Initialize the provider from the lockfile, validate the configuration, and run the mock tests. Initialization downloads the provider. The mock plans do not create resources or call the AWS API. [Terraform provider mocking](https://developer.hashicorp.com/terraform/language/tests/mocking)

```zsh
terraform -chdir=terraform init -backend=false
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform validate
terraform -chdir=terraform test
```

## 2. Prepare an approved development deployment

1. Set up the [project virtual environment](../README.md#install-on-macos). Build the ZIP from the [Mac packaging instructions](../docs/aws-operations.md#4-packaging). The ZIP must target **Python 3.12 on Linux x86_64**, even on Apple Silicon.
2. Use your organization's AWS CLI profile for the approved development account. Run `aws sts get-caller-identity` and confirm the account before planning.
3. Have the authorized secret owner store the JWT in the existing Secrets Manager secret as JSON with a `jwt` property. Use a full secret ARN from the same AWS account and region as Lambda. For a customer-managed secret key, provide its ARN in `secret_kms_key_arn` and ensure that key's policy permits the Lambda role to decrypt through Secrets Manager. The stack reads a secret reference into configuration and leaves the JWT in Secrets Manager.
4. Copy the example variables and fill in the AWS region, globally unique bucket name, ZenGuide tenant region, secret ARN, exact pilot campaign, and ZIP path. Paths such as `../output/your-package.zip` resolve from the `terraform` folder when using `-chdir=terraform`. Keep `schedule_enabled = false`.

```zsh
cp -n terraform/pilot.tfvars.example terraform/pilot.tfvars
open -e terraform/pilot.tfvars
```

The pilot uses local Terraform state. Keep it in a controlled workspace. For team deployment, agree on an approved remote backend and state access before the first apply. The deployer needs the organization's approved permissions to manage the listed resources and pass the two service roles.

## 3. Review the plan and apply only in the approved account

```zsh
terraform -chdir=terraform init
terraform -chdir=terraform plan -var-file=pilot.tfvars -out=pilot.tfplan
terraform -chdir=terraform show pilot.tfplan
```

Review the account, region, bucket, KMS key, log group, two IAM roles, function, and disabled schedule. The plan reads AWS. The next command creates resources and can incur AWS charges. Apply the reviewed plan only after approval and keep the same ZIP available.

```zsh
terraform -chdir=terraform apply pilot.tfplan
terraform -chdir=terraform output
```

## 4. Prove the complete AWS flow before enabling the schedule

In the AWS Lambda console, select the function named by the Terraform output. Create a test event with the exact approved campaign name and run it once.

```json
{"campaign_name": "Replace with the exact campaign name"}
```

Confirm that the handler returns `status: completed`, then verify the returned object exists under `proofpoint-reports/` and shows SSE-KMS with the intended key. Check CloudWatch for errors and reconcile the workbook against the same ZenGuide campaign. The operator needs separate permissions to invoke Lambda, view logs, or read and decrypt the report. Lambda's execution role only writes the report.

Once approved, set `schedule_enabled = true`, review a new plan, and apply that plan. The schedule uses the campaign name you configured and defaults to once per day. It does not discover completed campaigns. Scheduler delivery retries and Lambda execution retries are separate. A replay can create another workbook since object keys use the Lambda request ID. Add alerting, artifact retention, and duplicate-run handling before depending on this as a production reporting service. [AWS Lambda invocation behavior](https://docs.aws.amazon.com/cli/latest/reference/lambda/invoke.html)

To pause, set `schedule_enabled = false` and apply a reviewed plan. Terraform protects the report bucket and KMS key from accidental destruction. Before deliberate teardown, decide what to retain, preserve any required reports and access to their encryption key, and have the owner review the removal plan. Removing a key can make retained reports unreadable.
