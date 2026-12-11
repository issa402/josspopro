# AWS Operations Guide

This document explains the AWS adapter in `aws_handler.py`. It does not deploy resources. Work with your AWS/platform/security owners and use infrastructure as code before production.

## 1. Service responsibilities

| Service | One job in this design |
|---|---|
| EventBridge Scheduler | Invoke Lambda on an approved one-time or recurring schedule with a JSON campaign payload. |
| Lambda | Run the same client/report logic without a server to maintain. |
| Secrets Manager | Store the Proofpoint JWT outside code and Lambda environment variables. |
| IAM | Grant the scheduler and function only the actions/resources they require. |
| KMS | Protect the S3 report object with a customer-managed key; optionally protect the secret with another customer-managed key. |
| S3 | Store completed reports in a private, controlled prefix. |
| CloudWatch | Receive Lambda operational logs and metrics; trigger alarms. |

AWS documents that EventBridge Scheduler invokes Lambda asynchronously and supports retry limits and retention for unprocessed events. See [Invoke Lambda on a schedule](https://docs.aws.amazon.com/lambda/latest/dg/with-eventbridge-scheduler.html).

## 2. Handler contract

The Lambda handler is:

```text
aws_handler.lambda_handler
```

Expected event:

```json
{
  "campaign_name": "Exact campaign name"
}
```

Required environment variables:

| Variable | Example kind of value | Purpose |
|---|---|---|
| `PROOFPOINT_SECRET_ID` | Secret ARN or name | Passed to `GetSecretValue`. |
| `PROOFPOINT_REGION` | `US` | Selects the Proofpoint tenant host, not the Lambda region. |
| `REPORT_BUCKET` | private bucket name | Destination bucket. |
| `REPORT_KMS_KEY_ID` | KMS key ARN | Passed as `SSEKMSKeyId` for the report object. |

Expected secret value:

```json
{
  "jwt": "the-token-only"
}
```

Do not place the token in the event, environment variables, source, layer, deployment ZIP, or logs.

## 3. Invocation trace

1. Validate `campaign_name` before contacting AWS or Proofpoint.
2. Require all four environment variables.
3. Call Secrets Manager `GetSecretValue` and parse `SecretString` as JSON.
4. Create `ProofpointClient` with the tenant region and JWT.
5. Generate the workbook under Lambda's writable `/tmp` storage.
6. Upload the complete file to `proofpoint-reports/<aws_request_id>.xlsx`.
7. Request S3 server-side encryption with KMS (`aws:kms`) and the configured key.
8. Delete temporary data when `TemporaryDirectory` exits.
9. Return only status, bucket, and key—not event rows or the token.

AWS's Python secret guide lists `secretsmanager:GetSecretValue` as the required action and warns not to log secrets: [retrieve a secret with the Python SDK](https://docs.aws.amazon.com/secretsmanager/latest/userguide/retrieving-secrets-python-sdk.html).

## 4. Packaging

`requests` and `XlsxWriter` are not included in the standard Lambda Python runtime. `boto3` is supplied by the runtime, but packaging the bounded version from `requirements.txt` keeps local and deployed behavior aligned. Choose one supported approach:

- build a ZIP containing source plus installed dependencies for the Lambda runtime/architecture;
- create a Lambda layer for dependencies;
- build a Lambda container image;
- use AWS SAM/CDK/CloudFormation packaging.

You can prepare the ZIP from Mac Terminal. Lambda runs Linux, and the package must match the function's runtime and processor architecture. This example targets Python 3.12 on x86_64. For a Lambda function configured for arm64, use `manylinux_2_28_aarch64` and `manylinux2014_aarch64`. Choose the target based on the Lambda setting. [AWS Python ZIP packaging guide](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html)

```bash
source .venv/bin/activate
package_dir="$(mktemp -d)"
mkdir -p output
package_zip="$(pwd)/output/proofpoint-reporting-$(basename "$package_dir").zip"

python -m pip install -r requirements.txt --target "$package_dir" \
  --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 \
  --implementation cp --python-version 3.12 --only-binary=:all: --no-compile &&
  cp aws_handler.py proofpoint_client.py report.py "$package_dir/" &&
  (cd "$package_dir" && zip -qr "$package_zip" .) &&
  printf 'Created %s\n' "$package_zip"
```

Treat this as a learning command, not a repeatable production pipeline. A real deployment should use a clean build directory, checksum the artifact, scan dependencies, and create resources through versioned infrastructure as code.

## 5. Least-privilege IAM

Replace all placeholders. Keep secret, bucket prefix, and keys as narrow as practical.

### Lambda execution role

The project-specific portion resembles:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadOneProofpointSecret",
      "Effect": "Allow",
      "Action": "secretsmanager:GetSecretValue",
      "Resource": "arn:aws:secretsmanager:REGION:ACCOUNT_ID:secret:SECRET_NAME-*"
    },
    {
      "Sid": "WriteOnlyReportPrefix",
      "Effect": "Allow",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::REPORT_BUCKET/proofpoint-reports/*"
    },
    {
      "Sid": "EncryptReportObjects",
      "Effect": "Allow",
      "Action": [
        "kms:GenerateDataKey",
        "kms:Decrypt"
      ],
      "Resource": "arn:aws:kms:REGION:ACCOUNT_ID:key/REPORT_KEY_ID"
    }
  ]
}
```

S3 documents that `PutObject` always requires `s3:PutObject`, and an SSE-KMS upload also requires `kms:GenerateDataKey` and `kms:Decrypt`: [PutObject permissions](https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html#API_PutObject_RequestSyntax).

If Secrets Manager uses a customer-managed key rather than `aws/secretsmanager`, the role and that secret key's policy may also need a tightly scoped `kms:Decrypt`. Keep the secret-key statement distinct from the report-key statement so the purpose is visible.

Lambda also needs permission to write its log group/stream. Use the appropriate AWS-managed basic execution policy or an equivalent scoped policy approved by your platform team.

### Scheduler execution role

Scheduler needs only permission to invoke the target function:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "lambda:InvokeFunction",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT_ID:function:FUNCTION_NAME"
    }
  ]
}
```

Its trust policy must permit `scheduler.amazonaws.com` to assume the role. Follow the official Scheduler/Lambda instructions rather than copying account-specific ARNs.

### Policies outside IAM

Identity policy alone may not be enough. Review:

- KMS key policies for both report and secret keys;
- S3 bucket policy and public-access block;
- organization SCPs and permission boundaries;
- VPC endpoints and endpoint policies if the function runs in a VPC;
- cross-account restrictions if any resource is outside the function account.

## 6. S3 and KMS decisions

Recommended controls:

- block all public access;
- use bucket-owner-enforced object ownership;
- require TLS in the bucket policy;
- deny uploads that do not request the approved KMS key;
- restrict readers separately from writers;
- enable versioning if audit/recovery requires it;
- define lifecycle expiration from the approved retention period;
- consider Object Lock only if compliance requirements justify its operational cost;
- record the metric-definition version and reporting cutoff in future structured summaries.

The current key uses the unique Lambda request ID. That avoids collisions, but retries create multiple objects. A mature design should first save an immutable/versioned aggregate summary and derive Excel from it. A canonical key might include tenant, campaign GUID, cutoff, and metric version. Use conditional writes or versioning to make reruns safe.

## 7. Scheduling and failure handling

Do not schedule until a manual development invocation works and its report reconciles.

Configure Scheduler with:

- the exact JSON event expected by the handler;
- an explicit time zone and cron/rate expression;
- a retry policy based on Proofpoint/AWS failure behavior;
- a dead-letter queue for exhausted asynchronous deliveries;
- a schedule execution role scoped to one function;
- a documented owner and disable procedure.

The current client does not retry `429` or `5xx`. Scheduler retrying a whole invocation may produce another object because keys include request IDs. Before production, define test-first behavior for API backoff, AWS upload retry, duplicate invocation, and last-known-good report preservation.

## 8. Networking

Lambda must reach the public Proofpoint regional host over HTTPS and reach AWS service endpoints.

- A Lambda outside your VPC normally has managed outbound internet access.
- A Lambda attached to private VPC subnets needs an approved egress path (often NAT) for Proofpoint.
- Interface/gateway endpoints can provide private access to supported AWS services such as Secrets Manager, S3, KMS, and CloudWatch, subject to your architecture.
- DNS, proxy, firewall, certificate inspection, and route rules can all affect the call.

Never “fix” certificate errors by disabling TLS verification.

## 9. Runtime configuration

Select timeout and memory after measuring a representative largest campaign. The Lambda timeout must accommodate every Proofpoint page plus workbook creation and upload. The client currently allows up to 100 pages with per-request connect/read timeouts, so worst-case duration can be much longer than one request.

Lambda `/tmp` is ephemeral. Configure sufficient ephemeral storage for the workbook, but do not rely on it for durable history. The context manager removes the temporary folder after a normal invocation; the execution environment itself may be reused.

## 10. Logs, metrics, and alarms

Log operational metadata, not sensitive payloads. Useful fields include:

- run/request ID;
- campaign GUID or an approved non-sensitive reference;
- stage (`secret`, `fetch`, `summarize`, `upload`);
- page count and row count;
- duration;
- outcome and sanitized error category;
- bucket/key after successful upload;
- metric-definition version and reporting cutoff in a future design.

Never log the JWT, authorization header, secret response, raw event body, full employee identifiers, or workbook contents.

Alarm on Lambda errors/throttles, excessive duration, dead-letter messages, and lack of expected successful publication. A “function invoked” log is not proof of a complete report.

## 11. Deployment readiness checklist

- [ ] Proofpoint contract checked against current vendor docs/support.
- [ ] One known campaign probes successfully.
- [ ] Full local report reconciles with the approved UI report.
- [ ] Metric definitions and data retention approved.
- [ ] Dependencies built for the selected Python runtime and architecture.
- [ ] Secret contains valid JSON with `jwt`; rotation owner is named.
- [ ] Function environment contains all four non-secret settings.
- [ ] Function role is scoped to one secret, one S3 prefix, and required keys.
- [ ] Scheduler role is scoped to one function.
- [ ] Bucket public access is blocked; encryption, readers, and lifecycle are defined.
- [ ] Key policies, bucket policy, SCPs, and boundaries are tested.
- [ ] Egress to Proofpoint and AWS endpoints is verified.
- [ ] Timeout, memory, and ephemeral storage are load-tested.
- [ ] Retry/idempotency behavior is implemented and tested.
- [ ] Logs contain no credential or employee-level payload.
- [ ] Alarms and dead-letter handling reach a named operator.
- [ ] Infrastructure and deployment are reproducible from reviewed code.
- [ ] Rollback and schedule-disable steps are documented and exercised.
