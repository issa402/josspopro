"""Safe HTTP exercise using public httpbin and synthetic values only."""

import sys

import requests


URL = "https://httpbin.org/get"
PARAMS = {"campaign": "Practice Campaign", "page": 1}
HEADERS = {"Accept": "application/json"}


def run(send: bool = False) -> None:
    prepared = requests.Request("GET", URL, headers=HEADERS, params=PARAMS).prepare()
    print(prepared.method, prepared.url)
    if not send:
        return
    response = requests.get(URL, params=PARAMS, headers=HEADERS, timeout=(5, 15))
    print("HTTP", response.status_code)
    response.raise_for_status()
    print("Filters the server received:", response.json()["args"])


if __name__ == "__main__":
    run("--send" in sys.argv)

