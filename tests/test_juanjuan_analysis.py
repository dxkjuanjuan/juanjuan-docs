import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs") / "scripts/analysis.py"


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def analyse(self, data, *args, error=None):
        if isinstance(data, Path):
            path = data
        else:
            csv = isinstance(data, str)
            path = self.folder / ("measure.csv" if csv else "measure.json")
            path.write_text(data if csv else json.dumps(data), encoding="utf-8-sig")
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPT), str(path), "--y", "v", *args],
            capture_output=True, encoding="utf8", cwd=self.folder, timeout=30,
        )
        if error:
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(error, proc.stderr)
            self.assertEqual(proc.stdout, "")
        else:
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)

    def test_on_time_wrong_answer_changes_denominator_of_mean_only(self):
        data = "v,correct,on_time\n" + "".join(f"{n},1,1\n" for n in range(1, 9))
        data += ",,0\n99,1,0\n"
        for raw, count, rate, mean in [(data, 8, 0.8, 4.5),
                                      (data.replace("8,1,1", "8,0,1"), 7, 0.7, 4)]:
            result = self.analyse(raw, "--unit", "ms", "--trials")
            self.assertEqual(result["total"], 10)
            self.assertEqual(result["success_rate"], rate)
            self.assertEqual(result["successes"], count)
            self.assertEqual(result["n"], count)
            self.assertEqual(result["mean"], mean)
            self.assertEqual(result["rows"][-1]["v"], "99")
            self.assertEqual(result["unit"], "ms")

    def test_no_success_has_no_mean(self):
        result = self.analyse([dict(v=None, on_time=False)], "--trials")
        self.assertEqual(result["success_rate"], 0)
        self.assertIsNone(result["mean"])

    def test_threshold_before_rounding_and_no_pseudoreplication(self):
        result = self.analyse([dict(v=94.96, device="A")] * 100,
                              "--unit", "%", "--id", "device", "--threshold", "95")
        self.assertFalse(result["passed"])
        self.assertEqual(result["independent_units"], 1)
        self.assertEqual(result["n"], 100)

    def test_known_uncertainty_and_error(self):
        result = self.analyse("v\n1\n3\n", "--reference", "4", "--type-b", "2",
                              "--component", "2", "1")
        self.assertEqual(result["relative_error"], 0.5)
        self.assertEqual(result["u_a"], 1)
        self.assertAlmostEqual(result["std"], 2 ** 0.5)
        self.assertEqual(result["u_combined"], 3)
        single = self.analyse("v\n5\n")
        self.assertIsNone(single["u_a"])
        self.assertIsNone(single["std"])

    def test_invalid_input_is_not_silently_dropped(self):
        for data, args, error in [
            ("v\n1\n", ["--reference", "0"], "参考值"),
            ("v\n1\n", ["--type-b", "-1"], "非负"),
            ("v\n1\nNaN\n", [], "第 2"),
            ("v,v\n1,2\n", [], "表头"),
            ([], [], "空"),
            ([dict(v=1), dict(v=None)], [], "第 2"),
            ([dict(v=1, correct="?", on_time=True)], ["--trials"], "correct"),
            ("v,unit\n1,h\n2,s\n", ["--unit", "h"], "单位"),
        ]:
            with self.subTest(data=data, args=args):
                self.analyse(data, *args, error=error)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "需要 numpy")
    def test_fit_polynomial_and_rank_failure(self):
        options = ["--x", "t", "--x-unit", "h", "--unit", "m", "--fit", "2"]
        fit = self.analyse("v,t\n1,0\n2,1\n5,2\n10,3\n", *options)["fit"]
        for actual, expected in zip(fit["coefficients"], [1, 0, 1], strict=True):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(fit["r_squared"], 1)
        self.assertAlmostEqual(max(map(abs, fit["residuals"])), 0)
        self.analyse("v,t\n1,0\n2,0\n5,2\n", *options, error="欠定")

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "需要 matplotlib")
    def test_chart_marks_two_missing_hours(self):
        path = self.folder / "test.png"
        result = self.analyse("v,t\n1,0\n3,1\n9,4\n", "--x", "t", "--x-unit", "h",
                              "--step", "1", "--fit", "1", "--chart", str(path))
        self.assertEqual(result["gaps"], [[2, 4]])
        self.assertAlmostEqual(result["fit"]["coefficients"][0], 2)
        self.assertTrue(path.read_bytes().startswith(b"\x89PNG"))

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "需要 openpyxl")
    def test_xlsx_misleading_dimensions(self):
        from openpyxl import Workbook
        from zipfile import ZipFile
        original = self.folder / "initial.xlsx"
        path = self.folder / "short.xlsx"
        book = Workbook()
        for v in ("v", 100, 0, "=1+2"):
            book.active.append([v])
        book.save(original)
        with ZipFile(original) as src, ZipFile(path,"w") as dst:
            for name in src.namelist():
                dst.writestr(name,src.read(name).replace(b'A1:A4',b'A1:A2'))
        self.analyse(path, error="公式")

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "需要 openpyxl")
    def test_xlsx_formula_is_not_a_verified_measurement(self):
        from openpyxl import Workbook
        path = self.folder / "test.xlsx"
        book = Workbook()
        sheet = book.active
        sheet.append(["v"])
        sheet.append([42])
        book.save(path)
        self.assertEqual(self.analyse(path)["mean"], 42)
        sheet["A2"] = "=40+2"
        book.save(path)
        self.analyse(path, error="公式")
