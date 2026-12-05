#!/usr/bin/env python3
"""Measure individual-event recovery against aggregate historical benchmarks.

The ratio is a recovery-progress diagnostic, not an estimate of true Jubilee
frequency or reporting completeness. Aggregate newspaper counts can include
spatially broad/duplicated reporting and lack event-level dates/locations.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

try:
    from event_date_precision import classify_event_date, parse_iso_date
except ModuleNotFoundError:  # package import in the test suite
    from model_data.event_date_precision import classify_event_date, parse_iso_date

HERE = Path(__file__).resolve().parent
EVENTS = HERE / "event_history.json"
CANDIDATES = HERE / "historical_event_candidate_additions_20260906.json"
OUT = HERE / "historical_recovery_status.json"


def build_report(events_doc, candidate_doc):
    """Build the historical recovery diagnostic deterministically."""
    benchmarks = candidate_doc.get("aggregate_historical_benchmarks", [])
    if not benchmarks:
        raise ValueError("No aggregate historical benchmark available")
    benchmark = next(
        (row for row in benchmarks if row.get("benchmark_id") == "mobile_press_register_1946_1971_aggregate"),
        benchmarks[0],
    )
    start_s, end_s = benchmark["period"].split("-")
    start, end = date(int(start_s), 1, 1), date(int(end_s), 12, 31)

    recovered = []
    for event in events_doc.get("events", []):
        if event.get("classification") != "confirmed_jubilee":
            continue
        nominal_date = parse_iso_date(event.get("event_date_ct"))
        if nominal_date is None or not start <= nominal_date <= end:
            continue
        date_result = classify_event_date(event)
        recovered.append({
            "event_id": event.get("event_id"),
            "event_date_ct": event.get("event_date_ct"),
            "possible_event_dates_ct": date_result["possible_dates"],
            "date_status": date_result["status"],
            "location": (event.get("location") or {}).get("label"),
            "confidence": event.get("confidence"),
        })
    recovered.sort(key=lambda row: (row["event_date_ct"], row["event_id"] or ""))

    resolved = [row for row in recovered if row["date_status"].startswith("resolved_")]
    ambiguous = [row for row in recovered if not row["date_status"].startswith("resolved_")]
    aggregate = int(benchmark["reported_jubilees"])
    return {
        "schema_version": "2.0",
        "benchmark_id": benchmark["benchmark_id"],
        "period": benchmark["period"],
        "aggregate_newspaper_reports_only": aggregate,
        "aggregate_reported_jubilees": aggregate,
        "confirmed_ledger_rows_in_period": len(recovered),
        "resolved_day_ledger_rows": len(resolved),
        "resolved_unique_event_days": len({row["event_date_ct"] for row in resolved}),
        "ambiguous_date_ledger_rows": len(ambiguous),
        "ambiguous_event_ids": [row["event_id"] for row in ambiguous],
        "canonical_events": recovered,
        "ledger_row_recovery_fraction_vs_aggregate": round(len(recovered) / aggregate, 6) if aggregate else None,
        "resolved_day_recovery_fraction_vs_aggregate": round(len(resolved) / aggregate, 6) if aggregate else None,
        "status": "LARGE_HISTORICAL_RECOVERY_GAP",
        "interpretation": "The 135 figure is an aggregate newspaper-report count, not 135 canonical event rows. Row and resolved-day fractions are recovery diagnostics only; they are not event incidence, recall, sensitivity, or forecast skill.",
        "priority": "Recover individual 1946-1971 dates, shoreline locations and contemporaneous evidence, with Loesch 1946-1956 primary material first.",
        "guardrails": [
            "Do not manufacture event rows from aggregate counts.",
            "Keep confirmed occurrence separate from exact-day eligibility.",
            "Do not use ambiguous candidate dates in date-specific environmental joins.",
            "Do not assume uniform newspaper observation effort over time or shoreline.",
            "Deduplicate multiple stories describing the same Jubilee before admission.",
            "Preserve date/location uncertainty and source independence.",
        ],
        "production_action": "NO_CHANGE",
    }


def main() -> None:
    events_doc = json.loads(EVENTS.read_text(encoding="utf-8"))
    candidate_doc = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    output = build_report(events_doc, candidate_doc)
    OUT.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
