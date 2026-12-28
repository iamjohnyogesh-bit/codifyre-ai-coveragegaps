"""Read a coverage file and work out each patient's timeline."""

from __future__ import annotations

import csv
import datetime as dt
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .intervals import Span, covering, gaps as span_gaps, merge, overlaps as span_overlaps, total_days

REQUIRED_COLUMNS = ("patient_id", "payer", "start_date")
KNOWN_COLUMNS = ("patient_id", "payer", "product", "member_id", "start_date", "end_date", "dos")

ERROR = "error"
WARNING = "warning"
INFO = "info"
SEVERITIES = (ERROR, WARNING, INFO)

DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%m-%d-%Y")

RULE_LABEL = {
    "bad_date": "a date that will not parse",
    "bad_span": "coverage ends before it starts",
    "gap": "uncovered days between two spans",
    "overlap": "two spans covering the same days",
    "duplicate_span": "the same span twice",
    "open_span": "no end date",
    "dos_uncovered": "the date of service is not covered",
    "dos_overlap": "the date of service is covered twice",
}


class CoverageError(ValueError):
    """Raised when the coverage file cannot be read."""


def parse_date(value: str) -> dt.date:
    text = (value or "").strip()
    if not text:
        raise ValueError("empty date")
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date {text!r}")


@dataclass(frozen=True)
class Finding:
    severity: str
    rule: str
    message: str

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"unknown severity {self.severity!r}")

    @property
    def label(self) -> str:
        return RULE_LABEL.get(self.rule, self.rule)


@dataclass
class Record:
    patient_id: str
    payer: str
    product: str
    member_id: str
    start: dt.date
    end: Optional[dt.date]
    dos: Optional[dt.date]
    row_number: int

    def span(self, as_of: dt.date) -> Span:
        return Span(self.start, self.end or as_of, f"{self.payer}{' ' + self.product if self.product else ''}")

    @property
    def open(self) -> bool:
        return self.end is None


@dataclass
class Patient:
    patient_id: str
    records: List[Record] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    spans: List[Span] = field(default_factory=list)
    gaps: List[Span] = field(default_factory=list)
    overlaps: List[Span] = field(default_factory=list)

    @property
    def errors(self) -> List[Finding]:
        return [item for item in self.findings if item.severity == ERROR]

    @property
    def warnings(self) -> List[Finding]:
        return [item for item in self.findings if item.severity == WARNING]

    @property
    def clean(self) -> bool:
        return not self.errors

    @property
    def first_day(self) -> Optional[dt.date]:
        return min((span.start for span in self.spans), default=None)

    @property
    def last_day(self) -> Optional[dt.date]:
        return max((span.end for span in self.spans), default=None)

    @property
    def covered_days(self) -> int:
        return total_days(self.spans)

    @property
    def gap_days(self) -> int:
        return sum(span.days for span in self.gaps)

    @property
    def overlap_days(self) -> int:
        return sum(span.days for span in self.overlaps)

    def status(self) -> str:
        if any(item.rule == "dos_uncovered" for item in self.findings):
            return "service uncovered"
        if any(item.rule == "bad_span" or item.rule == "bad_date" for item in self.findings):
            return "bad data"
        if self.gaps:
            return "gap"
        if self.overlaps:
            return "overlap"
        return "clean"


@dataclass
class Report:
    patients: List[Patient] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)
    as_of: dt.date = field(default_factory=dt.date.today)

    def counts(self) -> Dict[str, int]:
        counts = Counter()
        for patient in self.patients:
            for finding in patient.findings:
                counts[finding.severity] += 1
        return dict(counts)

    def by_rule(self) -> List[Tuple[str, str, int]]:
        counts: Counter = Counter()
        severity: Dict[str, str] = {}
        for patient in self.patients:
            for finding in patient.findings:
                counts[finding.rule] += 1
                severity[finding.rule] = finding.severity
        return sorted(
            ((rule, severity[rule], count) for rule, count in counts.items()),
            key=lambda row: (-row[2], row[0]),
        )

    def status_counts(self) -> Dict[str, int]:
        counts = Counter(patient.status() for patient in self.patients)
        return dict(counts)

    def with_findings(self, severity: str) -> List[Patient]:
        return [p for p in self.patients if any(f.severity == severity for f in p.findings)]

    def clean_patients(self) -> List[Patient]:
        return [p for p in self.patients if p.clean]

    def ready(self) -> bool:
        return not self.with_findings(ERROR)

    def sorted_patients(self) -> List[Patient]:
        return sorted(
            self.patients,
            key=lambda p: (
                0 if p.errors else (1 if p.warnings else 2),
                -p.gap_days,
                -p.overlap_days,
                p.patient_id,
            ),
        )


def read_rows(path: str) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise CoverageError(f"{path} is empty")
        fields = [name.strip().lower() for name in reader.fieldnames]
        missing = [name for name in REQUIRED_COLUMNS if name not in fields]
        if missing:
            raise CoverageError(
                f"{path} is missing column(s): {', '.join(missing)}. "
                f"Needed at least: {', '.join(REQUIRED_COLUMNS)}. Useful: {', '.join(KNOWN_COLUMNS)}"
            )
        rows = []
        for raw in reader:
            row = {}
            for key, value in raw.items():
                if isinstance(value, list):  # more cells than headers
                    value = " ".join(part for part in value if part)
                row[(key or "").strip().lower()] = value or ""
            if not any(value.strip() for value in row.values()):
                continue
            rows.append(row)
        return rows


def _optional_date(value: str, label: str, patient_id: str, findings: List[Finding]) -> Optional[dt.date]:
    text = (value or "").strip()
    if not text:
        return None
    try:
        return parse_date(text)
    except ValueError:
        findings.append(Finding(ERROR, "bad_date", f"{label} {text!r} is not a date"))
        return None


def build_patient(patient_id: str, rows: Sequence[Dict[str, str]], as_of: dt.date) -> Patient:
    patient = Patient(patient_id=patient_id)
    seen: Counter = Counter()
    for row in rows:
        findings: List[Finding] = []
        start = _optional_date(row.get("start_date", ""), "start_date", patient_id, findings)
        end = _optional_date(row.get("end_date", ""), "end_date", patient_id, findings)
        dos = _optional_date(row.get("dos", ""), "dos", patient_id, findings)
        patient.findings.extend(findings)
        if start is None:
            patient.findings.append(Finding(ERROR, "bad_date", "row has no usable start date"))
            continue
        if end is not None and end < start:
            patient.findings.append(Finding(
                ERROR, "bad_span",
                f"{row.get('payer', '')} ends {end.isoformat()} before it starts {start.isoformat()}",
            ))
            continue
        record = Record(
            patient_id=patient_id,
            payer=(row.get("payer") or "").strip(),
            product=(row.get("product") or "").strip(),
            member_id=(row.get("member_id") or "").strip(),
            start=start,
            end=end,
            dos=dos,
            row_number=0,
        )
        key = (record.payer.casefold(), start, end)
        seen[key] += 1
        if seen[key] == 2:
            patient.findings.append(Finding(
                WARNING, "duplicate_span",
                f"{record.payer} {start.isoformat()} to {end.isoformat() if end else 'open'} appears more than once",
            ))
        if record.open:
            patient.findings.append(Finding(
                INFO, "open_span", f"{record.payer} has no end date, treated as open through {as_of.isoformat()}",
            ))
        patient.records.append(record)

    patient.spans = [record.span(as_of) for record in patient.records]
    if patient.spans:
        patient.gaps = span_gaps(patient.spans)
        patient.overlaps = span_overlaps(patient.spans)
        for gap in patient.gaps:
            patient.findings.append(Finding(
                ERROR, "gap", f"no coverage {gap.start.isoformat()} to {gap.end.isoformat()} ({gap.days} days)",
            ))
        for shared in patient.overlaps:
            payers = sorted({span.label for span in patient.spans if span.overlaps(shared)})
            patient.findings.append(Finding(
                ERROR, "overlap",
                f"{shared.start.isoformat()} to {shared.end.isoformat()} covered by "
                + " and ".join(payers),
            ))
        for record in patient.records:
            if record.dos is None:
                continue
            hits = covering(patient.spans, record.dos)
            if not hits:
                patient.findings.append(Finding(
                    ERROR, "dos_uncovered",
                    f"service on {record.dos.isoformat()} falls outside every coverage span",
                ))
            elif len(hits) > 1:
                patient.findings.append(Finding(
                    WARNING, "dos_overlap",
                    f"service on {record.dos.isoformat()} is inside {len(hits)} spans: "
                    + ", ".join(span.label for span in hits),
                ))
    return patient


def build_report(rows: Sequence[Dict[str, str]], as_of: Optional[dt.date] = None) -> Report:
    as_of = as_of or dt.date.today()
    report = Report(as_of=as_of)
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        patient_id = (row.get("patient_id") or "").strip()
        if not patient_id:
            report.problems.append("a row has no patient_id")
            continue
        grouped.setdefault(patient_id, []).append(row)
    for patient_id in sorted(grouped):
        report.patients.append(build_patient(patient_id, grouped[patient_id], as_of))
    return report
