"""Validate Proofpoint events, calculate aggregates, and create an Excel report."""

# The standard-library types describe row streams and mappings. reduce folds rows into a summary.
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import reduce
from pathlib import Path

# XlsxWriter converts the aggregate values into a real .xlsx archive.
import xlsxwriter


# Each event type gets counts for total rows, identifiable users, and unidentified rows.
@dataclass(frozen=True, slots=True)
class EventMetric:
    event_type: str
    event_rows: int
    distinct_users: int
    unidentified_rows: int


# Store the campaign identity with an immutable tuple of its metrics.
@dataclass(frozen=True, slots=True)
class CampaignSummary:
    campaign: str
    campaign_id: str
    metrics: tuple[EventMetric, ...]


# The accumulator tracks campaign IDs, row counts, unique users, and unidentified counts in order.
State = tuple[frozenset[str], Mapping[str, int], Mapping[str, frozenset[str]], Mapping[str, int]]


def _add_event(state: State, row: Mapping[str, object], campaign: str) -> State:
    # Unpack the current totals and check that the vendor row has an attributes mapping.
    campaign_ids, event_rows, users_by_event, unidentified_rows = state
    attributes_value = row.get("attributes") if isinstance(row, Mapping) else None
    if not isinstance(attributes_value, Mapping):
        raise ValueError("A response row is missing its attributes object.")
    attributes: Mapping[str, object] = attributes_value
    # The response must belong to the exact requested campaign.
    if attributes.get("campaignname") != campaign:
        raise ValueError("Proofpoint returned a row for a different campaign.")

    # A GUID identifies the campaign even when multiple campaigns share its name.
    raw_campaign_id = attributes.get("campaign_guid")
    campaign_id = raw_campaign_id.strip() if isinstance(raw_campaign_id, str) else ""
    if not campaign_id:
        raise ValueError("A response row is missing its campaign GUID.")
    # The set union creates a new set. A second GUID makes this report ambiguous.
    updated_ids = campaign_ids | {campaign_id}
    if len(updated_ids) > 1:
        raise ValueError("That name matched multiple campaigns. Choose a unique name.")

    # Keep rows with missing event types in an Unknown category so the count still includes them.
    raw_event_type = attributes.get("eventtype")
    event_type = raw_event_type.strip() if isinstance(raw_event_type, str) else ""
    event_type = event_type or "Unknown"
    # Copy the counts using dictionary unpacking and replace only this event type's total.
    updated_event_rows = {**event_rows, event_type: event_rows.get(event_type, 0) + 1}

    # Normalize case and whitespace before counting a unique email within one event type.
    raw_user = attributes.get("useremailaddress")
    user = raw_user.strip().casefold() if isinstance(raw_user, str) else ""
    # Only nonempty IDs with a character other than * enter the unique-user set.
    if user and user.strip("*"):
        users = users_by_event.get(event_type, frozenset()) | {user}
        return updated_ids, updated_event_rows, {**users_by_event, event_type: users}, unidentified_rows
    # Count masked or absent identities as rows. They add no unique users.
    return (
        updated_ids,
        updated_event_rows,
        users_by_event,
        {**unidentified_rows, event_type: unidentified_rows.get(event_type, 0) + 1},
    )


def summarize_events(events: Iterable[Mapping[str, object]], campaign: str) -> CampaignSummary:
    """Return an immutable aggregate summary for validated campaign rows."""
    # Validate the name and build new totals one row at a time as the iterator yields results.
    normalized_campaign = campaign.strip() if isinstance(campaign, str) else ""
    if not normalized_campaign:
        raise ValueError("A campaign name is required.")
    initial: State = (frozenset(), {}, {}, {})
    # reduce feeds each updated accumulator into the next call to _add_event.
    campaign_ids, event_rows, users_by_event, unidentified_rows = reduce(
        lambda state, row: _add_event(state, row, normalized_campaign),
        events,
        initial,
    )
    # An empty pull cannot produce a meaningful workbook.
    if not event_rows:
        raise ValueError("No event rows returned for that campaign.")
    # Sort event labels for a consistent workbook order and turn counts into immutable records.
    metrics = tuple(
        EventMetric(
            event_type=event_type,
            event_rows=event_rows[event_type],
            distinct_users=len(users_by_event.get(event_type, frozenset())),
            unidentified_rows=unidentified_rows.get(event_type, 0),
        )
        for event_type in sorted(event_rows)
    )
    # The previous validation leaves exactly one GUID. Extract it from the set.
    return CampaignSummary(normalized_campaign, next(iter(campaign_ids)), metrics)


def write_report(client, campaign: str, destination: Path) -> Path:
    """Pull every page before writing an aggregate-only Excel workbook."""
    # Finish pulling and validating every page before opening the output file.
    summary = summarize_events(client.iter_events(campaign), campaign)
    output_path = Path(destination)
    # Create missing parent folders. Existing directories are fine.
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # The context manager closes and finalizes the workbook, including after a write error.
    with xlsxwriter.Workbook(str(output_path)) as workbook:
        # Set up the worksheet, column widths, and style used for header cells.
        sheet = workbook.add_worksheet("Campaign Summary")
        sheet.set_column("A:A", 34)
        sheet.set_column("B:D", 29)
        header = workbook.add_format({"bold": True, "bg_color": "#D9EAF7"})
        # XlsxWriter counts rows and columns from zero, so row 0 and column 0 are A1.
        sheet.write_string(0, 0, "Campaign", header)
        sheet.write_string(0, 1, summary.campaign)
        sheet.write_string(1, 0, "Campaign GUID", header)
        sheet.write_string(1, 1, summary.campaign_id)
        # Start the table headers on Excel row 4, after the two campaign metadata rows and a blank row.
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
        # Start metric rows at index 4. Use explicit string and number methods to set each cell's type.
        for row_number, metric in enumerate(summary.metrics, start=4):
            sheet.write_string(row_number, 0, metric.event_type)
            sheet.write_number(row_number, 1, metric.event_rows)
            sheet.write_number(row_number, 2, metric.distinct_users)
            sheet.write_number(row_number, 3, metric.unidentified_rows)
        # Keep the header visible as the reader scrolls through a longer result.
        sheet.freeze_panes(4, 0)
    return output_path
