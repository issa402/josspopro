# Temporary directories keep workbook tests isolated and automatically remove output files.
import tempfile
import unittest
from pathlib import Path

from report import summarize_events, write_report

CAMPAIGN = "Practice Campaign"


# Build one synthetic vendor row. Optional overrides let each test vary only the important fields.
def event(
    event_type: str = "Clicked",
    user: str | None = "a@example.test",
    campaign_id: str = "guid-1",
    campaign: str = CAMPAIGN,
):
    return {
        "attributes": {
            "campaignname": campaign,
            "campaign_guid": campaign_id,
            "eventtype": event_type,
            "useremailaddress": user,
        }
    }


# Supply rows through the same iter_events interface that the real API client exposes.
class FakeClient:
    def __init__(self, rows):
        self.rows = tuple(rows)

    def iter_events(self, _campaign):
        yield from self.rows


class ReportTests(unittest.TestCase):
    def test_summarizes_rows_unique_users_and_masked_rows(self):
        # Include duplicate identities with different case, a second user, a masked row, and an unknown
        # type.
        summary = summarize_events(
            [
                event(),
                event(user="A@example.test"),
                event(user="b@example.test"),
                event(user="***"),
                event(event_type="", user=None),
            ],
            CAMPAIGN,
        )

        # Check the campaign and each count separately so errors point to the aggregation rule at fault.
        self.assertEqual(summary.campaign_id, "guid-1")
        clicked = next(metric for metric in summary.metrics if metric.event_type == "Clicked")
        self.assertEqual((clicked.event_rows, clicked.distinct_users, clicked.unidentified_rows), (4, 2, 1))
        unknown = next(metric for metric in summary.metrics if metric.event_type == "Unknown")
        self.assertEqual((unknown.event_rows, unknown.distinct_users, unknown.unidentified_rows), (1, 0, 1))

    def test_rejects_bad_or_ambiguous_rows(self):
        # Pair representative invalid input with the expected fragment of its error message.
        cases = [
            ([], "No event"),
            ([{}], "attributes"),
            ([event(campaign="Other")], "different campaign"),
            ([event(campaign_id="")], "campaign GUID"),
            ([event(), event(campaign_id="guid-2")], "multiple campaigns"),
        ]
        for rows, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    summarize_events(rows, CAMPAIGN)

    def test_writes_real_xlsx_after_complete_pull(self):
        # A new nested destination tests both directory creation and workbook output.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nested" / "report.xlsx"
            result = write_report(FakeClient([event()]), CAMPAIGN, path)

            self.assertEqual(result, path)
            self.assertTrue(path.is_file())
            # An XLSX workbook is a ZIP archive, whose first two bytes are PK.
            self.assertEqual(path.read_bytes()[:2], b"PK")

    def test_does_not_create_workbook_when_pull_fails(self):
        # Yield one row, then fail during iteration to imitate an error on a later page.
        class BrokenClient:
            def iter_events(self, _campaign):
                yield event()
                raise RuntimeError("page two failed")

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.xlsx"
            with self.assertRaisesRegex(RuntimeError, "page two"):
                write_report(BrokenClient(), CAMPAIGN, path)
            # A partial pull must leave the fresh destination absent.
            self.assertFalse(path.exists())


# Allow standalone execution as well as unittest discovery.
if __name__ == "__main__":
    unittest.main()
