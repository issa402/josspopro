# A temporary folder can hold nested/report.xlsx without leaving workbooks after the test.
import tempfile
import unittest
from pathlib import Path

from report import summarize_events, write_report

CAMPAIGN = "Practice Campaign"


# event(user="b@example.test") makes one fake attributes object with only the email overridden.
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


# FakeClient.iter_events yields fixture rows so the writer can read them without an API call.
class FakeClient:
    def __init__(self, rows):
        self.rows = tuple(rows)

    def iter_events(self, _campaign):
        yield from self.rows


class ReportTests(unittest.TestCase):
    def test_summarizes_rows_unique_users_and_masked_rows(self):
        # "a@example.test" and "A@example.test" should count as the same person.
        # "***" represents a masked user, and event_type="" exercises the Unknown event bucket.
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

        # "Clicked" should yield 4 rows, 2 distinct users, 1 masked row.
        self.assertEqual(summary.campaign_id, "guid-1")
        clicked = next(metric for metric in summary.metrics if metric.event_type == "Clicked")
        self.assertEqual((clicked.event_rows, clicked.distinct_users, clicked.unidentified_rows), (4, 2, 1))
        unknown = next(metric for metric in summary.metrics if metric.event_type == "Unknown")
        self.assertEqual((unknown.event_rows, unknown.distinct_users, unknown.unidentified_rows), (1, 0, 1))

    def test_rejects_bad_or_ambiguous_rows(self):
        # For example, [{}] must fail because the row has no attributes object.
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
        # Start with a missing nested directory and check that writing creates nested/report.xlsx.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nested" / "report.xlsx"
            result = write_report(FakeClient([event()]), CAMPAIGN, path)

            self.assertEqual(result, path)
            self.assertTrue(path.is_file())
            # An XLSX file is a ZIP archive, so its first two bytes should be b"PK".
            self.assertEqual(path.read_bytes()[:2], b"PK")

    def test_does_not_create_workbook_when_pull_fails(self):
        # Yield one row, then raise "page two failed" to simulate a later page error.
        class BrokenClient:
            def iter_events(self, _campaign):
                yield event()
                raise RuntimeError("page two failed")

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.xlsx"
            with self.assertRaisesRegex(RuntimeError, "page two"):
                write_report(BrokenClient(), CAMPAIGN, path)
            # If page two fails, the new report.xlsx path should remain absent.
            self.assertFalse(path.exists())


# Use unittest discovery, or run this file with the repo root on PYTHONPATH.
if __name__ == "__main__":
    unittest.main()
