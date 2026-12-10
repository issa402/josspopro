import unittest
from unittest.mock import Mock, patch

import requests

from proofpoint_client import ProofpointClient


def response(status=200, payload=None):
    result = Mock()
    result.status_code = status
    result.json.return_value = payload
    return result


class ProofpointClientTests(unittest.TestCase):
    def test_rejects_invalid_region_and_jwt(self):
        with self.assertRaisesRegex(ValueError, "region"):
            ProofpointClient("moon", "token")
        with self.assertRaisesRegex(ValueError, "JWT"):
            ProofpointClient("US", "Bearer token")

    def test_rejects_invalid_page_arguments(self):
        client = ProofpointClient("US", "test-token")
        for campaign, number, size in [("", 1, 100), ("Campaign", 0, 100), ("Campaign", 1, 0), ("Campaign", 1, 101)]:
            with self.subTest(campaign=campaign, number=number, size=size):
                with self.assertRaises(ValueError):
                    client.fetch_page(campaign, number, size)

    @patch("proofpoint_client.requests.get")
    def test_builds_expected_request_without_exposing_token(self, get):
        get.return_value = response(200, {"data": [], "links": {"next": None}})
        client = ProofpointClient(" us ", "test-token")

        page = client.fetch_page(" Practice Campaign ", page_size=1)

        self.assertEqual(page["data"], [])
        self.assertEqual(get.call_args.args[0], "https://results.us.securityeducation.com/api/reporting/phishing")
        kwargs = get.call_args.kwargs
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(kwargs["params"]["filter[_campaignname]"], '["Practice Campaign"]')
        self.assertEqual(kwargs["params"]["filter[_includenoaction]"], "TRUE")
        self.assertEqual(kwargs["params"]["page[size]"], 1)
        self.assertEqual(kwargs["timeout"], (5, 30))
        self.assertFalse(kwargs["allow_redirects"])

    @patch("proofpoint_client.requests.get", side_effect=requests.Timeout("secret details"))
    def test_hides_network_exception_details(self, _get):
        with self.assertRaisesRegex(RuntimeError, "Could not complete") as raised:
            ProofpointClient("US", "test-token").fetch_page("Campaign")
        self.assertNotIn("secret details", str(raised.exception))

    @patch("proofpoint_client.requests.get")
    def test_rejects_http_json_and_shape_failures(self, get):
        client = ProofpointClient("US", "test-token")
        get.return_value = response(429)
        with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
            client.fetch_page("Campaign")

        get.return_value = response(200)
        get.return_value.json.side_effect = ValueError("bad JSON")
        with self.assertRaisesRegex(RuntimeError, "not JSON"):
            client.fetch_page("Campaign")

        for payload in [None, {"data": {}, "links": {}}, {"data": [], "links": []}]:
            get.return_value = response(200, payload)
            with self.assertRaisesRegex(ValueError, "response shape"):
                client.fetch_page("Campaign")

    @patch("proofpoint_client.requests.get")
    def test_iterates_pages_and_stops(self, get):
        get.side_effect = [
            response(200, {"data": [{"id": "one"}], "links": {"next": "page-2"}}),
            response(200, {"data": [{"id": "two"}], "links": {"next": None}}),
        ]

        rows = list(ProofpointClient("US", "test-token").iter_events("Campaign"))

        self.assertEqual([row["id"] for row in rows], ["one", "two"])
        self.assertEqual([call.kwargs["params"]["page[number]"] for call in get.call_args_list], [1, 2])

    @patch("proofpoint_client.requests.get")
    def test_rejects_empty_middle_page_and_page_limit(self, get):
        get.return_value = response(200, {"data": [], "links": {"next": "page-2"}})
        with self.assertRaisesRegex(RuntimeError, "empty page"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign"))

        get.return_value = response(200, {"data": [{"id": "one"}], "links": {"next": "more"}})
        with self.assertRaisesRegex(RuntimeError, "Page limit"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign", max_pages=1))

        with self.assertRaisesRegex(ValueError, "max_pages"):
            list(ProofpointClient("US", "test-token").iter_events("Campaign", max_pages=0))


if __name__ == "__main__":
    unittest.main()
