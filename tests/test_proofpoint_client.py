# Use unittest for checks and Requests for the same exception type raised by the real HTTP client.
import unittest
from unittest.mock import Mock, patch

import requests

from proofpoint_client import ProofpointClient


# Return a stand-in response with just the status and JSON behavior used by the client.
def response(status=200, payload=None):
    result = Mock()
    result.status_code = status
    result.json.return_value = payload
    return result


class ProofpointClientTests(unittest.TestCase):
    def test_rejects_invalid_region_and_jwt(self):
        # Check that unsupported hosts and malformed credentials are rejected when a client is created.
        with self.assertRaisesRegex(ValueError, "region"):
            ProofpointClient("moon", "token")
        with self.assertRaisesRegex(ValueError, "JWT"):
            ProofpointClient("US", "Bearer token")

    def test_rejects_invalid_page_arguments(self):
        # Exercise invalid campaign, page number, and page size in one table of subtests.
        client = ProofpointClient("US", "test-token")
        for campaign, number, size in [("", 1, 100), ("Campaign", 0, 100), ("Campaign", 1, 0), ("Campaign", 1, 101)]:
            with self.subTest(campaign=campaign, number=number, size=size):
                with self.assertRaises(ValueError):
                    client.fetch_page(campaign, number, size)

    @patch("proofpoint_client.requests.get")
    def test_builds_expected_request_without_exposing_token(self, get):
        # Let the client build the GET arguments and capture them with a mock.
        get.return_value = response(200, {"data": [], "links": {"next": None}})
        client = ProofpointClient(" us ", "test-token")

        page = client.fetch_page(" Practice Campaign ", page_size=1)

        # Inspect the response and the arguments recorded by the fake GET.
        self.assertEqual(page["data"], [])
        self.assertEqual(get.call_args.args[0], "https://results.us.securityeducation.com/api/reporting/phishing")
        kwargs = get.call_args.kwargs
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(kwargs["params"]["filter[_campaignname]"], '["Practice Campaign"]')
        self.assertEqual(kwargs["params"]["filter[_includenoaction]"], "TRUE")
        self.assertEqual(kwargs["params"]["page[size]"], 1)
        self.assertEqual(kwargs["timeout"], (5, 30))
        self.assertFalse(kwargs["allow_redirects"])

    # The fake network error deliberately includes text that should never reach the caller.
    @patch("proofpoint_client.requests.get", side_effect=requests.Timeout("secret details"))
    def test_hides_network_exception_details(self, _get):
        with self.assertRaisesRegex(RuntimeError, "Could not complete") as raised:
            ProofpointClient("US", "test-token").fetch_page("Campaign")
        self.assertNotIn("secret details", str(raised.exception))

    @patch("proofpoint_client.requests.get")
    def test_rejects_http_json_and_shape_failures(self, get):
        # Start with an HTTP failure and check that the error includes its status.
        client = ProofpointClient("US", "test-token")
        get.return_value = response(429)
        with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
            client.fetch_page("Campaign")

        # Simulate a success status with invalid JSON to test the next validation boundary.
        get.return_value = response(200)
        get.return_value.json.side_effect = ValueError("bad JSON")
        with self.assertRaisesRegex(RuntimeError, "not JSON"):
            client.fetch_page("Campaign")

        # Valid JSON can still have the wrong data types. Check each malformed shape separately.
        for payload in [None, {"data": {}, "links": {}}, {"data": [], "links": []}]:
            get.return_value = response(200, payload)
            with self.assertRaisesRegex(ValueError, "response shape"):
                client.fetch_page("Campaign")

    @patch("proofpoint_client.requests.get")
    def test_iterates_pages_and_stops(self, get):
        # Return pages in sequence. The second response's absent next link should end the pull.
        get.side_effect = [
            response(200, {"data": [{"id": "one"}], "links": {"next": "page-2"}}),
            response(200, {"data": [{"id": "two"}], "links": {"next": None}}),
        ]

        # Turn the generator into a list so it makes both requests before these assertions.
        rows = list(ProofpointClient("US", "test-token").iter_events("Campaign"))

        self.assertEqual([row["id"] for row in rows], ["one", "two"])
        self.assertEqual([call.kwargs["params"]["page[number]"] for call in get.call_args_list], [1, 2])

    @patch("proofpoint_client.requests.get")
    def test_rejects_empty_middle_page_and_page_limit(self, get):
        # An empty page with a next link is inconsistent. The generator should stop with an error.
        get.return_value = response(200, {"data": [], "links": {"next": "page-2"}})
        with self.assertRaisesRegex(RuntimeError, "empty page"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign"))

        # Test the cap while the next link still points forward, then reject an invalid cap.
        get.return_value = response(200, {"data": [{"id": "one"}], "links": {"next": "more"}})
        with self.assertRaisesRegex(RuntimeError, "Page limit"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign", max_pages=1))

        with self.assertRaisesRegex(ValueError, "max_pages"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign", max_pages=0))


# Allow running this module directly as well as through discovery.
if __name__ == "__main__":
    unittest.main()
