"""Build a new editable document, handout or slide deck from verified sections."""
import argparse
import base64
import io
import json
import sys
from html import escape
from pathlib import Path
from json_input import read_json
from concepts import validate_concept, citation, FIELDS


def prepare(source):
    draft = read_json(source)
    if not draft["title"].strip() or not isinstance(draft["sections"], list) or not draft["sections"]:
        raise ValueError("title and sections required")
    lesson = draft.get("kind") == "lesson" or any(
        (set(FIELDS) | {"steps"}) & set(r) for r in draft["sections"])
    terms = set()
    for row in draft["sections"]:
        if not row["title"].strip() or not row["text"].strip():
            raise ValueError("section title and text required")
        if bool(row.get("question")) != bool(row.get("answer")):
            raise ValueError("include both question and answer")
        if lesson:
            validate_concept(row)
            term = row["term"].strip()
            if term in terms:
                raise ValueError("duplicate core concept: " + term)
            terms.add(term)
        if set(row) - set(FIELDS) - {"title", "text", "image", "caption", "source", "question", "answer", "focus", "steps"}:
            raise ValueError("unexpected section keys")
        if "steps" in row and (not isinstance(row["steps"], list) or not row["steps"] or any(
                not isinstance(pair, list) or len(pair) != 2 or not all(
                    isinstance(x, str) and x.strip() for x in pair) for pair in row["steps"])):
            raise ValueError("steps needs pairs of observation and inference")
        if row.get("focus") and not row.get("image"):
            raise ValueError("focus requires image")
        if row.get("image"):
            from PIL import Image, ImageOps
            rel = Path(row["image"])
            if rel.is_absolute() or rel.drive or ".." in rel.parts:
                raise ValueError("image must be located under draft directory")
            file = (source.parent / rel).resolve()
            if not file.is_relative_to(source.parent):
                raise ValueError("outside draft directory")
            if not row.get("caption") or not row.get("source"):
                raise ValueError("image needs a caption and source")
            with Image.open(file) as im:
                if im.format not in ("PNG", "JPEG"):
                    raise ValueError("use PNG or JPEG")
                if getattr(im, "is_animated", False):
                    raise ValueError("use a still image")
                clean = ImageOps.exif_transpose(im).convert("RGBA")
                clean.info.clear()
                dst = io.BytesIO()
                clean.save(dst, format="PNG")
                row["size"], row["mime"], row["bytes"] = clean.size, "png", dst.getvalue()
    return draft


def as_html(draft):
    title = escape(draft["title"])
    links, sections = [], []
    for i, r in enumerate(draft["sections"], 1):
        heading = escape(r["title"])
        links.append(f'<a href="#s{i}">{i:02}　{heading}</a>')
        definition = ""
        if r.get("definition"):
            definition = (f'<div data-core="{escape(r["term"])}">'
                          f'<blockquote data-part="definition">{escape(r["definition"])}</blockquote>'
                          f'<small class="source" data-part="source">{escape(citation(r))}</small>'
                          f'<p class="plain" data-part="plain">{escape(r["plain"])}</p>'
                          f'<p class="event" data-part="event">{escape(r["event"])}</p></div>')
        picture, practice = "", ""
        if "bytes" in r:
            data = base64.b64encode(r["bytes"]).decode()
            caption = escape(r["caption"])
            focus = "<br>" + escape(r["focus"]) if r.get("focus") else ""
            picture = (f'<figure><a href="#img{i}"><img id="img{i}" alt="{caption}" '
                       f'src="data:image/{r["mime"]};base64,{data}"></a><figcaption>{caption}{focus}</figcaption></figure>')
        if r.get("steps"):
            practice = '<ol class="reasoning">' + "".join(
                f'<li><b>{escape(obs)}</b>　{escape(why)}</li>' for obs, why in r["steps"]) + '</ol>'
        if r.get("question"):
            practice += (f'<details><summary>{escape(r["question"])}</summary>'
                        f'<p>{escape(r["answer"])}</p></details>')
        sections.append(f'<section id="s{i}"><h2>{heading}</h2>{definition}<div class="pair">{picture}'
                        f'<p>{escape(r["text"])}</p></div><small>{escape(r.get("source",""))}</small>'
                        f'{practice}</section>')
    base = (Path(__file__).resolve().parents[1] / "assets/lesson.html").read_text(encoding="utf-8")
    return base.replace("@@TITLE@@", title).replace("@@LINKS@@", "".join(links)).replace("@@BODY@@", "".join(sections))


def as_md(draft):
    lines = ["# " + draft["title"]]
    for r in draft["sections"]:
        lines.append("## " + r["title"])
        if r.get("definition"):
            lines.extend(["> " + r["definition"], citation(r), r["plain"], r["event"]])
        if "bytes" in r:
            data = base64.b64encode(r["bytes"]).decode()
            lines.append(f'![{r["caption"]}](data:image/{r["mime"]};base64,{data})')
        lines.extend(r.get(k) for k in ("text", "source", "question", "answer") if r.get(k))
    return "\n\n".join(lines) + "\n"


def as_docx(draft, output):
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.oxml.ns import qn
    d = Document()
    page = d.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = Cm(2.5)
    for key, name, size in [("Normal", "宋体", 12), ("Title", "黑体", 22), ("Heading 1", "黑体", 16),
                            ("Caption", "宋体", 10)]:
        style = d.styles[key]
        style.font.name, style.font.size = "Times New Roman", Pt(size)
        style.element.rPr.rFonts.set(qn("w:eastAsia"), name)
        style.font.color.rgb = RGBColor.from_string("172B43")
    d.styles["Normal"].paragraph_format.line_spacing = 1.5
    d.add_heading(draft["title"], 0)
    for r in draft["sections"]:
        d.add_heading(r["title"], 1)
        if r.get("definition"):
            d.add_paragraph().add_run(r["definition"]).bold = True
            d.paragraphs[-1].paragraph_format.keep_with_next = True
            d.add_paragraph(citation(r), "Caption").paragraph_format.keep_with_next = True
            d.add_paragraph(r["plain"])
            d.add_paragraph(r["event"])
        for line in r["text"].splitlines():
            d.add_paragraph(line)
        if "bytes" in r:
            w, h = r["size"]
            d.add_picture(io.BytesIO(r["bytes"]), width=Cm(min(15, 16*w/h)))
            d.paragraphs[-1].paragraph_format.keep_with_next = True
            d.paragraphs[-1].alignment = 1
            d.add_paragraph(r["caption"], "Caption").alignment = 1
        if r.get("source"):
            d.add_paragraph(r["source"], "Caption")
        if r.get("question"):
            d.add_paragraph(r["question"]).paragraph_format.keep_with_next = True
            d.add_paragraph(r["answer"])
    d.save(output)


def as_slides(draft, output):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_AUTO_SIZE
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    def box(text, left, top, width, height, size, bold=False):
        frame = slide.shapes.add_textbox(*map(Inches, [left, top, width, height])).text_frame
        frame.word_wrap = True
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.text = text
        for p in frame.paragraphs:
            p.font.name, p.font.size, p.font.bold = "Microsoft YaHei", Pt(size), bold
            p.font.color.rgb = RGBColor.from_string("104E92" if bold else "19344A")
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    box(draft["title"], 1, 2.5, 11, 3, 38, True)
    for r in draft["sections"]:
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        box(r["title"], .6, .38, 12, 1, 30, True)
        left = .6
        if "bytes" in r:
            w, h = r["size"]
            factor = min(5.5 / w, 4.1 / h)
            slide.shapes.add_picture(io.BytesIO(r["bytes"]), Inches(.6), Inches(1.65),
                                     Inches(w * factor), Inches(h * factor))
            box(r["caption"], .6, 5.85, 5.6, .77, 14)
            left = 6.45
        lead = [r["definition"], citation(r), r["plain"], r["event"]] if r.get("definition") else []
        body = "\n".join(lead + [r[k] for k in ["text", "question", "answer"] if r.get(k)])
        box(body, left, 1.55, 12.65 - left, 4.95, 21)
        if r.get("source"):
            box(r["source"], .6, 6.73, 12, .64, 12)
    deck.save(output)


def compose(source, output):
    draft = prepare(source.resolve())
    suffix = output.suffix.lower()
    buffer = io.BytesIO()
    if suffix != ".html":
        for section in draft["sections"]:
            for i, (obs, why) in enumerate(section.get("steps", []), 1):
                section["text"] += f"\n{i}. {obs}　{why}"
            if section.get("focus"):
                section["caption"] += "　" + section["focus"]
    if suffix in (".docx", ".pptx"):
        (as_docx if suffix == ".docx" else as_slides)(draft, buffer)
    elif suffix in (".html", ".md"):
        buffer.write((as_html if suffix == ".html" else as_md)(draft).encode("utf-8"))
    else:
        raise ValueError("use .docx .pptx .html or .md")
    with output.open("xb") as f:
        f.write(buffer.getvalue())
    return {"draft": str(output), "sections": len(draft["sections"]), "pending": ["layout", "content"]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    try:
        print(json.dumps(compose(**vars(cli.parse_args()))))
    except Exception as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)
