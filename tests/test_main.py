# Use unittest for assertions, Path for file arguments, and patch to replace CLI dependencies.
import unittest
from pathlib import Path
from unittest.mock import patch

import main


class MainTests(unittest.TestCase):
    # Replace the token prompt, client, and output to isolate the probe command.
    @patch("main.getpass", return_value="test-token")
    @patch("main.ProofpointClient")
    @patch("builtins.print")
    def test_probe_flow(self, print_, client_type, _getpass):
        # Give the constructed client a fake one-row page and verify what the operator sees.
        client_type.return_value.fetch_page.return_value = {"data": [{}], "links": {"next": "next"}}
        exit_code = main.run(["probe", "--region", "US", "--campaign", "Campaign"])
        self.assertEqual(exit_code, 0)
        print_.assert_any_call("HTTP 200. Rows returned: 1")

    @patch("main.getpass", return_value="test-token")
    @patch("main.ProofpointClient")
    # Stub the writer as well as the prompt and client so this test makes no workbook.
    @patch("main.write_report", return_value=Path("output/report.xlsx"))
    def test_report_flow(self, write, client_type, _getpass):
        # Verify the CLI forwards the campaign and the parsed Path to the report function.
        exit_code = main.run(["report", "--region", "US", "--campaign", "Campaign", "--output", "output/report.xlsx"])
        self.assertEqual(exit_code, 0)
        write.assert_called_once_with(client_type.return_value, "Campaign", Path("output/report.xlsx"))


# Allow running this module without test discovery.
if __name__ == "__main__":
    unittest.main()
