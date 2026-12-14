"""Validate Proofpoint events, calculate aggregates, and create an Excel report."""

# `reduce` folds API rows into one state, such as a running count of Email Click rows.
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import reduce
from pathlib import Path

# XlsxWriter creates an XLSX archive such as output/campaign-report.xlsx.
import xlsxwriter


# An Email Click metric can hold 3 total rows, 1 known user, and 1 unidentified row.
@dataclass(frozen=True, slots=True)
class EventMetric:
    event_type: str
    event_rows: int
    distinct_users: int
    unidentified_rows: int


# Keep a campaign ID such as 'practice-001' with a tuple of EventMetric values.
@dataclass(frozen=True, slots=True)
class CampaignSummary:
    campaign: str
    campaign_id: str
    metrics: tuple[EventMetric, ...]


# One state can hold {'practice-001'}, click counts, distinct user sets, and masked-row counts.
State = tuple[frozenset[str], Mapping[str, int], Mapping[str, frozenset[str]], Mapping[str, int]]


def _add_event(state: State, row: Mapping[str, object], campaign: str) -> State:
    # Read row['attributes'], for example {'campaignname': 'Practice Campaign', 'eventtype': 'Email Click'}.
    campaign_ids, event_rows, users_by_event, unidentified_rows = state
    attributes_value = row.get("attributes") if isinstance(row, Mapping) else None
    if not isinstance(attributes_value, Mapping):
        raise ValueError("A response row is missing its attributes object.")
    attributes: Mapping[str, object] = attributes_value
    # With campaign='Practice Campaign', reject an attributes mapping whose campaignname is 'Other'.
    if attributes.get("campaignname") != campaign:
        raise ValueError("Proofpoint returned a row for a different campaign.")

    # Use the GUID 'practice-001' as identity even when another campaign has the same name.
    raw_campaign_id = attributes.get("campaign_guid")
    campaign_id = raw_campaign_id.strip() if isinstance(raw_campaign_id, str) else ""
    if not campaign_id:
        raise ValueError("A response row is missing its campaign GUID.")
    # Joining {'practice-001'} with {'practice-002'} yields two GUIDs and stops the report.
    updated_ids = campaign_ids | {campaign_id}
    if len(updated_ids) > 1:
        raise ValueError("That name matched multiple campaigns. Choose a unique name.")

    # A missing or blank eventtype becomes 'Unknown', so the source row is still counted.
    raw_event_type = attributes.get("eventtype")
    event_type = raw_event_type.strip() if isinstance(raw_event_type, str) else ""
    event_type = event_type or "Unknown"
    # Dictionary unpacking copies the counts, e.g. bump Email Click from 2 to 3 while preserving No Action.
    updated_event_rows = {**event_rows, event_type: event_rows.get(event_type, 0) + 1}

    # ' ALEX@example.test ' and 'alex@example.test' normalize to the same ID for one event type.
    raw_user = attributes.get("useremailaddress")
    user = raw_user.strip().casefold() if isinstance(raw_user, str) else ""
    # Add 'alex@example.test' to the set, while the all-star identity '******' stays out.
    if user and user.strip("*"):
        users = users_by_event.get(event_type, frozenset()) | {user}
        return updated_ids, updated_event_rows, {**users_by_event, event_type: users}, unidentified_rows
    # A row with '******' adds one unidentified row and zero identifiable users.
    return (
        updated_ids,
        updated_event_rows,
        users_by_event,
        {**unidentified_rows, event_type: unidentified_rows.get(event_type, 0) + 1},
    )


def summarize_events(events: Iterable[Mapping[str, object]], campaign: str) -> CampaignSummary:
    """Return an immutable aggregate summary for validated campaign rows."""
    # Strip whitespace from ' Practice Campaign ' and pull rows from the client one at a time.
    normalized_campaign = campaign.strip() if isinstance(campaign, str) else ""
    if not normalized_campaign:
        raise ValueError("A campaign name is required.")
    initial: State = (frozenset(), {}, {}, {})
    # `reduce` sends row 1's updated counts into _add_event for row 2, and repeats until finished.
    campaign_ids, event_rows, users_by_event, unidentified_rows = reduce(
        lambda state, row: _add_event(state, row, normalized_campaign),
        events,
        initial,
    )
    # If there are zero event rows, raise an error rather than create an empty workbook.
    if not event_rows:
        raise ValueError("No event rows returned for that campaign.")
    # Sort labels such as 'Email Click' and 'No Action' for repeatable output and create metric records.
    metrics = tuple(
        EventMetric(
            event_type=event_type,
            event_rows=event_rows[event_type],
            distinct_users=len(users_by_event.get(event_type, frozenset())),
            unidentified_rows=unidentified_rows.get(event_type, 0),
        )
        for event_type in sorted(event_rows)
    )
    # Extract 'practice-001' from the one-item GUID set after checking for mixed campaigns.
    return CampaignSummary(normalized_campaign, next(iter(campaign_ids)), metrics)


def write_report(client, campaign: str, destination: Path) -> Path:
    """Pull every page before writing an aggregate-only Excel workbook."""
    # Finish validating all pages first. A 429 on page 2 stops before workbook creation.
    summary = summarize_events(client.iter_events(campaign), campaign)
    output_path = Path(destination)
    # For output/pilot.xlsx, create the output folder if needed and accept it if it already exists.
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # The workbook context saves and closes the XLSX, such as output/pilot.xlsx, on exit.
    with xlsxwriter.Workbook(str(output_path)) as workbook:
        # Set widths for event labels and count columns in the Campaign Summary worksheet.
        sheet = workbook.add_worksheet("Campaign Summary")
        sheet.set_column("A:A", 34)
        sheet.set_column("B:D", 29)
        header = workbook.add_format({"bold": True, "bg_color": "#D9EAF7"})
        # `write_string(0, 0, 'Campaign')` writes the literal text to Excel cell A1.
        sheet.write_string(0, 0, "Campaign", header)
        sheet.write_string(0, 1, summary.campaign)
        sheet.write_string(1, 0, "Campaign GUID", header)
        sheet.write_string(1, 1, summary.campaign_id)
        # Excel row 4 contains headers such as Event type, below the metadata and a blank row.
        sheet.write_row(
            3,
            0,
            [
                "Event type",
                "Event rows",
                "Distinct identifiable users",
                "Masked or missing ID rows",
            ],
            header,
        )
        # Excel row 5 can contain the text 'Email Click' followed by numeric counts such as 3, 1, and 1.
        for row_number, metric in enumerate(summary.metrics, start=4):
            sheet.write_string(row_number, 0, metric.event_type)
            sheet.write_number(row_number, 1, metric.event_rows)
            sheet.write_number(row_number, 2, metric.distinct_users)
            sheet.write_number(row_number, 3, metric.unidentified_rows)
        # `freeze_panes(4, 0)` keeps Excel rows 1–4 visible above the scrolling metrics.
        sheet.freeze_panes(4, 0)
    return output_path
