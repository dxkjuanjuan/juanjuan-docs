"""Generate from data, read back the artifacts, and challenge common input failures."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from io import BytesIO
from docx import Document
from docx.shared import Cm
from lxml import etree
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"
sys.path.insert(0, str(BASE / "scripts"))
DATA = BASE / "assets/figures"


class RealFiles(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.tmp = Path(self.folder.name)
        self.out = self.tmp / "结果"
        self.spec = DATA / "ratio.json"

    def test_output_can_stand_alone_and_cannot_overwrite(self):
        from figures import produce
        produce(self.spec, self.out)
        for file in ("figure.html", "first.svg", "fragment.html", "figure.css", "use.js",
                     "model.json", "spec.json"):
            self.assertTrue((self.out / file).is_file(), file)
        svg = etree.parse(str(self.out / "first.svg"))
        self.assertTrue(svg.getroot().tag.endswith("svg"))
        self.assertIn("67.5%", (self.out / "figure.html").read_text(encoding="utf8"))
        with self.assertRaises(FileExistsError):
            produce(self.spec, self.out)

    def test_csv_replaces_numbers_and_updates_source(self):
        from figures import produce
        csv = self.tmp / "记录.csv"
        csv.write_text("name,part,total\n一班,2,8\n二班,5,6\n", encoding="utf-8-sig")
        # Reject CSV overrides if the spec still embeds obsolete values.
        with self.assertRaises(ValueError):
            produce(self.spec, self.out, data=csv)
        source = self.tmp / "external.json"
        spec = json.loads(self.spec.read_text(encoding="utf8"))
        del spec['rows']
        spec['source'] = '新记录，表 2 各班结果，{{csv}}。'
        source.write_text(json.dumps(spec), encoding="utf8")
        produce(source, self.out, data=csv)
        run = json.loads((self.out / "model.json").read_text(encoding="utf8"))
        self.assertEqual(run["states"][-1]["readout"], "7 / 14 = 50%")
        self.assertEqual(len(run["inputs"]["csv"]), 64)
        for bad in ("name,total,total\na,2,3\nb,3,5", "name,part,total\na,1.0,2\nb,3,5",
                    "name,part,total\na,=1+2,3\nb,0,1", "name,part,total\na,2,4,6\nb,1,3"):
            csv.write_text(bad, encoding="utf8")
            with self.assertRaises(ValueError):
                produce(source, self.tmp / "bad", data=csv)
            self.assertFalse((self.tmp / "bad").exists())

    def test_data_has_a_visible_source_and_no_stale_sample_claims(self):
        from figures import produce
        path = self.tmp / "本次测量.csv"
        path.write_text("name,value\n清晨,6\n傍晚,8\n", encoding="utf8")
        source = self.tmp / "request.json"
        spec = json.loads((DATA / 'threshold.json').read_text(encoding="utf8"))
        del spec["rows"]
        source.write_text(json.dumps(spec), encoding="utf8")
        with self.assertRaisesRegex(ValueError,"来源|出处"):
            produce(source, self.out, data=path)
        report = produce(DATA / "threshold-csv.json", self.out, data=path)
        self.assertEqual(report['states'][0]['mean'], '7')
        self.assertIn(path.name, report["source"])
        self.assertNotIn(str(self.tmp), json.dumps(report, ensure_ascii=False))
        page = (self.out / "figure.html").read_text(encoding="utf8")
        self.assertIn(path.name, page)
        self.assertNotIn("第一轮 10 分钟", page)

    def test_template_default_chinese_style_and_duplicate_nested_marker(self):
        from figures import insert_word
        png = BytesIO()
        Image.new('RGB', (800,362),'white').save(png,'PNG')
        item = dict(json.loads(self.spec.read_text(encoding='utf8')),legend="刻度",
                    states=[dict(name='乙',readout='2 / 3',explanation='数字')])
        doc = Document()
        style = doc.styles['Normal']
        style.name = '正文'
        style.style_id = 'a'
        from docx.oxml.ns import qn
        for node in doc.styles.element.iter(qn("w:basedOn")):
            if node.get(qn("w:val")) == 'Normal':
                node.set(qn("w:val"),'a')
        doc.add_paragraph('{{figure}}')
        home = self.tmp / '中文副本.docx'
        doc.save(home)
        out = self.tmp / '插图结果.docx'
        insert_word(item,png.getvalue(),out,home)
        saved = Document(out)
        self.assertEqual(saved.paragraphs[0].style.name,'正文')
        self.assertEqual(len(saved.inline_shapes),1)
        table = doc.add_table(rows=1,cols=1)
        inside = table.cell(0,0).add_table(rows=1,cols=1)
        p = inside.cell(0,0).paragraphs[0]
        p.add_run('{{fig')
        p.add_run('ure}}')
        doc.save(home)
        with self.assertRaisesRegex(ValueError,"唯一"):
            insert_word(item,png.getvalue(),self.out,home)
        self.assertFalse(self.out.exists())

    def test_precision_loss_is_explicit(self):
        from figures import _csv_rows
        with self.assertRaisesRegex(ValueError, "2.*value"):
            _csv_rows(b"name,value\na,1.0000000000000001\nb,1\n", "scale")
        self.assertEqual(_csv_rows(b"name,value\na,0.125\nb,0\n","scale")[0]["value"], .125)

    def test_multisection_template_uses_target_section_width(self):
        from figures import insert_word
        old = self.tmp / '两节.docx'
        doc = Document()
        doc.add_paragraph('第一节封面')
        section = doc.add_section()
        section.page_width, section.left_margin, section.right_margin = Cm(17), Cm(3), Cm(3)
        doc.add_paragraph('{{figure}}')
        doc.add_paragraph('原有结论')
        doc.save(old)
        image = BytesIO()
        Image.new('RGB',(800,362),'white').save(image,'PNG')
        spec = dict(json.loads(self.spec.read_text(encoding='utf8')),legend="刻度",
                    states=[dict(name='乙',readout='2 / 3',explanation='数字')])
        out = self.tmp/'插图结果.docx'
        insert_word(spec,image.getvalue(),out,old)
        result = Document(out)
        self.assertEqual(len(result.sections),2)
        self.assertAlmostEqual(result.inline_shapes[0].width.cm,11,places=2)
        self.assertEqual(result.paragraphs[-1].text,'原有结论')

    def test_bad_inputs_are_explained(self):
        from figures import _csv_rows, insert_word
        with self.assertRaises(ValueError):
            _csv_rows(b'a,b,c', [])
        bad = self.tmp/'bad.docx'
        bad.write_text("普通文本", encoding="utf8")
        with self.assertRaises(ValueError):
            insert_word({},b'',self.tmp/'new.docx',bad)

    def test_shallow_section_and_indents(self):
        from figures import insert_word
        old = self.tmp/'narrow.docx'
        doc = Document()
        section = doc.sections[0]
        section.page_height = Cm(14.8)
        section.top_margin = section.bottom_margin = Cm(4)
        fmt = doc.styles["Normal"].paragraph_format
        fmt.left_indent, fmt.right_indent, fmt.first_line_indent = Cm(1.5), Cm(1.5), Cm(1)
        doc.add_paragraph('{{figure}}')
        doc.save(old)
        img = BytesIO()
        Image.new('RGB',(800,362),'white').save(img,'PNG')
        meta=dict(json.loads(self.spec.read_text(encoding='utf8')),legend="复核",
                  states=[dict(name='甲',readout='3',explanation='三项')])
        out=self.tmp/'narrow-copy.docx'
        insert_word(meta,img.getvalue(),out,old)
        d=Document(out)
        self.assertLessEqual(d.inline_shapes[0].height.cm,6.79)
        fig=d.paragraphs[1].paragraph_format
        self.assertEqual((fig.left_indent,fig.right_indent,fig.first_line_indent),(0,0,0))

    def test_malformed_input_never_creates_a_partial_output(self):
        from figures import produce
        src = self.tmp / "bad.json"
        for text in ['{"id":"a","id":"b"}', 'null', self.spec.read_text(encoding='utf8').replace('"total": 10','"total": 0')]:
            src.write_text(text, encoding="utf8")
            with self.assertRaises(ValueError):
                produce(src, self.out)
            self.assertFalse(self.out.exists())

    def test_editable_report_has_alt_text_and_preserves_input_template(self):
        from figures import insert_word
        old = self.tmp / "旧稿.docx"
        draft = Document()
        draft.add_paragraph("原稿的前一段")
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        marker = draft.add_paragraph("{{figure}}")
        marker.paragraph_format.page_break_before = True
        lang = OxmlElement("w:lang")
        lang.set(qn("w:val"), "zh-CN")
        marker.runs[0]._r.get_or_add_rPr().append(lang)
        draft.add_paragraph("原稿的下一段")
        draft.save(old)
        raw = old.read_bytes()
        b = BytesIO()
        Image.new('RGB', (800, 362), 'white').save(b, 'PNG')
        spec = json.loads(self.spec.read_text(encoding="utf8"))
        meta = dict(spec, legend="读刻度", states=[dict(name='甲组',readout='9 / 10 = 90%',explanation='共十件')])
        out = self.tmp / "副本.docx"
        insert_word(meta,b.getvalue(),out,old,"{{figure}}")
        self.assertEqual(raw,old.read_bytes())
        doc = Document(out)
        self.assertTrue(doc.paragraphs[1].paragraph_format.page_break_before)
        self.assertEqual(doc.paragraphs[0].text,"原稿的前一段")
        self.assertEqual(doc.paragraphs[-1].text,"原稿的下一段")
        self.assertEqual(doc.tables[0].cell(1,1).text,"9 / 10 = 90%")
        self.assertIn('90%',doc.inline_shapes[0]._inline.docPr.get("descr"))
        self.assertLessEqual(doc.inline_shapes[0].width,Cm(16))
        marker.paragraph_format.page_break_before = None
        marker.style = "Body Text"
        marker.style.paragraph_format.page_break_before = True
        other = self.tmp/"styled.docx"
        draft.save(other)
        styled = self.tmp/"styled-out.docx"
        insert_word(meta,b.getvalue(),styled,other,"{{figure}}")
        self.assertTrue(Document(styled).paragraphs[1].paragraph_format.page_break_before)
        marker._p.append(OxmlElement("w:bookmarkStart"))
        marked = self.tmp / "bookmarked.docx"
        draft.save(marked)
        with self.assertRaises(ValueError):
            insert_word(meta,b.getvalue(),self.tmp/"x.docx",marked,"{{figure}}")
        for anchor in ("原稿", "缺失"):
            with self.assertRaises(ValueError):
                insert_word(meta,b.getvalue(),self.tmp/"x.docx",old,anchor)
        with self.assertRaises(FileExistsError):
            insert_word(meta,b.getvalue(),old,old,"{{figure}}")
