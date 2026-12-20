"""Aggregate-only profile of the two private workbooks.

Usage: python scripts/profile_private_data.py [--check]
Prints JSON; never prints rows, names, identifiers, free text or exact dates.
--check compares the output with data/sample_profile.json.

Suppression: a count of 1-4 prints as "<5". Where a published total would let a
reader subtract back to such a count, the large count prints as a ">=" bound.
The workbooks are profiled separately and are never joined.
"""
import json
import statistics
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "private_inputs" / "Trauma Registry a (1).xlsx"
AMBULANCE = ROOT / "private_inputs" / "ambulance_data (1).xlsx"
PROFILE = ROOT / "data" / "sample_profile.json"

CALL, ASSIGN, START, SCENE, LEAVE = (
    "Call Date (dd/mm/yyyy)", "Case Assigned Time", "Base Start Time",
    "Scene Arrival Time", "Scene Departure Time")
HOSP, HOSP_LEAVE, BASE, CLOSE = (
    "Hospital Reach Time", "Hospital Start Time", "Base Reach Time",
    "Case Closing Date & Time")
TIMES = [CALL, ASSIGN, START, SCENE, LEAVE, HOSP, HOSP_LEAVE, BASE, CLOSE]
INTERVALS = {
    "call_to_assignment": (CALL, ASSIGN),
    "assignment_to_base_departure": (ASSIGN, START),
    "assignment_to_scene_arrival": (ASSIGN, SCENE),
    "call_to_scene_arrival": (CALL, SCENE),
    "on_scene": (SCENE, LEAVE),
    "scene_departure_to_hospital": (LEAVE, HOSP),
    "call_to_hospital": (CALL, HOSP),
    "hospital_arrival_to_ambulance_departure": (HOSP, HOSP_LEAVE),
}


def load(path):
    from openpyxl import load_workbook
    sheet = load_workbook(path, data_only=True).worksheets[0]
    rows = list(sheet.iter_rows(values_only=True))
    header = [str(c).strip() for c in rows[0]]
    body = [dict(zip(header, r)) for r in rows[1:] if any(c is not None for c in r)]
    return sheet.title, header, body


def small(n):
    return "<5" if 0 < n < 5 else n


def part(n, total):
    """Count within a published total, protected against subtraction."""
    if 0 < n < 5:
        return "<5"
    return f">={total - 4}" if 0 < total - n < 5 else n


def counts(rows, key):
    c = Counter(str(r[key]).strip() for r in rows if r[key] is not None)
    hidden = [n for n in c.values() if n < 5]
    out = {}
    for name, n in c.most_common():
        if n < 5:
            out[name] = "<5"
        elif hidden and sum(hidden) < 5:
            # Remainder is itself under 5: publish a bound, not the count.
            out[name] = f">={n + sum(hidden) - 4 * len(hidden)}"
        else:
            out[name] = n
    return out


def minutes(row, pair):
    a, b = (row[k] for k in pair)
    if not (isinstance(a, datetime) and isinstance(b, datetime)):
        return None
    return (b - a).total_seconds() / 60


def spread(values, total):
    if len(values) < 5:
        return {"n": "<5"}
    q1, med, q3 = statistics.quantiles(values, n=4, method="inclusive")
    return {"n": part(len(values), total), "median": round(med, 1),
            "iqr": [round(q1, 1), round(q3, 1)]}


def months(rows, key):
    d = [r[key] for r in rows if isinstance(r[key], datetime)]
    lo, hi = min(d).strftime("%Y-%m"), max(d).strftime("%Y-%m")
    return lo if lo == hi else f"{lo} to {hi}"


def number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def registry():
    title, header, rows = load(REGISTRY)
    ift = [r for r in rows if r["CaseType"] == "IFT"]
    scene = [r for r in rows if r["CaseType"] == "Scene"]
    rta = [r for r in rows if r["Emergency_Sub_Type"] == "RTA"]
    trauma = [r for r in rows if r["Emergency_Type"] == "Trauma"]
    ids = {"TAEI_ID", "RequestId", "CaseId", "VehicleCode", "PatientCode"}
    bare = {tuple(v for k, v in r.items() if k not in ids) for r in rows}

    def bad(key, lo, hi):
        return small(sum(number(r[key]) is not None and not lo <= r[key] <= hi
                         for r in rows))

    return {
        "sheet": title, "case_rows": len(rows), "columns": len(header),
        "date_range": months(rows, "DataTimeOfTriage"),
        "rta_rows": len(rta),
        "rta_ift_rows": sum(r["CaseType"] == "IFT" for r in rta),
        "rta_scene_rows": sum(r["CaseType"] == "Scene" for r in rta),
        "all_ift_rows": len(ift), "all_scene_rows": len(scene),
        "distinct_destination_codes": len({r["DestinationHospitalCode"] for r in rows}),
        "referral_reason_ift": counts(ift, "ReasonForReferral"),
        "referral_reason_scene": counts(scene, "ReasonForReferral"),
        "time_intervals": "None computable: one timestamp per row (triage).",
        "quality": {
            "duplicate_rows_ignoring_ids": small(len(rows) - len(bare)),
            "scene_rows_with_source_hospital_code":
                sum(bool(r["SourceHospitalCode"]) for r in scene),
            "scene_rows_with_referral_reason":
                sum(bool(r["ReasonForReferral"]) for r in scene),
            "trauma_rows": len(trauma),
            "trauma_rows_with_cardiac_referral_reason":
                sum(str(r["ReasonForReferral"]).startswith("Cardi") for r in trauma),
            "respiratory_rate_outside_1_to_80": bad("RR", 1, 80),
            "systolic_bp_outside_30_to_300": bad("BP_SBP", 30, 300),
            "diastolic_bp_outside_10_to_200": bad("BP_DBP", 10, 200),
            "temperature_rows_plausible_only_as_celsius_30_to_45": small(sum(
                number(r["Temperature"]) is not None and 30 <= r["Temperature"] <= 45
                for r in rows)),
            "non_numeric_or_blank_vitals_or_age_rows": small(sum(
                any(number(r[k]) is None for k in
                    ("Age", "Temperature", "BP_SBP", "BP_DBP", "RR", "SPO2", "GCS"))
                for r in rows)),
            "handling": "Flagged only. No row dropped or imputed; counts use all rows.",
        },
    }


def ambulance():
    title, header, rows = load(AMBULANCE)
    kind, reason = "Emergency / IFT", "Reason for IFT Referral"
    groups = {"scene_emergency": [r for r in rows if r[kind] == "EMERGENCY"],
              "inter_facility_transfer": [r for r in rows if r[kind] == "IFT"]}
    ift = groups["inter_facility_transfer"]

    def stats(data, total):
        out = {}
        for name, pair in INTERVALS.items():
            v = [m for r in data if (m := minutes(r, pair)) is not None]
            out[name] = spread(v, total)
        return out

    seen, runs = set(), []
    for r in rows:
        k = tuple(r[t] for t in TIMES)
        if k not in seen:
            seen.add(k)
            runs.append(r)
    shift = []
    for name, data in groups.items():
        once = [r for r in runs if r in data]
        a, b = stats(data, len(data)), stats(once, len(once))
        shift += [abs(a[i]["median"] - b[i]["median"]) for i in INTERVALS]

    # Adjacent recorded timestamps must not run backwards.
    backwards = 0
    for r in rows:
        t = [r[k] for k in TIMES if isinstance(r[k], datetime)]
        backwards += any(b < a for a, b in zip(t, t[1:]))

    def supplied_differs(r):
        v = r["Response Time"]
        d = timedelta(hours=v.hour, minutes=v.minute, seconds=v.second)
        return abs(d.total_seconds() / 60 - minutes(r, (ASSIGN, SCENE))) > 0.04

    facility = sum(r[reason] == "NON AVAILABILITY OF FACILITY" for r in ift)
    specialist = sum(r[reason] == "NON AVAILABILITY OF SPECIALIST" for r in ift)
    response = [minutes(r, (ASSIGN, SCENE)) for r in rows]
    return {
        "sheet": title, "case_rows": len(rows), "columns": len(header),
        "date_range": months(rows, CALL),
        "ift_rows": len(ift), "emergency_rows": len(groups["scene_emergency"]),
        "ift_facility_unavailable": part(facility, len(ift)),
        "ift_specialist_unavailable": part(specialist, len(ift)),
        "ift_facility_or_specialist_unavailable": facility + specialist,
        "vehicle_type_counts": counts(rows, "Vehicle Type"),
        "response_time_minutes_median": round(statistics.median(response), 2),
        "response_time_definition":
            "Case assigned to scene arrival, all 50 rows. Excludes call-to-assignment.",
        "interval_minutes": {g: stats(d, len(d)) for g, d in groups.items()},
        "quality": {
            "rows_with_backwards_timestamps": small(backwards),
            "scene_rows_without_hospital_time":
                small(sum(r[HOSP] is None for r in groups["scene_emergency"])),
            "ift_rows_without_hospital_time": small(sum(r[HOSP] is None for r in ift)),
            "exact_duplicate_rows": small(len(rows) - len({tuple(r.values()) for r in rows})),
            "extra_rows_repeating_another_rows_timestamps": small(len(rows) - len(runs)),
            "largest_median_shift_if_repeats_removed_minutes": round(max(shift), 1),
            "rows_where_supplied_response_time_differs_from_timestamps":
                small(sum(map(supplied_differs, rows))),
            "zero_hospital_odometer_only_where_no_hospital_time":
                all((r["Hospital (ODO)"] == 0) == (r[HOSP] is None) for r in rows),
            "handling": "No row dropped or imputed. Blank hospital times are excluded from "
                        "hospital intervals only. Zero hospital odometer is treated as missing.",
        },
    }


def main():
    if not (REGISTRY.exists() and AMBULANCE.exists()):
        print("Private workbooks not found in private_inputs/; nothing to profile.")
        return 0
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("openpyxl is required: pip install openpyxl", file=sys.stderr)
        return 1
    result = {"trauma_registry": registry(), "ambulance": ambulance()}
    if "--check" in sys.argv[1:]:
        saved = json.loads(PROFILE.read_text(encoding="utf-8"))
        wrong = [f"{s}.{k}" for s, block in result.items() for k in block
                 if saved.get(s, {}).get(k) != block[k]]
        print("MISMATCH: " + ", ".join(wrong) if wrong else "All computed values match.")
        return int(bool(wrong))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
