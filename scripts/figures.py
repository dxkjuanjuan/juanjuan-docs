"""Build a standalone visual, an embed and optional editable Word material from one spec."""
import argparse
import base64
import csv
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import BadZipFile

from json_input import parse_json


def _number(s, location="JSON"):
    try:
        value = float(s)
        precise = Decimal(s)
    except (ValueError, OverflowError, InvalidOperation) as exc:
        raise ValueError(f"{location} 数值格式错误") from exc
    if not precise.is_finite() or not abs(value) <= 1e12 or Decimal(str(value)) != precise:
        raise ValueError(f"{location} 超出范围或会损失精度，请调整单位")
    return value


def _csv_rows(raw, kind):
    if not isinstance(kind, str):
        raise ValueError("图类型须为字符串")
    keys = {"ratio": ["name", "part", "total"], "scale": ["name", "value"],
            "threshold": ["name", "value"]}.get(kind)
    if keys is None:
        raise ValueError("CSV 只用于 ratio、scale 和 threshold")
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, None) != keys:
        raise ValueError("CSV 表头应为 " + ",".join(keys))
    items = []
    for row in reader:
        if len(row) != len(keys) or not row[0].strip():
            raise ValueError(f"CSV 第 {reader.line_num} 行列数或名称有误")
        values = {"name": row[0]}
        for key, value in zip(keys[1:], row[1:]):
            pattern = r"-?[0-9]+(?:\.[0-9]+)?" if kind != "ratio" else r"[0-9]+"
            if not re.fullmatch(pattern, value):
                raise ValueError(f"CSV 第 {reader.line_num} 行 {key} 不是预期数值")
            values[key] = (_number(value, f"第 {reader.line_num} 行 {key}") if kind != "ratio"
                           else int(value))
        items.append(values)
    return items


def _source(path, digests, name):
    if path.stat().st_size > 256 * 1024:
        raise ValueError("请先截出本幅图所需的栏目和行")
    data = path.read_bytes()
    digests[name] = sha256(data).hexdigest()
    return data


def _width(section, png):
    from PIL import Image
    from docx.shared import Cm
    if not all((section.page_width, section.left_margin, section.right_margin)):
        raise ValueError("缺少页面尺寸或页边距，请另取完整模板")
    width = section.page_width - section.left_margin - section.right_margin
    gutter = section.gutter or 0
    if width - gutter < Cm(8):
        raise ValueError("正文栏过窄，请改用单独图页")
    if not section.page_height:
        raise ValueError("缺少目标节纸张高度")
    height = section.page_height - (section.top_margin or 0) - (section.bottom_margin or 0)
    with Image.open(BytesIO(png)) as image:
        max_width = (height-Cm(1.6)) * image.width / image.height
    actual = int(min(width - gutter, Cm(16), max_width))
    if actual < Cm(8):
        raise ValueError("图位高度不足，请改用单独图页")
    return actual


def insert_word(meta, png, out, template=None, anchor="{{figure}}"):
    """Insert only at a unique plain marker in the body of a working copy."""
    from docx import Document
    from lxml.etree import XMLSyntaxError
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Emu, Pt
    from word_layout import create, table_style, header_rule

    if out.exists():
        raise FileExistsError(out)
    break_before = None
    if template:
        if template.suffix.lower() != ".docx" or not re.fullmatch(r"\{\{[-_a-zA-Z0-9]{1,64}\}\}", anchor):
            raise ValueError("仅接受 .docx 工作副本和 {{figure}} 形式的段落占位")
        raw_template = template.read_bytes()
        try:
            doc = Document(BytesIO(raw_template))
        except (BadZipFile, KeyError, ValueError, XMLSyntaxError, IndexError, RuntimeError) as exc:
            raise ValueError("Word 模板无法读取，请检查 DOCX 结构、格式和加密状态") from exc
        markers = [p for p in doc.paragraphs if p.text == anchor]
        # Body text includes nested cells and text boxes not returned by doc.paragraphs.
        count = sum("".join(t.text or "" for t in p.iter(qn("w:t"))).count(anchor)
                    for p in doc._element.body.iter(qn("w:p")))
        if count != 1 or len(markers) != 1:
            raise ValueError("模板需要唯一、独占正文段落的图位")
        marker = markers[0]._p
        break_before = markers[0].paragraph_format.page_break_before
        style, seen = markers[0].style, set()
        while break_before is None and style and style.style_id not in seen:
            seen.add(style.style_id)
            break_before = style.paragraph_format.page_break_before
            style = style.base_style
        allowed = {qn("w:"+s) for s in ("p", "pPr", "r", "rPr", "t")}
        formatting = {qn("w:pPr"), qn("w:rPr")}
        if any(element.tag not in allowed and
               not any(a.tag in formatting for a in element.iterancestors())
               for element in marker.iter()):
            raise ValueError("图位含有域、书签或其他内容，请换用纯文本段落")
        if marker.xpath("./w:pPr/w:sectPr"):
            raise ValueError("不得删除带分节符的图位")
        index = len(marker.xpath("preceding-sibling::w:p[w:pPr/w:sectPr]"))
        if len(doc.sections) != 1 + len(doc._element.body.xpath("./w:p/w:pPr/w:sectPr")):
            raise ValueError("分节结构复杂，请另存单栏图页")
        section = doc.sections[index]
        cols = section._sectPr.xpath("./w:cols")
        if cols and (cols[0].get(qn("w:num"), "1") != "1" or len(cols[0]) > 1):
            raise ValueError("多栏模板请按实际栏宽手工嵌图")
    else:
        doc = create({"kind": "report", "title": meta["title"], "sections": []})
        marker = doc.add_paragraph()._p
        section = doc.sections[0]
    width = _width(section, png)

    from docx.enum.style import WD_STYLE_TYPE

    def local_style(name):
        if name and name in doc.styles and doc.styles[name].type == WD_STYLE_TYPE.PARAGRAPH:
            return doc.styles[name]
        return None

    def paragraph(text="", style=None, keep=True):
        p = doc.add_paragraph(text, local_style(style))
        p.paragraph_format.keep_with_next = keep
        marker.addprevious(p._p)
        return p

    first = meta["states"][0]
    question = paragraph(meta["question"])
    if break_before is not None:
        question.paragraph_format.page_break_before = break_before
    art = paragraph()
    art.alignment = 1
    art.paragraph_format.line_spacing = 1.0
    art.paragraph_format.left_indent = art.paragraph_format.right_indent = Pt(0)
    art.paragraph_format.first_line_indent = Pt(0)
    art.paragraph_format.space_before = art.paragraph_format.space_after = Pt(0)
    picture = art.add_run().add_picture(BytesIO(png), width=Emu(width))
    desc = meta["title"] + "。" + first["name"] + " " + first["readout"] + "。" + first["explanation"]
    picture._inline.docPr.set("descr", desc + " " + meta["legend"])
    caption = paragraph(meta["title"] + "（" + meta["mode"] + "，" + first["name"] + "）", "Caption")
    caption.alignment = 1
    paragraph(meta["legend"], "Evidence Note")
    table = doc.add_table(rows=0, cols=3)
    table.autofit = False
    weights = (.26, .29, .45) if meta.get("kind") == "threshold" else (.21, .29, .50)
    for column, ratio in zip(table.columns, weights):
        column.width = Emu(int(width * ratio))
    table_style(table, "172E36")
    records = [("条件", "读数", "判断依据")]
    records += [(s["name"], s["readout"], s["explanation"]) for s in meta["states"]]
    for n, record in enumerate(records):
        row = table.add_row()
        prop = row._tr.get_or_add_trPr()
        prop.append(OxmlElement("w:cantSplit"))
        if not n:
            prop.append(OxmlElement("w:tblHeader"))
        for col, (cell, text, ratio) in enumerate(zip(row.cells, record, weights)):
            cell.width = Emu(int(width * ratio))
            if not n:
                header_rule(cell, "172E36")
            p = cell.paragraphs[0]
            if (cell_style := local_style("Table Text")) is not None:
                p.style = cell_style
            p.paragraph_format.keep_with_next = not n
            p.paragraph_format.left_indent = p.paragraph_format.right_indent = Pt(0)
            p.paragraph_format.first_line_indent = Pt(0)
            if n and col == 0 and meta.get("kind") == "threshold":
                text = text.replace(" · ", "\n")
            run = p.add_run(text)
            run.bold = not n
            run.font.size = Pt(10.5)
    marker.addprevious(table._tbl)
    paragraph(meta["limit"], "Evidence Note")
    paragraph("依据　" + meta["source"], "Evidence Note", keep=False)
    marker.getparent().remove(marker)
    result = BytesIO()
    doc.save(result)
    with out.open("xb") as stream:
        stream.write(result.getvalue())
    return sha256(raw_template).hexdigest() if template else None


def produce(source, output, *, data=None, word=False, template=None, anchor="{{figure}}", dark=False):
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    inputs = {}
    spec = parse_json(_source(source, inputs, "spec").decode("utf-8-sig"), parse_float=_number)
    if not isinstance(spec, dict):
        raise ValueError("输入须为一个图的对象")
    if data:
        if "rows" in spec:
            raise ValueError("使用 CSV 时请移除内嵌 rows 并核对题名、出处和问题")
        spec["rows"] = _csv_rows(_source(data, inputs, "csv"), spec.get("kind"))
        ref = spec.get("source")
        if not isinstance(ref, str) or ref.count("{{csv}}") != 1:
            raise ValueError("外部数据的出处需有一个 {{csv}}，用实际文件名标出本次来源，另查标题和问题")
        spec["source"] = ref.replace("{{csv}}", data.name)
    elif isinstance(spec.get("source"), str) and "{{csv}}" in spec["source"]:
        raise ValueError("出处要求 CSV，请同时传入 --data")
    word = word or bool(template)
    cmd = ["node", str(Path(__file__).with_name("figure") / "build.mjs")]
    if word:
        cmd.append("--word")
    if dark:
        cmd.append("--dark")
    result = subprocess.run(cmd, input=json.dumps(spec, allow_nan=False).encode(), capture_output=True,
                            timeout=90, check=False)
    if result.returncode:
        raise ValueError(result.stderr.decode("utf8", errors="replace").strip()[:600])
    files = parse_json(result.stdout.decode())
    model = files["report"]
    model["inputs"] = inputs
    paths = {"html": "figure.html", "svg": "first.svg", "fragment": "fragment.html",
             "css": "figure.css", "js": "use.js"}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "build"
        stage.mkdir()
        for key, path in paths.items():
            (stage / path).write_bytes(files[key].encode())
        if word:
            png = base64.b64decode(files["png"], validate=True)
            (stage / "first.png").write_bytes(png)
            used = insert_word(model, png, stage / "figure.docx", template, anchor)
            if used:
                inputs["template"] = used
        (stage / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf8")
        model["outputs"] = {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(stage.iterdir())}
        (stage / "model.json").write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf8")
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        os.rename(stage, output)
    return model


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--data", type=Path)
    cli.add_argument("--word", action="store_true")
    cli.add_argument("--template", type=Path)
    cli.add_argument("--anchor", default="{{figure}}")
    cli.add_argument("--dark", action="store_true")
    try:
        model = produce(**vars(cli.parse_args()))
    except ImportError:
        cli.error("Word 输出需 Pillow、python-docx 与 lxml，请检查 requirements.txt")
    except (ValueError, OSError, csv.Error, subprocess.TimeoutExpired) as exc:
        cli.error(str(exc))
    print(model["title"], len(model["states"]), "个状态已生成，需核对内容、来源与最终版面")


if __name__ == "__main__":
    main()
