import unittest

from model_data.validate_montrose_agrinovo_commissioning import (
    validate_bench_evidence,
    validate_geometry_evidence,
)


def passing_bench():
    return {
        "configured_one_sensor_at_a_time": True,
        "do": {
            "factory_address": 1,
            "configured_address": 2,
            "readback_address": 2,
            "model": "DO-110",
            "revision": "1.2",
            "decode_profile": "little_endian_float32_rev_1_2",
        },
        "ec": {
            "factory_address": 1,
            "configured_address": 3,
            "readback_address": 3,
            "model": "EC-110",
            "revision": "1.2",
            "decode_profile": "uint16_fixed_scaling_rev_1_2",
        },
        "salinity_compensation": {
            "ec_measured_ppt": 18.4,
            "ec_observed_at": "2026-07-01T10:00:00-05:00",
            "do_applied_integer_ppt": 18,
            "do_applied_at": "2026-07-01T10:01:00-05:00",
            "max_source_age_seconds": 300,
            "logged_as_separate_fields": True,
        },
        "write_persistence": {
            "do_address_after_power_cycle": True,
            "ec_address_after_power_cycle": True,
            "do_compensation_after_power_cycle": True,
            "frequent_writes_planned": False,
            "manufacturer_safe_write_cadence_documented": False,
        },
        "ec_cable": {
            "factory_cable_length_m": 5.0,
            "planned_run_m": 4.5,
            "extension_or_splice_used": False,
        },
    }


class BenchGateTests(unittest.TestCase):
    def test_passing_fixture(self):
        self.assertEqual(validate_bench_evidence(passing_bench()), [])

    def test_collision_and_cross_decode_fail(self):
        packet = passing_bench()
        packet["ec"]["configured_address"] = 2
        packet["ec"]["readback_address"] = 2
        packet["ec"]["decode_profile"] = "little_endian_float32_rev_1_2"
        self.assertEqual(
            validate_bench_evidence(packet),
            ["EC_DECODE_PROFILE_MISMATCH", "MODBUS_ADDRESS_COLLISION"],
        )

    def test_fractional_or_stale_compensation_fails(self):
        packet = passing_bench()
        packet["salinity_compensation"]["do_applied_integer_ppt"] = 18.4
        packet["salinity_compensation"]["do_applied_at"] = "2026-07-01T10:10:00-05:00"
        self.assertEqual(
            validate_bench_evidence(packet),
            ["DO_COMPENSATION_NOT_INTEGER_PPT", "DO_COMPENSATION_STALE"],
        )

    def test_frequent_writes_require_documented_safe_cadence(self):
        packet = passing_bench()
        packet["write_persistence"]["frequent_writes_planned"] = True
        self.assertEqual(
            validate_bench_evidence(packet),
            ["FREQUENT_WRITES_WITHOUT_DOCUMENTED_SAFE_CADENCE"],
        )

    def test_ec_extension_fails(self):
        packet = passing_bench()
        packet["ec_cable"]["extension_or_splice_used"] = True
        packet["ec_cable"]["planned_run_m"] = 6
        self.assertEqual(
            validate_bench_evidence(packet),
            ["EC_FACTORY_CABLE_EXTENDED_OR_UNKNOWN", "EC_PLANNED_RUN_EXCEEDS_FACTORY_CABLE"],
        )


class GeometryGateTests(unittest.TestCase):
    def test_actual_wet_unburied_bracket_fixture_passes(self):
        packet = {
            "site": "Montrose_actual_sensor_bracket",
            "measured_at": "2027-02-01T12:00:00-06:00",
            "repeatable_reference_id": "bracket_stop_to_bed",
            "water_column_m": 0.72,
            "sensor_face_clearance_above_bed_m": 0.20,
            "sensor_face_wet": True,
            "sensor_face_buried": False,
            "source_class": "direct_bracket_measurement",
        }
        self.assertEqual(validate_geometry_evidence(packet), [])

    def test_rough_home_frontage_and_dry_record_fail(self):
        packet = {
            "site": "home_frontage",
            "measured_at": "2027-02-01T12:00:00-06:00",
            "repeatable_reference_id": "rough_visual",
            "water_column_m": 0.49,
            "sensor_face_clearance_above_bed_m": 0.0,
            "sensor_face_wet": False,
            "sensor_face_buried": False,
            "source_class": "home_frontage_rough_observation",
        }
        self.assertEqual(
            validate_geometry_evidence(packet),
            [
                "INELIGIBLE_GEOMETRY_PROXY",
                "NOT_ACTUAL_MONTROSE_BRACKET",
                "SENSOR_FACE_DRY_OR_WETNESS_UNKNOWN",
            ],
        )


if __name__ == "__main__":
    unittest.main()

