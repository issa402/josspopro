import tempfile
import unittest
from pathlib import Path

from report import summarize_events, write_report

CAMPAIGN = "Practice Campaign"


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


class FakeClient:
    def __init__(self, rows):
        self.rows = tuple(rows)

    def iter_events(self, _campaign):
        yield from self.rows


class ReportTests(unittest.TestCase):
    def test_summarizes_rows_unique_users_and_masked_rows(self):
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

        self.assertEqual(summary.campaign_id, "guid-1")
        clicked = next(metric for metric in summary.metrics if metric.event_type == "Clicked")
        self.assertEqual((clicked.event_rows, clicked.distinct_users, clicked.unidentified_rows), (4, 2, 1))
        unknown = next(metric for metric in summary.metrics if metric.event_type == "Unknown")
        self.assertEqual((unknown.event_rows, unknown.distinct_users, unknown.unidentified_rows), (1, 0, 1))

    def test_rejects_bad_or_ambiguous_rows(self):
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
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nested" / "report.xlsx"
            result = write_report(FakeClient([event()]), CAMPAIGN, path)

            self.assertEqual(result, path)
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_bytes()[:2], b"PK")

    def test_does_not_create_workbook_when_pull_fails(self):
        class BrokenClient:
            def iter_events(self, _campaign):
                yield event()
                raise RuntimeError("page two failed")

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.xlsx"
            with self.assertRaisesRegex(RuntimeError, "page two"):
                write_report(BrokenClient(), CAMPAIGN, path)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
