"""Expected failures observed when complete-looking lessons omitted a step."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"
sys.path.insert(0, str(BASE / "scripts"))

STEPS = [
    ["start", "在明细表选择本月批次"],
    ["act", "点开记录 423"],
    ["read", "读取实收列的 8 件"],
    ["judge", "相差 2 件，先标短收"],
    ["limit", "若单号不符，先停止比对"],
    ["check", "回到原签收单逐行复核"],
]


class TaskWalk(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.doc = Path(self.folder.name) / "sample.docx"
        self.plan = self.doc.with_suffix(".json")
        self.rules = {"inventory": ["receipt"], "tasks": [
            {"id": "receipt", "kind": "operate", "heading": "追查一笔短收",
             "before": "请独立试一次", "steps": [x[:] for x in STEPS]}]}

    def test_signed_readings_do_not_supply_a_positive_number(self):
        from walkthrough import check
        task = {"heading": "温度", "kind": "operate", "steps": [["read", "10 ℃"]]}
        for sign in ("-", "−", "－", "- ", "−\u00a0", "－\u3000", "负", "负 "):
            with self.subTest(sign=sign):
                blocks = [(1, "温度"), (0, "甲班为 "+sign+"10 ℃")]
                self.assertIsNotNone(check(blocks, task)[1])
                self.assertEqual(check(blocks+[(0, "乙班为 10 ℃")], task), (1, None))
        self.assertEqual(check([(1, "温度"), (0, "测到 +10 ℃")], task), (1, None))

    def test_scientific_notation_cannot_supply_an_isolated_reading(self):
        from walkthrough import check
        for quote, number in (("-10 ℃", "1e-10 ℃"), ("-10 ℃", "1.2E-10 ℃"),
                              ("10 ℃", "1.2E+10 ℃"), ("10 ℃", "1e10 ℃"),
                              ("1.2", "1.2e-10 ℃"), ("+10 ℃", "1e+10 ℃")):
            task = {"heading": "读数", "kind": "operate", "steps": [["baseline", quote]]}
            with self.subTest(number=number, quote=quote):
                blocks = [(1, "读数"), (0, "原表为 "+number)]
                self.assertIsNotNone(check(blocks, task)[1])
                self.assertEqual(check(blocks + [(0, "另一行是 "+quote)], task), (1, None))

    def test_an_unchanged_reading_requires_two_distinct_observations(self):
        from walkthrough import validate, check
        reading = "平均值 11.5 分钟，符合"
        steps = [["start", "先看小于 12 分钟的条件"], ["baseline", reading],
                 ["act", "放宽为不高于 12 分钟"], ["read", reading],
                 ["judge", "仍有半分钟余量"], ["limit", "这里只比较均值"],
                 ["check", "把总时间 23 分钟与 24 分钟比较"]]
        task = {"id": "t", "kind": "comparison", "heading": "用时", "steps": steps}
        validate({"inventory":["t"], "tasks":[task]})
        blocks = [(1, "用时")]+[(0, quote) for role, quote in steps]
        self.assertEqual(check(blocks, task), (7, None))
        for i in (2, 4):
            self.assertIsNotNone(check(blocks[:i]+blocks[i+1:], task)[1])
        steps[-1][1] = reading
        with self.assertRaises(ValueError):
            validate({"inventory":["t"], "tasks":[task]})

    def test_comparison_needs_both_readings_and_a_change(self):
        from walkthrough import validate
        steps = [["start","先把仪表放平"], ["baseline","记录空载 0 克"],
                 ["act","放上待测件"], ["read","这时指针在 40 克"],
                 ["judge","增加了 40 克"], ["limit","空载不稳就不要读数"],
                 ["check","移走待测件，复核是否回零"]]
        self.rules["tasks"][0].update(kind="comparison", steps=steps)
        self.rules["tasks"][0].pop("before")
        validate(self.rules)
        doc = Document()
        doc.add_heading("追查一笔短收", 1)
        for _, sentence in steps:
            doc.add_paragraph(sentence)
        doc.save(self.doc)
        self.assertEqual(self.inspect()["status"], "reader_required")
        changed = doc.paragraphs[2]
        changed.text = "放上待测件"
        doc.paragraphs[3].text = "记录空载 0 克"
        doc.save(self.doc)
        self.assertEqual(self.inspect()["issues"][0]["code"], "order")
        for wrong in (steps[1:], steps[:1]+steps[2:], steps[:1]+steps[2:3]+steps[1:2]+steps[3:],
                      steps[:3]+steps[4:], steps[:-1], steps+[["act","未记录的第二次改变"]]):
            self.rules["tasks"][0]["steps"] = wrong
            with self.assertRaises(ValueError):
                validate(self.rules)

    @unittest.skipUnless(os.getenv("TEACHING_BROWSER"), "needs Node/Playwright and TEACHING_BROWSER")
    def test_adjacent_reading_in_figure_is_body_but_caption_and_hidden_text_are_not(self):
        self.doc = self.doc.with_suffix(".html")
        rows = "".join(f"<p>{q}</p>" for _, q in STEPS)
        needle = "<p>"+STEPS[2][1]+"</p>"
        figure = '<figure class="jj-frame" data-focus="reading">{}</figure>'
        original = '<p data-readout>'+STEPS[2][1]+'</p>'
        versions = [original,original.replace("data-readout","data-readout hidden"),
                    '<figcaption>'+original+'</figcaption>',needle,
                    '<p data-readout style="opacity:0">'+STEPS[2][1]+'</p>']
        self.doc.write_text('<meta charset="utf-8">' + "".join(
            f"<article><h1>第{i}节</h1>"+rows.replace(needle,figure.format(version))+"</article>"
            for i, version in enumerate(versions)), encoding="utf8")
        self.rules={"inventory":[str(i) for i in range(len(versions))],
                    "tasks":[dict(id=str(i),kind="operate",heading=f"第{i}节",steps=STEPS)
                             for i in range(len(versions))]}
        result=self.inspect()
        self.assertEqual({(i["id"],i["width"]) for i in result["issues"]},
                         {(str(i),w) for i in range(1,5) for w in (360,768,1024,1440)})

    def write(self, omit=-1, switch=False):
        d = Document()
        d.add_heading("追查一笔短收", 1)
        rows = list(STEPS)
        if switch:
            rows[1], rows[2] = rows[2], rows[1]
        for i, (_, value) in enumerate(rows):
            if i == omit:
                continue
            if i == 2:
                p = d.add_table(1, 1).cell(0, 0).paragraphs[0]
                p.add_run(value[:3]).bold = True
                p.add_run(value[3:])
            else:
                d.add_paragraph(value)
        d.add_paragraph("请独立试一次")
        d.add_paragraph(STEPS[1][1])
        d.add_heading("另一节", 1)
        d.add_paragraph(STEPS[1][1])
        d.save(self.doc)
        return d

    def inspect(self):
        from walkthrough import inspect
        self.plan.write_text(json.dumps(self.rules, ensure_ascii=False), encoding="utf8")
        return inspect(self.doc, self.plan)

    def test_visibility_inheritance_direct_override_and_first_manual_break(self):
        d = self.write()
        p = d.paragraphs[2]
        d.styles["Normal"].font.hidden = True
        for other in d.paragraphs + [d.tables[0].cell(0, 0).paragraphs[0]]:
            if other._p is not p._p:
                for r in other.runs:
                    r.font.hidden = False
        d.save(self.doc)
        self.assertEqual(self.inspect()["issues"][0]["role"], "act")
        p.runs[0].font.hidden = False
        d.save(self.doc)
        self.assertFalse(self.inspect()["issues"])
        p.runs[0].text = "点开记录\n423"
        d.save(self.doc)
        self.rules["tasks"][0]["steps"][1][1] = "点开记录 423"
        self.assertEqual(self.inspect()["issues"][0]["role"], "act")

    def test_boundary_stops_at_character_and_must_be_unique(self):
        d = self.write()
        marker = self.rules["tasks"][0]["before"]
        d.paragraphs[-4].text = STEPS[-1][1]+"。"+marker
        d.paragraphs[-5].text = "请复查"
        d.save(self.doc)
        self.assertFalse(self.inspect()["issues"])
        d.paragraphs[-4].add_run(marker)
        d.save(self.doc)
        self.assertEqual(self.inspect()["issues"][0]["code"], "boundary")

    def test_actual_body_table_order_and_sha(self):
        self.write()
        result = self.inspect()
        self.assertEqual(result["status"], "reader_required")
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["checks"][0]["matched"], 6)
        self.assertEqual(len(result["document"]), 64)
        self.assertIn("execution", result["pending"])

    def test_refuses_borrowing_from_answer_heading_or_other_section(self):
        self.write(1)
        self.assertEqual(self.inspect()["issues"][0]["role"], "act")
        self.rules["tasks"][0].pop("before")
        d = Document(self.doc)
        d.paragraphs[-3].text = "没有动作"
        d.save(self.doc)
        self.assertEqual(self.inspect()["issues"][0]["code"], "missing")
        self.rules["tasks"][0]["steps"][0][1] = "追查一笔短收"
        self.assertEqual(self.inspect()["issues"][0]["role"], "start")

    def test_numeric_endpoints_do_not_match_a_different_record(self):
        for wrong in ("点开记录 4230","点开记录 423.9","点开记录 423,000","点开记录 423-A"):
            with self.subTest(wrong=wrong):
                d = self.write()
                p = d.paragraphs[2]
                p.text = wrong
                d.save(self.doc)
                self.assertEqual(self.inspect()["issues"][0]["role"], "act")
                p.add_run("，然后点开记录 423。")
                d.save(self.doc)
                self.assertFalse(self.inspect()["issues"])

    def test_numeric_start_and_default_heading_style(self):
        d = self.write()
        d.paragraphs[2].text = "记录 1423 号已打开"
        d.save(self.doc)
        self.rules["tasks"][0]["steps"][1][1] = "423 号已打开"
        self.assertEqual(self.inspect()["issues"][0]["role"], "act")

    @unittest.skipUnless(os.getenv("TEACHING_BROWSER"), "needs Node/Playwright and TEACHING_BROWSER")
    def test_independent_small_source_and_word_web_share_the_same_plan(self):
        from compose import compose
        for ext in ("docx", "html"):
            out = self.doc.with_suffix("."+ext)
            compose(BASE/"assets/example.json",out)
            from walkthrough import inspect
            checks = inspect(out,BASE/"assets/walkthrough.json")
            self.assertEqual(checks["issues"], [])
            self.assertEqual({c["matched"] for c in checks["checks"]},{4,6})

    def test_no_reversed_dependency_even_when_keywords_present(self):
        self.write(switch=True)
        self.assertEqual(self.inspect()["issues"][0]["code"], "order")

    def test_no_direct_hidden_or_deleted_text(self):
        for kind in ("hidden", "style", "deleted"):
            with self.subTest(kind=kind):
                d = self.write()
                p = d.paragraphs[2]
                run = p.runs[0]
                if kind == "hidden":
                    run.font.hidden = True
                elif kind == "style":
                    style = d.styles.add_style("HiddenTest", WD_STYLE_TYPE.CHARACTER)
                    style.font.hidden = True
                    run.style = style
                else:
                    old = OxmlElement("w:del")
                    old.append(run._r)
                    p._p.append(old)
                d.save(self.doc)
                self.assertEqual(self.inspect()["issues"][0]["role"], "act")

    def test_incomplete_inventory_unknown_roles_or_recycled_evidence(self):
        self.write()
        cases = [
            {"inventory": ["receipt", "second"]},
            {"inventory": ["receipt", "receipt"]},
            {"inventory": [], "tasks": []},
            {"tasks": self.rules["tasks"] * 2},
        ]
        row = self.rules["tasks"][0]
        for fields in ({"kind": "misc"}, {"steps": STEPS[:-1]}, {"before": " "},
                       {"steps": [*STEPS, ["custom", "xx"]]},
                       {"steps": [*STEPS, ["act", "点开 记录423"]]},
                       {"steps": [*STEPS, ["check", "待补"]]}):
            cases.append({"tasks": [{**row, **fields}]})
        first = self.rules
        for patch in cases:
            self.rules = {**first, **patch}
            with self.subTest(patch=patch):
                with self.assertRaises(ValueError):
                    self.inspect()

    def test_missing_or_ambiguous_boundary_does_not_extend_scope(self):
        d = self.write()
        self.rules["tasks"][0]["before"] = "改掉的问题"
        self.assertEqual(self.inspect()["issues"][0]["code"], "boundary")
        d.add_heading("追查一笔短收", 1)
        d.save(self.doc)
        self.assertEqual(self.inspect()["issues"][0]["code"], "heading")

    def test_word_native_question_answer_styles_are_not_evidence(self):
        doc=self.write(5)
        doc.styles.add_style("Question", WD_STYLE_TYPE.PARAGRAPH)
        answer=doc.styles.add_style("Answer", WD_STYLE_TYPE.PARAGRAPH)
        answer.element.set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}styleId", "s42")
        other=doc.styles.add_style("Other Answer", WD_STYLE_TYPE.PARAGRAPH)
        other.base_style=answer
        doc.paragraphs[-4].style="Question"
        doc.paragraphs[-3].text=STEPS[-1][1]
        doc.paragraphs[-3].style=other
        doc.save(self.doc)
        self.assertEqual(self.inspect()["issues"][0]["role"], "check")
        self.rules["tasks"][0].pop("before")
        self.assertEqual(self.inspect()["issues"][0]["role"], "check")

    @unittest.skipUnless(os.getenv("TEACHING_BROWSER"), "needs Node/Playwright and TEACHING_BROWSER")
    def test_question_is_a_boundary_only_and_partial_offscreen_text_is_not_readable(self):
        self.doc = self.doc.with_suffix(".html")
        rows = "".join(f"<p>{text}</p>" for _,text in STEPS)
        cases = [rows, rows.replace("<p>点开", '<p style="position:relative;left:-45px">点开'),
                 rows.replace("<p>点开记录 423</p>","")]
        self.doc.write_text("<meta charset=utf-8>"+"".join(
            f"<article><h2>样本{i}</h2>{case}<details open><summary>请独立试一次</summary>"
            "<p>点开记录 423</p></details></article>" for i,case in enumerate(cases)), encoding="utf8")
        tasks = [dict(id=f"t{i}", kind="operate", heading=f"样本{i}",before="请独立试一次",steps=STEPS)
                 for i in range(len(cases))]
        self.rules = {"inventory":[x["id"] for x in tasks],"tasks":tasks}
        result = self.inspect()
        self.assertEqual({(t["width"], t["id"],t["code"]) for t in result["issues"]},
                         {(w,f"t{i}","missing") for w in [360,768,1024,1440] for i in [1,2]})

    def test_core_integrity_binds_full_definition_citation_plain_and_event_to_same_section(self):
        from compose import compose
        example=BASE/"assets/example.json"
        data=json.loads(example.read_text(encoding="utf-8"))
        row=data["sections"][0]
        compose(example,self.doc)
        c={k:row[k] for k in ("term","form","definition","authority","locator","plain","event","url")}
        self.rules["tasks"]=[dict(id="receipt",kind="concept",heading=row["title"],core=c)]
        self.assertEqual(self.inspect()["checks"][0]["matched"],4)
        for field in ["definition","source","plain","event"]:
            d=Document(self.doc)
            if field=="source":
                p=next(p for p in d.paragraphs if row["authority"] in p.text)
                p.text="同一机构，位置不明"
            else:
                p=next(p for p in d.paragraphs if row[field]==p.text)
                p.text="误删了关键内容"
            out=self.doc.with_name(field+".docx")
            d.save(out)
            original=self.doc
            self.doc=out
            try:
                self.assertEqual(self.inspect()["issues"][0]["role"],field)
            finally:
                self.doc=original
        c["locator"]="待确认"
        with self.assertRaises(ValueError):
            self.inspect()

    def test_report_is_not_forced_into_teaching_mode(self):
        d = Document()
        d.add_heading("实验记录", 1)
        roles = ["condition","observe","infer","limit","check"]
        lines = ["固定每箱 10 件", "本箱实收 8 件", "差额为 2 件", "仅凭差额不能归因", "查双方交接单"]
        for line in lines:
            d.add_paragraph(line)
        d.save(self.doc)
        self.rules["tasks"][0] = dict(id="receipt",kind="report",heading="实验记录",
                                      steps=list(zip(roles, lines)))
        self.assertFalse(self.inspect()["issues"])
        d.paragraphs[-2].text = "一切正常"
        d.save(self.doc)
        self.assertEqual(self.inspect()["issues"][0]["role"], "limit")

    @unittest.skipUnless(os.getenv("TEACHING_BROWSER"), "needs Node/Playwright and TEACHING_BROWSER")
    def test_real_html_clipping_contents_boundaries_and_line_breaks(self):
        self.doc = self.doc.with_suffix(".html")
        rows = "".join(f"<p>{text}</p>" for _,text in STEPS)
        variants = [
            rows.replace("点开记录 423","点开<b>记录</b> 423"),
            rows.replace("点开记录 423",'<span style="clip-path:inset(50%)">点开记录 423</span>'),
            rows.replace("点开记录 423","点开记<br>录 423"),
            rows.replace("<p>点开记录 423</p>","<pre>点开记录\n423</pre>"),
            rows.replace("<p>点开记录 423",'<h1 style="display:contents">另一章</h1><p>点开记录 423'),
            rows.replace("<p>点开记录 423",'<h1><small>另一章</small></h1><p>点开记录 423'),
        ]
        self.doc.write_text("<meta charset=utf-8>"+"".join(
            f"<article><h1>章节{i}</h1>{case}</article>" for i,case in enumerate(variants)),encoding="utf8")
        tasks = [dict(id=f"t{i}", kind="operate", heading=f"章节{i}", steps=STEPS)
                 for i in range(len(variants))]
        self.rules = {"inventory":[x["id"] for x in tasks], "tasks":tasks}
        result = self.inspect()
        self.assertEqual({(t["width"],t["id"]) for t in result["issues"]},
                         {(w,f"t{i}") for w in [360,768,1024,1440] for i in range(1,6)})
        self.assertTrue(all(t["role"]=="act" for t in result["issues"]))

    @unittest.skipUnless(os.getenv("TEACHING_BROWSER"), "needs Node/Playwright and TEACHING_BROWSER")
    def test_real_html_rejects_hidden_other_section_and_solution(self):
        self.doc = self.doc.with_suffix(".html")
        self.rules["tasks"][0].pop("before")
        pre = "<meta charset=utf-8><article><h1>追查一笔短收</h1>"
        quote = STEPS[1][1]
        post = ("<details open><summary>参考答案</summary><p>"+quote+"</p></details></article>"
                "<article><h1>另一节</h1><p>"+quote+"</p></article>")
        for extra in ("", "hidden", 'style="opacity:0"', 'style="font-size:0"',
                      'style="height:0;overflow:hidden"'):
            rows = "".join(f"<p {extra if i==1 else ''}>{line}</p>" for i,(_,line) in enumerate(STEPS))
            self.doc.write_text(pre+rows+post, encoding="utf8")
            result = self.inspect()
            with self.subTest(extra=extra):
                if extra:
                    self.assertEqual({i["width"] for i in result["issues"]}, {360,768,1024,1440})
                    self.assertTrue(all(i["role"]=="act" for i in result["issues"]))
                else:
                    self.assertFalse(result["issues"])


if __name__ == "__main__":
    unittest.main()
