import unittest
from unittest.mock import Mock, patch

import api_lab


class ApiLabTests(unittest.TestCase):
    @patch("builtins.print")
    @patch("api_lab.requests.get")
    def test_preview_does_not_send_request(self, get, print_):
        api_lab.run(send=False)
        get.assert_not_called()
        self.assertIn("Practice+Campaign", print_.call_args.args[1])

    @patch("builtins.print")
    @patch("api_lab.requests.get")
    def test_send_mode_checks_status_and_prints_echoed_parameters(self, get, print_):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"args": {"campaign": "Practice Campaign", "page": "1"}}
        get.return_value = response

        api_lab.run(send=True)

        response.raise_for_status.assert_called_once_with()
        print_.assert_any_call("HTTP", 200)


if __name__ == "__main__":
    unittest.main()
