"""Flag possible changes of meaning in a rewrite. Never assign a style score."""
import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
from zipfile import BadZipFile

from lxml import etree, html

from course import paragraphs
from inspect_doc import fingerprint, office

TOKEN = {
    "quote": re.compile(r'“[^”\n]+”|「[^」\n]+」|『[^』\n]+』|"[^"\n]+"'),
    "number": re.compile(
        r"(?:(?:>=|<=|!=|[≤≥≠<>≈=±])\s*)?[-+−]?\d+(?:[.,]\d+)*(?:[eE][-+]?\d+)?"
        r"(?:[ \t]*(?:个\s*百分点|百分点|[%％‰℃°]|千克|元|万元|件|毫秒|分钟|小时|天|次"
        r"|个|秒|千米|厘米|毫米|米|毫克|人|[a-zA-ZμΩµ]+(?:[²³]|\^\d+)?(?:/[a-zA-ZμΩµ]+[²³]?)?))?"),
    # Include standalone units in column headings, even if all the data cells are unchanged.
    "unit": re.compile(
        r"(?:[(（\[【]|单位\s*[：:]\s*|(?<![A-Za-z0-9_:/])[／/])\s*"
        r"([A-Za-zμµΩ°℃%％‰²³·^0-9/.\-]+|千克|克|毫克|元|万元|件|毫秒|秒|分|分钟|小时|天|千米|厘米|毫米|米)"
        r"(?=\s*(?:[)）\]】]|$|[|，,。]))"),
    "status": re.compile(
        r"尚未|并未|未能|未曾|未|不得|不可|不能|无法|不|没有|禁止|仅限|只在|除非|仅|至少|至多|"
        r"可以|可能|有望|预计|预期|计划|将于|拟于|应当|必须|能|已完成|已经|已|证实|"
        r"相关性?|因果|导致|实测|测得|模拟|仿真|推测|假设"),
    "literal": re.compile(r'\x60[^\x60\n]+\x60|https?://[^\s<>）)。，]+'),
}
STYLE = re.compile(r"综上所述|总而言之|值得(?:注意|强调|一提)的是|具有(?:十分|非常|极其)?重要意义|"
                   r"随着.{0,20}不断发展|本[章节]将(?:深入|详细)|充分体现了|赋能|至关重要")


def html_blocks(path):
    root = html.document_fromstring(path.read_text(encoding="utf-8-sig"),
                                     parser=html.HTMLParser(no_network=True, huge_tree=True))
    for node in root.xpath("//style|//script|//template|//svg|//noscript"):
        node.drop_tree()
    boundary = {"address", "article", "aside", "blockquote", "br", "details", "div", "li",
                "h1", "h2", "h3", "h4", "h5", "h6", "figcaption", "section", "summary",
                "p", "pre", "td", "th", "tr", "dt", "dd", "title", "footer", "header"}
    tokens = []
    for step, element in etree.iterwalk(root, events=("start", "end")):
        if element.tag in boundary:
            tokens.append("\n")
        if step == "start":
            if isinstance(element.tag, str):
                tokens.append(element.text or "")
        else:
            tokens.append(element.tail or "")
    return "".join(tokens).splitlines()


def blocks(path):
    """Compare text blocks, not layout or visibility."""
    ext = path.suffix.lower()
    if ext in {".docx", ".txt", ".md"}:
        result = paragraphs(path)
    elif ext in {".html", ".htm"}:
        result = html_blocks(path)
    elif ext == ".pptx":
        result = [line for p in office(path, {}, [], [], False) for line in p.splitlines()[1:]]
    else:
        raise ValueError("use DOCX, PPTX, HTML, MD or TXT")
    result = [s.strip() for s in result if s.strip()]
    if not result:
        raise ValueError("no comparable text")
    return result


def compare(source, edited, protect=()):
    if source.suffix.lower() != edited.suffix.lower() or source.samefile(edited):
        raise ValueError("use two separate files of the same format")
    original, revision = fingerprint(source), fingerprint(edited)
    a, b = blocks(source), blocks(edited)
    if original != fingerprint(source) or revision != fingerprint(edited):
        raise ValueError("file changed while reading")
    flags, changes, hints = [], [], []
    for index, phrase in enumerate(protect, 1):
        if not isinstance(phrase, str) or not phrase.strip():
            raise ValueError("invalid protected text")
        count = sum(s.count(phrase) for s in a)
        if not count:
            raise ValueError(f"protected text {index} absent in source")
        if count != sum(s.count(phrase) for s in b):
            flags.append({"kind": "protected", "item": index})
    for action, i, j, k, l in SequenceMatcher(None, a, b).get_opcodes():
        if action == "equal":
            continue
        changes.append({"action": action, "before": [i+1, j] if i<j else [],
                        "after": [k+1, l] if k<l else []})
        for key, regex in TOKEN.items():
            old = [regex.findall(line) for line in a[i:j]]
            new = [regex.findall(line) for line in b[k:l]]
            if list(filter(bool, old)) != list(filter(bool, new)):
                flags.append({"kind": key, "change": len(changes)})
    for pos, line in enumerate(b, 1):
        if STYLE.search(line):
            hints.append({"block": pos, "read_for": "specific_evidence"})
    return {"source": original, "revision": revision, "changes": changes, "flags": flags,
            "style": hints, "status": "check_changes" if flags else "reader_required",
            "pending": ["meaning", "attribution", "omissions", "author_voice", "layout",
                        "links_media_notes_and_non_body_content"]}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path)
    cli.add_argument("edited", type=Path)
    cli.add_argument("--protect", action="append", default=[])
    args = cli.parse_args()
    try:
        result = compare(args.original, args.edited, args.protect)
    except (ValueError, OSError, BadZipFile, etree.Error, KeyError) as exc:
        print(json.dumps({"status":"error", "error":str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 2 if result["flags"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
