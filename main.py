"""Command-line entry point for local Proofpoint report runs."""

import argparse
from collections.abc import Sequence
from getpass import getpass
from pathlib import Path

from proofpoint_client import ProofpointClient
from report import write_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Proofpoint ZenGuide phishing reporting")
    parser.add_argument("command", choices=("probe", "report"))
    parser.add_argument("--region", required=True, choices=("US", "EU", "AP", "CA", "IN"))
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--output", type=Path, default=Path("output/campaign-report.xlsx"))
    return parser


def run(arguments: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(arguments)
    jwt = getpass("Proofpoint Results API JWT: ")
    client = ProofpointClient(args.region, jwt)
    if args.command == "probe":
        page = client.fetch_page(args.campaign, page_size=1)
        print(f"HTTP 200. Rows returned: {len(page['data'])}")
        print(f"Another page available: {bool(page['links'].get('next'))}")
        return 0
    path = write_report(client, args.campaign, args.output)
    print(f"Report saved to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
