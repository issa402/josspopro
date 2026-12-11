# TemporaryDirectory cleans up after the test. Mock and patch fake only the process boundaries.
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import main


class OfflineEndToEndTests(unittest.TestCase):
    # Stub the token prompt and HTTP call while running real argument parsing and workbook creation.
    @patch("main.getpass", return_value="test-token")
    @patch("proofpoint_client.requests.get")
    def test_cli_arguments_flow_through_http_client_into_workbook(self, get, _getpass):
        # Provide one synthetic event in a final API page.
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "data": [
                {
                    "attributes": {
                        "campaignname": "Practice Campaign",
                        "campaign_guid": "guid-1",
                        "eventtype": "Clicked",
                        "useremailaddress": "learner@example.test",
                    }
                }
            ],
            "links": {"next": None},
        }
        get.return_value = response

        # Use a fresh output path so a previous test run cannot satisfy the file checks.
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "campaign.xlsx"
            # Call the same CLI function with the arguments a user would type in Terminal.
            exit_code = main.run(
                [
                    "report",
                    "--region",
                    "US",
                    "--campaign",
                    "Practice Campaign",
                    "--output",
                    str(output),
                ]
            )

            # Check successful execution, the ZIP signature of an XLSX file, and the first requested page.
            self.assertEqual(exit_code, 0)
            self.assertEqual(output.read_bytes()[:2], b"PK")
            self.assertEqual(get.call_args.kwargs["params"]["page[number]"], 1)


# Allow direct execution as well as unittest discovery.
if __name__ == "__main__":
    unittest.main()
