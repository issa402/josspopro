import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import main


class MainTests(unittest.TestCase):
    @patch("main.getpass", return_value="test-token")
    @patch("main.ProofpointClient")
    @patch("builtins.print")
    def test_probe_flow(self, print_, client_type, _getpass):
        client_type.return_value.fetch_page.return_value = {"data": [{}], "links": {"next": "next"}}
        exit_code = main.run(["probe", "--region", "US", "--campaign", "Campaign"])
        self.assertEqual(exit_code, 0)
        print_.assert_any_call("HTTP 200. Rows returned: 1")

    @patch("main.getpass", return_value="test-token")
    @patch("main.ProofpointClient")
    @patch("main.write_report", return_value=Path("output/report.xlsx"))
    def test_report_flow(self, write, client_type, _getpass):
        exit_code = main.run(["report", "--region", "US", "--campaign", "Campaign", "--output", "output/report.xlsx"])
        self.assertEqual(exit_code, 0)
        write.assert_called_once_with(client_type.return_value, "Campaign", Path("output/report.xlsx"))


if __name__ == "__main__":
    unittest.main()
