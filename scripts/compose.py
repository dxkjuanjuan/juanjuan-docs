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
from profiles import apply_profile


def validate_table(row):
    grid = row["table"]
    if row.get("image") or row.get("focus"):
        raise ValueError("use one image or one native table per draft section")
    if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("lead_in","caption","source")):
        raise ValueError("native table needs lead_in, caption and source")
    if not isinstance(grid, dict) or set(grid) - {"numeric"} != {"headers","rows"}:
        raise ValueError("table requires headers and rows")
    headings, values = grid["headers"], grid["rows"]
    if not isinstance(headings, list) or not headings or not isinstance(values, list) or not values:
        raise ValueError("empty table")
    cols = grid.get("numeric", [])
    if (not isinstance(cols, list) or any(type(c) is not int or not 1 <= c <= len(headings) for c in cols)
            or len(set(cols)) != len(cols)):
        raise ValueError("numeric 需要不重复的列号，从 1 开始")
    for line in [headings, *values]:
        if (not isinstance(line, list) or len(line) != len(headings) or
                any(not isinstance(cell,str) or not cell.strip() or "\n" in cell or "\r" in cell for cell in line)):
            raise ValueError("provide explicit, single-line text or marked missing values for each cell")


def html_table(row):
    grid = row["table"]
    def cells(line, tag):
        values = []
        for n, s in enumerate(line, 1):
            attrs = ' scope="col"' if tag == "th" else ""
            if n in grid.get("numeric", []):
                attrs += ' style="text-align:right"'
            values.append(f"<{tag}{attrs}>{escape(s)}</{tag}>")
        return "".join(values)
    headers = cells(grid["headers"], "th")
    rows = "".join("<tr>"+cells(line, "td")+"</tr>" for line in grid["rows"])
    return (f'<p class="lead-in">{escape(row["lead_in"])}</p>'
            f'<div class="scroll" role="region" tabindex="0" aria-label="{escape(row["caption"])}">'
            f'<table><caption>{escape(row["caption"])}</caption><thead><tr>{headers}</tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


def md_table(row):
    def cells(values):
        return "| " + " | ".join(c.replace("|",r"\|") for c in values) + " |"
    grid = row["table"]
    return [row["lead_in"], row["caption"], "\n".join([cells(grid["headers"]),
        cells(["---:" if n in grid.get("numeric", []) else "---"
               for n in range(1, len(grid["headers"])+1)]), *(cells(r) for r in grid["rows"])])]


def docx_table(doc, row):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from word_layout import header_rule, table_style
    grid = row["table"]
    doc.add_paragraph(row["lead_in"], "Reading Cue").paragraph_format.keep_with_next = True
    cap = doc.add_paragraph(row["caption"], "Caption")
    cap.paragraph_format.keep_with_next = True
    cap.alignment = 1
    table = doc.add_table(rows=0,cols=len(grid["headers"]))
    ink = str(doc.styles["Heading 1"].font.color.rgb)
    table_style(table, ink)
    for n, line in enumerate([grid["headers"], *grid["rows"]]):
        tr = table.add_row()
        tr._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if n == 0:
            tr._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for col, (cell,value) in enumerate(zip(tr.cells,line), 1):
            p = cell.paragraphs[0]
            if col in grid.get("numeric", []):
                p.alignment = 2
            p.style = "Table Text"
            if n == 0:
                p.paragraph_format.keep_with_next = True
            run = p.add_run(value)
            run.bold = n == 0
            if n == 0:
                header_rule(cell, ink)


def prepare(source):
    draft = read_json(source)
    apply_profile(draft)
    if not draft["title"].strip() or not isinstance(draft["sections"], list) or not draft["sections"]:
        raise ValueError("title and sections required")
    lesson = draft.get("kind") == "lesson" or (
        draft.get("kind") != "report" and any(
            (set(FIELDS) | {"steps", "url"}) & set(r) for r in draft["sections"]))
    terms = set()
    for row in draft["sections"]:
        if not row["title"].strip() or not row["text"].strip():
            raise ValueError("section title and text required")
        if bool(row.get("question")) != bool(row.get("answer")):
            raise ValueError("include both question and answer")
        if lesson or (set(FIELDS) | {"url"}) & set(row):
            validate_concept(row)
            term = row["term"].strip()
            if term in terms:
                raise ValueError("duplicate core concept: " + term)
            terms.add(term)
        if set(row) - set(FIELDS) - {"title", "text", "image", "caption", "url", "source", "question", "answer", "focus", "steps", "lead_in", "point", "table"}:
            raise ValueError("unexpected section keys")
        if "steps" in row and (not isinstance(row["steps"], list) or not row["steps"] or any(
                not isinstance(pair, list) or len(pair) != 2 or not all(
                    isinstance(x, str) and x.strip() for x in pair) for pair in row["steps"])):
            raise ValueError("steps needs pairs of observation and inference")
        if "table" in row:
            validate_table(row)
        elif (row.get("focus") or row.get("lead_in")) and not row.get("image"):
            raise ValueError("focus and lead_in require image")
        for key in ("lead_in", "point", "focus"):
            if key in row and (not isinstance(row[key], str) or not row[key].strip()):
                raise ValueError(f"empty or invalid {key}")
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
            ref = escape(citation(r))
            if r.get("url"):
                ref = f'<a href="{escape(r["url"])}" target="_blank" rel="noopener noreferrer">{ref}</a>'
            definition = (f'<div data-core="{escape(r["term"])}">'
                          f'<blockquote data-part="definition">{escape(r["definition"])}</blockquote>'
                          f'<small class="source" data-part="source">{ref}</small>'
                          f'<p class="plain" data-part="plain">{escape(r["plain"])}</p>'
                          f'<p class="event" data-part="event">{escape(r["event"])}</p></div>')
        picture, practice = html_table(r) if "table" in r else "", ""
        if "bytes" in r:
            data = base64.b64encode(r["bytes"]).decode()
            caption = escape(r["caption"])
            focus = "<br>" + escape(r["focus"]) if r.get("focus") else ""
            lead = f'<p class="lead-in">{escape(r["lead_in"])}</p>' if r.get("lead_in") else ""
            picture = (f'{lead}<figure><a href="#img{i}" aria-label="放大 {caption}"><img id="img{i}" alt="{caption}" '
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
    import re
    values = {"TITLE": title, "LINKS": "".join(links), "BODY": "".join(sections)}
    return re.sub(r"@@(TITLE|LINKS|BODY)@@", lambda m: values[m[1]], base)


def as_md(draft):
    lines = ["# " + draft["title"]]
    for r in draft["sections"]:
        lines.append("## " + r["title"])
        if r.get("definition"):
            ref = citation(r)
            if r.get("url"):
                ref += " <" + r["url"] + ">"
            lines.extend(["> " + r["definition"], ref, r["plain"], r["event"]])
        if "table" in r:
            lines.extend(md_table(r))
        if "bytes" in r:
            if r.get("lead_in"):
                lines.append(r["lead_in"])
            data = base64.b64encode(r["bytes"]).decode()
            lines.append(f'![{r["caption"]}](data:image/{r["mime"]};base64,{data})')
        lines.extend(r.get(k) for k in ("text", "source", "question", "answer") if r.get(k))
    return "\n\n".join(lines) + "\n"


def add_docx_source(doc, row):
    """Use a normal link relationship. No remote template or auto-updating field."""
    p = doc.add_paragraph(style="Evidence Note")
    p.paragraph_format.keep_with_next = True
    if not row.get("url"):
        p.add_run(citation(row))
        return
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    link = OxmlElement('w:hyperlink')
    link.set(qn('r:id'), p.part.relate_to(row["url"], RT.HYPERLINK, is_external=True))
    run = p.add_run(citation(row))
    run.underline = True
    run.font.color.rgb = doc.styles["Heading 1"].font.color.rgb
    link.append(run._r)
    p._p.append(link)


def as_docx(draft, output):
    from docx.shared import Cm, Pt
    from word_layout import create, step
    d = create(draft)
    for r in draft["sections"]:
        d.add_heading(r["title"], 1)
        if r.get("definition"):
            d.add_paragraph(r["definition"], "Definition")
            d.paragraphs[-1].paragraph_format.keep_with_next = True
            add_docx_source(d, r)
            d.add_paragraph(r["plain"])
            d.add_paragraph(r["event"])
        if "table" in r:
            docx_table(d, r)
        if "bytes" in r:
            if r.get("lead_in"):
                d.add_paragraph(r["lead_in"], "Reading Cue").paragraph_format.keep_with_next = True
            w, h = r["size"]
            d.add_picture(io.BytesIO(r["bytes"]), width=Cm(min(15, 16*w/h)))
            d.paragraphs[-1].paragraph_format.keep_with_next = True
            d.paragraphs[-1].alignment = 1
            d.add_paragraph(r["caption"], "Caption").alignment = 1
            if r.get("focus"):
                d.add_paragraph(r["focus"], "Evidence Note").paragraph_format.keep_with_next = True
        for index, line in enumerate(r["text"].splitlines()):
            paragraph = d.add_paragraph(line)
            if draft.get('profile') == 'paper':
                paragraph.paragraph_format.first_line_indent = Pt(24)
            if index == 0 and ("table" in r or "bytes" in r):
                paragraph.paragraph_format.space_before = Pt(7)
        for i, (obs, why) in enumerate(r.get("steps", []), 1):
            step(d, i, obs, why)
        if r.get("source"):
            d.add_paragraph(r["source"], "Evidence Note")
        if r.get("question"):
            d.add_paragraph(r["question"], "Question").paragraph_format.keep_with_next = True
            d.add_paragraph(r["answer"], "Answer")
    d.save(output)


def as_slides(draft, output):
    from slides import as_slides as make_slides
    make_slides(draft, output)


def compose(source, output):
    draft = prepare(source.resolve())
    suffix = output.suffix.lower()
    apply_profile(draft, suffix)
    buffer = io.BytesIO()
    if suffix in (".md", ".pptx"):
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
