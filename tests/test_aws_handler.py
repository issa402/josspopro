# json.dumps builds {"jwt":"test-token"}, and SimpleNamespace supplies a fake AWS request ID.
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import aws_handler


class AwsHandlerTests(unittest.TestCase):
    def test_rejects_missing_campaign(self):
        # Examples: a missing event, {}, and {"campaign_name":"  "} each raise a campaign error.
        for event in [None, {}, {"campaign_name": "  "}]:
            with self.subTest(event=event):
                with self.assertRaisesRegex(ValueError, "campaign_name"):
                    aws_handler.lambda_handler(event, SimpleNamespace(aws_request_id="request-1"))

    # Use fake environment settings such as PROOFPOINT_SECRET_ID="secret-id".
    # clear=True isolates the test from any credential or AWS config in your terminal environment variables.
    @patch.dict(
        os.environ,
        {
            "PROOFPOINT_SECRET_ID": "secret-id",
            "PROOFPOINT_REGION": "US",
            "REPORT_BUCKET": "private-bucket",
            "REPORT_KMS_KEY_ID": "key-id",
        },
        clear=True,
    )
    # Patch where the handler looks up each object, for example aws_handler.boto3.client.
    @patch("aws_handler.write_report")
    @patch("aws_handler.ProofpointClient")
    @patch("aws_handler.boto3.client")
    def test_reads_secret_generates_report_and_uploads_encrypted_object(self, boto_client, client_type, write_report):
        # The mock returns one stand-in for "secretsmanager" and another for "s3".
        secret_client = Mock()
        secret_client.get_secret_value.return_value = {"SecretString": json.dumps({"jwt": "test-token"})}
        s3_client = Mock()
        boto_client.side_effect = lambda service: {"secretsmanager": secret_client, "s3": s3_client}[service]

        # b"xlsx" is just enough for an openable file. The real workbook writer is mocked here.
        def make_report(_client, _campaign, path):
            path.write_bytes(b"xlsx")
            return path

        # Invoke with {"campaign_name":"Campaign"} and context.aws_request_id="request-1".
        write_report.side_effect = make_report
        result = aws_handler.lambda_handler({"campaign_name": "Campaign"}, SimpleNamespace(aws_request_id="request-1"))

        # The fake JWT goes to the Proofpoint client. The S3 mock receives the encrypted upload settings.
        client_type.assert_called_once_with("US", "test-token")
        upload = s3_client.put_object.call_args.kwargs
        self.assertEqual(upload["Bucket"], "private-bucket")
        self.assertEqual(upload["Key"], "proofpoint-reports/request-1.xlsx")
        self.assertEqual(upload["ServerSideEncryption"], "aws:kms")
        self.assertEqual(upload["SSEKMSKeyId"], "key-id")
        self.assertEqual(result["status"], "completed")

    @patch.dict(
        os.environ,
        {
            "PROOFPOINT_SECRET_ID": "secret-id",
            "PROOFPOINT_REGION": "US",
            "REPORT_BUCKET": "private-bucket",
            "REPORT_KMS_KEY_ID": "key-id",
        },
        clear=True,
    )
    # A SecretString of "{}" parses as JSON but has no required jwt field.
    @patch("aws_handler.boto3.client")
    def test_rejects_malformed_secret(self, boto_client):
        boto_client.return_value.get_secret_value.return_value = {"SecretString": "{}"}
        with self.assertRaisesRegex(ValueError, "valid JWT"):
            aws_handler.lambda_handler({"campaign_name": "Campaign"}, SimpleNamespace(aws_request_id="request-1"))


# Run this test directly with Python when the repo root is on PYTHONPATH, or use unittest discovery.
if __name__ == "__main__":
    unittest.main()
