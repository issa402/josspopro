# Terraform line-by-line guide

Read this with the files open in a second tab. Start with the variables, follow one value into Lambda, then follow one workbook into S3. The [Mac deployment runbook](../terraform/README.md) has the commands for the pilot.

## What Terraform does here

The AWS provider translates the configuration into AWS operations. Terraform reads the `.tf` files in the directory as one module, builds a dependency graph from their references, and compares the result with the infrastructure recorded in state. You can read the files in any order, but the walkthrough below follows the path a value takes through the module.

In HCL, a block starts with `{` and closes with `}`. An argument assigns a value with `=`. A `variable` provides an input, a `local` names a calculation, a `data` block reads information, a `resource` declares something managed, and an `output` displays a useful result. In an address like `aws_s3_bucket.reports.arn`, the first component is the resource type, the second is its local label, and the third is an attribute. An ARN is an AWS resource identifier. `jsonencode()` translates an HCL object into a string accepted by AWS policy and event APIs.

Line ranges group statements that work together. Blank lines separate steps, and closing brackets finish the block, list, or object described for that range.

## versions.tf

| [Source lines](../terraform/versions.tf) | What they do |
| --- | --- |
| 1–2 | Open the Terraform settings block and allow Terraform CLI versions from 1.7 up to, but excluding, 2.0. The 1.7 minimum supports provider mocks in the test file. |
| 3–9 | Declare the provider dependency and call it `aws`. The Registry source is `hashicorp/aws`. The pessimistic constraint `~> 6.0` allows compatible 6.x versions. Terraform records the version it actually selects in its lockfile. |
| 11–13 | Configure the AWS provider to operate in the deployment region supplied as `var.aws_region`. This is where Lambda runs, which is independent of your ZenGuide tenant region. |
| 15 | Read the active AWS partition. The module uses its partition identifier for ARN validation and its DNS suffix when building regional service names for IAM conditions. |
| 16 | Read the AWS caller identity. The account ID ties the secret reference and the Scheduler trust policy to the account in which Terraform is running. |
| 18–20 | Compose the object ARN pattern from the bucket ARN and `/proofpoint-reports/*`. The wildcard represents every workbook key under this prefix. Both IAM and KMS checks reuse the same pattern. |

## variables.tf

| [Source lines](../terraform/variables.tf) | What they do |
| --- | --- |
| 1–4 | Require an AWS region as a string. The description explains that the Lambda function, storage, and preexisting secret belong in that region. |
| 6–9 | Require a globally unique bucket name as a string. The configuration uses it to create the report bucket. |
| 11–13 | Require a ZenGuide region code as a string. The Lambda handler passes this to the API client for host selection. |
| 14–18 | `contains()` checks the value against five supported uppercase codes. An unsupported value stops planning with the specified error. |
| 20–23 | Require the complete ARN of an existing Secrets Manager secret. The ARN locates the secret whose JSON payload has a `jwt` property. |
| 25–29 | Accept the ARN of a customer-managed KMS key used by the secret, when relevant. The `null` default leaves the extra decrypt statement out of the role policy. |
| 31–33 | Require the campaign name used by the scheduled event. |
| 34–38 | Strip surrounding whitespace with `trimspace()` for the validation check, then require a positive length. This check catches empty and spaces-only values. |
| 40–43 | Require the local path to the Lambda ZIP. The ZIP has to exist during planning so Terraform can compute the hash. Its contents must work with the function runtime and architecture. |
| 45–48 | Set a default identifier for the pilot. The Lambda function, schedule, log group, and IAM role names derive from it. Pick a distinct name for each separate stack. |
| 49–53 | Use `regex()` to match the full name against the permitted characters and length. `can()` turns a mismatch into a failed validation instead of reporting an unhandled regex error. |
| 55–59 | Define the schedule switch as a Boolean. The default is `false`, so a newly deployed pilot can be tested manually before recurring calls begin. |
| 61–65 | Define the expression as text and default it to `rate(1 day)`. The Scheduler resource uses this expression when enabled. |

## storage.tf

| [Source lines](../terraform/storage.tf) | What they do |
| --- | --- |
| 1–4 | Create a KMS key for report encryption. The description identifies its purpose, rotation is enabled, and AWS waits 30 days if key deletion is scheduled. Keep this key available for as long as its reports need to be readable. |
| 6–9 | Reject a Terraform plan that destroys or replaces the key while this resource declaration includes `prevent_destroy`. |
| 11–13 | Create the S3 bucket using the configured name. `force_destroy = false` leaves a nonempty bucket protected from automatic object removal by Terraform. |
| 15–18 | Also reject a Terraform plan that destroys or replaces the bucket while this declaration includes `prevent_destroy`. |
| 20–21 | Bind the separate public-access block to the created bucket by its ID. |
| 22 | Block operations that would install a new public ACL. An access control list (ACL) is a legacy grants mechanism for S3 resources. |
| 23 | Block new public bucket policies. |
| 24 | Ignore any public grants in ACLs when evaluating access. |
| 25–26 | Restrict access when a public policy already exists, then close the public-access block. |
| 28–33 | Bind ownership controls to this bucket. `BucketOwnerEnforced` disables ACLs and makes the bucket owner own the bucket's objects. Access is controlled through policies. |
| 35–38 | Bind default encryption to this bucket and keep S3 Bucket Keys disabled. That preserves an object-level KMS encryption context so the Lambda role can scope its key usage to the workbook prefix. |
| 39–44 | Use S3 server-side encryption with KMS (`aws:kms`) and supply the report key ARN as the default. Python also requests the same mode and key explicitly on each upload. |
| 46–50 | Attach the TLS policy to this bucket and encode the policy using AWS's IAM policy language version and a list of statements. |
| 51–55 | Deny S3 actions for any principal when `aws:SecureTransport` is false. Both the bucket ARN and the wildcard object ARN are listed so the condition applies to bucket-level and object-level requests. |
| 56–58 | Close the statement list, convert the policy to JSON, and finish the resource. |

S3 Bucket Keys change the encryption context from the object ARN to the bucket ARN. Changing the setting requires reviewing the KMS policy together with it. [S3 Bucket Keys](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html)

## lambda.tf

| [Source lines](../terraform/lambda.tf) | What they do |
| --- | --- |
| 1–4 | Create the CloudWatch Logs group using Lambda's `/aws/lambda/<function-name>` convention and set retention to 30 days. This pre-created group lets the function role avoid a general permission to create log groups. |
| 6–8 | Create the Lambda execution role and begin defining its trust policy. Trust determines who can assume the role. |
| 9–16 | Use IAM policy version `2012-10-17` and allow the Lambda service principal to call `sts:AssumeRole`. Lambda receives temporary credentials for runtime AWS requests. |
| 18–22 | Attach an inline policy named `reporting` to that role. The role reference creates a dependency and tells Terraform which role to modify. This second policy determines what the function may do after assuming the role. |
| 23–28 | Begin a statement list and allow creating log streams and writing events for the existing report group. The suffix `:*` covers the streams beneath the group. |
| 29–33 | Permit `GetSecretValue` for the configured secret ARN only. This is the call Python uses immediately before making an authenticated ZenGuide request. |
| 34–38 | Permit `PutObject` for keys matching the workbook prefix. The Lambda role gains upload access from this statement. |
| 39–42 | Allow the data-key and decrypt operations used for SSE-KMS only on the report key. |
| 43–47 | Require that KMS calls arrive through S3 in the deployment region and that the encryption context matches the report object prefix. `StringEquals` checks the service exactly. `StringLike` evaluates the wildcard in the object ARN. |
| 48–51 | Use a conditional to supply either an empty list or one extra statement. A supplied secret-key ARN adds decrypt permission for that key. `concat()` appends the result to the required statements. |
| 52–60 | On that optional statement, limit decrypt to requests through regional Secrets Manager for the exact secret ARN, then close the statement, policy, and role policy resource. The existing key's policy must also allow the use. |
| 62–64 | Declare the function, set its AWS name, and assign it the IAM role we created. ARN references become Terraform graph dependencies. |
| 65–66 | Set the path to the ZIP and hash its bytes with SHA-256 in base64 form. Terraform can detect changed code even when the filename stays the same. |
| 67 | Name the Python module and function AWS invokes. `aws_handler.lambda_handler` means `lambda_handler()` inside `aws_handler.py` at the ZIP root. |
| 68–71 | Set Python 3.12, x86_64, 512 MB of memory, and a 300-second invocation timeout. Mac packaging must target this AWS runtime. Large or slow campaigns may exceed five minutes. |
| 73–75 | Start the environment-variable map and pass the Secrets Manager ARN under the exact key Python reads. Only the reference belongs in configuration and state. |
| 76 | Pass the ZenGuide region separately from the AWS provider region. |
| 77 | Pass the destination bucket's name to Python. |
| 78–80 | Pass the report KMS key ARN and close the environment map. Python supplies it to S3 as part of the encrypted upload request. |
| 82–90 | Before creation or update, verify that the secret ARN starts with the active partition, region, and account prefix. A mismatch yields the supplied error. This checks the ARN prefix. Lambda confirms secret availability and access at runtime. |
| 92–93 | Explicitly depend on the attached reporting policy so Terraform creates it before the Lambda function. The function's role reference alone establishes ordering for the role itself. |

## scheduler.tf

| [Source lines](../terraform/scheduler.tf) | What they do |
| --- | --- |
| 1–3 | Create a dedicated Scheduler group named after the pilot. The group is the source boundary for the execution role. |
| 5–12 | Create a separate Scheduler role. The trust policy allows the Scheduler service to assume it. Scheduler needs a role to invoke Lambda, and Lambda needs its own role to read the secret and write reports. |
| 13–19 | Require both the current AWS account and the exact schedule group ARN for role assumption, then finish the trust policy. |
| 21–26 | Attach the `invoke-report` permission policy to the Scheduler role. Convert the HCL statement list into JSON. |
| 27–32 | Allow only `lambda:InvokeFunction` against the exact function ARN, then close the statement, policy, and resource. |
| 34–36 | Declare the recurring schedule and assign it the configured name and dedicated group. |
| 37–39 | Convert the Boolean switch into AWS's `ENABLED` or `DISABLED` state. Configure the expression and use UTC for evaluating it. |
| 41–43 | Turn off the optional flexible delivery window. The schedule does not intentionally spread invocation across a configured window. |
| 45–48 | Define the target as the Lambda function, provide the Scheduler role ARN, and serialize a JSON object with the exact `campaign_name` field that the Python handler expects. |
| 49–53 | Limit delivery retries to two and the retryable event age to 900 seconds, then close the target. These settings govern Scheduler delivery. Lambda has separate controls for failures after event delivery. |
| 55–62 | Require the invoke policy and all four storage configuration resources to exist before creating or updating the schedule. The S3 bucket reference in Lambda establishes a bucket dependency but does not by itself require the separate protection resources. |

AWS's trust-policy guidance uses the full schedule group ARN for `aws:SourceArn`. [Scheduler trust policy conditions](https://docs.aws.amazon.com/scheduler/latest/UserGuide/cross-service-confused-deputy-prevention.html)

## outputs.tf

| [Source lines](../terraform/outputs.tf) | What they do |
| --- | --- |
| 1–3 | Output the deployed function name used by a manual Lambda invocation. |
| 5–7 | Combine the deployed bucket name and workbook prefix into an `s3://` location. Each invocation writes a workbook below that prefix. |
| 9–11 | Output the log group name so an operator can find the function's logs in CloudWatch. |

## pilot.tfvars.example

| [Source line](../terraform/pilot.tfvars.example) | What it does |
| --- | --- |
| 1 | Shows a sample AWS deployment region. Use the region of the preexisting secret. |
| 2 | Gives a placeholder for a new globally unique S3 bucket name. |
| 3 | Shows the US ZenGuide tenant code as an example. Choose the code that matches the tenant. |
| 4 | Shows the format of the ARN for the preexisting secret. Substitute the full reference, including its suffix. |
| 5 | Gives a placeholder for the exact pilot campaign name that Scheduler sends. |
| 6 | Points to a ZIP under the repository's `output/` directory when running Terraform from `terraform/`. Replace it with the actual artifact name. An absolute path also works. |
| 7 | Keeps recurring runs off during the manual pilot. |

The example uses the `.example` suffix so Terraform won't load it as a deployment input by itself. Copy it to the filename from the runbook and pass that file with `-var-file`. The actual environment's values belong in that local file.

## tests/pilot.tftest.hcl

| [Source lines](../terraform/tests/pilot.tftest.hcl) | What they do |
| --- | --- |
| 1–4 | Replace AWS with a mock provider and make partition lookups return the common partition and DNS suffix. |
| 5–8 | Set a fabricated caller account ID so the ARN prefix and the Scheduler trust condition can be evaluated offline. |
| 10–15 | Supply example variables for the test runs. The pretend secret ARN matches the fake account and region. |
| 16–17 | Provide an existing fixture file for the local hash function and close the variable block. The mock plan only checks wiring, so it can hash the project's dependency manifest. A real deployment requires a Lambda ZIP. |
| 19–25 | Run a plan with the default schedule switch and require state `DISABLED`. A false assertion reports the provided message. |
| 27–30 | Use `&&` to require all four S3 public-access settings to be enabled. |
| 32–35 | Verify both the handler reference and the secret ARN passed in the Lambda environment block. `[0]` selects its one environment block. |
| 37–40 | Parse the planned Scheduler input back into an HCL value and check that it contains the configured campaign name. |
| 42–49 | Loop over the encryption rules and their settings. `alltrue()` checks that the rules use SSE-KMS and keep Bucket Keys off. |
| 51–56 | Run a second plan using a local override that sets the schedule switch to true. |
| 58–62 | Require that this explicit override changes the schedule state to `ENABLED`. |

These plans check how the module evaluates. Provider mocks skip resource creation and vendor requests, so a staging run is still needed to check effective AWS permissions and Proofpoint responses. [Terraform provider mocking](https://developer.hashicorp.com/terraform/language/tests/mocking)

## .terraform.lock.hcl

| [Source lines](../terraform/.terraform.lock.hcl) | What they do |
| --- | --- |
| 1–2 | Generated comments explain that Terraform maintains this file during initialization and may replace manual edits. |
| 4–6 | Identify the provider by its full Registry address, record the exact selected version, and record the version range used for selection. |
| 7–28 | List package checksums and close the provider block. `h1:` checksums describe provider package contents, and `zh:` checksums describe the published ZIP archives. There are multiple entries because provider packages differ across operating systems and processor architectures. |

Keep the generated lockfile in Git and review its changes when upgrading the provider. The lockfile records dependencies, while state records managed infrastructure. [Terraform dependency lockfile](https://developer.hashicorp.com/terraform/language/files/dependency-lock)

## Check your understanding

1. Trace `campaign_name` from the variable file to the Scheduler event and then to `event.get("campaign_name")` in Python.
2. Find both IAM roles. Explain which can invoke the function and which can call Secrets Manager.
3. Trace the report key from `storage.tf` through `REPORT_KMS_KEY_ID` to the S3 upload.
4. Explain why changing the deployment ZIP's contents triggers an update even when its filename stays the same.
5. Find the offline test that verifies recurring runs stay disabled. Use the runbook to identify the separate live check for a real API response.
