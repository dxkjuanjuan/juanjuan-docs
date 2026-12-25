"""Separate blind attempts from aided answers, repeated reading and actual execution."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"


class TransferTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.lesson = self.folder / "lesson.html"
        self.lesson.write_text("example", encoding="utf8")
        self.plan = {"questions": [
            dict(id="a", kind="diagnosis", prompt="What failed?", rubric="private key point"),
            dict(id="b", kind="procedure", prompt="Where to look?", rubric="open the panel")]}
        self.save("plan.json", self.plan)
        self.record = {"reader": "model", "mode": "blind",
                       "access": {"result": "within_scope", "closed_calls": 0, "basis": "exam log 3-7"}, "retell": "The indicator changes",
                       "answers": [dict(id=i, answer="I saw "+i, basis="section 2", grade="independent")
                                   for i in ("a", "b")]}

    def save(self, name, value):
        (self.folder / name).write_text(json.dumps(value), encoding="utf8")

    def execute(self, action, expected=0):
        script = SKILL / "scripts/transfer.py"
        self.assertTrue(script.is_file(), "no separate test of independent performance")
        args = [sys.executable, "-B", str(script), action, "lesson.html", "plan.json", "lock.json"]
        if action == "check":
            self.save("reading.json", self.record)
            args.append("reading.json")
        result = subprocess.run(args, cwd=self.folder, capture_output=True, encoding="utf8")
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        if action == "prepare" and expected == 0:
            self.record["trial"] = data["trial"]
        return data

    def test_student_copy_and_no_unwarranted_claim(self):
        paper = self.execute("prepare")
        self.assertNotIn("private key point", str(paper))
        self.assertIn("Where to look?", str(paper))
        result = self.execute("check")
        self.assertEqual(result["independent"], ["a", "b"])
        self.assertEqual(result["status"], "simulation_only")
        self.assertEqual(result["practice_unverified"], ["b"])
        self.execute("prepare", 2)

    def test_blocker_requires_reason_and_location(self):
        self.execute("prepare")
        row = self.record["answers"][1]
        row.update(grade="partial")
        self.assertIn("gap", self.execute("check", 2)["error"])
        row["gap"] = "No way to reach the control panel"
        result = self.execute("check", 2)
        self.assertEqual(result["status"], "revise")
        self.assertEqual(result["independent"], ["a"])
        self.assertEqual(result["gaps"][0]["id"], "b")

    def test_reread_cannot_pass_as_blind(self):
        self.execute("prepare")
        for mode in ("reread", "assisted"):
            self.record["mode"] = mode
            result = self.execute("check", 2)
            self.assertEqual(result["independent"], [])
            self.assertEqual(result["status"], "fresh_reader_required")

    def test_missing_duplicate_unexpected_or_empty(self):
        self.execute("prepare")
        a,b = self.record["answers"]
        for rows in [[a], [a,a], [a,b,dict(a,id="x")], [a,dict(b,answer=" ")], [a,dict(b,grade="ok")]]:
            self.record["answers"] = rows
            self.assertIn("error", self.execute("check", 2))

    def test_cannot_reuse_attempt_for_new_trial(self):
        self.execute("prepare")
        self.record["trial"] = "different"
        self.assertIn("trial", self.execute("check", 2)["error"])

    def test_no_credit_for_missing_unverified_or_out_of_scope_access(self):
        self.execute("prepare")
        baseline = self.record.pop("access")
        for audit in [None, {}, dict(baseline, result="uncertain"), dict(baseline, result="outside_scope"),
                      dict(baseline, closed_calls=1), dict(baseline, basis=""), dict(baseline,closed_calls=False)]:
            self.record["access"] = audit
            result = self.execute("check", 2)
            self.assertEqual(result["independent"], [])
            self.assertEqual(result["status"], "audit_required")

    def test_humans_need_the_same_evidence_for_independent_credit(self):
        self.execute("prepare")
        self.record["reader"]="human"
        ok=self.record["access"]
        self.assertEqual(self.execute("check")["status"],"reader_record_only")
        for access in [None,dict(ok,result="outside_scope"),dict(ok,closed_calls=1)]:
            with self.subTest(access=access):
                self.record["access"]=access
                result=self.execute("check",2)
                self.assertEqual(result["status"],"audit_required")
                self.assertEqual(result["independent"],[])

    def test_image_delivery_needs_coverage_and_the_actual_returned_pages(self):
        self.execute("prepare")
        audit = self.record["access"]
        audit["delivery"] = "pages"
        first = dict(index=1, expected="start", observed="start", sent="a"*64, received="a"*64)
        last = dict(index=2, expected="end", observed="end", sent="b"*64, received="b"*64)
        audit.update(page_count=2, coverage="Checked the first and last paragraphs of both sections")
        for rows in [[], [first], [first, first], [last, first], [first,dict(last,observed="start")],
                     [first,dict(last,received="a"*64)], [first,dict(last,sent="a"*64,received="a"*64)], [first,dict(last,sent="?",received="?")]]:
            audit["pages"] = rows
            report = self.execute("check", 2)
            self.assertEqual(report["status"], "audit_required")
            self.assertEqual(report["independent"], [])
        audit["pages"] = [first,last]
        self.assertEqual(self.execute("check")["status"], "simulation_only")
        audit["coverage"] = ""
        self.assertEqual(self.execute("check", 2)["status"], "audit_required")

    def test_extension_is_not_a_core_success_or_blocker(self):
        self.plan["questions"][0]["kind"] = "extension"
        self.save("plan.json", self.plan)
        self.execute("prepare")
        result = self.execute("check")
        self.assertEqual(result["independent"], ["b"])
        self.assertEqual(result["extensions"][0]["id"], "a")
        self.record["answers"][0].update(grade="partial", gap="outside stated scope")
        result = self.execute("check")
        self.assertEqual(result["status"], "simulation_only")
        self.assertEqual(result["extensions"][0]["grade"], "partial")

    def test_changed_lesson_and_changed_plan(self):
        self.execute("prepare")
        self.lesson.write_text("modified", encoding="utf8")
        self.assertIn("changed", self.execute("check", 2)["error"])
        self.lesson.write_text("example", encoding="utf8")
        self.plan["questions"].pop()
        self.save("plan.json", self.plan)
        self.assertIn("changed", self.execute("check", 2)["error"])
