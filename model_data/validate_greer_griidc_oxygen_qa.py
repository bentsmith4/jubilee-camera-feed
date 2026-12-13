"""Metadata-only QA guards for Greer GRIIDC oxygen records.

The checks in this module operate on synthetic metadata fixtures.  They do not
download the archive, normalize observations, create event/control labels, or
make an oxygen value eligible for production use.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable
from zoneinfo import ZoneInfo


GREER_UDI = "R4.x260.000:0129"
GRAHAM_UDI = "R4.x260.000:0047"
SHILLER_UDI = "R4.x260.000:0099"
SHARED_CRUISE = "PS17-02"
CENTRAL = ZoneInfo("America/Chicago")


def _instant(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp lacks a time zone")
    return parsed


def _clock_holds(row: dict[str, Any]) -> list[str]:
    holds: list[str] = []
    try:
        utc_time = _instant(row["utc_time"])
        if utc_time.utcoffset() != timezone.utc.utcoffset(utc_time):
            holds.append("UTC_FIELD_NOT_UTC")
        utc_time = utc_time.astimezone(timezone.utc)

        unix_value = row["unix_timestamp"]
        if isinstance(unix_value, bool) or not isinstance(unix_value, (int, float)):
            raise TypeError("UNIX timestamp is not numeric")
        unix_time = datetime.fromtimestamp(unix_value, tz=timezone.utc)
        if abs((unix_time - utc_time).total_seconds()) > 0.001:
            holds.append("UTC_UNIX_MISMATCH")

        reported_local = _instant(row["local_central_time"])
        expected_local = utc_time.astimezone(CENTRAL)
        if (
            reported_local.utcoffset() != expected_local.utcoffset()
            or reported_local.replace(tzinfo=None) != expected_local.replace(tzinfo=None)
        ):
            holds.append("LOCAL_CENTRAL_DST_MISMATCH")
    except (KeyError, OSError, OverflowError, TypeError, ValueError):
        holds.append("CLOCK_TRIAD_INVALID_OR_INCOMPLETE")
    return holds


def screen_greer_row(row: dict[str, Any]) -> list[str]:
    """Return deterministic holds for one Greer synthetic metadata row."""

    holds: list[str] = []
    if row.get("udi") != GREER_UDI:
        holds.append("SOURCE_UDI_MISMATCH")

    file_name = row.get("file_name")
    oxygen_field = row.get("oxygen_field")
    if row.get("record_class") == "raw_physical":
        if oxygen_field == "O2_MG_PER_L":
            holds.append("RAW_O2_PUBLISHER_DOCUMENTED_ERRONEOUS_CONVERSION")
        else:
            holds.append("RAW_O2_FIELD_NOT_VERIFIED")
    elif file_name == "727daynight-interp.csv":
        if row.get("oxygen_conversion_status") != "publisher_corrected_mg_l":
            holds.append("INTERPOLATED_O2_CORRECTION_NOT_VERIFIED")
        holds.append("INTERPOLATED_OFFSHORE_NOT_DIRECT_NEARSHORE_OBSERVATION")
    else:
        holds.append("UNRECOGNIZED_GREER_FILE_ROLE")

    longitude = row.get("longitude")
    if not isinstance(longitude, (int, float)) or longitude == 0:
        holds.append("INVALID_LONGITUDE_FOR_GEOGRAPHIC_MATCHING")

    altitude = row.get("altitude_m")
    altitude_ok = row.get("ALTITUDE_OK")
    if not isinstance(altitude, (int, float)):
        holds.append("ALTITUDE_NUMERIC_VALUE_MISSING")
    if altitude_ok != 1:
        holds.append("ALTITUDE_FLAG_INVALID_FOR_SEABED_DISTANCE")

    holds.extend(_clock_holds(row))
    return sorted(set(holds))


def cross_source_holds(sources: Iterable[dict[str, Any]]) -> list[str]:
    """Validate independence and unit comparability across PS17-02 sources."""

    source_rows = list(sources)
    holds: list[str] = []
    expected_udis = {GREER_UDI, GRAHAM_UDI, SHILLER_UDI}
    observed_udis = {row.get("udi") for row in source_rows}
    if not expected_udis.issubset(observed_udis):
        holds.append("PS17_02_SOURCE_SET_INCOMPLETE")

    shared = [row for row in source_rows if row.get("cruise_id") == SHARED_CRUISE]
    if len({row.get("udi") for row in shared}) > 1:
        holds.append("PS17_02_SOURCES_NOT_INDEPENDENT_NIGHTS")

    shiller = next((row for row in source_rows if row.get("udi") == SHILLER_UDI), None)
    if shiller is None:
        return sorted(set(holds))
    if shiller.get("dataset_version") != 2:
        holds.append("SHILLER_VERSION_2_NOT_VERIFIED")
    if shiller.get("oxygen_units") == "umol/kg" and not isinstance(
        shiller.get("density_kg_l"), (int, float)
    ):
        holds.append("SHILLER_DENSITY_REQUIRED_FOR_MG_L_COMPARISON")
    return sorted(set(holds))

