import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import main


class OfflineEndToEndTests(unittest.TestCase):
    @patch("main.getpass", return_value="test-token")
    @patch("proofpoint_client.requests.get")
    def test_cli_arguments_flow_through_http_client_into_workbook(self, get, _getpass):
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

        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "campaign.xlsx"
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

            self.assertEqual(exit_code, 0)
            self.assertEqual(output.read_bytes()[:2], b"PK")
            self.assertEqual(get.call_args.kwargs["params"]["page[number]"], 1)


if __name__ == "__main__":
    unittest.main()
