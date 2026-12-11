"""Command-line entry point for local Proofpoint report runs."""

# These standard-library helpers parse options, type the argument list, hide input, and handle paths.
import argparse
from collections.abc import Sequence
from getpass import getpass
from pathlib import Path

# The local CLI shares its API client and report writer with Lambda.
from proofpoint_client import ProofpointClient
from report import write_report


def build_parser() -> argparse.ArgumentParser:
    # Declare one positional command and the named options accepted by this CLI.
    parser = argparse.ArgumentParser(description="Proofpoint ZenGuide phishing reporting")
    parser.add_argument("command", choices=("probe", "report"))
    # The region refers to the ZenGuide tenant, which determines the API hostname.
    parser.add_argument("--region", required=True, choices=("US", "EU", "AP", "CA", "IN"))
    parser.add_argument("--campaign", required=True)
    # Parse the output as a Path. Use this default when the option is omitted.
    parser.add_argument("--output", type=Path, default=Path("output/campaign-report.xlsx"))
    return parser


def run(arguments: Sequence[str] | None = None) -> int:
    # Pass an explicit list in tests or let argparse read the Terminal arguments.
    args = build_parser().parse_args(arguments)
    # Prompt for the token without showing the characters as they are typed.
    jwt = getpass("Proofpoint Results API JWT: ")
    client = ProofpointClient(args.region, jwt)
    # Probe checks a single page and prints counts without exposing result rows.
    if args.command == "probe":
        page = client.fetch_page(args.campaign, page_size=1)
        print(f"HTTP 200. Rows returned: {len(page['data'])}")
        print(f"Another page available: {bool(page['links'].get('next'))}")
        return 0
    # The report branch consumes the full result set before writing the workbook.
    path = write_report(client, args.campaign, args.output)
    print(f"Report saved to {path}")
    return 0


# An import defines run() for tests. Direct execution uses its return value as the exit code.
if __name__ == "__main__":
    raise SystemExit(run())
