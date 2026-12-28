import datetime as dt
import os
import tempfile
import unittest

from coveragegaps.analyze import (
    ERROR,
    INFO,
    WARNING,
    CoverageError,
    Finding,
    build_patient,
    build_report,
    parse_date,
    read_rows,
)

AS_OF = dt.date(2026, 12, 28)


def row(**overrides):
    base = {"patient_id": "P1", "payer": "Aetna", "start_date": "2026-01-01", "end_date": "2026-03-31"}
    base.update(overrides)
    return base


def rules(patient):
    return [finding.rule for finding in patient.findings]


class DateTests(unittest.TestCase):
    def test_iso(self):
        self.assertEqual(parse_date("2026-12-28"), AS_OF)

    def test_us(self):
        self.assertEqual(parse_date("12/28/2026"), AS_OF)

    def test_bad(self):
        with self.assertRaises(ValueError):
            parse_date("next Tuesday")

    def test_empty(self):
        with self.assertRaises(ValueError):
            parse_date("")


class FindingTests(unittest.TestCase):
    def test_bad_severity(self):
        with self.assertRaises(ValueError):
            Finding("fatal", "gap", "x")

    def test_label(self):
        self.assertEqual(Finding(ERROR, "gap", "").label, "uncovered days between two spans")


class PatientTests(unittest.TestCase):
    def test_clean_single_span(self):
        patient = build_patient("P1", [row()], AS_OF)
        self.assertEqual(patient.status(), "clean")
        self.assertEqual(patient.covered_days, 90)
        self.assertEqual(patient.gap_days, 0)

    def test_handoff_with_no_hole(self):
        patient = build_patient("P1", [row(end_date="2026-03-31"),
                                       row(payer="Cigna", start_date="2026-04-01", end_date="2026-06-30")], AS_OF)
        self.assertEqual(patient.gaps, [])
        self.assertEqual(patient.status(), "clean")

    def test_gap_between_spans(self):
        patient = build_patient("P1", [row(end_date="2026-01-31"),
                                       row(payer="Cigna", start_date="2026-02-10", end_date="2026-03-31")], AS_OF)
        self.assertEqual(patient.gap_days, 9)
        self.assertIn("gap", rules(patient))
        self.assertEqual(patient.status(), "gap")

    def test_overlap_between_two_payers(self):
        patient = build_patient("P1", [row(end_date="2026-03-31"),
                                       row(payer="Medicaid", start_date="2026-03-01", end_date="2026-04-30")], AS_OF)
        self.assertEqual(patient.overlap_days, 31)
        self.assertIn("overlap", rules(patient))
        self.assertEqual(patient.status(), "overlap")

    def test_overlap_message_names_both_payers(self):
        patient = build_patient("P1", [row(end_date="2026-03-31"),
                                       row(payer="Medicaid", start_date="2026-03-01", end_date="2026-04-30")], AS_OF)
        message = [f.message for f in patient.findings if f.rule == "overlap"][0]
        self.assertIn("Aetna", message)
        self.assertIn("Medicaid", message)

    def test_open_span_runs_to_as_of(self):
        patient = build_patient("P1", [row(start_date="2026-12-01", end_date="")], AS_OF)
        self.assertEqual(patient.last_day, AS_OF)
        self.assertIn("open_span", rules(patient))
        self.assertEqual(patient.findings[0].severity, INFO)

    def test_end_before_start(self):
        patient = build_patient("P1", [row(start_date="2026-05-01", end_date="2026-04-01")], AS_OF)
        self.assertIn("bad_span", rules(patient))
        self.assertEqual(patient.status(), "bad data")
        self.assertEqual(patient.spans, [])

    def test_bad_date(self):
        patient = build_patient("P1", [row(start_date="someday")], AS_OF)
        self.assertIn("bad_date", rules(patient))

    def test_missing_start_date(self):
        patient = build_patient("P1", [row(start_date="")], AS_OF)
        self.assertIn("bad_date", rules(patient))

    def test_bad_end_date_does_not_kill_the_span(self):
        patient = build_patient("P1", [row(end_date="oops")], AS_OF)
        self.assertIn("bad_date", rules(patient))
        self.assertEqual(len(patient.spans), 1)

    def test_duplicate_span_is_a_warning(self):
        patient = build_patient("P1", [row(), row()], AS_OF)
        self.assertIn("duplicate_span", rules(patient))
        severities = {f.rule: f.severity for f in patient.findings}
        self.assertEqual(severities["duplicate_span"], WARNING)

    def test_dos_outside_every_span(self):
        patient = build_patient("P1", [row(start_date="2026-01-01", end_date="2026-03-31", dos="2026-06-01")], AS_OF)
        self.assertIn("dos_uncovered", rules(patient))
        self.assertEqual(patient.status(), "service uncovered")

    def test_dos_inside_coverage_is_quiet(self):
        patient = build_patient("P1", [row(start_date="2026-01-01", end_date="2026-03-31", dos="2026-02-01")], AS_OF)
        self.assertNotIn("dos_uncovered", rules(patient))

    def test_dos_inside_two_spans_is_a_warning(self):
        patient = build_patient("P1", [
            row(end_date="2026-03-31", dos="2026-03-15"),
            row(payer="Medicaid", start_date="2026-03-01", end_date="2026-04-30"),
        ], AS_OF)
        self.assertIn("dos_overlap", rules(patient))
        severities = {f.rule: f.severity for f in patient.findings}
        self.assertEqual(severities["dos_overlap"], WARNING)

    def test_patient_with_no_usable_rows(self):
        patient = build_patient("P1", [row(start_date="x")], AS_OF)
        self.assertEqual(patient.spans, [])
        self.assertEqual(patient.covered_days, 0)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.report = build_report([
            row(patient_id="A"),
            row(patient_id="B", end_date="2026-01-31"),
            row(patient_id="B", payer="Cigna", start_date="2026-02-10", end_date="2026-03-31"),
            row(patient_id="C", start_date="2026-05-01", end_date="2026-04-01"),
        ], as_of=AS_OF)

    def test_patients_are_grouped(self):
        self.assertEqual([p.patient_id for p in self.report.patients], ["A", "B", "C"])

    def test_counts(self):
        counts = self.report.counts()
        self.assertEqual(counts[ERROR], 2)  # B gap, C bad span

    def test_ready_false(self):
        self.assertFalse(self.report.ready())

    def test_clean_patients(self):
        self.assertEqual([p.patient_id for p in self.report.clean_patients()], ["A"])

    def test_sorted_puts_errors_first(self):
        self.assertNotEqual(self.report.sorted_patients()[-1].patient_id, "B")

    def test_by_rule(self):
        found = {rule: count for rule, _, count in self.report.by_rule()}
        self.assertEqual(found["gap"], 1)
        self.assertEqual(found["bad_span"], 1)

    def test_row_without_patient_id_is_reported(self):
        report = build_report([row(patient_id="")], as_of=AS_OF)
        self.assertEqual(len(report.patients), 0)
        self.assertEqual(len(report.problems), 1)

    def test_empty_file(self):
        report = build_report([], as_of=AS_OF)
        self.assertTrue(report.ready())
        self.assertEqual(report.patients, [])


class ReadRowsTests(unittest.TestCase):
    def _write(self, text):
        handle, path = tempfile.mkstemp(suffix=".csv")
        os.close(handle)
        with open(path, "w", encoding="utf-8") as stream:
            stream.write(text)
        self.addCleanup(os.unlink, path)
        return path

    def test_reads_and_normalises(self):
        rows = read_rows(self._write("Patient_ID,Payer,Start_Date\nP1,Aetna,2026-01-01\n"))
        self.assertEqual(rows[0]["start_date"], "2026-01-01")

    def test_blank_rows_skipped(self):
        self.assertEqual(len(read_rows(self._write("patient_id,payer,start_date\nP1,Aetna,2026-01-01\n,,\n"))), 1)

    def test_ragged_row_does_not_crash(self):
        rows = read_rows(self._write("patient_id,payer,start_date\nP1,Aetna,2026-01-01,extra,more\n"))
        self.assertEqual(len(rows), 1)

    def test_missing_columns(self):
        with self.assertRaises(CoverageError) as caught:
            read_rows(self._write("patient_id,payer\nP1,Aetna\n"))
        self.assertIn("start_date", str(caught.exception))

    def test_empty_file(self):
        with self.assertRaises(CoverageError):
            read_rows(self._write(""))


if __name__ == "__main__":
    unittest.main()
