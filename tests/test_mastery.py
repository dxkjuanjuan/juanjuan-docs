"""Test the five abilities separately and try to pass a changed or contaminated trial."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"
sys.path.insert(0, str(BASE / "scripts"))

import mastery


def write(file, obj):
    file.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf8")


class Readback(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.lesson, self.plan, self.trial = home / "lesson.txt", home / "plan.json", home / "trial"
        self.lesson.write_text("力臂是一段距离。手压在尺的45刻度，支点在30。", encoding="utf8")
        self.questions = json.loads((BASE / "assets/mastery.json").read_text("utf8"))
        self.probes=next(q for q in self.questions["questions"] if q["kind"]=="procedure").pop("probes")
        write(self.plan, self.questions)
        self.args = (self.lesson, self.plan, self.trial)

    def stage(self):
        opened=mastery.seal(*self.args)
        self.assertEqual(set(opened),{"trial","question"})
        self.assertNotIn("rubric",json.dumps(opened))
        self.assertNotIn("expected",json.dumps(opened))
        self.trial_id=opened['trial']
        self.first="从支点量到力的作用线的垂直距离，再乘力得到力矩大小。"
        (self.trial / "retell.txt").write_text(self.first,encoding="utf8")
        released=mastery.release(*self.args)
        self.assertEqual(len(released['questions']),4)
        self.assertTrue(all(set(q)=={"id","prompt"} for q in released['questions']))
        with self.assertRaises(FileExistsError):
            mastery.release(*self.args)
        self.rows=[]
        for q in self.questions["questions"]:
            answer=self.first if q["kind"]=="retell" else "按要求写出的试答 "+q["id"]
            self.rows.append(dict(id=q["id"],answer=answer,grade="independent",basis="逐句核对第 "+q["id"]+" 项"))
        self.file=self.trial/"reading.json"
        self.record=dict(trial=self.trial_id,reader="model",mode="blind",retell=self.first,answers=self.rows,
                         access=dict(result="within_scope",basis="独立审查只读记录",closed_calls=0))
        trace=dict(trial=self.trial_id, lesson=mastery.digest(self.lesson),reviewer="试读记录复核员",
                   calls=[dict(phase="study",kind="read",sha256=mastery.digest(self.lesson))],
                   source="已核查的匿名试读记录，条目 1–4",hints=False,new_case=True)
        self.trace=self.trial/"access.json"
        write(self.trace,trace)
        self.record["access"]["trace"]=mastery.digest(self.trace)
        write(self.file,self.record)
        task=next(q for q in self.questions["questions"] if q["kind"]=="procedure")
        self.index=next(i for i,e in enumerate(self.rows) if e["id"]==task["id"])
        self.run=self.trial/(task["id"]+".run.json")
        self.result=dict(trial=self.trial_id,id=task["id"],actor="replay",engine="计算表",case=task["case"],
                         answer_sha256=sha256(self.rows[self.index]["answer"].encode()).hexdigest(),
                         observed=task["expected"])
        write(self.run,self.result)

    def test_happy_is_graded_simulation_not_claim_of_human_mastery(self):
        self.stage()
        report=mastery.grade(*self.args)
        self.assertEqual(set(report["abilities"]),{"retell","judgment","calculation","procedure","transfer"})
        self.assertEqual(report["status"],"simulation_with_replay")
        self.assertEqual(report["abilities"]["procedure"],"replayed")
        self.assertFalse(report["learner_operation_observed"])
        self.assertEqual(report["gaps"],[])

    def test_wrong_result_missing_receipt_or_misattributed_run(self):
        self.stage()
        self.run.unlink()
        self.assertEqual(mastery.grade(*self.args)["status"],"operation_required")
        for key,v in [('observed',[0]),('trial','unrelated'),('answer_sha256','0'*64),('case','other')]:
            write(self.run,dict(self.result,**{key:v}))
            with self.subTest(key=key):
                self.assertEqual(mastery.grade(*self.args)["status"],"operation_required")

    def test_results_treat_same_number_as_equal_but_not_bool_or_string(self):
        self.stage()
        write(self.run,dict(self.result,observed=[-6.0]))
        self.assertEqual(mastery.grade(*self.args)["status"],"simulation_with_replay")
        self.assertTrue(mastery.same_result([{"n":8}],[{"n":8.0}]))
        for x in [[{"n":"8"}],[{"n":8,"k":2}],[{"n":7.999999999}],[]]:
            self.assertFalse(mastery.same_result([{"n":8}],x))
        self.assertFalse(mastery.same_result([1,0],[True,False]))
        self.assertFalse(mastery.same_result([1,2],[2,1]))

    def test_shifted_columns_are_not_an_observed_operation(self):
        task=next(q for q in self.questions["questions"] if q["kind"]=="procedure")
        task["expected"]=[{"id":"001","score":8}]
        write(self.plan,self.questions)
        self.stage()
        self.record["reader"]="human"
        write(self.file,self.record)
        self.result.update(actor="reader",observed=[{"score":8.0,"id":"001"}])
        write(self.run,self.result)
        report=mastery.grade(*self.args)
        self.assertEqual(report["status"],"operation_required")
        self.assertFalse(report["learner_operation_observed"])
        self.result["observed"]=[{"id":"001","score":8.0}]
        write(self.run,self.result)
        self.assertTrue(mastery.grade(*self.args)["learner_operation_observed"])

    def test_first_prompt_must_not_reveal_later_questions_or_rubrics(self):
        early=self.questions["questions"][0]
        original=early["prompt"]
        for leak in ("prompt","rubric"):
            early["prompt"]=original+" 另有 "+self.questions["questions"][-1][leak]
            write(self.plan,self.questions)
            with self.subTest(leak=leak),self.assertRaises(ValueError):
                mastery.seal(*self.args)
            self.assertFalse(self.trial.exists())

    def test_first_answer_cannot_already_contain_the_unseen_question(self):
        mastery.seal(*self.args)
        text=self.questions["questions"][-1]["prompt"]
        for raw in (text,"  ".join(text)):
            (self.trial/"retell.txt").write_text("我已经读过"+raw,encoding="utf8")
            with self.assertRaisesRegex(ValueError,"new"):
                mastery.release(*self.args)
            self.assertFalse((self.trial/"released.json").exists())

    def test_unit_case_and_internal_spaces_are_significant(self):
        task=next(q for q in self.questions["questions"] if q["kind"]=="procedure")
        task.update(case="1 mW",expected=[.001],probes=[dict(case="1 MW",expected=[1000000])])
        write(self.plan,self.questions)
        self.stage()
        self.result["probes"]=[dict(case="1 MW",observed=[1000000])]
        write(self.run,self.result)
        self.assertEqual(mastery.grade(*self.args)["status"],"simulation_with_replay")
        self.result["probes"][0]["case"]="1 mW"
        write(self.run,self.result)
        self.assertEqual(mastery.grade(*self.args)["status"],"operation_required")
        task.update(case="a b",probes=[dict(case="ab",expected=[2])])
        mastery.procedure_cases(task)

    def test_decimal_place_does_not_disappear_in_receipt(self):
        self.plan.write_text(self.plan.read_text("utf8").replace("[-6]", "[1000000000000000.01]"),encoding="utf8")
        old=mastery.seal(*self.args)
        act=next(q for q in mastery.checks(self.lesson,self.plan).values() if q["kind"]=="procedure")
        path=self.trial/(act["id"]+".run.json")
        receipt=dict(engine="test",actor="replay",id=act["id"],case=act["case"],trial=old["trial"],
                     answer_sha256=sha256(b"test").hexdigest(),observed=[-6])
        for cents,expect in [("00","unverified"),("01","replayed")]:
            path.write_text(json.dumps(receipt).replace("[-6]","[1000000000000000."+cents+"]"),encoding="utf8")
            self.assertEqual(mastery.operation(self.trial,old["trial"],act,"test"),expect)

    def test_example_probes_follow_one_changed_input_at_a_time(self):
        import re
        table=[7,12,3,30]
        self.assertEqual(len(self.probes),4)
        for p in self.probes:
            new=list(map(int,re.findall(r"\d+",p["case"].split("=")[-1])))
            self.assertEqual(sum(a!=b for a,b in zip(new,table)),1)
            a,b,c,d=new
            self.assertEqual([a*b-c*d],p["expected"])
            table=new

    def test_control_probe_catches_an_unchanging_output(self):
        task=next(q for q in self.questions["questions"] if q["kind"]=="procedure")
        task["probes"]=[dict(case="right arm now 28",expected=[0])]
        write(self.plan,self.questions)
        self.stage()
        self.assertEqual(mastery.grade(*self.args)["status"],"operation_required")
        for case,out in [("right arm now 28",[-6]),("different",[0]),("right arm now 28",[0])]:
            self.result["probes"]=[dict(case=case,observed=out)]
            write(self.run,self.result)
            correct=out==[0] and case=="right arm now 28"
            self.assertEqual(mastery.grade(*self.args)["status"],"simulation_with_replay" if correct else "operation_required")

    def test_same_case_or_no_discriminating_probe_rejected(self):
        task=next(q for q in self.questions["questions"] if q["kind"]=="procedure")
        for probe in (dict(case=task["case"],expected=[8]),dict(case="different",expected=task["expected"])):
            task["probes"]=[probe]
            write(self.plan,self.questions)
            with self.assertRaises(ValueError):
                mastery.seal(*self.args)
            self.assertFalse(self.trial.exists())

    def test_retell_and_plan_cannot_be_swapped(self):
        self.stage()
        self.rows[0]["answer"]="漏掉了距离"
        write(self.file,self.record)
        with self.assertRaises(ValueError):
            mastery.grade(*self.args)
        self.lesson.write_text("替换版本",encoding="utf8")
        with self.assertRaises(ValueError):
            mastery.grade(*self.args)

    def test_contamination_and_unreviewed_calls(self):
        self.stage()
        for k,v in [('hints',True),('new_case',False),('calls',[]),
                    ('calls',[dict(phase="closed",kind="read",sha256=mastery.digest(self.lesson))])]:
            trace=json.loads(self.trace.read_text('utf8'))
            write(self.trace,{**trace,k:v})
            self.record['access']['trace']=mastery.digest(self.trace)
            write(self.file,self.record)
            result=mastery.grade(*self.args)
            self.assertEqual(result['status'],'audit_required')
            self.assertNotIn('independent',result["abilities"].values())
            write(self.trace,trace)

    def test_new_case_fails_if_copied_from_reader_or_ungraded(self):
        self.lesson.write_text(self.questions["questions"][-1]["prompt"],encoding="utf8")
        with self.assertRaises(ValueError):
            mastery.seal(*self.args)
        self.lesson.write_text("新的讲义。",encoding="utf8")
        self.questions["questions"].pop()
        write(self.plan,self.questions)
        with self.assertRaises(ValueError):
            mastery.seal(*self.args)

    def test_record_failure_and_require_new_attempt(self):
        self.stage()
        self.rows[1].update(grade="partial",gap="没有比较两端的转动方向")
        write(self.file,self.record)
        report=mastery.grade(*self.args)
        self.assertEqual(report["status"],"revise")
        self.assertEqual(report["gaps"][0]["gap"],"没有比较两端的转动方向")
        self.record["mode"]="reread"
        self.rows[1]["grade"]="independent"
        write(self.file,self.record)
        result=mastery.grade(*self.args)
        self.assertIn(result["status"],("audit_required","fresh_reader_required"))
        self.assertNotIn("independent",result["abilities"].values())
