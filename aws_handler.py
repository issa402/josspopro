"""AWS Lambda adapter: secret retrieval, report generation, and encrypted upload."""

# `json` decodes the secret JSON. `Path` builds paths such as /tmp/<folder>/report.xlsx.
import json
import os
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory

# Boto3 uses the Lambda execution role for AWS calls such as GetSecretValue and PutObject.
import boto3

# Both the Mac CLI and Lambda call the same write_report() for 'Practice Campaign'.
from proofpoint_client import ProofpointClient
from report import write_report


def _required_environment(name: str) -> str:
    # A missing REPORT_BUCKET or a value made only of spaces raises a configuration error.
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Required Lambda configuration {name} is missing.")
    return value


def _read_jwt(secret_id: str) -> str:
    # `secret_id` is a secret reference such as a Secrets Manager ARN. GetSecretValue retrieves its value.
    response = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)
    # `SecretString` can contain JSON shaped like {"jwt":"<raw-jwt>"}. Decode it to look up 'jwt'.
    try:
        secret = json.loads(response["SecretString"])
        jwt = secret["jwt"]
    except (KeyError, TypeError, json.JSONDecodeError):
        raise ValueError("The configured secret does not contain a valid JWT value.") from None
    # A value of null or spaces for the jwt key stops execution before requests reach Proofpoint.
    if not isinstance(jwt, str) or not jwt.strip():
        raise ValueError("The configured secret does not contain a valid JWT value.")
    return jwt.strip()


def lambda_handler(event, context) -> Mapping[str, str]:
    """Generate one named campaign report from an EventBridge-style event."""
    # An example scheduler event is {"campaign_name":"Practice Campaign"}, with no token inside it.
    campaign = event.get("campaign_name") if isinstance(event, dict) else None
    campaign = campaign.strip() if isinstance(campaign, str) else ""
    if not campaign:
        raise ValueError("Lambda input must include a campaign_name.")

    # `PROOFPOINT_SECRET_ID` contains a reference, while `PROOFPOINT_REGION` can be 'US'.
    secret_id = _required_environment("PROOFPOINT_SECRET_ID")
    region = _required_environment("PROOFPOINT_REGION")
    bucket = _required_environment("REPORT_BUCKET")
    kms_key_id = _required_environment("REPORT_KMS_KEY_ID")
    # An invocation ID of 'demo-123' becomes the key proofpoint-reports/demo-123.xlsx.
    request_id = getattr(context, "aws_request_id", "")
    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("Lambda context must include an AWS request ID.")

    # Pass the raw JWT to the API client for its Bearer header. S3 uses the AWS execution role.
    client = ProofpointClient(region, _read_jwt(secret_id))
    key = f"proofpoint-reports/{request_id}.xlsx"
    # `TemporaryDirectory(dir='/tmp')` can create /tmp/<folder>/report.xlsx and clean it up automatically.
    with TemporaryDirectory(dir="/tmp") as folder:
        path = write_report(client, campaign, Path(folder) / "report.xlsx")
        # `open('rb')` passes the .xlsx as bytes to S3 PutObject, rather than decoding it as text.
        with path.open("rb") as workbook:
            boto3.client("s3").put_object(
                Bucket=bucket,
                Key=key,
                Body=workbook,
                ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                # `aws:kms` tells S3 to encrypt the workbook using the key referenced by REPORT_KMS_KEY_ID.
                ServerSideEncryption="aws:kms",
                SSEKMSKeyId=kms_key_id,
            )
    # A successful response can point to proofpoint-reports/demo-123.xlsx without returning the report data.
    return {"status": "completed", "bucket": bucket, "key": key}
