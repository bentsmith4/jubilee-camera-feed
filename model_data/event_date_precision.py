"""Shared event-date eligibility rules for date-specific research joins.

An occurrence can be confirmed while its exact civil day remains unresolved.
Date-specific joins must therefore evaluate explicit ambiguity separately from
the existence of ``event_date_ct``.  Legacy rows with a valid date and no
precision field remain eligible so schema evolution does not silently discard
older evidence.
"""
from __future__ import annotations

from datetime import date


UNRESOLVED_PRECISION_MARKERS = (
    "ambigu",
    "unknown",
    "undated",
    "month_precision",
    "month_only",
    "year_precision",
    "year_only",
    "date_range",
    "range_only",
)


def parse_iso_date(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def classify_event_date(event):
    """Return a deterministic date status for a single event row.

    The result contains ``date`` only when the row is safe for a date-specific
    join.  Multiple candidate days, a candidate/date mismatch, or an explicit
    unresolved precision marker fail closed without changing occurrence status.
    """
    parsed = parse_iso_date(event.get("event_date_ct"))
    raw_candidates = event.get("possible_event_dates_ct") or []
    candidate_dates = sorted({
        candidate.isoformat()
        for candidate in (parse_iso_date(value) for value in raw_candidates)
        if candidate is not None
    })

    if parsed is None:
        return {
            "status": "missing_or_invalid_date",
            "date": None,
            "possible_dates": candidate_dates,
        }
    if len(candidate_dates) > 1:
        return {
            "status": "ambiguous_multiple_candidate_dates",
            "date": None,
            "possible_dates": candidate_dates,
        }
    if candidate_dates and candidate_dates[0] != parsed.isoformat():
        return {
            "status": "inconsistent_candidate_date",
            "date": None,
            "possible_dates": candidate_dates,
        }

    precision = str(event.get("date_precision") or "").strip().lower()
    if precision and any(marker in precision for marker in UNRESOLVED_PRECISION_MARKERS):
        return {
            "status": "explicitly_unresolved_date_precision",
            "date": None,
            "possible_dates": candidate_dates,
        }
    return {
        "status": "resolved_legacy_day" if not precision else "resolved_day",
        "date": parsed,
        "possible_dates": candidate_dates,
    }

