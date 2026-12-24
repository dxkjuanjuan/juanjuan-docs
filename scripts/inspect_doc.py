"""Read-only document inventory. No Office execution or network requests."""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile

from lxml import etree, html


def fingerprint(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FORMULA_REVIEW = "〔公式需核对原件〕"


def math_text(node):
    """Linearize a small explicit OMML subset. Never join 2 and exponent 12 into 212."""
    if node is None:
        return FORMULA_REVIEW
    name = etree.QName(node).localname
    if name == "t":
        return node.text or ""
    if name.endswith("Pr") or name in {"ctrlPr", "argPr"}:
        return ""
    if name in {"oMath","e","r","sup","sub","num","den"}:
        return "".join(math_text(c) for c in node if isinstance(c.tag, str))
    def part(tag):
        return math_text(node.find(MATH + tag))
    if name in {"sSup","sSub","sSubSup"}:
        value = part("e")
        if node.find(MATH + "sub") is not None:
            value += "_(" + part("sub") + ")"
        if node.find(MATH + "sup") is not None:
            value += "^(" + part("sup") + ")"
        return value
    if name == "f":
        return "(" + part("num") + ")/(" + part("den") + ")"
    if name == "d":
        def char(kind, default):
            field = node.find(f"{MATH}dPr/{MATH}{kind}Chr")
            return field.get(MATH + "val", default) if field is not None else default
        items = [math_text(e) for e in node.findall(MATH + "e")]
        return char("beg", "(") + char("sep", "|").join(items) + char("end", ")")
    return FORMULA_REVIEW


def word_paragraph(paragraph):
    """Keep paragraph boundaries, line breaks and formula order, even in tables."""
    def read(node):
        if node.tag == WORD + "t":
            return node.text or ""
        if node.tag in {WORD + "br", WORD + "cr"}:
            return "\n"
        if node.tag == WORD + "tab" and not node.attrib:
            return "\t"
        if node.tag == WORD + "r":
            run = "".join(read(c) for c in node if c.tag != WORD + "rPr")
            vert = node.find(WORD + "rPr/" + WORD + "vertAlign")
            align = vert.get(WORD + "val") if vert is not None else None
            if run and align in {"superscript", "subscript"}:
                return ("^(" if align == "superscript" else "_(") + run + ")"
            return run
        if node.tag == MATH + "oMath":
            return math_text(node)
        if node.tag in {WORD + "p", WORD + "del", WORD + "moveFrom", WORD + "pPr"}:
            return ""
        return "".join(read(c) for c in node)
    return "".join(read(c) for c in paragraph).strip()


def toc_results(paragraphs, ns):
    """Read only the displayed result of a TOC, including nested PAGEREF fields."""
    w = "{" + ns["w"] + "}"
    stack, lines = [], []
    for p in paragraphs:
        fragments = []
        for node in p.iter():
            if node.tag == w + "fldChar":
                kind = node.get(w + "fldCharType")
                if kind == "begin":
                    stack.append(["", False])
                elif kind == "separate" and stack:
                    stack[-1][1] = bool(re.match(r"^\s*TOC\b", stack[-1][0], re.I))
                elif kind == "end" and stack:
                    stack.pop()
            elif node.tag == w + "instrText" and stack:
                stack[-1][0] += node.text or ""
            elif node.tag in (w + "t", w + "tab") and (
                    any(item[1] for item in stack) or any(
                        re.match(r"^\s*TOC\b", f.get(w + "instr", ""), re.I)
                        for f in node.iterancestors(w + "fldSimple"))):
                if node.tag == w + "t":
                    fragments.append(node.text or "")
                elif not node.attrib:
                    fragments.append("\t")
        if fragments:
            lines.append("".join(fragments).strip())
    return lines


def field_codes(root):
    """Reassemble runs inside each Word field, without joining adjacent fields."""
    stack = []
    for node in root.iter():
        if node.tag == WORD + "fldSimple":
            yield node.get(WORD + "instr", "")
        elif node.tag == WORD + "fldChar":
            action = node.get(WORD + "fldCharType")
            if action == "begin":
                stack.append([])
            elif action == "end" and stack:
                yield "".join(stack.pop())
        elif node.tag == WORD + "instrText":
            if stack:
                stack[-1].append(node.text or "")
            else:
                yield node.text or ""
    for incomplete in stack:
        yield "".join(incomplete)


def field_warnings(root, pending):
    if "field_links" not in pending and any(
            re.search(r"\b(DDEAUTO|DDE|INCLUDETEXT|INCLUDEPICTURE|LINK)\b", field, re.I)
            for field in field_codes(root)):
        pending.append("field_links")


def office(path, metrics, issues, pending, toc):
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    parts = []
    with ZipFile(path) as z:
        names = z.namelist()
        if sum(i.file_size for i in z.infolist()) > 512 * 1024**2:
            raise ValueError("expanded package exceeds 512 MiB")
        if any(n.lower().endswith("vbaproject.bin") for n in names):
            issues.append("macro")
        embedded = [n for n in names if "/embeddings/" in n]
        if embedded:
            pending.append("embedded_files")
        metrics["embedded_files"] = len(embedded)
        rels = [etree.fromstring(z.read(n), parser) for n in names if n.endswith(".rels")]
        external = [r for root in rels for r in root if r.get("TargetMode") == "External"]
        metrics["external_targets"] = len(external)
        if any(not r.get("Type", "").endswith("/hyperlink") for r in external):
            issues.append("external_object")
        if path.suffix.lower() == ".pptx":
            slides = sorted((n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                            key=lambda n: int(re.search(r"\d+", n)[0]))
            if not slides:
                issues.append("empty_presentation")
            metrics["slides"] = len(slides)
            for n in slides:
                root = etree.fromstring(z.read(n), parser)
                parts.append(n + "\n" + "\n".join(root.xpath("//*[local-name()='t']/text()")))
            pending.extend(["slide_order", "notes", "media"])
            return parts
        root = etree.fromstring(z.read("word/document.xml"), parser)
        def find(query):
            return root.xpath(query, namespaces=ns)
        text = word_paragraph
        metrics["equations"] = sum(1 for _ in root.iter(MATH+"oMath"))
        metrics["raised_lowered_runs"] = len(find("//w:rPr/w:vertAlign[@w:val='superscript' or @w:val='subscript']"))
        if metrics["equations"] or metrics["raised_lowered_runs"]:
            pending.append("formula_fidelity")
        paras = find("//w:body//w:p")
        lines = [text(p) for p in paras]
        if not any(lines):
            issues.append("empty_or_image_only")
        metrics.update(paragraphs=len(paras), tables=len(find("//w:tbl")),
                       drawings=len(find("//w:drawing")), controls=len(find("//w:sdt")),
                       captions=sum(bool(re.match(r"图\s*\d", s)) for s in lines),
                       tracked=len(find("//w:ins|//w:del|//w:moveFrom|//w:moveTo")),
                       hidden=len(find("//w:vanish")), comments=sum(n.startswith("word/comments") for n in names))
        if any(metrics[k] for k in ("tracked", "hidden", "comments")):
            pending.append("revision_privacy")
        if "word/styles.xml" in names:
            styles = etree.fromstring(z.read("word/styles.xml"), parser)
            headings = {s.get("{%s}styleId" % ns["w"]) for s in styles.xpath(
                "//w:style[w:pPr/w:outlineLvl]", namespaces=ns)}
        else:
            headings = set()
        outlines = [text(p) for p in paras if p.xpath("./w:pPr/w:outlineLvl", namespaces=ns)
                    or any(x in headings for x in p.xpath("./w:pPr/w:pStyle/@w:val", namespaces=ns))]
        metrics["outline_paragraphs"] = len(outlines)
        field_warnings(root, pending)
        metrics["toc_field"] = any(re.search(r"\bTOC\b", field, re.I) for field in field_codes(root))
        start = next((i for i, line in enumerate(lines) if re.fullmatch(r"目\s*录|contents", line, re.I)), None)
        entries = []
        candidates = lines
        if metrics["toc_field"]:
            candidates = toc_results(paras, ns)
            start = None
        for i, line in enumerate(candidates):
            if start is not None and i <= start:
                continue
            if line and line in outlines and "\t" not in line and start is not None:
                break
            if entries and line and "\t" not in line and not re.search(r"[.·…]{2,}", line):
                break
            if start is None and not metrics["toc_field"]:
                continue
            m = re.fullmatch(r"(.+?)(?:\t+|[.·…]{2,})\s*(\d+|[ivxlcdm]+)", line, re.I)
            if m:
                entries.append({"title": m[1].strip(), "page": m[2]})
            elif line and start is not None and i > start + 2 and not entries:
                break
        metrics["toc_entries"] = len(entries)
        if (toc or start is not None or metrics["toc_field"]) and not entries:
            issues.append("toc_empty")
        if entries:
            metrics["toc"] = entries
            pending.append("toc_page_matches")
        pending.extend(["pagination", "edit_save_reopen", "template_controls"])
        parts.extend(f"P{i} {line}" for i, line in enumerate(lines, 1) if line)
        for n in names:
            if re.fullmatch(r"word/(header\d+|footer\d+|footnotes|endnotes)\.xml", n):
                aux = etree.fromstring(z.read(n), parser)
                field_warnings(aux, pending)
                parts.extend(f"{n} {text(p)}" for p in aux.xpath("//w:p", namespaces=ns) if text(p))
    return parts


def lesson_audit(doc, metrics, issues, pending):
    from concepts import LOCATOR, FORMS, weak_reference
    links = set(doc.xpath("//aside//nav//a/@href"))
    units = doc.xpath("//main/section | //main/article[@data-course or "
                      "contains(concat(' ', normalize-space(@class), ' '),' concept ')]")
    missing = {}
    if not units:
        issues.append("no_lesson_units")
    for i, unit in enumerate(units, 1):
        anchor = unit.get("id", "")
        absent = []
        if not anchor or "#" + anchor not in links:
            absent.append("sidebar")
        blocks = unit.xpath(".//*[@data-core]")
        if not blocks:
            absent.append("core")
        for block in blocks:
            parts = block.xpath(".//*[@data-part]")
            if [p.get("data-part") for p in parts] != ["definition", "source", "plain", "event"]:
                absent.append("core_order")
                continue
            definition, ref, plain, event = (p.text_content().strip() for p in parts)
            if (not block.get("data-core").strip() or block.get("data-core") not in definition
                    or not any(form in ref for form in FORMS) or not re.search(LOCATOR, ref, re.I)
                    or weak_reference(ref) or not plain or not event or len({definition,plain,event}) != 3):
                absent.append("core_fields")
        for label, selector in {
            "definition": ".//blockquote | .//*[@class='definition' or @data-part='definition']",
            "source": ".//small | .//*[@class='source' or @data-part='source']",
            "plain": ".//*[@class='plain' or @data-part='plain']", "event": ".//*[@class='event' or @data-part='event']",
            "steps": ".//ol[@class='reasoning']/li",
            "question": ".//details/summary | .//*[@class='quiz']",
            "answer": ".//details/p | .//*[@class='quiz']//button",
        }.items():
            if not any(x.text_content().strip() for x in unit.xpath(selector)):
                absent.append(label)
        if absent:
            missing[anchor or f"unit-{i}"] = absent
    metrics.update(lesson_units=len(units), incomplete_lessons=missing)
    if missing:
        issues.append("missing_lesson_components")
    pending.extend(["source_fidelity", "core_inventory", "plain_language", "trace_reasoning", "unseen_variant", "line_width", "figure_alignment"])


def web(path, metrics, issues, pending, lesson):
    doc = html.document_fromstring(path.read_text(encoding="utf-8-sig"),
                                   parser=html.HTMLParser(no_network=True))
    if lesson:
        lesson_audit(doc, metrics, issues, pending)
    ids = Counter(doc.xpath("//*[@id]/@id"))
    broken = {unquote(x[1:]) for x in doc.xpath("//a/@href") if x.startswith("#") and len(x) > 1}
    broken -= set(ids) | set(doc.xpath("//a/@name"))
    dup = [k for k, count in ids.items() if count > 1]
    urls = doc.xpath("//@src|//@poster|//object/@data|//link[contains(@rel,'stylesheet')]/@href|"
                     "//link[@rel='preload']/@href|//image/@href|//use/@href")
    css = "\n".join(doc.xpath("//style/text()|//@style"))
    urls += re.findall(r"""(?:url\(\s*|@import\s+)['"]?([^'")\s]+)""", css, re.I)
    linked = [i for i,u in enumerate(urls, 1) if not u.strip().lower().startswith(("data:", "#"))]
    if doc.xpath("//@srcset"):
        pending.append("srcset")
    if doc.xpath("//script"):
        pending.append("runtime_resources")
    metrics.update(anchors=len(ids), duplicate_ids=dup[:30], missing_targets=sorted(broken)[:30],
                   images=len(doc.xpath("//img[@src]")), no_alt=len(doc.xpath("//img[@src and not(@alt)]")),
                   linked_assets=len(linked), resource_indices=linked[:10], sections=len(doc.xpath("//section")))
    for name in ("duplicate_ids", "missing_targets", "linked_assets"):
        if metrics[name]:
            issues.append(name)
    if metrics["no_alt"]:
        pending.append("image_description")
    pending.extend(["isolated_offline", "mobile", "interaction", "print"])
    for el in doc.xpath("//style|//script"):
        el.drop_tree()
    return [el.text_content().strip() for el in doc.xpath("//h1|//h2|//h3|//p|//li|//td|//th|//figcaption|//summary")]


def page_reading_flags(texts):
    """Point to unusually short CJK line endings. PDF extraction order needs visual confirmation."""
    flags = []
    previous = ""
    for page, text in enumerate(texts, 1):
        for line, raw in enumerate(text.splitlines(), 1):
            token = re.sub(r"\s+", "", raw)
            if not token or token.isdigit():
                continue
            if (len(previous) >= 14 and not re.search(r"[。！？!?]([’”」》])?$", previous)
                    and re.fullmatch(r"[\u3400-\u9fff]{1,2}[。！？][’”」》]?", token)):
                flags.append({"page":page, "line":line, "reason":"short_tail"})
            previous = token
    return flags


def inspect_file(path, toc=False, extract=None, lesson=False):
    path = Path(path)
    digest = fingerprint(path)
    metrics, issues, pending = {}, [], ["source_coverage", "claims", "visual_review"]
    ext = path.suffix.lower()
    if lesson and ext not in (".html", ".htm"):
        raise ValueError("--lesson requires HTML")
    if ext in (".docx", ".pptx"):
        parts = office(path, metrics, issues, pending, toc)
    elif ext in (".html", ".htm"):
        parts = web(path, metrics, issues, pending, lesson)
    elif ext == ".pdf":
        from pypdf import PdfReader
        pdf = PdfReader(path)
        parts = []
        metrics.update(pages=len(pdf.pages), no_text=[])
        pages = [page.extract_text() or "" for page in pdf.pages]
        metrics["line_review"] = page_reading_flags(pages)
        if metrics["line_review"]:
            pending.append("inspect_line_endings")
        for number, t in enumerate(pages, 1):
            if not t.strip():
                metrics["no_text"].append(number)
            parts.append(f"[p{number}]\n{t}")
        if metrics["no_text"]:
            pending.append("scan_or_blank")
    elif ext in (".md", ".txt"):
        parts = [path.read_text(encoding="utf-8-sig")]
    else:
        raise ValueError("supported: docx, pptx, html, pdf, md, txt")
    data = "\n".join(parts)
    if not data.strip():
        issues.append("no_text")
    if fingerprint(path) != digest:
        raise ValueError("source changed during read")
    if extract:
        with Path(extract).open("x", encoding="utf-8") as f:
            f.write(data)
    return dict(sha256=digest, metrics=metrics, issues=issues, pending=pending)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path")
    p.add_argument("--toc", action="store_true", help="require Word TOC with page entries")
    p.add_argument("--extract", help="save a new UTF-8 file with located text")
    p.add_argument("--lesson", action="store_true", help="verify lesson navigation and explanation coverage")
    args = p.parse_args()
    try:
        report = inspect_file(**vars(args))
        print(json.dumps(report))
        sys.exit(2 if report["issues"] else 0)
    except Exception as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)
