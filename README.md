# coveragegaps

**Where the coverage timeline has a hole, and whether the visit fell in it.**

A coverage file goes in: patient, payer, start, end, and optionally the date of service. Out comes each patient's timeline with the gaps and overlaps named to the day, and a flag on any service that landed outside coverage. Terminal, JSON, CSV, or a dashboard with the timelines drawn.

Built by **Codifyre AI**. Python 3.9+, standard library only.

---

## Why

A patient switches payers and one day falls between the two spans. A patient is on two plans for three months and nobody notices until both payers deny as secondary. A visit sits twenty days after coverage ended. None of that is visible in a list of rows; it only exists as a shape on a timeline, and the shape is arithmetic: inclusive date spans, merged, with the holes and the double-covered days pulled out.

## Quickstart

```bash
git clone https://github.com/iamjohnyogesh-bit/codifyre-ai-coveragegaps.git
cd codifyre-ai-coveragegaps

python3 examples/make_example.py
python3 -m coveragegaps examples/coverage.csv
```

```
coveragegaps 1.0.0  as of 2026-12-28
9 patients: 3 clean, 2 with gaps, 2 with overlaps, 2 with an uncovered service
7 errors, 1 warnings
verdict: fix the errors first

PT-1006  2025-10-04 to 2026-09-29  service uncovered
  error   uncovered days between two spans: no coverage 2026-02-02 to 2026-03-02 (29 days)
  error   the date of service is not covered: service on 2026-11-08 falls outside every coverage span

PT-1003  2025-11-03 to 2026-10-29  gap
  error   uncovered days between two spans: no coverage 2026-03-04 to 2026-03-22 (19 days)

PT-1009  2026-03-03 to 2026-09-19  overlap
  warning the same span twice: UnitedHealthcare 2026-03-03 to 2026-09-19 appears more than once
  error   two spans covering the same days: 2026-03-03 to 2026-09-19 covered by UnitedHealthcare Choice

PT-1004  2025-12-13 to 2026-11-18  overlap
  error   two spans covering the same days: 2026-06-11 to 2026-08-30 covered by Blue Shield PPO and Medicaid Managed

PT-1007  2025-05-07 to 2026-05-02  service uncovered
  error   the date of service is not covered: service on 2026-06-11 falls outside every coverage span

PT-1008  - to -  bad data
  error   coverage ends before it starts: Blue Shield ends 2026-06-11 before it starts 2026-09-29

PT-1005  2026-07-31 to 2026-12-28  clean
```

Dashboard, one self-contained file, light by default with a dark toggle. Each patient gets a timeline bar: green covered, red gap, yellow overlap.

```bash
python3 -m coveragegaps examples/coverage.csv --html report.html
```

## The coverage file

| column | required | meaning |
| --- | --- | --- |
| `patient_id` | yes | groups rows into one timeline |
| `payer` | yes | the plan name, used in the messages |
| `start_date` | yes | first covered day, inclusive |
| `end_date` | no | last covered day, inclusive; blank means open |
| `product` | no | plan product, shown with the payer |
| `member_id` | no | carried through to the JSON |
| `dos` | no | a date of service to test against the timeline |

An open span runs to the `--as-of` date, which defaults to today, so a patient who is covered now is not reported as having a gap after their last row.

## What is checked

| rule | severity | what it means |
| --- | --- | --- |
| `gap` | error | uncovered days between two of the patient's own spans |
| `overlap` | error | days covered by more than one span, with both payers named |
| `dos_uncovered` | error | the date of service falls outside every span |
| `bad_span` | error | the end date is before the start date |
| `bad_date` | error | a date that will not parse |
| `duplicate_span` | warning | the same payer and dates appear more than once |
| `dos_overlap` | warning | the date of service is inside more than one span |
| `open_span` | info | no end date, treated as open through the as-of date |

Gaps and overlaps are only counted between a patient's own spans, never before the first row or after the last, because a missing earlier record is not evidence of no coverage.

## Options

```
coveragegaps COVERAGE.csv
  --as-of YYYY-MM-DD     where open spans run to (default: today)
  --format text|json|csv
  --html PATH            also write the dashboard
  --fail-on error|warning|never   exit 1 at this level (default: error)
  --quiet                no stdout (pair with --html)
  --version
```

Exit codes: `0` fine, `1` findings at the level asked for, `2` bad input.

Before an eligibility run, so a hole never becomes a denial:

```bash
python3 -m coveragegaps coverage.csv --as-of 2026-12-28 --fail-on error --quiet --html gaps.html
```

## What it does not do

This reads the dates in your file and nothing else. It does not query a payer, does not know which plan is primary, does not check benefits, and cannot tell a real gap from a row somebody forgot to load. A clean timeline means the rows you have agree with each other; eligibility itself still needs the payer's answer.

## Layout

```
coveragegaps/
  intervals.py  inclusive date spans: merge, gaps, overlaps, membership
  analyze.py    coverage rows in, per-patient timelines and findings out
  render.py     text, JSON, CSV, single-file HTML dashboard with timeline bars
  cli.py        the command line
tests/          92 tests
examples/       make_example.py writes a file with one of each case
```

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

92 tests: the span maths including leap February and one-day holes, merge and adjacency, gap and overlap detection, open spans, date-of-service checks, the duplicate rule, ragged CSV rows, all three renderers, the timeline segments, HTML escaping, and the CLI including each exit code.

## License

MIT, Copyright (c) 2026 Yogesh Ramasubbu.
