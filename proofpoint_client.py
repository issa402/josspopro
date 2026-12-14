"""Small, defensive client for the Proofpoint ZenGuide Results API."""

# `json` encodes a filter such as ['Practice Campaign']; Requests sends the HTTPS GET.
import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field

import requests

# An allowlist maps a tenant code such as US to results.us.securityeducation.com.
HOSTS = {
    "US": "results.us.securityeducation.com",
    "EU": "results.eu.securityeducation.com",
    "AP": "results.ap.securityeducation.com",
    "CA": "results.zenguide.ca",
    "IN": "results.securityeducation.in",
}


# The dataclass supplies ProofpointClient('US', raw_jwt). Frozen fields block later reassignment.
@dataclass(frozen=True, slots=True)
class ProofpointClient:
    """Fetch paginated phishing results for one regional tenant."""

    region: str
    # `repr(client)` can show region='US' while leaving out the JWT field.
    jwt: str = field(repr=False)

    def __post_init__(self) -> None:
        # At runtime, normalize a string such as ' us ' to 'US' before looking up the host.
        normalized_region = self.region.strip().upper() if isinstance(self.region, str) else ""
        normalized_jwt = self.jwt.strip() if isinstance(self.jwt, str) else ""
        if normalized_region not in HOSTS:
            raise ValueError("Choose a Proofpoint region: US, EU, AP, CA, or IN.")
        # Accept the raw JWT alone. A pasted header value beginning with 'Bearer ' contains whitespace.
        if not normalized_jwt or any(character.isspace() for character in normalized_jwt):
            raise ValueError("Supply the JWT itself, without the Bearer prefix.")
        # Set cleaned values during frozen initialization, for example region='US' after trimming.
        object.__setattr__(self, "region", normalized_region)
        object.__setattr__(self, "jwt", normalized_jwt)

    # `client.url` for US is https://results.us.securityeducation.com/api/reporting/phishing.
    @property
    def url(self) -> str:
        return f"https://{HOSTS[self.region]}/api/reporting/phishing"

    def fetch_page(self, campaign: str, page_number: int = 1, page_size: int = 100) -> dict:
        """Fetch and validate one page for an exact campaign name."""
        # Reject a campaign made only of spaces or invalid paging input such as page_number=0.
        normalized_campaign = campaign.strip() if isinstance(campaign, str) else ""
        if not normalized_campaign:
            raise ValueError("A campaign name is required.")
        # Python treats True as an int subclass. This check rejects True rather than silently using page 1.
        if isinstance(page_number, bool) or not isinstance(page_number, int) or page_number < 1:
            raise ValueError("page_number must be a positive integer.")
        if isinstance(page_size, bool) or not isinstance(page_size, int) or not 1 <= page_size <= 100:
            raise ValueError("page_size must be an integer from 1 through 100.")

        # Both local and Lambda runs send `Authorization: Bearer <raw-jwt>` here over HTTPS.
        headers = {"Authorization": f"Bearer {self.jwt}", "Accept": "application/json"}
        # `json.dumps(['Practice Campaign'])` produces the text '["Practice Campaign"]' for one query value.
        params = {
            "filter[_campaignname]": json.dumps([normalized_campaign]),
            "filter[_includenoaction]": "TRUE",
            "page[number]": page_number,
            "page[size]": page_size,
        }
        # Use connect/read timeouts of 5/30 seconds. A 302 redirect may not move this authenticated request.
        try:
            response = requests.get(
                self.url,
                headers=headers,
                params=params,
                timeout=(5, 30),
                allow_redirects=False,
            )
        # A timeout becomes a short HTTPS error that omits the URL, headers, and underlying exception.
        except requests.RequestException:
            raise RuntimeError("Could not complete the Proofpoint HTTPS request.") from None

        # If page 2 returns 429, stop with 'Proofpoint returned HTTP 429 on page 2.'
        if response.status_code != 200:
            raise RuntimeError(f"Proofpoint returned HTTP {response.status_code} on page {page_number}.")
        # Expect a decoded dict such as {'data': [], 'links': {'next': None}}. Reject a list as the root.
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
        # With max_pages=100, a server advertising page 101 cannot keep this job fetching forever.
        if isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 1:
            raise ValueError("max_pages must be a positive integer.")
        # If links.next is truthy, request page_number + 1 on the same allowlisted endpoint.
        for page_number in range(1, max_pages + 1):
            page = self.fetch_page(campaign, page_number=page_number)
            rows = page["data"]
            has_next_page = bool(page["links"].get("next"))
            # If data=[] but links.next points to page 2, stop because the page shape indicates missing work.
            if has_next_page and not rows:
                raise RuntimeError("Proofpoint returned an empty page with a next link.")
            # `yield from` forwards each row separately, such as {'attributes': {'eventtype': 'Email Click'}}.
            yield from rows
            if not has_next_page:
                return
        # If page 100 still advertises another page, fail instead of publishing a partial report.
        raise RuntimeError("Page limit reached before all results were retrieved.")
