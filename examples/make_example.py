"""Write the sample coverage file used in the README.

Every patient is a different case: a clean timeline, a gap, an overlap, a
switch that leaves a hole, an open span, and a date of service outside
coverage. Dates are built from today so the open spans stay sensible.

    python3 examples/make_example.py
"""

from __future__ import annotations

import csv
import datetime as dt
import pathlib

HERE = pathlib.Path(__file__).resolve().parent

# patient_id, payer, product, member_id, start offset (days ago), end offset (days ago or ""), dos offset
ROWS = [
    # clean: one span, closed
    ("PT-1001", "Aetna", "PPO", "AET88213", 400, 30, ""),
    # a clean handoff with no hole: Aetna ends, Cigna starts the next day
    ("PT-1002", "Aetna", "PPO", "AET88344", 500, 200, ""),
    ("PT-1002", "Cigna", "Open Access", "CIG55210", 199, 20, ""),
    # a gap between two spans
    ("PT-1003", "UnitedHealthcare", "Choice", "UHC77310", 420, 300, ""),
    ("PT-1003", "UnitedHealthcare", "Choice Plus", "UHC77311", 280, 60, ""),
    # two payers covering the same months
    ("PT-1004", "Blue Shield", "PPO", "BS44120", 380, 120, ""),
    ("PT-1004", "Medicaid", "Managed", "MCD99101", 200, 40, ""),
    # an open span, still active
    ("PT-1005", "Medicaid", "Managed", "MCD99122", 150, "", ""),
    # a date of service inside the gap
    ("PT-1006", "Cigna", "Open Access", "CIG55301", 450, 330, ""),
    ("PT-1006", "Cigna", "Open Access", "CIG55302", 300, 90, ""),
    # a date of service after coverage ended
    ("PT-1007", "Aetna", "HMO", "AET88401", 600, 240, ""),
    # an end date before the start date
    ("PT-1008", "Blue Shield", "HMO", "BS44210", 90, 200, ""),
    # two identical rows
    ("PT-1009", "UnitedHealthcare", "Choice", "UHC77402", 300, 100, ""),
    ("PT-1009", "UnitedHealthcare", "Choice", "UHC77402", 300, 100, ""),
]


def main() -> None:
    today = dt.date.today()
    path = HERE / "coverage.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["patient_id", "payer", "product", "member_id", "start_date", "end_date", "dos"])
        for patient_id, payer, product, member_id, start_ago, end_ago, dos_ago in ROWS:
            start = today - dt.timedelta(days=start_ago)
            end = (today - dt.timedelta(days=end_ago)).isoformat() if end_ago != "" else ""
            dos = ""
            if patient_id == "PT-1006":
                dos = (start + dt.timedelta(days=250)).isoformat()
            elif patient_id == "PT-1007":
                dos = (today - dt.timedelta(days=200)).isoformat()
            writer.writerow([patient_id, payer, product, member_id, start.isoformat(), end, dos])
    print(f"wrote {path} ({len(ROWS)} coverage rows on {len({row[0] for row in ROWS})} patients)")


if __name__ == "__main__":
    main()
