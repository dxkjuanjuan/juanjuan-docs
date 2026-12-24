"""Test only the editable first draft. Pagination needs a rendered check."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"
sys.path.insert(0, str(BASE/"scripts"))
from compose import compose
from inspect_doc import field_codes


class WordReading(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.draft = json.loads((BASE/"assets/example.json").read_text(encoding="utf8"))

    def create(self):
        path = self.root/"chapter.docx"
        source = self.root/"record.json"
        source.write_text(json.dumps(self.draft, ensure_ascii=False), encoding="utf8")
        compose(source, path)
        return Document(path)

    def test_page_review_locates_prose_tails_without_flagging_table_cells(self):
        from inspect_doc import page_reading_flags
        note = "两份记录里相同的编号并不能证明它们记录了同一"
        flags = page_reading_flags([note+"\n份。\n甲\n乙。\n"+note, "件。\n(2)\n图 1\n5"])
        self.assertEqual([(f["page"], f["line"]) for f in flags], [(1, 2), (2, 1)])
        self.assertEqual(page_reading_flags(["名称\n乙。\n1\n", "标题\n低。"]), [])
        self.assertFalse(any("份" in str(f) for f in flags))

    def test_native_pages_and_reading_hierarchy(self):
        d = self.create()
        row = self.draft["sections"][0]
        with ZipFile(self.root/"chapter.docx") as z:
            footer = [name for name in z.namelist() if name.startswith("word/footer")]
            self.assertEqual(len(footer), 1)
            self.assertIn("PAGE", [x.strip() for x in field_codes(etree.fromstring(z.read(footer[0])))])
        block = {p.text:p for p in d.paragraphs}
        self.assertEqual(block[row["title"]].style.name, "Heading 1")
        self.assertTrue(block[row["question"]].paragraph_format.keep_with_next)
        for key in ("definition", "question", "answer"):
            self.assertNotEqual(block[row[key]].style.name, "Normal")
        self.assertNotEqual(block[row["question"]].style,block[row["answer"]].style)
        self.assertTrue(d.styles["Normal"].paragraph_format.widow_control)
        self.assertFalse(d.styles["Caption"].font.italic)
        self.assertTrue(d.styles["Normal"].element.rPr.rFonts.get(qn("w:eastAsia")))

    def test_reasoning_is_not_one_unformatted_string(self):
        d = self.create()
        for name, why in self.draft["sections"][0]["steps"]:
            rows = [p for p in d.paragraphs if why in p.text]
            self.assertEqual(len(rows), 1)
            p = rows[0]
            self.assertEqual(p.style.name,"Reasoning")
            self.assertTrue(any(name in r.text and r.bold for r in p.runs))
            self.assertTrue(any(why in r.text and not r.bold for r in p.runs))
            self.assertLess(p.style.paragraph_format.first_line_indent,0)
        self.assertIsNotNone(d.tables[0].rows[0]._tr.find(".//"+qn("w:tblHeader")))

    def test_no_forced_learning_features_or_renumbered_questions_in_report(self):
        self.draft = dict(kind="report", title="实验记录", sections=[
            dict(title="原表 Ⅲ", text="第 6 题需要复核。\n保留原句和单位。", source="实验原表第 2 页")])
        d = self.create()
        self.assertEqual([p.text for p in d.paragraphs],
                         ["实验记录","原表 Ⅲ","第 6 题需要复核。","保留原句和单位。","实验原表第 2 页"])
        self.assertEqual(str(d.styles["Normal"].font.color.rgb),"000000")
        self.assertEqual(str(d.styles["Heading 1"].font.color.rgb),"000000")
        self.assertFalse(any(p.style.name=="Reasoning" for p in d.paragraphs))

    def test_figure_caption_stays_with_the_original(self):
        from PIL import Image
        Image.new("RGB",(250,150),"white").save(self.root/"plot.png")
        self.draft = dict(title="演示",sections=[dict(
            title="对照",text="实线比虚线低。",image="plot.png",caption="图 1 方向",
            lead_in="先看横坐标。",source="教学示例",focus="只比较同一天")])
        d=self.create()
        rows = d.paragraphs
        photo = next(i for i,p in enumerate(rows) if p._p.find(".//"+qn("w:drawing")) is not None)
        self.assertTrue(rows[photo-1].paragraph_format.keep_with_next)
        self.assertTrue(rows[photo].paragraph_format.keep_with_next)
        self.assertEqual(rows[photo+1].style.name,"Caption")
        self.assertEqual(rows[photo+1].text,"图 1 方向")
        self.assertEqual(rows[photo+2].text,"只比较同一天")
        self.assertEqual(rows[photo+3].text,"实线比虚线低。")


if __name__=="__main__":
    unittest.main()
