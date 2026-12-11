"""AWS Lambda adapter: secret retrieval, report generation, and encrypted upload."""

# Use the standard library for JSON, environment variables, paths, and temporary storage.
import json
import os
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory

# The AWS SDK uses the configured Lambda execution role for AWS API calls.
import boto3

# The Lambda handler shares the reporting code with the local CLI.
from proofpoint_client import ProofpointClient
from report import write_report


def _required_environment(name: str) -> str:
    # Treat missing, empty, and whitespace-only settings as configuration errors.
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Required Lambda configuration {name} is missing.")
    return value


def _read_jwt(secret_id: str) -> str:
    # Fetch the JSON secret using the reference supplied by Terraform.
    response = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)
    # Decode the secret value and normalize malformed data to an error that omits the value.
    try:
        secret = json.loads(response["SecretString"])
        jwt = secret["jwt"]
    except (KeyError, TypeError, json.JSONDecodeError):
        raise ValueError("The configured secret does not contain a valid JWT value.") from None
    # Reject missing or whitespace-only credentials before building the API client.
    if not isinstance(jwt, str) or not jwt.strip():
        raise ValueError("The configured secret does not contain a valid JWT value.")
    return jwt.strip()


def lambda_handler(event, context) -> Mapping[str, str]:
    """Generate one named campaign report from an EventBridge-style event."""
    # The scheduler supplies campaign_name in its JSON payload. Validate it before making AWS calls.
    campaign = event.get("campaign_name") if isinstance(event, dict) else None
    campaign = campaign.strip() if isinstance(campaign, str) else ""
    if not campaign:
        raise ValueError("Lambda input must include a campaign_name.")

    # Terraform sets these four environment variables on the function.
    secret_id = _required_environment("PROOFPOINT_SECRET_ID")
    region = _required_environment("PROOFPOINT_REGION")
    bucket = _required_environment("REPORT_BUCKET")
    kms_key_id = _required_environment("REPORT_KMS_KEY_ID")
    # Use the Lambda invocation identifier in the object name to avoid sharing a fixed report key.
    request_id = getattr(context, "aws_request_id", "")
    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("Lambda context must include an AWS request ID.")

    # Only the API client needs the token. The S3 upload uses AWS credentials from the role.
    client = ProofpointClient(region, _read_jwt(secret_id))
    key = f"proofpoint-reports/{request_id}.xlsx"
    # Lambda provides writable space under /tmp. The context manager cleans up the report on exit.
    with TemporaryDirectory(dir="/tmp") as folder:
        path = write_report(client, campaign, Path(folder) / "report.xlsx")
        # Open the ZIP-based workbook as binary data. S3 reads the stream during PutObject.
        with path.open("rb") as workbook:
            boto3.client("s3").put_object(
                Bucket=bucket,
                Key=key,
                Body=workbook,
                ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                # Request explicit server-side encryption using the configured KMS key.
                ServerSideEncryption="aws:kms",
                SSEKMSKeyId=kms_key_id,
            )
    # Return an object reference after the upload finishes. Leave the workbook contents in S3.
    return {"status": "completed", "bucket": bucket, "key": key}
