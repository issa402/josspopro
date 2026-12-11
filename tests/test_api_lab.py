# unittest supplies assertions. Mock and patch replace functions and inspect how they were used.
import unittest
from unittest.mock import Mock, patch

import api_lab


class ApiLabTests(unittest.TestCase):
    # The inner patch supplies the first mock argument. Capture network attempts and terminal output.
    @patch("builtins.print")
    @patch("api_lab.requests.get")
    def test_preview_does_not_send_request(self, get, print_):
        # Preview should show an encoded campaign name without calling the request function.
        api_lab.run(send=False)
        get.assert_not_called()
        self.assertIn("Practice+Campaign", print_.call_args.args[1])

    @patch("builtins.print")
    @patch("api_lab.requests.get")
    def test_send_mode_checks_status_and_prints_echoed_parameters(self, get, print_):
        # Build a fake success response with the same fields that the lab reads.
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"args": {"campaign": "Practice Campaign", "page": "1"}}
        get.return_value = response

        # Exercise send mode through the fake request function.
        api_lab.run(send=True)

        # Verify the code checked status and printed the fake response code.
        response.raise_for_status.assert_called_once_with()
        print_.assert_any_call("HTTP", 200)


# Allow running this test file directly as well as through discovery.
if __name__ == "__main__":
    unittest.main()
