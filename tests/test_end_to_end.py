# A temporary directory holds the generated campaign.xlsx, then removes it when the test ends.
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import main


class OfflineEndToEndTests(unittest.TestCase):
    # The token prompt returns "test-token". Mocked HTTP supplies the payload to the real report code.
    @patch("main.getpass", return_value="test-token")
    @patch("proofpoint_client.requests.get")
    def test_cli_arguments_flow_through_http_client_into_workbook(self, get, _getpass):
        # This final page has one attributes object and "next": None.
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

        # Use a fresh path such as /tmp/.../campaign.xlsx to avoid accepting an older workbook.
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "campaign.xlsx"
            # Pass an argument list equivalent to report --region US --campaign "Practice Campaign".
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

            # Expect exit code 0, ZIP signature b"PK", and page[number]=1.
            self.assertEqual(exit_code, 0)
            self.assertEqual(output.read_bytes()[:2], b"PK")
            self.assertEqual(get.call_args.kwargs["params"]["page[number]"], 1)


# Use unittest discovery from the repo root, or run this file with the repo root on PYTHONPATH.
if __name__ == "__main__":
    unittest.main()
