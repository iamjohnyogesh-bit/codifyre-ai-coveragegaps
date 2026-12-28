import datetime as dt
import json
import unittest

from coveragegaps.analyze import build_report
from coveragegaps.render import build_html, days_text, render_csv, render_json, render_text, segments

AS_OF = dt.date(2026, 12, 28)


def report():
    return build_report([
        {"patient_id": "A", "payer": "Aetna", "start_date": "2026-01-01", "end_date": "2026-03-31"},
        {"patient_id": "B", "payer": "Aetna", "start_date": "2026-01-01", "end_date": "2026-01-31"},
        {"patient_id": "B", "payer": "Cigna", "start_date": "2026-02-10", "end_date": "2026-03-31"},
        {"patient_id": "C", "payer": "Blue", "start_date": "2026-05-01", "end_date": "2026-04-01"},
    ], as_of=AS_OF)


class TextTests(unittest.TestCase):
    def test_header(self):
        text = render_text(report())
        self.assertIn("coveragegaps 1.0.0  as of 2026-12-28", text)
        self.assertIn("3 patients", text)

    def test_summary_counts_gaps_and_overlaps(self):
        text = render_text(report())
        self.assertIn("1 with gaps", text)

    def test_findings_are_readable(self):
        text = render_text(report())
        self.assertIn("no coverage 2026-02-01 to 2026-02-09 (9 days)", text)

    def test_clean_verdict(self):
        clean = build_report([{"patient_id": "A", "payer": "Aetna", "start_date": "2026-01-01",
                               "end_date": "2026-03-31"}], as_of=AS_OF)
        self.assertIn("coverage timelines agree", render_text(clean))

    def test_days_text(self):
        self.assertEqual(days_text(1), "1 day")
        self.assertEqual(days_text(9), "9 days")


class JsonTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(render_json(report()))

    def test_totals(self):
        self.assertEqual(self.payload["tool"], "coveragegaps")
        self.assertEqual(self.payload["totals"]["patients"], 3)
        self.assertFalse(self.payload["totals"]["ready"])

    def test_patient_shape(self):
        patient = [p for p in self.payload["patients"] if p["patient_id"] == "B"][0]
        self.assertEqual(patient["gap_days"], 9)
        self.assertEqual(patient["gaps"][0]["start"], "2026-02-01")
        self.assertEqual(len(patient["spans"]), 2)

    def test_by_rule(self):
        rules = {item["rule"] for item in self.payload["by_rule"]}
        self.assertIn("gap", rules)


class CsvTests(unittest.TestCase):
    def test_header_and_rows(self):
        lines = render_csv(report()).strip().splitlines()
        self.assertTrue(lines[0].startswith("patient_id,status,severity"))
        self.assertGreater(len(lines), 2)

    def test_gap_span_rows_carry_dates(self):
        text = render_csv(report())
        row = [line for line in text.splitlines() if "gap_span" in line][0]
        self.assertIn("2026-02-01,2026-02-09", row)


class SegmentTests(unittest.TestCase):
    def test_segments_cover_gap_and_covered(self):
        patient = [p for p in report().patients if p.patient_id == "B"][0]
        kinds = [kind for _, _, kind in segments(patient)]
        self.assertEqual(kinds, ["covered", "gap", "covered"])

    def test_overlap_segment(self):
        report_ = build_report([
            {"patient_id": "A", "payer": "Aetna", "start_date": "2026-01-01", "end_date": "2026-03-31"},
            {"patient_id": "A", "payer": "Medicaid", "start_date": "2026-03-01", "end_date": "2026-04-30"},
        ], as_of=AS_OF)
        kinds = [kind for _, _, kind in segments(report_.patients[0])]
        self.assertIn("overlap", kinds)

    def test_no_spans(self):
        empty = build_report([{"patient_id": "Z", "payer": "Aetna", "start_date": "nope"}], as_of=AS_OF)
        self.assertEqual(segments(empty.patients[0]), [])


class HtmlTests(unittest.TestCase):
    def test_self_contained_and_light_first(self):
        page = build_html(report(), source="coverage.csv", generated_at=dt.datetime(2026, 12, 28, 21, 0))
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("Codifyre AI", page)
        self.assertIn("theme-toggle", page)
        self.assertIn("codifyre-coveragegaps-theme", page)
        self.assertNotIn('<body class="dark"', page)

    def test_cards_and_panels(self):
        page = build_html(report())
        self.assertIn("Gap days", page)
        self.assertIn("Timelines", page)
        self.assertIn("Findings by rule", page)

    def test_timeline_blocks(self):
        page = build_html(report())
        self.assertIn('class="timeline"', page)
        self.assertIn('class="gap"', page)

    def test_escapes_data(self):
        rows = [{"patient_id": "<script>x</script>", "payer": "A & B", "start_date": "2026-01-01",
                 "end_date": "2026-02-01"}]
        page = build_html(build_report(rows, as_of=AS_OF))
        self.assertNotIn("<script>x</script>", page)
        self.assertIn("&lt;script&gt;x&lt;/script&gt;", page)
        self.assertIn("A &amp; B", page)

    def test_only_external_assets_are_fonts(self):
        page = build_html(report())
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("https://"), 3)


if __name__ == "__main__":
    unittest.main()
