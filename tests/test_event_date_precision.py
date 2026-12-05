import copy
import unittest

from model_data.build_historical_recovery_status import build_report
from model_data.event_date_precision import classify_event_date
from model_data import backtest_water_quality as wqp


class EventDatePrecisionTests(unittest.TestCase):
    def test_multiple_candidate_days_are_ambiguous(self):
        result = classify_event_date({
            "event_date_ct": "1959-07-07",
            "possible_event_dates_ct": ["1959-07-08", "1959-07-07", "1959-07-08"],
            "date_precision": "one_day_ambiguity_archive_metadata_vs_published_caption",
        })
        self.assertEqual(result["status"], "ambiguous_multiple_candidate_dates")
        self.assertIsNone(result["date"])
        self.assertEqual(result["possible_dates"], ["1959-07-07", "1959-07-08"])

    def test_legacy_valid_day_without_precision_is_resolved(self):
        result = classify_event_date({"event_date_ct": "2024-06-12"})
        self.assertEqual(result["status"], "resolved_legacy_day")
        self.assertEqual(result["date"].isoformat(), "2024-06-12")

    def test_water_quality_selector_is_deterministic(self):
        events = [
            {"event_id": "legacy", "event_date_ct": "2024-06-12", "classification": "confirmed_jubilee"},
            {
                "event_id": "ambiguous",
                "event_date_ct": "1959-07-07",
                "possible_event_dates_ct": ["1959-07-07", "1959-07-08"],
                "date_precision": "one_day_ambiguity",
                "classification": "confirmed_jubilee",
            },
            {"event_id": "unknown", "event_date_ct": None, "date_precision": "unknown", "classification": "confirmed_jubilee"},
        ]
        forward = wqp.analyze([], {"events": events})
        reverse = wqp.analyze([], {"events": list(reversed(copy.deepcopy(events)))})
        keys = (
            "confirmed_events_in_database",
            "confirmed_event_ids_without_valid_date",
            "confirmed_event_ids_with_ambiguous_date",
            "conservative_temporal_validation_blocks",
        )
        self.assertEqual({key: forward[key] for key in keys}, {key: reverse[key] for key in keys})
        self.assertEqual(forward["confirmed_events_in_database"], 1)

    def test_recovery_status_separates_rows_days_and_aggregate(self):
        events = {
            "events": [
                {"event_id": "resolved", "event_date_ct": "1950-09-17", "classification": "confirmed_jubilee", "location": {}},
                {
                    "event_id": "ambiguous",
                    "event_date_ct": "1959-07-07",
                    "possible_event_dates_ct": ["1959-07-08", "1959-07-07"],
                    "date_precision": "one_day_ambiguity",
                    "classification": "confirmed_jubilee",
                    "location": {},
                },
                {"event_id": "outside", "event_date_ct": "2020-09-07", "classification": "confirmed_jubilee", "location": {}},
            ]
        }
        candidates = {"aggregate_historical_benchmarks": [{
            "benchmark_id": "mobile_press_register_1946_1971_aggregate",
            "period": "1946-1971",
            "reported_jubilees": 135,
        }]}
        report = build_report(events, candidates)
        self.assertEqual(report["aggregate_newspaper_reports_only"], 135)
        self.assertEqual(report["confirmed_ledger_rows_in_period"], 2)
        self.assertEqual(report["resolved_day_ledger_rows"], 1)
        self.assertEqual(report["resolved_unique_event_days"], 1)
        self.assertEqual(report["ambiguous_date_ledger_rows"], 1)
        self.assertEqual([row["event_id"] for row in report["canonical_events"]], ["resolved", "ambiguous"])


if __name__ == "__main__":
    unittest.main()
