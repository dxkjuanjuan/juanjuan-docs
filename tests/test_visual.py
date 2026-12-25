"""Round trip rendered text, an actual white-on-white label, and separate author choices."""
from importlib.util import find_spec
from docx import Document
from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"
sys.path.insert(0, str(BASE / "scripts"))
from compose import compose


class Profiles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'draft.json'
        self.spec = {"title":"手的位置与平衡","kind":"report","sections":[
            {"title":"怎样配平","text":"左右力矩相等。","point":"右侧力臂需要增加到两倍。"}]}

    def make(self, profile, suffix="docx"):
        self.source.write_text(json.dumps(dict(self.spec,profile=profile)),encoding="utf8")
        out=self.root/(profile+"."+suffix)
        compose(self.source,out)
        return out

    def test_paper_and_lab_use_separate_styles(self):
        a,b=[Document(self.make(key)) for key in ["paper","lab"]]
        self.assertAlmostEqual(a.paragraphs[-1].paragraph_format.first_line_indent.pt,24,delta=.2)
        self.assertIsNone(b.paragraphs[-1].paragraph_format.first_line_indent)
        self.assertNotEqual(str(a.styles['Heading 1'].font.color.rgb),str(b.styles['Heading 1'].font.color.rgb))
        self.assertEqual([p.text for p in a.paragraphs],[p.text for p in b.paragraphs])

    @unittest.skipUnless(find_spec("pptx"), "python-pptx required")
    def test_defense_separates_projected_point_and_notes(self):
        from pptx import Presentation
        slides=Presentation(self.make("defense","pptx")).slides
        text="".join(s.text for s in slides[1].shapes if s.has_text_frame)
        self.assertIn("右侧力臂",text)
        self.assertNotIn("左右力矩相等",text)
        self.assertIn("左右力矩相等",slides[1].notes_slide.notes_text_frame.text)

    @unittest.skipUnless(find_spec("pptx"), "python-pptx required")
    def test_defense_table_and_claim_share_view_and_reason_stays_in_notes(self):
        from pptx import Presentation
        row=self.spec["sections"][0]
        row.update(lead_in="两边用力不同，要改变哪个量？",caption="表 1  两侧平衡条件",source="教学设例",
                   table={"headers":["位置","力（N）","力臂（cm）"],"rows":[["左","6","15"],["右","3","30"]],"numeric":[2,3]})
        deck=Presentation(self.make("defense","pptx"))
        pages=[slide for slide in deck.slides if any(s.has_table for s in slide.shapes)]
        self.assertEqual(len(pages),1)
        page=pages[0]
        text="".join(s.text for s in page.shapes if s.has_text_frame)
        for key in ("title","point","source","lead_in","caption"):
            self.assertIn(row[key],text)
        self.assertIn(row["text"],page.notes_slide.notes_text_frame.text)
        self.assertEqual(len(deck.slides),2)
        table=next(s.table for s in page.shapes if s.has_table)
        self.assertEqual(table.cell(1,2).text,"15")
        self.assertEqual(int(table.cell(1,2).text_frame.paragraphs[0].alignment),3)

    def test_quantities_align_right_ids_stay_intact(self):
        self.spec["sections"][0].update(lead_in="两次读数。",caption="表 1",source="教学设例",
            table={"headers":["编号","力矩"],"rows":[["001","12.1"],["021","102.6"]],"numeric":[2]})
        table=Document(self.make("lab")).tables[0]
        for row in table.rows:
            self.assertNotEqual(row.cells[0].paragraphs[0].alignment,2)
            self.assertEqual(row.cells[1].paragraphs[0].alignment,2)
        self.assertEqual(table.cell(1,0).text,"001")
        for col in [[True],[0],[3],[2,2]]:
            self.spec["sections"][0]["table"]["numeric"]=col
            with self.assertRaises(ValueError):
                self.make("paper")

    def test_reject_wrong_profile_and_silent_conflict(self):
        for profile in ["unknown","defense","lecture"]:
            with self.subTest(profile=profile),self.assertRaises(ValueError):
                self.make(profile)


@unittest.skipUnless(all(find_spec(k) for k in ("reportlab","pdfplumber","pypdfium2")), "render extras needed")
class Proof(unittest.TestCase):
    def setUp(self):
        import visual
        self.check=visual
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        self.file,self.plan,self.out=root/'proof.pdf',root/'plan.json',root/'review'
        self.spec={"profile":"lab","anchors":[{"id":"title","text":"Trial A","role":"title"},
                   {"id":"note","text":"Read 90","role":"body"}],
                   "relations":[{"a":"title","b":"note","rule":"align_left"},
                                {"a":"title","b":"note","rule":"below"}]}

    def pdf(self,pt=12,dx=0,white=False,split=False):
        from reportlab.pdfgen.canvas import Canvas
        c=Canvas(str(self.file),pagesize=(595,842))
        c.setFont("Helvetica",22)
        c.drawString(71,760,"Trial A")
        if split:
            c.showPage()
        c.setFont("Helvetica",pt)
        if white:
            c.setFillColorRGB(1,1,1)
        c.drawString(71+dx,681,"Read 90")
        c.save()

    def render(self, tag="v"):
        self.plan.write_text(json.dumps(self.spec),encoding="utf8")
        return self.check.render(self.file,self.plan,self.out/tag)

    def test_real_pages_bound_to_a_manual_reading_log(self):
        self.pdf()
        result=self.render()
        self.assertEqual(result["status"],"read_pages")
        self.assertTrue((self.out/"v/page-001.png").is_file())
        log=self.out/"observed.json"
        receipt=dict(document=result["document"],plan=result["plan"],profile="lab",reviewer="Test reviewer",pages=[
            dict(page=1,sha256=result["pages"][0]["sha256"],readback="Trial A / Read 90",
                 judgment="legible",reason="Title and body share the left edge.")])
        log.write_text(json.dumps(receipt),encoding="utf8")
        verdict=self.check.review(self.file,self.plan,self.out/"v",log)
        self.assertEqual(verdict["status"],"review_record_only")
        (self.out/"v/page-001.png").write_bytes(b'wrong')
        with self.assertRaises(ValueError):
            self.check.review(self.file,self.plan,self.out/"v",log)

    def test_new_check_plan_needs_a_new_reading_of_same_pdf(self):
        self.pdf()
        old=self.render()
        log=self.out/"reading.json"
        receipt=dict(document=old["document"],profile="lab",plan=old["plan"],reviewer="Test",pages=[
            dict(page=1,sha256=old["pages"][0]["sha256"],readback="Trial A / Read 90",
                 judgment="legible",reason="The heading and body text line up.")])
        log.write_text(json.dumps(receipt),encoding="utf8")
        self.spec["anchors"][1].update(keep=True)
        new=self.render("other")
        self.assertEqual(new["document"],old["document"])
        self.assertNotEqual(new["plan"],old["plan"])
        with self.assertRaises(ValueError):
            self.check.review(self.file,self.plan,self.out/"other",log)
        receipt["plan"]=new["plan"]
        receipt["pages"][0]["reason"]="Read and 90 also fit on the same line."
        log.write_text(json.dumps(receipt),encoding="utf8")
        self.assertEqual(self.check.review(self.file,self.plan,self.out/"other",log)["plan"],new["plan"])

    def test_detect_real_defects_in_final_page(self):
        for issue,changes in [('small',dict(pt=6)),('align_left',dict(dx=24)),
                              ('no_ink',dict(white=True)),('below',dict(split=True))]:
            with self.subTest(issue=issue):
                self.pdf(**changes)
                data=self.render(issue)
                self.assertIn(issue,[q["issue"] for q in data["issues"]])
                self.assertEqual(data["status"],"revise")

    def test_one_hidden_minus_sign_invalidates_the_reading(self):
        from reportlab.pdfgen.canvas import Canvas
        self.spec["anchors"][1].update(text="-120",keep=True)
        for hidden in (True,False):
            c=Canvas(str(self.file),pagesize=(595,842))
            c.setFont("Helvetica",22)
            c.drawString(71,760,"Trial A")
            c.setFont("Courier",16)
            if hidden:
                c.setFillColorRGB(1,1,1)
            c.drawString(71,681,"-")
            c.setFillColorRGB(0,0,0)
            c.drawString(80.6,681,"120")
            c.save()
            report=self.render(str(hidden))
            self.assertEqual(report["status"],"revise" if hidden else "read_pages")
            if hidden:
                self.assertIn(dict(issue="no_ink",location="note"),report["issues"])

    def test_missing_expected_text_and_wrong_output_format(self):
        self.pdf()
        self.spec["anchors"][1]["text"]="Not actually present"
        self.spec["profile"]="defense"
        data=self.render()
        self.assertTrue({"missing","orientation"}<=set(q["issue"] for q in data["issues"]))

    def test_unit_split_and_ambiguous_phrase(self):
        from reportlab.pdfgen.canvas import Canvas
        c=Canvas(str(self.file),pagesize=(595,842))
        c.setFont("Helvetica",22)
        c.drawString(71,760,"Trial A")
        c.setFont("Helvetica",12)
        c.drawString(71,681,"Read 90")
        c.drawString(71,660,"cm")
        c.save()
        self.spec["anchors"][1].update(text="90 cm",keep=True)
        data=self.render()
        self.assertIn("split",[q["issue"] for q in data["issues"]])

    def test_unknown_rule_or_missing_check_cannot_succeed(self):
        self.pdf()
        self.spec["relations"][0]["rule"]="pass_everything"
        with self.assertRaises(ValueError):
            self.render()
        self.spec["relations"]=[]
        self.spec["anchors"]=[]
        with self.assertRaises(ValueError):
            self.render()
