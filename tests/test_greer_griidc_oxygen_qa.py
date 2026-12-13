import unittest
from datetime import datetime, timezone

from model_data.validate_greer_griidc_oxygen_qa import (
    cross_source_holds,
    screen_greer_row,
)


def base_row():
    utc_time = datetime(2016, 7, 28, 6, 30, tzinfo=timezone.utc)
    return {
        "udi": "R4.x260.000:0129",
        "record_class": "raw_physical",
        "file_name": "synthetic-raw-physical.csv",
        "oxygen_field": "O2_MG_PER_L",
        "oxygen_value": 4.2,
        "longitude": -88.3,
        "altitude_m": 1.7,
        "ALTITUDE_OK": 1,
        "utc_time": "2016-07-28T06:30:00Z",
        "unix_timestamp": utc_time.timestamp(),
        "local_central_time": "2016-07-28T01:30:00-05:00",
    }


class GreerRowQATests(unittest.TestCase):
    def test_plausible_raw_oxygen_value_is_rejected(self):
        self.assertEqual(
            screen_greer_row(base_row()),
            ["RAW_O2_PUBLISHER_DOCUMENTED_ERRONEOUS_CONVERSION"],
        )

    def test_corrected_process_file_remains_interpolated_and_offshore(self):
        row = base_row()
        row.update(
            {
                "record_class": "interpolated_physical",
                "file_name": "727daynight-interp.csv",
                "oxygen_field": "oxygen_mg_l",
                "oxygen_conversion_status": "publisher_corrected_mg_l",
            }
        )
        self.assertEqual(
            screen_greer_row(row),
            ["INTERPOLATED_OFFSHORE_NOT_DIRECT_NEARSHORE_OBSERVATION"],
        )

    def test_zero_longitude_blocks_geographic_matching(self):
        row = base_row()
        row["longitude"] = 0
        self.assertIn("INVALID_LONGITUDE_FOR_GEOGRAPHIC_MATCHING", screen_greer_row(row))

    def test_numeric_altitude_with_failed_flag_blocks_seabed_distance(self):
        row = base_row()
        row["ALTITUDE_OK"] = 0
        self.assertIn("ALTITUDE_FLAG_INVALID_FOR_SEABED_DISTANCE", screen_greer_row(row))

    def test_cdt_clock_triad_passes_for_july(self):
        self.assertNotIn("LOCAL_CENTRAL_DST_MISMATCH", screen_greer_row(base_row()))
        self.assertNotIn("UTC_UNIX_MISMATCH", screen_greer_row(base_row()))

    def test_fixed_cst_is_rejected_during_daylight_time(self):
        row = base_row()
        row["local_central_time"] = "2016-07-28T00:30:00-06:00"
        self.assertIn("LOCAL_CENTRAL_DST_MISMATCH", screen_greer_row(row))

    def test_unix_disagreement_is_rejected(self):
        row = base_row()
        row["unix_timestamp"] += 3600
        self.assertIn("UTC_UNIX_MISMATCH", screen_greer_row(row))


class CrossSourceQATests(unittest.TestCase):
    def test_shared_cruise_is_not_independent_and_shiller_needs_density(self):
        holds = cross_source_holds(
            [
                {"udi": "R4.x260.000:0129", "cruise_id": "PS17-02"},
                {"udi": "R4.x260.000:0047", "cruise_id": "PS17-02"},
                {
                    "udi": "R4.x260.000:0099",
                    "cruise_id": "PS17-02",
                    "dataset_version": 2,
                    "oxygen_units": "umol/kg",
                    "density_kg_l": None,
                },
            ]
        )
        self.assertEqual(
            holds,
            [
                "PS17_02_SOURCES_NOT_INDEPENDENT_NIGHTS",
                "SHILLER_DENSITY_REQUIRED_FOR_MG_L_COMPARISON",
            ],
        )

    def test_density_clears_only_the_unit_conversion_hold(self):
        holds = cross_source_holds(
            [
                {"udi": "R4.x260.000:0129", "cruise_id": "PS17-02"},
                {"udi": "R4.x260.000:0047", "cruise_id": "PS17-02"},
                {
                    "udi": "R4.x260.000:0099",
                    "cruise_id": "PS17-02",
                    "dataset_version": 2,
                    "oxygen_units": "umol/kg",
                    "density_kg_l": 1.022,
                },
            ]
        )
        self.assertEqual(holds, ["PS17_02_SOURCES_NOT_INDEPENDENT_NIGHTS"])


if __name__ == "__main__":
    unittest.main()

