"""Produce aggregate learning outcomes from a tutor pilot CSV."""

import argparse
import csv
import json
from pathlib import Path

ARMS = ("adaptive", "fixed")
FIELDS = {"arm", "stage", "pre_correct", "practice_attempts", "practice_correct", "post_correct"}


def summarize(stream):
    reader = csv.DictReader(stream)
    if reader.fieldnames is None or len(reader.fieldnames) != len(FIELDS) or set(reader.fieldnames) != FIELDS:
        raise ValueError("Expected the six columns from the tutor pilot export.")

    groups = {
        arm: {"assigned": 0, "pre_submitted": 0, "pre_passes": 0, "completed": 0, "final_passes": 0}
        for arm in ARMS
    }
    for row in reader:
        if None in row or None in row.values() or row["arm"] not in groups:
            raise ValueError(f"Invalid group or column count at CSV line {reader.line_num}.")
        stage, pre, post = row["stage"], row["pre_correct"], row["post_correct"]
        if (
            stage not in {"pre", "practice", "post", "done"}
            or pre not in {"", "0", "1"}
            or post not in {"", "0", "1"}
            or (pre == "") != (stage == "pre")
            or (post != "") != (stage == "done")
        ):
            raise ValueError(f"Invalid stage or assessment scores at CSV line {reader.line_num}.")
        group = groups[row["arm"]]
        group["assigned"] += 1
        group["pre_submitted"] += pre != ""
        group["pre_passes"] += pre == "1"
        group["completed"] += post != ""
        group["final_passes"] += post == "1"

    def percent(numerator, denominator):
        return round(100 * numerator / denominator, 2) if denominator else None

    for group in groups.values():
        group["missing_final"] = group["assigned"] - group["completed"]
        group["pre_pass_percent"] = percent(group["pre_passes"], group["pre_submitted"])
        group["final_pass_percent_completed"] = percent(group["final_passes"], group["completed"])
        group["final_pass_percent_assigned"] = percent(group["final_passes"], group["assigned"])

    adaptive, fixed = (groups[arm] for arm in ARMS)
    difference = None
    if adaptive["completed"] and fixed["completed"]:
        difference = round(100 * (
            adaptive["final_passes"] / adaptive["completed"]
            - fixed["final_passes"] / fixed["completed"]
        ), 2)
    return {
        "groups": groups,
        "adaptive_minus_fixed_final_pass_percentage_points": difference,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    args = parser.parse_args()
    try:
        with args.csv_file.open(encoding="utf-8-sig", newline="") as stream:
            report = summarize(stream)
    except (OSError, UnicodeError, ValueError, csv.Error) as error:
        parser.exit(2, f"Pilot summary unavailable: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
