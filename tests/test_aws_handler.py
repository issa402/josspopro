# JSON builds fake secrets. os.environ supplies Lambda configuration, and SimpleNamespace fakes its context.
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import aws_handler


class AwsHandlerTests(unittest.TestCase):
    def test_rejects_missing_campaign(self):
        # Exercise missing and blank campaign values with separate subtest results.
        for event in [None, {}, {"campaign_name": "  "}]:
            with self.subTest(event=event):
                with self.assertRaisesRegex(ValueError, "campaign_name"):
                    aws_handler.lambda_handler(event, SimpleNamespace(aws_request_id="request-1"))

    # Replace the environment with controlled settings so a developer's configuration cannot affect the
    # test.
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
    # Mock the external dependencies in the module where the handler looks them up.
    @patch("aws_handler.write_report")
    @patch("aws_handler.ProofpointClient")
    @patch("aws_handler.boto3.client")
    def test_reads_secret_generates_report_and_uploads_encrypted_object(self, boto_client, client_type, write_report):
        # Give the AWS services separate fake clients. The SDK mock picks one using the service name.
        secret_client = Mock()
        secret_client.get_secret_value.return_value = {"SecretString": json.dumps({"jwt": "test-token"})}
        s3_client = Mock()
        boto_client.side_effect = lambda service: {"secretsmanager": secret_client, "s3": s3_client}[service]

        # Write a few placeholder bytes so the handler can really open the expected temporary file.
        def make_report(_client, _campaign, path):
            path.write_bytes(b"xlsx")
            return path

        # Run the stub report writer as part of this invocation with a synthetic event and context.
        write_report.side_effect = make_report
        result = aws_handler.lambda_handler({"campaign_name": "Campaign"}, SimpleNamespace(aws_request_id="request-1"))

        # Inspect the actual client construction and upload arguments captured by the mocks.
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
    # Use valid JSON that is missing the jwt field to exercise secret validation.
    @patch("aws_handler.boto3.client")
    def test_rejects_malformed_secret(self, boto_client):
        boto_client.return_value.get_secret_value.return_value = {"SecretString": "{}"}
        with self.assertRaisesRegex(ValueError, "valid JWT"):
            aws_handler.lambda_handler({"campaign_name": "Campaign"}, SimpleNamespace(aws_request_id="request-1"))


# Make the file runnable as a standalone unittest module.
if __name__ == "__main__":
    unittest.main()
