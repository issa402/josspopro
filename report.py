"""Validate Proofpoint events, calculate aggregates, and create an Excel report."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import reduce
from pathlib import Path

import xlsxwriter


@dataclass(frozen=True, slots=True)
class EventMetric:
    event_type: str
    event_rows: int
    distinct_users: int
    unidentified_rows: int


@dataclass(frozen=True, slots=True)
class CampaignSummary:
    campaign: str
    campaign_id: str
    metrics: tuple[EventMetric, ...]


State = tuple[frozenset[str], Mapping[str, int], Mapping[str, frozenset[str]], Mapping[str, int]]


def _add_event(state: State, row: Mapping[str, object], campaign: str) -> State:
    campaign_ids, event_rows, users_by_event, unidentified_rows = state
    attributes_value = row.get("attributes") if isinstance(row, Mapping) else None
    if not isinstance(attributes_value, Mapping):
        raise ValueError("A response row is missing its attributes object.")
    attributes: Mapping[str, object] = attributes_value
    if attributes.get("campaignname") != campaign:
        raise ValueError("Proofpoint returned a row for a different campaign.")

    raw_campaign_id = attributes.get("campaign_guid")
    campaign_id = raw_campaign_id.strip() if isinstance(raw_campaign_id, str) else ""
    if not campaign_id:
        raise ValueError("A response row is missing its campaign GUID.")
    updated_ids = campaign_ids | {campaign_id}
    if len(updated_ids) > 1:
        raise ValueError("That name matched multiple campaigns. Choose a unique name.")

    raw_event_type = attributes.get("eventtype")
    event_type = raw_event_type.strip() if isinstance(raw_event_type, str) else ""
    event_type = event_type or "Unknown"
    updated_event_rows = {**event_rows, event_type: event_rows.get(event_type, 0) + 1}

    raw_user = attributes.get("useremailaddress")
    user = raw_user.strip().casefold() if isinstance(raw_user, str) else ""
    if user and user.strip("*"):
        users = users_by_event.get(event_type, frozenset()) | {user}
        return updated_ids, updated_event_rows, {**users_by_event, event_type: users}, unidentified_rows
    return (
        updated_ids,
        updated_event_rows,
        users_by_event,
        {**unidentified_rows, event_type: unidentified_rows.get(event_type, 0) + 1},
    )


def summarize_events(events: Iterable[Mapping[str, object]], campaign: str) -> CampaignSummary:
    """Return an immutable aggregate summary for validated campaign rows."""
    normalized_campaign = campaign.strip() if isinstance(campaign, str) else ""
    if not normalized_campaign:
        raise ValueError("A campaign name is required.")
    initial: State = (frozenset(), {}, {}, {})
    campaign_ids, event_rows, users_by_event, unidentified_rows = reduce(
        lambda state, row: _add_event(state, row, normalized_campaign),
        events,
        initial,
    )
    if not event_rows:
        raise ValueError("No event rows returned for that campaign.")
    metrics = tuple(
        EventMetric(
            event_type=event_type,
            event_rows=event_rows[event_type],
            distinct_users=len(users_by_event.get(event_type, frozenset())),
            unidentified_rows=unidentified_rows.get(event_type, 0),
        )
        for event_type in sorted(event_rows)
    )
    return CampaignSummary(normalized_campaign, next(iter(campaign_ids)), metrics)


def write_report(client, campaign: str, destination: Path) -> Path:
    """Pull every page before writing an aggregate-only Excel workbook."""
    summary = summarize_events(client.iter_events(campaign), campaign)
    output_path = Path(destination)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with xlsxwriter.Workbook(str(output_path)) as workbook:
        sheet = workbook.add_worksheet("Campaign Summary")
        sheet.set_column("A:A", 34)
        sheet.set_column("B:D", 29)
        header = workbook.add_format({"bold": True, "bg_color": "#D9EAF7"})
        sheet.write_string(0, 0, "Campaign", header)
        sheet.write_string(0, 1, summary.campaign)
        sheet.write_string(1, 0, "Campaign GUID", header)
        sheet.write_string(1, 1, summary.campaign_id)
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
        for row_number, metric in enumerate(summary.metrics, start=4):
            sheet.write_string(row_number, 0, metric.event_type)
            sheet.write_number(row_number, 1, metric.event_rows)
            sheet.write_number(row_number, 2, metric.distinct_users)
            sheet.write_number(row_number, 3, metric.unidentified_rows)
        sheet.freeze_panes(4, 0)
    return output_path
