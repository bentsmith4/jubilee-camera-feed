"""Research-only acceptance checks for the Montrose Agrinovo bench packet.

This module validates commissioning evidence.  It does not communicate with a
sensor, approve a purchase, or make a reading eligible for production use.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


DO_MODEL = "DO-110"
EC_MODEL = "EC-110"
DO_DECODE = "little_endian_float32_rev_1_2"
EC_DECODE = "uint16_fixed_scaling_rev_1_2"


def _instant(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp lacks a time zone")
    return parsed.astimezone(timezone.utc)


def validate_bench_evidence(packet: dict[str, Any]) -> list[str]:
    """Return deterministic hold reasons; an empty list means bench-gate pass."""

    holds: list[str] = []
    do = packet.get("do", {})
    ec = packet.get("ec", {})
    salinity = packet.get("salinity_compensation", {})
    writes = packet.get("write_persistence", {})
    cable = packet.get("ec_cable", {})

    if not packet.get("configured_one_sensor_at_a_time", False):
        holds.append("ADDRESS_SETUP_NOT_ISOLATED")

    if do.get("factory_address") != 1 or ec.get("factory_address") != 1:
        holds.append("FACTORY_ADDRESS_NOT_VERIFIED_AS_1")

    do_address = do.get("configured_address")
    ec_address = ec.get("configured_address")
    if not isinstance(do_address, int) or not 1 <= do_address <= 247:
        holds.append("DO_ADDRESS_INVALID")
    if not isinstance(ec_address, int) or not 1 <= ec_address <= 247:
        holds.append("EC_ADDRESS_INVALID")
    if isinstance(do_address, int) and do_address == ec_address:
        holds.append("MODBUS_ADDRESS_COLLISION")
    if do.get("readback_address") != do_address:
        holds.append("DO_ADDRESS_READBACK_MISMATCH")
    if ec.get("readback_address") != ec_address:
        holds.append("EC_ADDRESS_READBACK_MISMATCH")

    if do.get("model") != DO_MODEL or do.get("revision") != "1.2":
        holds.append("DO_MODEL_REVISION_UNRESOLVED")
    if ec.get("model") != EC_MODEL or ec.get("revision") != "1.2":
        holds.append("EC_MODEL_REVISION_UNRESOLVED")
    if do.get("decode_profile") != DO_DECODE:
        holds.append("DO_DECODE_PROFILE_MISMATCH")
    if ec.get("decode_profile") != EC_DECODE:
        holds.append("EC_DECODE_PROFILE_MISMATCH")

    measured = salinity.get("ec_measured_ppt")
    applied = salinity.get("do_applied_integer_ppt")
    if not isinstance(measured, (int, float)):
        holds.append("EC_SALINITY_MISSING")
    if isinstance(applied, bool) or not isinstance(applied, int):
        holds.append("DO_COMPENSATION_NOT_INTEGER_PPT")
    if salinity.get("logged_as_separate_fields") is not True:
        holds.append("MEASURED_AND_APPLIED_SALINITY_NOT_SEPARATED")

    try:
        observed_at = _instant(salinity["ec_observed_at"])
        applied_at = _instant(salinity["do_applied_at"])
        max_age = salinity["max_source_age_seconds"]
        if not isinstance(max_age, int) or max_age <= 0:
            holds.append("COMPENSATION_STALENESS_LIMIT_MISSING")
        elif (applied_at - observed_at).total_seconds() < 0:
            holds.append("COMPENSATION_SOURCE_FROM_FUTURE")
        elif (applied_at - observed_at).total_seconds() > max_age:
            holds.append("DO_COMPENSATION_STALE")
    except (KeyError, TypeError, ValueError):
        holds.append("COMPENSATION_CLOCK_EVIDENCE_MISSING")

    for key in ("do_address_after_power_cycle", "ec_address_after_power_cycle"):
        if writes.get(key) is not True:
            holds.append(key.upper() + "_NOT_PERSISTENT")
    if writes.get("do_compensation_after_power_cycle") is not True:
        holds.append("DO_COMPENSATION_PERSISTENCE_NOT_VERIFIED")
    if writes.get("frequent_writes_planned") is True and not writes.get(
        "manufacturer_safe_write_cadence_documented", False
    ):
        holds.append("FREQUENT_WRITES_WITHOUT_DOCUMENTED_SAFE_CADENCE")

    if cable.get("extension_or_splice_used") is not False:
        holds.append("EC_FACTORY_CABLE_EXTENDED_OR_UNKNOWN")
    planned = cable.get("planned_run_m")
    factory = cable.get("factory_cable_length_m")
    if not isinstance(planned, (int, float)) or not isinstance(factory, (int, float)):
        holds.append("EC_CABLE_RUN_UNVERIFIED")
    elif planned > factory:
        holds.append("EC_PLANNED_RUN_EXCEEDS_FACTORY_CABLE")

    return sorted(set(holds))


def validate_geometry_evidence(packet: dict[str, Any]) -> list[str]:
    """Validate measurements made at the actual Montrose bracket."""

    holds: list[str] = []
    if packet.get("site") != "Montrose_actual_sensor_bracket":
        holds.append("NOT_ACTUAL_MONTROSE_BRACKET")
    if not packet.get("repeatable_reference_id"):
        holds.append("REPEATABLE_REFERENCE_MISSING")
    try:
        _instant(packet["measured_at"])
    except (KeyError, TypeError, ValueError):
        holds.append("GEOMETRY_TIMESTAMP_MISSING")
    for field in ("water_column_m", "sensor_face_clearance_above_bed_m"):
        if not isinstance(packet.get(field), (int, float)):
            holds.append(field.upper() + "_MISSING")
    if packet.get("sensor_face_wet") is not True:
        holds.append("SENSOR_FACE_DRY_OR_WETNESS_UNKNOWN")
    if packet.get("sensor_face_buried") is not False:
        holds.append("SENSOR_FACE_BURIED_OR_BURIAL_UNKNOWN")
    if packet.get("source_class") in {"home_frontage_rough_observation", "regional_gauge"}:
        holds.append("INELIGIBLE_GEOMETRY_PROXY")
    return sorted(set(holds))

