"""Research-only position screening for DISL Sofar / WMO 42357.

The GCOOS incident report establishes an off-watch episode beginning on the
local calendar date 2025-08-09 and reports the buoy back on station by
2025-08-15, without exact cutover times. This module deliberately does not
treat a fixed catalog coordinate, a fresh row, or passing wave QC as position
telemetry. It is not wired into production ingestion.
"""

from collections import Counter
import csv
from datetime import date, datetime
import hashlib
from zoneinfo import ZoneInfo


CANONICAL_SOURCE_ID = "wmo_42357_disl_sofar"
ALIASES = {
    "DISL_Sofar_Spotter",
    "ioos-station-DISL-Sofar_Spotter",
    "ioos-station-wmo-42357",
    "urn:ioos:station:wmo:42357",
    "42357",
}
CENTRAL = ZoneInfo("America/Chicago")
INCIDENT_FIRST_LOCAL_DATE = date(2025, 8, 9)
INCIDENT_LAST_LOCAL_DATE = date(2025, 8, 15)


def canonical_source_id(alias):
    """Deduplicate documented catalog aliases to one physical platform."""
    if alias not in ALIASES:
        raise ValueError("unknown_wmo_42357_alias")
    return CANONICAL_SOURCE_ID


def _instant(value):
    if not isinstance(value, str):
        return None
    try:
        instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return instant if instant.tzinfo is not None else None


def position_disposition(row):
    """Return a fail-closed research disposition for one catalog row."""
    observed = _instant(row.get("time"))
    if observed is None:
        return {
            "position_eligible": False,
            "disposition": "HOLD_TIME_OR_TIMEZONE_INVALID",
            "production_weight": 0,
        }
    local_day = observed.astimezone(CENTRAL).date()
    if INCIDENT_FIRST_LOCAL_DATE <= local_day <= INCIDENT_LAST_LOCAL_DATE:
        disposition = "HOLD_POSITION_UNVERIFIED_INCIDENT_WINDOW"
    else:
        disposition = "POSITION_NOT_PROVEN_BY_CATALOG_ROW"
    return {
        "position_eligible": False,
        "disposition": disposition,
        "local_date": local_day.isoformat(),
        "production_weight": 0,
    }


def read_erddap_csv(path):
    """Read an ERDDAP CSV while excluding its second, units-only row."""
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return [row for row in rows if row.get("time") != "UTC"]


def summarize_erddap_csv(path):
    """Produce the bounded one-pass evidence summary used by the receipt."""
    rows = read_erddap_csv(path)
    observed = [_instant(row.get("time")) for row in rows]
    if not rows or any(value is None for value in observed):
        raise ValueError("empty_or_invalid_erddap_rows")
    held = [
        row
        for row in rows
        if position_disposition(row)["disposition"]
        == "HOLD_POSITION_UNVERIFIED_INCIDENT_WINDOW"
    ]
    coordinates = sorted({(row.get("latitude"), row.get("longitude")) for row in rows})
    qc = Counter(row.get("wave_direction_qc_1_agg") for row in rows)
    gaps = [
        (right - left).total_seconds() / 60
        for left, right in zip(observed, observed[1:])
    ]
    with open(path, "rb") as handle:
        payload_hash = hashlib.sha256(handle.read()).hexdigest()
    return {
        "source_id": CANONICAL_SOURCE_ID,
        "row_count": len(rows),
        "first_observed_at": observed[0].isoformat().replace("+00:00", "Z"),
        "last_observed_at": observed[-1].isoformat().replace("+00:00", "Z"),
        "incident_window_held_rows": len(held),
        "incident_window_first_row": held[0]["time"],
        "incident_window_last_row": held[-1]["time"],
        "reported_coordinate_pairs": coordinates,
        "wave_direction_aggregate_qc_counts": dict(sorted(qc.items())),
        "largest_gap_minutes": max(gaps),
        "payload_sha256": payload_hash,
        "position_proven_by_rows": False,
        "wave_direction_metadata_eligible": False,
        "production_weight": 0,
    }

