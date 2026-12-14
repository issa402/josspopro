# unittest supplies assertions, and requests.Timeout lets a test raise the same exception as a network timeout.
import unittest
from unittest.mock import Mock, patch

import requests

from proofpoint_client import ProofpointClient


# For example response(429) creates a fake response with status_code=429.
def response(status=200, payload=None):
    result = Mock()
    result.status_code = status
    result.json.return_value = payload
    return result


class ProofpointClientTests(unittest.TestCase):
    def test_rejects_invalid_region_and_jwt(self):
        # Reject an unknown region ("moon") and a credential with a pasted "Bearer " prefix.
        with self.assertRaisesRegex(ValueError, "region"):
            ProofpointClient("moon", "token")
        with self.assertRaisesRegex(ValueError, "JWT"):
            ProofpointClient("US", "Bearer token")

    def test_rejects_invalid_page_arguments(self):
        # Examples in the table include an empty campaign, page 0, and page size 101.
        client = ProofpointClient("US", "test-token")
        for campaign, number, size in [("", 1, 100), ("Campaign", 0, 100), ("Campaign", 1, 0), ("Campaign", 1, 101)]:
            with self.subTest(campaign=campaign, number=number, size=size):
                with self.assertRaises(ValueError):
                    client.fetch_page(campaign, number, size)

    @patch("proofpoint_client.requests.get")
    def test_builds_expected_request_without_exposing_token(self, get):
        # The mock answers with HTTP 200 and an empty data list, so the test sends no network request.
        get.return_value = response(200, {"data": [], "links": {"next": None}})
        client = ProofpointClient(" us ", "test-token")

        page = client.fetch_page(" Practice Campaign ", page_size=1)

        # For example, the recorded Authorization header is "Bearer test-token" and page size is 1.
        self.assertEqual(page["data"], [])
        self.assertEqual(get.call_args.args[0], "https://results.us.securityeducation.com/api/reporting/phishing")
        kwargs = get.call_args.kwargs
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(kwargs["params"]["filter[_campaignname]"], '["Practice Campaign"]')
        self.assertEqual(kwargs["params"]["filter[_includenoaction]"], "TRUE")
        self.assertEqual(kwargs["params"]["page[size]"], 1)
        self.assertEqual(kwargs["timeout"], (5, 30))
        self.assertFalse(kwargs["allow_redirects"])

    # "secret details" stands in for sensitive network context that must stay out of the resulting error.
    @patch("proofpoint_client.requests.get", side_effect=requests.Timeout("secret details"))
    def test_hides_network_exception_details(self, _get):
        with self.assertRaisesRegex(RuntimeError, "Could not complete") as raised:
            ProofpointClient("US", "test-token").fetch_page("Campaign")
        self.assertNotIn("secret details", str(raised.exception))

    @patch("proofpoint_client.requests.get")
    def test_rejects_http_json_and_shape_failures(self, get):
        # The simulated 429 should produce an error containing "HTTP 429".
        client = ProofpointClient("US", "test-token")
        get.return_value = response(429)
        with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
            client.fetch_page("Campaign")

        # HTTP 200 with a broken JSON body must still raise a "not JSON" error.
        get.return_value = response(200)
        get.return_value.json.side_effect = ValueError("bad JSON")
        with self.assertRaisesRegex(RuntimeError, "not JSON"):
            client.fetch_page("Campaign")

        # For example, {"data": {}, "links": {}} is valid JSON but data must be a list.
        for payload in [None, {"data": {}, "links": {}}, {"data": [], "links": []}]:
            get.return_value = response(200, payload)
            with self.assertRaisesRegex(ValueError, "response shape"):
                client.fetch_page("Campaign")

    @patch("proofpoint_client.requests.get")
    def test_iterates_pages_and_stops(self, get):
        # Page one has next="page-2". Page two has next=None, which stops iteration.
        get.side_effect = [
            response(200, {"data": [{"id": "one"}], "links": {"next": "page-2"}}),
            response(200, {"data": [{"id": "two"}], "links": {"next": None}}),
        ]

        # list(...) consumes the generator now, so recorded page numbers should be [1, 2].
        rows = list(ProofpointClient("US", "test-token").iter_events("Campaign"))

        self.assertEqual([row["id"] for row in rows], ["one", "two"])
        self.assertEqual([call.kwargs["params"]["page[number]"] for call in get.call_args_list], [1, 2])

    @patch("proofpoint_client.requests.get")
    def test_rejects_empty_middle_page_and_page_limit(self, get):
        # {"data": [], "links": {"next": "page-2"}} raises instead of silently returning partial data.
        get.return_value = response(200, {"data": [], "links": {"next": "page-2"}})
        with self.assertRaisesRegex(RuntimeError, "empty page"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign"))

        # With max_pages=1, a next link means incomplete data. max_pages=0 is itself invalid.
        get.return_value = response(200, {"data": [{"id": "one"}], "links": {"next": "more"}})
        with self.assertRaisesRegex(RuntimeError, "Page limit"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign", max_pages=1))

        with self.assertRaisesRegex(ValueError, "max_pages"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign", max_pages=0))


# For example, python tests/test_proofpoint_client.py can launch this module with the repo on PYTHONPATH.
if __name__ == "__main__":
    unittest.main()
