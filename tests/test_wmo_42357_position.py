import os
import tempfile
import unittest

from model_data.screen_wmo_42357_position import (
    canonical_source_id,
    position_disposition,
    summarize_erddap_csv,
)


class Wmo42357PositionScreenTests(unittest.TestCase):
    def test_catalog_aliases_are_one_platform(self):
        aliases = (
            "DISL_Sofar_Spotter",
            "ioos-station-DISL-Sofar_Spotter",
            "ioos-station-wmo-42357",
            "urn:ioos:station:wmo:42357",
            "42357",
        )
        self.assertEqual(
            {canonical_source_id(alias) for alias in aliases},
            {"wmo_42357_disl_sofar"},
        )

    def test_unknown_alias_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "unknown_wmo_42357_alias"):
            canonical_source_id("another-buoy")

    def test_incident_dates_are_held_in_central_time(self):
        self.assertEqual(
            position_disposition({"time": "2025-08-09T05:00:00Z"})["disposition"],
            "HOLD_POSITION_UNVERIFIED_INCIDENT_WINDOW",
        )
        self.assertEqual(
            position_disposition({"time": "2025-08-16T04:59:59Z"})["disposition"],
            "HOLD_POSITION_UNVERIFIED_INCIDENT_WINDOW",
        )

    def test_exact_unknown_cutovers_are_not_invented(self):
        self.assertEqual(
            position_disposition({"time": "2025-08-09T04:59:59Z"})["disposition"],
            "POSITION_NOT_PROVEN_BY_CATALOG_ROW",
        )
        self.assertEqual(
            position_disposition({"time": "2025-08-16T05:00:00Z"})["disposition"],
            "POSITION_NOT_PROVEN_BY_CATALOG_ROW",
        )

    def test_fresh_nominal_coordinate_and_passing_qc_do_not_override_hold(self):
        row = {
            "time": "2025-08-10T12:00:00Z",
            "latitude": "30.0921",
            "longitude": "-88.2122",
            "wave_direction_qc_1_agg": "1",
            "fresh": True,
        }
        result = position_disposition(row)
        self.assertFalse(result["position_eligible"])
        self.assertEqual(
            result["disposition"], "HOLD_POSITION_UNVERIFIED_INCIDENT_WINDOW"
        )

    def test_invalid_time_fails_closed(self):
        self.assertEqual(
            position_disposition({"time": "UTC"})["disposition"],
            "HOLD_TIME_OR_TIMEZONE_INVALID",
        )

    def test_erddap_units_row_is_not_counted(self):
        payload = (
            "time,latitude,longitude,wave_direction_qc_1_agg\n"
            "UTC,degrees_north,degrees_east,1\n"
            "2025-08-09T05:10:00Z,30.0921,-88.2122,1\n"
            "2025-08-16T05:20:00Z,30.0921,-88.2122,1\n"
        )
        with tempfile.NamedTemporaryFile(
            "w", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(payload)
            path = handle.name
        try:
            summary = summarize_erddap_csv(path)
        finally:
            os.unlink(path)
        self.assertEqual(summary["row_count"], 2)
        self.assertEqual(summary["incident_window_held_rows"], 1)
        self.assertFalse(summary["position_proven_by_rows"])
        self.assertFalse(summary["wave_direction_metadata_eligible"])


if __name__ == "__main__":
    unittest.main()

