"""AWS Lambda adapter: secret retrieval, report generation, and encrypted upload."""

import json
import os
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory

import boto3

from proofpoint_client import ProofpointClient
from report import write_report


def _required_environment(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Required Lambda configuration {name} is missing.")
    return value


def _read_jwt(secret_id: str) -> str:
    response = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)
    try:
        secret = json.loads(response["SecretString"])
        jwt = secret["jwt"]
    except (KeyError, TypeError, json.JSONDecodeError):
        raise ValueError("The configured secret does not contain a valid JWT value.") from None
    if not isinstance(jwt, str) or not jwt.strip():
        raise ValueError("The configured secret does not contain a valid JWT value.")
    return jwt.strip()


def lambda_handler(event, context) -> Mapping[str, str]:
    """Generate one named campaign report from an EventBridge-style event."""
    campaign = event.get("campaign_name") if isinstance(event, dict) else None
    campaign = campaign.strip() if isinstance(campaign, str) else ""
    if not campaign:
        raise ValueError("Lambda input must include a campaign_name.")

    secret_id = _required_environment("PROOFPOINT_SECRET_ID")
    region = _required_environment("PROOFPOINT_REGION")
    bucket = _required_environment("REPORT_BUCKET")
    kms_key_id = _required_environment("REPORT_KMS_KEY_ID")
    request_id = getattr(context, "aws_request_id", "")
    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("Lambda context must include an AWS request ID.")

    client = ProofpointClient(region, _read_jwt(secret_id))
    key = f"proofpoint-reports/{request_id}.xlsx"
    with TemporaryDirectory(dir="/tmp") as folder:
        path = write_report(client, campaign, Path(folder) / "report.xlsx")
        with path.open("rb") as workbook:
            boto3.client("s3").put_object(
                Bucket=bucket,
                Key=key,
                Body=workbook,
                ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                ServerSideEncryption="aws:kms",
                SSEKMSKeyId=kms_key_id,
            )
    return {"status": "completed", "bucket": bucket, "key": key}
