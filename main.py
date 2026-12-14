"""Command-line entry point for local Proofpoint report runs."""

# `argparse` reads options such as --region US; `Path` represents output/campaign-report.xlsx.
import argparse
from collections.abc import Sequence
from getpass import getpass
from pathlib import Path

# Both this CLI and Lambda use ProofpointClient plus write_report() for the same campaign.
from proofpoint_client import ProofpointClient
from report import write_report


def build_parser() -> argparse.ArgumentParser:
    # `probe` is positional in `python main.py probe --region US --campaign 'Practice Campaign'`.
    parser = argparse.ArgumentParser(description="Proofpoint ZenGuide phishing reporting")
    parser.add_argument("command", choices=("probe", "report"))
    # `--region US` selects the ZenGuide US hostname, regardless of your Mac's location.
    parser.add_argument("--region", required=True, choices=("US", "EU", "AP", "CA", "IN"))
    parser.add_argument("--campaign", required=True)
    # `--output output/pilot.xlsx` becomes a Path. Without it, use output/campaign-report.xlsx.
    parser.add_argument("--output", type=Path, default=Path("output/campaign-report.xlsx"))
    return parser


def run(arguments: Sequence[str] | None = None) -> int:
    # A test can pass ['probe', '--region', 'US', '--campaign', 'Practice Campaign'] instead of Terminal input.
    args = build_parser().parse_args(arguments)
    # At the hidden prompt, paste the raw JWT alone. The client adds the `Bearer ` prefix when sending it.
    jwt = getpass("Proofpoint Results API JWT: ")
    client = ProofpointClient(args.region, jwt)
    # Ask for at most one row. A one-record campaign can print 1 row and False for 'Another page available'.
    if args.command == "probe":
        page = client.fetch_page(args.campaign, page_size=1)
        print(f"HTTP 200. Rows returned: {len(page['data'])}")
        print(f"Another page available: {bool(page['links'].get('next'))}")
        return 0
    # Report mode reads every result page before writing a file such as output/pilot.xlsx.
    path = write_report(client, args.campaign, args.output)
    print(f"Report saved to {path}")
    return 0


# `python main.py ...` exits with run()'s result, e.g. 0 for success. Importing it skips this block.
if __name__ == "__main__":
    raise SystemExit(run())
