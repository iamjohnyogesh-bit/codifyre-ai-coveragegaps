import contextlib
import io
import json
import os
import tempfile
import unittest

from coveragegaps.cli import main

COVERAGE = """patient_id,payer,start_date,end_date
A,Aetna,2026-01-01,2026-03-31
B,Aetna,2026-01-01,2026-01-31
B,Cigna,2026-02-10,2026-03-31
C,Blue,2026-05-01,2026-04-01
"""

CLEAN = """patient_id,payer,start_date,end_date
A,Aetna,2026-01-01,2026-03-31
"""


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "coverage.csv")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(COVERAGE)
        self.clean_path = os.path.join(self.tmp, "clean.csv")
        with open(self.clean_path, "w", encoding="utf-8") as handle:
            handle.write(CLEAN)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_text_output(self):
        code, out, _ = self.run_cli(self.path, "--as-of", "2026-12-28")
        self.assertEqual(code, 1)
        self.assertIn("3 patients", out)

    def test_json_output(self):
        code, out, _ = self.run_cli(self.path, "--as-of", "2026-12-28", "--format", "json", "--fail-on", "never")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["totals"]["patients"], 3)

    def test_csv_output(self):
        code, out, _ = self.run_cli(self.path, "--as-of", "2026-12-28", "--format", "csv", "--fail-on", "never")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("patient_id,status,severity"))

    def test_html_written(self):
        target = os.path.join(self.tmp, "report.html")
        code, _, err = self.run_cli(self.path, "--as-of", "2026-12-28", "--html", target, "--fail-on", "never")
        self.assertEqual(code, 0)
        self.assertIn("Codifyre AI", open(target, encoding="utf-8").read())
        self.assertIn("wrote", err)

    def test_quiet_writes_html_only(self):
        target = os.path.join(self.tmp, "quiet.html")
        code, out, _ = self.run_cli(self.path, "--as-of", "2026-12-28", "--html", target, "--quiet",
                                    "--fail-on", "never")
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertTrue(os.path.exists(target))

    def test_fail_on_error_is_default(self):
        code, _, err = self.run_cli(self.path, "--as-of", "2026-12-28")
        self.assertEqual(code, 1)
        self.assertIn("with errors", err)

    def test_fail_on_never(self):
        self.assertEqual(self.run_cli(self.path, "--as-of", "2026-12-28", "--fail-on", "never")[0], 0)

    def test_clean_file_exits_zero(self):
        code, out, _ = self.run_cli(self.clean_path, "--as-of", "2026-12-28")
        self.assertEqual(code, 0)
        self.assertIn("coverage timelines agree", out)

    def test_fail_on_warning(self):
        warn_path = os.path.join(self.tmp, "warn.csv")
        with open(warn_path, "w", encoding="utf-8") as handle:
            handle.write("patient_id,payer,start_date,end_date\nA,Aetna,2026-01-01,2026-02-01\n"
                         "A,Aetna,2026-01-01,2026-02-01\n")
        code, _, err = self.run_cli(warn_path, "--as-of", "2026-12-28", "--fail-on", "warning")
        self.assertEqual(code, 1)
        self.assertIn("with errors", err)

    def test_missing_file_exits_two(self):
        code, _, err = self.run_cli(os.path.join(self.tmp, "nope.csv"))
        self.assertEqual(code, 2)
        self.assertIn("coveragegaps:", err)

    def test_missing_columns_exits_two(self):
        thin = os.path.join(self.tmp, "thin.csv")
        with open(thin, "w", encoding="utf-8") as handle:
            handle.write("patient_id,payer\nA,Aetna\n")
        code, _, err = self.run_cli(thin)
        self.assertEqual(code, 2)
        self.assertIn("start_date", err)

    def test_bad_as_of_exits_two(self):
        with self.assertRaises(SystemExit) as caught:
            main([self.path, "--as-of", "yesterday"])
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
