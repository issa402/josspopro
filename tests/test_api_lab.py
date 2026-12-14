# Mock and patch let a test check, for example, that requests.get was never called in preview mode.
import unittest
from unittest.mock import Mock, patch

import api_lab


class ApiLabTests(unittest.TestCase):
    # The inner requests.get patch is passed as get, then the outer builtins.print patch as print_.
    @patch("builtins.print")
    @patch("api_lab.requests.get")
    def test_preview_does_not_send_request(self, get, print_):
        # Preview URL should contain "Practice+Campaign" while get.assert_not_called() still passes.
        api_lab.run(send=False)
        get.assert_not_called()
        self.assertIn("Practice+Campaign", print_.call_args.args[1])

    @patch("builtins.print")
    @patch("api_lab.requests.get")
    def test_send_mode_checks_status_and_prints_echoed_parameters(self, get, print_):
        # The synthetic HTTP 200 returns echoed args such as {"campaign":"Practice Campaign","page":"1"}.
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"args": {"campaign": "Practice Campaign", "page": "1"}}
        get.return_value = response

        # send=True reaches the mocked requests.get rather than contacting the public service.
        api_lab.run(send=True)

        # Expect one raise_for_status() call and the printed arguments ("HTTP", 200).
        response.raise_for_status.assert_called_once_with()
        print_.assert_any_call("HTTP", 200)


# Use unittest discovery, or run this file with Python after putting the repo root on PYTHONPATH.
if __name__ == "__main__":
    unittest.main()
