import datetime as dt
import unittest

from coveragegaps.intervals import (
    Span,
    covering,
    gaps,
    in_any,
    merge,
    overlaps,
    total_days,
)

D = dt.date


class SpanTests(unittest.TestCase):
    def test_single_day_span(self):
        self.assertEqual(Span(D(2026, 1, 1), D(2026, 1, 1)).days, 1)

    def test_month_length(self):
        self.assertEqual(Span(D(2026, 1, 1), D(2026, 1, 31)).days, 31)

    def test_leap_february(self):
        self.assertEqual(Span(D(2024, 2, 1), D(2024, 2, 29)).days, 29)

    def test_end_before_start_rejected(self):
        with self.assertRaises(ValueError):
            Span(D(2026, 2, 1), D(2026, 1, 1))

    def test_contains_both_ends(self):
        span = Span(D(2026, 1, 1), D(2026, 1, 31))
        self.assertTrue(span.contains(D(2026, 1, 1)))
        self.assertTrue(span.contains(D(2026, 1, 31)))
        self.assertFalse(span.contains(D(2025, 12, 31)))

    def test_overlaps(self):
        a = Span(D(2026, 1, 1), D(2026, 1, 31))
        b = Span(D(2026, 1, 31), D(2026, 2, 10))
        self.assertTrue(a.overlaps(b))

    def test_touching_days_do_not_overlap(self):
        a = Span(D(2026, 1, 1), D(2026, 1, 31))
        b = Span(D(2026, 2, 1), D(2026, 2, 28))
        self.assertFalse(a.overlaps(b))

    def test_intersection(self):
        a = Span(D(2026, 1, 1), D(2026, 1, 31))
        b = Span(D(2026, 1, 15), D(2026, 2, 5))
        self.assertEqual(a.intersection(b), Span(D(2026, 1, 15), D(2026, 1, 31)))

    def test_no_intersection(self):
        self.assertIsNone(Span(D(2026, 1, 1), D(2026, 1, 5)).intersection(Span(D(2026, 2, 1), D(2026, 2, 5))))

    def test_str(self):
        self.assertEqual(str(Span(D(2026, 1, 1), D(2026, 1, 31))), "2026-01-01..2026-01-31")


class MergeTests(unittest.TestCase):
    def test_merges_overlapping(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 20)), Span(D(2026, 1, 10), D(2026, 1, 31))]
        self.assertEqual(merge(spans), [Span(D(2026, 1, 1), D(2026, 1, 31))])

    def test_merges_adjacent(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 31)), Span(D(2026, 2, 1), D(2026, 2, 28))]
        self.assertEqual(merge(spans), [Span(D(2026, 1, 1), D(2026, 2, 28))])

    def test_keeps_a_one_day_hole(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 30)), Span(D(2026, 2, 1), D(2026, 2, 28))]
        self.assertEqual(len(merge(spans)), 2)

    def test_sorts_input(self):
        spans = [Span(D(2026, 3, 1), D(2026, 3, 31)), Span(D(2026, 1, 1), D(2026, 1, 31))]
        self.assertEqual(merge(spans)[0].start, D(2026, 1, 1))

    def test_empty(self):
        self.assertEqual(merge([]), [])


class GapTests(unittest.TestCase):
    def test_single_gap(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 31)), Span(D(2026, 2, 10), D(2026, 2, 28))]
        self.assertEqual(gaps(spans), [Span(D(2026, 2, 1), D(2026, 2, 9))])

    def test_no_gap_when_adjacent(self):
        self.assertEqual(gaps([Span(D(2026, 1, 1), D(2026, 1, 31)), Span(D(2026, 2, 1), D(2026, 2, 5))]), [])

    def test_two_gaps(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 10)), Span(D(2026, 2, 1), D(2026, 2, 10)),
                 Span(D(2026, 3, 1), D(2026, 3, 10))]
        self.assertEqual(len(gaps(spans)), 2)

    def test_no_gap_outside_the_spans(self):
        self.assertEqual(gaps([Span(D(2026, 1, 1), D(2026, 1, 10))]), [])

    def test_gap_ignores_unmerged_overlap(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 20)), Span(D(2026, 1, 10), D(2026, 1, 31))]
        self.assertEqual(gaps(spans), [])


class OverlapTests(unittest.TestCase):
    def test_finds_the_shared_days(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 31)), Span(D(2026, 1, 15), D(2026, 2, 10))]
        self.assertEqual(overlaps(spans), [Span(D(2026, 1, 15), D(2026, 1, 31))])

    def test_no_overlap_when_adjacent(self):
        self.assertEqual(overlaps([Span(D(2026, 1, 1), D(2026, 1, 31)), Span(D(2026, 2, 1), D(2026, 2, 5))]), [])

    def test_three_way_overlap_merges(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 31)), Span(D(2026, 1, 10), D(2026, 1, 20)),
                 Span(D(2026, 1, 15), D(2026, 1, 25))]
        self.assertEqual(overlaps(spans), [Span(D(2026, 1, 10), D(2026, 1, 25))])

    def test_duplicate_span_is_an_overlap(self):
        span = Span(D(2026, 1, 1), D(2026, 1, 31))
        self.assertEqual(overlaps([span, span]), [span])


class CoverageTests(unittest.TestCase):
    def test_total_days_counts_once(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 31)), Span(D(2026, 1, 15), D(2026, 2, 10))]
        self.assertEqual(total_days(spans), 41)

    def test_covering(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 31), "Aetna"), Span(D(2026, 1, 20), D(2026, 2, 10), "Cigna")]
        self.assertEqual([span.label for span in covering(spans, D(2026, 1, 25))], ["Aetna", "Cigna"])

    def test_in_any(self):
        spans = [Span(D(2026, 1, 1), D(2026, 1, 31))]
        self.assertTrue(in_any(spans, D(2026, 1, 15)))
        self.assertFalse(in_any(spans, D(2026, 2, 15)))

    def test_in_any_empty(self):
        self.assertFalse(in_any([], D(2026, 1, 15)))


if __name__ == "__main__":
    unittest.main()
