"""Safe HTTP exercise using public httpbin and synthetic values only."""

# `sys.argv` holds the command words, such as ['api_lab.py', '--send'].
import sys

# Requests can prepare a URL in memory or send a real GET to the public practice service.
import requests

# Use synthetic values only: the example query contains a practice campaign and page 1.
URL = "https://httpbin.org/get"
PARAMS = {"campaign": "Practice Campaign", "page": 1}
HEADERS = {"Accept": "application/json"}


def run(send: bool = False) -> None:
    # Preparing encodes a value such as 'Practice Campaign' as 'Practice+Campaign' without sending it.
    prepared = requests.Request("GET", URL, headers=HEADERS, params=PARAMS).prepare()
    print(prepared.method, prepared.url)
    # Without --send, the lab prints the encoded URL and returns before requests.get().
    if not send:
        return
    # The tuple sets a 5-second connect timeout and a 15-second read timeout.
    response = requests.get(URL, params=PARAMS, headers=HEADERS, timeout=(5, 15))
    print("HTTP", response.status_code)
    # Raise on an HTTP error such as 404 before looking for the response's 'args' field.
    response.raise_for_status()
    print("Filters the server received:", response.json()["args"])


# `python api_lab.py` runs this block. `import api_lab` leaves the network idle.
if __name__ == "__main__":
    run("--send" in sys.argv)
