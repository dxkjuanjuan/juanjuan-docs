"""Read back the embedded pixels, viewport and provenance before trusting an excerpt."""
import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

from lxml import html
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"
sys.path.insert(0, str(BASE / "scripts"))


def sample(fmt="PNG", **options):
    buf = BytesIO()
    img = Image.new("RGB", (120, 90), "white")
    img.putpixel((64, 45), (17, 93, 112))
    img.save(buf, fmt, **options)
    return buf.getvalue()


def note(raw):
    return dict(key="page-5-a", title="量筒示意", box=[40, 25, 50, 45],
                question="在刻度线上看见几处颜色变化？", source="绘制样本 <A> 第 5 行",
                alt="中央有一个深色标记", explanation="白色背景上有一个深蓝点。再对照原图。",
                sha256=hashlib.sha256(raw).hexdigest())


class Focus(unittest.TestCase):
    def test_crop_without_resampling(self):
        from focus import frame
        for fmt, mime in (("JPEG", "jpeg"), ("PNG", "png")):
            raw = sample(fmt)
            data = note(raw)
            part = frame(raw, data)
            self.assertEqual(part.count("base64,"), 1)
            item = html.fromstring(part)
            self.assertEqual(item.attrib["data-focus"], data["key"])
            self.assertEqual(item.attrib["data-window"], "40,25,50,45")
            self.assertEqual(item.attrib["data-digest"], data["sha256"])
            self.assertEqual(item.xpath(".//img/@alt"), [data["alt"]])
            url, = item.xpath(".//img/@src")
            self.assertTrue(url.startswith(f"data:image/{mime};base64,"))
            self.assertEqual(base64.b64decode(url.split(",")[1]), raw)
            self.assertEqual(item.xpath(".//button[@hidden]/@type"), ["button"])
            positions = [part.index(data["question"]), part.index("<img"),
                         part.index("绘制样本 &lt;A&gt;"), part.index(data["explanation"])]
            self.assertEqual(positions, sorted(positions))

    def test_bounds_types_and_provenance(self):
        from focus import frame
        raw = sample()
        for change in [{"box": box} for box in ([-1, 1, 2, 3], [0, 0, 121, 80],
                        [119, 88, 2, 2], [0, 0, 3, 91], [0, 1, 0, 5],
                        [True, 0, 30, 15], [3, 4, 50.5, 60], [1, 5], "1,2,3,4")] + [
                            {"sha256": "0"*64}, {"key": 'x"></p>'}, {"source": "  "},
                            {"title": None}, {"alt": ""}, {"explanation": "\n"},
                            {"question": "\u200b"}, {"soure": "typo"}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                frame(raw, {**note(raw), **change})
        frame(raw, {**note(raw), "box": [0, 0, 120, 90]})
        self.assertIn("&lt;img", frame(raw, {**note(raw), "title": '<img src=x onerror="alert(1)">'}))

    def test_untrusted_images(self):
        from focus import frame
        exif = Image.Exif()
        exif[274] = 6
        for raw in (sample("JPEG", exif=exif), sample("GIF"), sample()[:42], b"<svg/>"):
            with self.assertRaises(ValueError):
                frame(raw, note(raw))

    def test_png_integrity(self):
        from focus import frame
        raw = sample()
        pos = raw.index(b"IDAT")
        crc = pos + 4 + int.from_bytes(raw[pos-4:pos], "big")
        damaged = raw[:crc] + bytes([raw[crc] ^ 1]) + raw[crc + 1:]
        jpeg = sample("JPEG")
        for data in (raw[:-12], raw[:-4], damaged, raw + raw, jpeg + jpeg, jpeg + b"end"):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                frame(data, note(data))

    def test_read_back_bound_region(self):
        from focus import frame, verify
        raw = sample()
        data = note(raw)
        part = frame(raw, data)
        verify(html.fromstring(part), data)
        for old, new in (("left:-80.", "left:-70."), ("width:240.", "width:250."),
                         ("50/45", "50/46"), ('height="90"', 'height="80"'),
                         ("白色", "灰色"), ("&lt;A&gt;", "&lt;B&gt;"), ("data-focus=", "data-ignored=")):
            changed = part.replace(old, new)
            self.assertNotEqual(changed, part)
            with self.subTest(old=old), self.assertRaises(ValueError):
                verify(html.fromstring(changed), data)

    def test_reject_occlusion_or_lost_styles_in_the_fragment(self):
        from focus import frame, verify
        raw=sample()
        data=note(raw)
        part=frame(raw,data)
        for old,new in [('class="jj-frame"',''), ('data-readout','data-readout style="opacity:0"'),
                        ('白色','<span hidden>白</span>色'),('class="jj-window"','hidden class="jj-window"'),
                        ('</strong>', '</strong>反转'),('<img ', '<img hidden '),('data-look','data-look hidden')]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                verify(html.fromstring(part.replace(old,new)),data)

    def test_build_and_read_back(self):
        from focus import build
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = sample()
            src = root / "原图.png"
            src.write_bytes(raw)
            job, dest = root / "说明.json", root / "印样"
            job.write_text(json.dumps(note(raw)), "utf8")
            build(src, job, dest)
            book = (dest / "read.html").read_text("utf8")
            self.assertIn((dest / "fragment.html").read_text("utf8"), book)
            self.assertNotIn(str(root), book)
            self.assertIn("showModal", book)
            self.assertIn("@media print", book)
            self.assertEqual(src.read_bytes(), raw)
            record = json.loads((dest / "reading-item.json").read_text("utf8"))
            spec = note(raw)
            self.assertEqual(record, dict(caption=spec["title"], before=spec["question"],
                                          after=spec["explanation"], minWidth=None,
                                          focus={k: spec[k] for k in ("alt", "source", "key", "box", "sha256")}))
            with self.assertRaises(FileExistsError):
                build(src, job, dest)
            job.write_text('{"key":"one","key":"two"}', "utf8")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                build(src, job, root / "another")
            self.assertFalse((root / "another").exists())


if __name__ == "__main__":
    unittest.main()
