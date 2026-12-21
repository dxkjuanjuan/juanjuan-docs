"""Black-box tests of portable inspection, evidence and document output."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import base64
import re

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs") / "scripts"


class DocsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def call(self, tool, *args, ok=True):
        script = SCRIPTS / (tool + ".py")
        self.assertTrue(script.is_file(), f"{tool} not implemented")
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *map(str, args)],
                                cwd=self.root, capture_output=True, encoding="utf-8", check=False)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr or result.stdout)
        return json.loads(result.stdout)

    def put(self, name, obj):
        p = self.root / name
        p.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return p

    def test_nested_tables_and_ignored_toc_instruction(self):
        d = Document()
        d.add_paragraph("目　录")
        d.add_paragraph("请按 F9 更新目录")
        inner = d.add_table(1, 1).cell(0, 0).add_table(1, 1)
        inner.cell(0, 0).text = "附录第六题"
        d.sections[0].header.paragraphs[0].text = "课程名称"
        d.save(self.root / "a.docx")
        r = self.call("inspect_doc", "a.docx", "--toc", "--extract", "材料.txt", ok=False)
        self.assertEqual(r["metrics"]["tables"], 2)
        self.assertIn("toc_empty", r["issues"])
        for word in ["附录第六题", "课程名称"]:
            self.assertIn(word, (self.root / "材料.txt").read_text(encoding="utf-8"))

    def test_toc_claim_is_not_page_verification(self):
        d = Document()
        for p in ["目录", "标题\t5"]:
            d.add_paragraph(p)
        d.add_heading("标题", 1)
        d.save(self.root / "a.docx")
        r = self.call("inspect_doc", "a.docx", "--toc")
        self.assertEqual(r["metrics"]["toc_entries"], 1)
        self.assertIn("pagination", r["pending"])

    def test_offline_assets_and_links(self):
        self.put("a.html", '<style>p{background:url(./pic.png)}</style><p id="x"></p>'
                 '<img src="a.png"><div id="x"></div><a href="#absent">go</a>')
        r = self.call("inspect_doc", "a.html", ok=False)
        self.assertTrue({"duplicate_ids", "missing_targets", "linked_assets"} <= set(r["issues"]))
        self.assertGreaterEqual(r["metrics"]["linked_assets"], 2)
        self.put("b.html", '<h1 id="中">题</h1><a href="#%E4%B8%AD">回</a><a href="https://example.org">来源</a>')
        self.assertEqual(self.call("inspect_doc", "b.html")["issues"], [])

    def test_reject_unreadable(self):
        self.put("bad.docx", "not a file")
        self.assertIn("error", self.call("inspect_doc", "bad.docx", ok=False))

    def test_no_leak_of_signed_asset_urls(self):
        self.put("input.html", '<img src="https://example.invalid/x?sign=private-marker">')
        report = self.call("inspect_doc", "input.html", ok=False)
        self.assertNotIn("private-marker", str(report))

    def test_body_tab_does_not_count_as_toc(self):
        d = Document()
        d.add_paragraph("目录")
        d.add_paragraph("F9 更新目录")
        d.add_heading("统计", 1)
        d.add_paragraph("样本数\t99")
        d.save(self.root / "bad.docx")
        self.call("inspect_doc", "bad.docx", "--toc", ok=False)

    def test_empty_toc_field_cannot_reuse_prior_tab(self):
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        d = Document()
        d.add_paragraph("Quantity\t99")
        run = d.add_paragraph().add_run()
        for kind in ("begin", "separate", "end"):
            field = OxmlElement("w:fldChar")
            field.set(qn("w:fldCharType"),kind)
            run._r.append(field)
            if kind == "begin":
                instr = OxmlElement("w:instrText")
                instr.text = ' TOC \\o "1-2" '
                run._r.append(instr)
        d.add_paragraph("正文\t7")
        d.save(self.root / "empty.docx")
        self.call("inspect_doc","empty.docx","--toc",ok=False)

    def test_review_all_sources(self):
        for name in ("a", "b", "result"):
            self.put(name, name)
        self.put("task.json", {"inventory":["one"],"sources":["a","b"],"outputs":["result"],
                               "checks":[{"id":"one","source":"a","output":"result","target":"result",
                                          "location":"p2","method":"read","status":"pass","evidence":"seen"}]})
        self.call("evidence","bind","task.json","state.json")
        self.call("evidence","check","state.json",ok=False)

    def test_strip_image_metadata(self):
        from PIL import Image, PngImagePlugin
        meta = PngImagePlugin.PngInfo()
        meta.add_text("Author", "private-marker")
        Image.new("RGB", (40, 30), "blue").save(self.root / "p.png", pnginfo=meta)
        self.put("d.json", {"title":"x","sections":[{"title":"x","text":"x","image":"p.png",
                                                     "source":"photo","caption":"x"}]})
        self.call("compose","d.json","a.html")
        raw = (self.root / "a.html").read_text(encoding="utf-8")
        self.assertNotIn(b"private-marker", base64.b64decode(re.search('base64,([^"]+)',raw)[1]))

    def test_json_duplicate(self):
        self.put("a.json", '[{"v":1,"v":96},{"v":99}]')
        r = subprocess.run([sys.executable,"-B",str(SCRIPTS/"analysis.py"),"a.json","--y","v",
                            "--unit","%","--threshold","95"], cwd=self.root, capture_output=True)
        self.assertEqual(r.returncode,2,r.stdout)

    def test_render_only_generated_pages(self):
        self.put("unsafe.html", '<script>console.log("bad")</script>')
        self.call("print_pdf", "unsafe.html", "unsafe.pdf", ok=False)
        self.assertFalse((self.root / "unsafe.pdf").exists())

    def test_evidence_binds_versions_and_covers_independent_inventory(self):
        self.put("guide.txt", "A\nB")
        self.put("final.md", "版本一")
        spec = {"sources": ["guide.txt"], "outputs": ["final.md"], "inventory": ["A", "B"],
                "checks": [{"id": "A", "source": "guide.txt", "location": "第一题",
                            "output": "final.md", "target": "第1节", "method": "逐题对照",
                            "status": "pass", "evidence": "式与代入相符"}]}
        self.put("task.json", spec)
        self.call("evidence", "bind", "task.json", "lock.json")
        self.assertIn("B", str(self.call("evidence", "check", "lock.json", ok=False)["issues"]))
        spec["checks"].append(dict(spec["checks"][0], id="B", location="第二题", target="第2节"))
        self.put("task.json", spec)
        self.call("evidence", "bind", "task.json", "second.json")
        self.assertEqual(self.call("evidence", "check", "second.json")["issues"], [])
        self.put("final.md", "版本二")
        self.call("evidence", "check", "second.json", ok=False)
        self.put("final.md", "版本一")
        self.put("guide.txt", "A\nB\nC")
        self.call("evidence", "check", "second.json", ok=False)

    def test_no_pass_on_empty_or_exempt_hard_requirement(self):
        self.put("task.json", {"sources": [], "outputs": [], "checks": [], "inventory": []})
        self.call("evidence", "bind", "task.json", "lock.json", ok=False)
        self.put("req.txt", "A")
        self.put("a.md", "A")
        spec = {"sources":["req.txt"],"outputs":["a.md"],"inventory":["A"],
                "checks":[{"id":"A","source":"req.txt","location":"p1","target":"p2","output":"a.md",
                           "method":"阅读","status":"na","evidence":"打不开"}]}
        self.put("task.json", spec)
        self.call("evidence","bind","task.json","a.json")
        self.call("evidence","check","a.json",ok=False)

    def test_authoring(self):
        from PIL import Image
        Image.new("RGB", (40, 30), "blue").save(self.root / "p.png")
        self.put("draft.json", {"title":"网络基础","sections":[{"title":"比较前缀",
            "text":"只比较左侧的位。 <b>例</b>", "image":"p.png", "caption":"图 1 前缀",
            "source":"自绘","question":"改变条件？","answer":"重新匹配。"}]})
        for ext in ("html", "docx", "md"):
            self.call("compose", "draft.json", "new."+ext)
        s = (self.root/"new.html").read_text(encoding="utf-8")
        self.assertIn("data:image/png;base64,", s)
        self.assertIn("&lt;b&gt;", s)
        self.assertIn("重新匹配", s)
        self.assertEqual(len(Document(self.root/"new.docx").inline_shapes), 1)
        self.assertIn("自绘", (self.root/"new.md").read_text(encoding="utf-8"))
        self.call("compose", "draft.json", "new.docx", ok=False)

    def test_no_unsafe_image(self):
        self.put("s.json", {"title":"x","sections":[{"title":"x","text":"text","image":"../other.png"}]})
        self.call("compose","s.json","x.html",ok=False)
        self.assertFalse((self.root/"x.html").exists())

    def test_editable_slides(self):
        try:
            import pptx
        except ImportError:
            self.skipTest("requires python-pptx")
        self.put("s.json", {"title":"数据","sections":[{"title":"统计","text":"成功 8 次","source":"模拟"}]})
        self.call("compose","s.json","s.pptx")
        slides = pptx.Presentation(self.root/"s.pptx").slides
        self.assertEqual(len(slides), 2)
        self.assertIn("成功 8 次", "".join(s.text for s in slides[1].shapes if s.has_text_frame))
