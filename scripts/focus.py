"""Make an offline, readable excerpt from a reviewed original and its reading notes."""
import argparse
import json
import base64
from hashlib import sha256
from html import escape
from io import BytesIO
from pathlib import Path
import re
import unicodedata

from PIL import Image
from json_input import read_json

ASSETS = Path(__file__).resolve().parents[1] / "assets/review"
TEXT = ("key", "title", "question", "source", "alt", "explanation", "sha256")
LIMIT = 24 * 1024 * 1024


def _text(value, key):
    if (not isinstance(value, str)
            or not any(c.isprintable() and not c.isspace() for c in value)
            or any(unicodedata.category(c) in ("Cs", "Cc") for c in value)):
        raise ValueError(f"{key} 需要可读的单行文本")
    return escape(value.strip())


def _end_of_image(raw, fmt):
    """Require one outer image. This does not strip EXIF, thumbnails or other metadata."""
    if fmt == "PNG":
        pos = 8
        while pos + 12 <= len(raw):
            size = int.from_bytes(raw[pos:pos+4], "big")
            tag = raw[pos+4:pos+8]
            pos += 12 + size
            if tag == b"IEND":
                if size or not raw.endswith(b"IEND\xaeB\x60\x82"):
                    break
                return pos
    elif fmt == "JPEG":
        # Length-delimited sections may themselves contain thumbnails. In the
        # scan data, escaped FF bytes and restart markers do not end a scan.
        pos = 2
        while pos < len(raw):
            if raw[pos] != 255:
                break
            while pos < len(raw) and raw[pos] == 255:
                pos += 1
            if pos >= len(raw):
                break
            marker = raw[pos]
            pos += 1
            if marker == 0xD9:
                return pos
            if marker == 1:
                continue
            size = int.from_bytes(raw[pos:pos+2], "big")
            if size < 2:
                break
            pos += size
            if marker == 0xDA:
                next_marker = re.compile(b"\xff[^\x00\xff\xd0-\xd7]").search(raw, pos)
                if next_marker is None:
                    break
                pos = next_marker.start()
    raise ValueError("图片缺少完整的结束标记")


def _image(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= LIMIT:
        raise ValueError("单幅图片须为不超过 24 MiB 的字节串")
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG"]) as img:
            width, height = img.size
            if max(width, height) > 16384 or width * height > 25000000:
                raise ValueError("像素过多，请选用更小的图片")
            if _end_of_image(raw, img.format) != len(raw):
                raise ValueError("图片有尾随数据，需核对来源")
            img.verify()
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG"]) as img:
            if getattr(img, "is_animated", False) or img.getexif().get(274, 1) != 1:
                raise ValueError("请使用无方向变换的静态图")
            img.load()
            return width, height, Image.MIME[img.format]
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("需要能完整解码的 PNG 或 JPEG") from exc


def _cap(w, h):
    return min(900, round(2.2*w), max(1, round(740*w/h)))


def frame(raw, spec):
    """Return one figure. The entire original is embedded, including out-of-view pixels."""
    if not isinstance(spec, dict) or set(spec) != set(TEXT) | {"box"}:
        raise ValueError("请对照读图说明检查字段是否缺失或拼错")
    t = {k: _text(spec[k], k) for k in TEXT}
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", spec["key"]):
        raise ValueError("图号只用字母、数字、连字符与下划线，以字母或数字开头")
    if not isinstance(raw, bytes) or sha256(raw).hexdigest() != spec["sha256"].lower():
        raise ValueError("与核图时的 SHA-256 不符，请重新核对图、框和读数")
    width, height, mime = _image(raw)
    box = spec["box"]
    if not isinstance(box, list) or len(box) != 4 or any(type(i) is not int for i in box):
        raise ValueError("box 应为原图左、上、宽、高四个整像素数")
    x, y, w, h = box
    if not (0 <= x < x + w <= width and 0 <= y < y + h <= height):
        raise ValueError("选区为空或超出原图")
    area = ",".join(map(str, box))
    coords = f"width:{100*width/w:.9f}%;left:{-100*x/w:.9f}%;top:{-100*y/h:.9f}%"
    data = base64.b64encode(raw).decode("ascii")
    # A tall selection should still fit the printed page. The original remains zoomable.
    cap = _cap(w, h)
    return f'''<figure class="jj-frame" data-focus="{t['key']}" data-window="{area}" data-digest="{t['sha256'].lower()}">
<p data-look>{t['question']}</p>
<div class="jj-window" style="aspect-ratio:{w}/{h};max-width:{cap}px">
<img width="{width}" height="{height}" loading="lazy" alt="{t['alt']}" style="{coords}" src="data:{mime};base64,{data}">
</div>
<figcaption><strong>{t['title']}</strong><span>{t['source']}</span>
<button type="button" hidden data-open-frame aria-label="查看原图，{t['title']}">查看原图</button></figcaption>
<p data-readout>{t['explanation']}</p>
</figure>'''


def verify(element, spec):
    """Read back one authored lxml figure. This does not check the surrounding CSS or the claims."""
    def require(ok, label):
        if not ok:
            raise ValueError(f"图 {spec['key']} 复核失败，{label}")

    def only(query):
        found = element.xpath(query)
        require(len(found) == 1, query)
        return found[0]

    def styles(el):
        terms = [v.split(":", 1) for v in el.get("style", "").split(";") if v]
        require(all(len(v) == 2 for v in terms) and len(terms) == len(dict(terms)), "样式重复或缺失")
        return dict(terms)

    require(element.get("class") == "jj-frame", "缺失选区样式")
    require(set(element.attrib) == {"class", "data-focus", "data-window", "data-digest"}, "额外属性")
    require(list(child.tag for child in element) == ["p", "div", "figcaption", "p"], "读图内容结构")
    expected = ((element[0], {"data-look"}), (element[1], {"class", "style"}),
                (element[2], set()), (element[3], {"data-readout"}))
    for node, attrs in expected:
        require(set(node.attrib) == attrs, "图文顺序或可见性")
    require([child.tag for child in element[1]] == ["img"] and
            [child.tag for child in element[2]] == ["strong", "span", "button"], "图与出处结构")
    for node in element.iter():
        require(not (node.tail or "").strip(), "多余文字")
        if len(node):
            require(node in (element, element[1], element[2]) and not (node.text or "").strip(), "需要纯文本")
    require(not element[2][0].attrib and not element[2][1].attrib, "图题或来源不可读")
    require(set(element[1][0].attrib) == {"src", "style", "width", "height", "loading", "alt"},
            "图片属性变更")
    require(set(element[2][2].attrib) == {"type", "hidden", "data-open-frame", "aria-label"} and
            element[2][2].get("type") == "button" and element[2][2].text == "查看原图", "原图按钮")
    require(element.tag == "figure" and element.get("data-focus") == spec["key"], "图号")
    require(element.get("data-digest") == spec["sha256"].lower(), "摘要")
    img = only("./div[@class='jj-window']/img")
    require(not img.get("srcset") and only(".//img") is img, "图像来源")
    src = img.get("src", "")
    head, _, encoded = src.partition(",")
    raw = base64.b64decode(encoded, validate=True)
    require(sha256(raw).hexdigest() == spec["sha256"].lower(), "原图不同")
    width, height, mime = _image(raw)
    require(head == f"data:{mime};base64", "图片类型")
    require((img.get("width"), img.get("height")) == (str(width), str(height)), "原图尺寸")
    viewport, image = styles(img.getparent()), styles(img)
    require(set(viewport) == {"aspect-ratio", "max-width"} and
            set(image) == {"width", "left", "top"}, "显示参数")
    require(all(re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?%", v) for v in image.values()), "百分比")
    x, y, w, h = spec["box"]
    require(element.get("data-window") == f"{x},{y},{w},{h}", "标记区域")
    require(viewport["aspect-ratio"] == f"{w}/{h}", "选区宽高")
    require(viewport["max-width"] == f"{_cap(w, h)}px", "选区限宽")
    # Convert the displayed percentages back to source pixels, independently of the encoder.
    recovered = [float(image[k][:-1]) * m / 100
                 for k, m in (("left", -w), ("top", -h), ("width", w))]
    require(all(abs(have-want) < .001 for have, want in zip(recovered, (x, y, width))), "显示位置")
    for query, k in (("./p[@data-look]", "question"), ("./figcaption/strong", "title"),
                     ("./figcaption/span", "source"), ("./p[@data-readout]", "explanation")):
        require(only(query).text_content() == spec[k].strip(), k)
    require(img.get("alt") == spec["alt"].strip(), "替代文字")
    require(element[2][2].get("aria-label") == "查看原图，" + spec["title"].strip(), "原图说明")


def build(image, job, output):
    """Write a new self-contained reader plus embeddable files. No external URL or file lookup in JSON."""
    if output.exists():
        raise FileExistsError(output)
    if image.stat().st_size > LIMIT or job.stat().st_size > 65536:
        raise ValueError("输入超过单幅图或说明的大小限制")
    from lxml import html
    spec = read_json(job)
    part = frame(image.read_bytes(), spec)
    verify(html.fromstring(part, parser=html.HTMLParser(huge_tree=True)), spec)
    css = (ASSETS / "focus.css").read_text("utf8")
    js = (ASSETS / "focus.js").read_text("utf8")
    page = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>对照原图</title><style>
body{{background:#fffefa;color:#142d39;font:17px/1.8 "Microsoft YaHei",sans-serif}}
main{{width:min(100% - 24px,44em);margin:3rem auto}}
{css}</style></head><body><main>{part}</main><script>{js}</script></body></html>'''
    output.mkdir(parents=True)
    record = dict(caption=spec["title"].strip(), before=spec["question"].strip(),
                  after=spec["explanation"].strip(), minWidth=None,
                  focus={k: spec[k].strip() if isinstance(spec[k], str) else spec[k]
                         for k in ("key", "box", "sha256", "alt", "source")})
    with (output / "reading-item.json").open("x", encoding="utf8", newline="\n") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    for name, body in (("fragment.html", part), ("focus.css", css),
                       ("focus.js", js), ("read.html", page)):
        with (output / name).open("x", encoding="utf8", newline="\n") as stream:
            stream.write(body)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("image", "job", "output"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    try:
        build(args.image, args.job, args.output)
    except (ValueError, OSError) as error:
        cli.error(f"无法生成读图页。{error}")
