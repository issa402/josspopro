# unittest checks outputs, and Path("output/report.xlsx") lets us check how the CLI parses a path.
import unittest
from pathlib import Path
from unittest.mock import patch

import main


class MainTests(unittest.TestCase):
    # Return "test-token" from the hidden prompt and intercept the client and printed output.
    @patch("main.getpass", return_value="test-token")
    @patch("main.ProofpointClient")
    @patch("builtins.print")
    def test_probe_flow(self, print_, client_type, _getpass):
        # One fake row makes the probe print "HTTP 200. Rows returned: 1".
        client_type.return_value.fetch_page.return_value = {"data": [{}], "links": {"next": "next"}}
        exit_code = main.run(["probe", "--region", "US", "--campaign", "Campaign"])
        self.assertEqual(exit_code, 0)
        print_.assert_any_call("HTTP 200. Rows returned: 1")

    @patch("main.getpass", return_value="test-token")
    @patch("main.ProofpointClient")
    # Here write_report returns Path("output/report.xlsx") without writing a real workbook.
    @patch("main.write_report", return_value=Path("output/report.xlsx"))
    def test_report_flow(self, write, client_type, _getpass):
        # The assertion expects the writer to receive "Campaign" and Path("output/report.xlsx").
        exit_code = main.run(["report", "--region", "US", "--campaign", "Campaign", "--output", "output/report.xlsx"])
        self.assertEqual(exit_code, 0)
        write.assert_called_once_with(client_type.return_value, "Campaign", Path("output/report.xlsx"))


# Use unittest discovery, or run this file directly with the repo root on PYTHONPATH.
if __name__ == "__main__":
    unittest.main()
