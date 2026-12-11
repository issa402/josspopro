"""Small, defensive client for the Proofpoint ZenGuide Results API."""

# Use standard-library JSON encoding and type helpers, then Requests for network I/O.
import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field

import requests

# Keep an allowlist of known ZenGuide API hosts keyed by tenant region.
HOSTS = {
    "US": "results.us.securityeducation.com",
    "EU": "results.eu.securityeducation.com",
    "AP": "results.ap.securityeducation.com",
    "CA": "results.zenguide.ca",
    "IN": "results.securityeducation.in",
}


# The dataclass generates the constructor. Frozen fields prevent reassignment after setup.
@dataclass(frozen=True, slots=True)
class ProofpointClient:
    """Fetch paginated phishing results for one regional tenant."""

    region: str
    # Exclude the credential from the generated object representation.
    jwt: str = field(repr=False)

    def __post_init__(self) -> None:
        # Normalize input before resolving a host. Type hints alone do not validate a value at runtime.
        normalized_region = self.region.strip().upper() if isinstance(self.region, str) else ""
        normalized_jwt = self.jwt.strip() if isinstance(self.jwt, str) else ""
        if normalized_region not in HOSTS:
            raise ValueError("Choose a Proofpoint region: US, EU, AP, CA, or IN.")
        # Expect the JWT alone and reject whitespace such as a pasted Bearer prefix.
        if not normalized_jwt or any(character.isspace() for character in normalized_jwt):
            raise ValueError("Supply the JWT itself, without the Bearer prefix.")
        # Store the cleaned values while initializing this frozen instance.
        object.__setattr__(self, "region", normalized_region)
        object.__setattr__(self, "jwt", normalized_jwt)

    # Expose the endpoint like a read-only attribute. The hostname comes from the allowlist.
    @property
    def url(self) -> str:
        return f"https://{HOSTS[self.region]}/api/reporting/phishing"

    def fetch_page(self, campaign: str, page_number: int = 1, page_size: int = 100) -> dict:
        """Fetch and validate one page for an exact campaign name."""
        # Reject an empty campaign and out-of-range page settings before making a request.
        normalized_campaign = campaign.strip() if isinstance(campaign, str) else ""
        if not normalized_campaign:
            raise ValueError("A campaign name is required.")
        # In Python, bool is a subclass of int. Check explicitly so True cannot become page one.
        if isinstance(page_number, bool) or not isinstance(page_number, int) or page_number < 1:
            raise ValueError("page_number must be a positive integer.")
        if isinstance(page_size, bool) or not isinstance(page_size, int) or not 1 <= page_size <= 100:
            raise ValueError("page_size must be an integer from 1 through 100.")

        # Send the JWT in the Authorization header and let Requests encode the query string.
        headers = {"Authorization": f"Bearer {self.jwt}", "Accept": "application/json"}
        # The campaign filter is itself a JSON array encoded as a string in one query parameter.
        params = {
            "filter[_campaignname]": json.dumps([normalized_campaign]),
            "filter[_includenoaction]": "TRUE",
            "page[number]": page_number,
            "page[size]": page_size,
        }
        # Limit connection and read waits. Disable redirects to keep the request on the chosen endpoint.
        try:
            response = requests.get(
                self.url,
                headers=headers,
                params=params,
                timeout=(5, 30),
                allow_redirects=False,
            )
        # Convert network failures into a message without URLs, headers, or request details.
        except requests.RequestException:
            raise RuntimeError("Could not complete the Proofpoint HTTPS request.") from None

        # Any non-success status stops the pull before report generation.
        if response.status_code != 200:
            raise RuntimeError(f"Proofpoint returned HTTP {response.status_code} on page {page_number}.")
        # Decode JSON and validate that data and links have the shapes the pagination loop expects.
        try:
            payload = response.json()
        except ValueError:
            raise RuntimeError("Proofpoint returned a response that was not JSON.") from None
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("data"), list)
            or not isinstance(payload.get("links"), dict)
        ):
            raise ValueError("Unexpected Proofpoint response shape.")
        return payload

    def iter_events(self, campaign: str, max_pages: int = 100) -> Iterator[Mapping[str, object]]:
        """Yield all rows while enforcing a finite page limit."""
        # A page cap ensures the caller cannot get stuck if the response keeps advertising another page.
        if isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 1:
            raise ValueError("max_pages must be a positive integer.")
        # Use numbered requests to the allowlisted endpoint. Treat links.next only as a continuation flag.
        for page_number in range(1, max_pages + 1):
            page = self.fetch_page(campaign, page_number=page_number)
            rows = page["data"]
            has_next_page = bool(page["links"].get("next"))
            # An empty page claiming more results is ambiguous and should fail the run.
            if has_next_page and not rows:
                raise RuntimeError("Proofpoint returned an empty page with a next link.")
            # Forward each row as it arrives, keeping only the current API page in this generator.
            yield from rows
            if not has_next_page:
                return
        # Reaching the cap while more pages are advertised means the data is incomplete.
        raise RuntimeError("Page limit reached before all results were retrieved.")
