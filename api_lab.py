"""Safe HTTP exercise using public httpbin and synthetic values only."""

# sys.argv contains the script name and the arguments passed to the script.
import sys

# Requests prepares the URL and can also send it over HTTP.
import requests

# These examples use synthetic values and a public HTTP echo service.
URL = "https://httpbin.org/get"
PARAMS = {"campaign": "Practice Campaign", "page": 1}
HEADERS = {"Accept": "application/json"}


def run(send: bool = False) -> None:
    # Preparing encodes the query parameters without opening a network connection.
    prepared = requests.Request("GET", URL, headers=HEADERS, params=PARAMS).prepare()
    print(prepared.method, prepared.url)
    # Preview mode ends after printing the encoded URL.
    if not send:
        return
    # The timeout pair controls connection time and time waiting for incoming data.
    response = requests.get(URL, params=PARAMS, headers=HEADERS, timeout=(5, 15))
    print("HTTP", response.status_code)
    # Raise for an HTTP error before trying to read the success payload.
    response.raise_for_status()
    print("Filters the server received:", response.json()["args"])


# This guard runs the lab only when this file is executed directly.
if __name__ == "__main__":
    run("--send" in sys.argv)
