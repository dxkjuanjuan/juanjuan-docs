"""Find a declared sequence in an actual chapter. Never infer that a reader succeeded."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile

from lxml import etree

from concepts import citation, validate_concept
from inspect_doc import WORD, fingerprint, word_paragraph
from json_input import read_json

REQUIRED = {
    "operate": {"start", "act", "read", "judge", "limit", "check"},
    "comparison": {"start", "baseline", "act", "read", "judge", "limit", "check"},
    "report": {"condition", "observe", "infer", "limit", "check"},
    "derive": {"need", "given", "work", "result", "check"},
}
# Dependencies permit several valid explanations and more than one action.
BEFORE = {
    "operate": [("start", "act"), ("act", "read"), ("read", "judge"), ("judge", "check")],
    "comparison": [("start", "baseline"), ("baseline", "act"), ("act", "read"),
                   ("read", "judge"), ("judge", "check")],
    "report": [("condition", "observe"), ("observe", "infer")],
    "derive": [("given", "work"), ("need", "work"), ("work", "result"), ("result", "check")],
}


def norm(value):
    return " ".join(value.split())


def present(value):
    return isinstance(value, str) and bool(value.strip()) and not re.fullmatch(
        r"暂缺|待补.*|待确认|略|未知|无|TBD|TODO|N/A|[.。…?？-]+", value.strip(), re.I)


def validate(plan):
    if not isinstance(plan, dict) or set(plan) != {"inventory", "tasks"}:
        raise ValueError("declare inventory and tasks")
    ids, tasks = plan["inventory"], plan["tasks"]
    if (not isinstance(ids, list) or not ids or not all(present(x) for x in ids)
            or len(set(map(norm, ids))) != len(ids) or not isinstance(tasks, list)
            or not all(isinstance(x, dict) for x in tasks)
            or ids != [x.get("id") for x in tasks]):
        raise ValueError("unique inventory IDs must match tasks in order")
    normalized = []
    for t in tasks:
        kind = t.get("kind")
        if kind == "concept":
            core = t.get("core")
            if (not isinstance(core, dict) or set(t) - {"id","heading","kind","core","before"}
                    or not present(t.get("heading")) or ("before" in t and not present(t["before"]))):
                raise ValueError("a concept task needs a heading and a complete core entry")
            validate_concept(core)
            steps = [["definition", core["definition"]], ["source", citation(core)],
                     ["plain", core["plain"]], ["event", core["event"]]]
            normalized.append(dict(t, steps=steps))
            continue
        if (set(t) - {"id", "kind", "heading", "before", "steps"} or not present(t.get("heading"))
                or not isinstance(kind, str) or kind not in REQUIRED
                or ("before" in t and not present(t["before"])) or not isinstance(t.get("steps"), list)):
            raise ValueError("task requires kind, heading, steps and an optional stop phrase")
        roles, seen = [], {}
        for pair in t["steps"]:
            if (not isinstance(pair, list) or len(pair) != 2 or not all(present(x) for x in pair)
                    or pair[0] not in REQUIRED[kind]):
                raise ValueError("expected [role, nonempty quotation] for "+kind)
            role, quote = pair
            compact = "".join(quote.split())
            # Identical observations are legitimate on either side of a change.
            # check() consumes both occurrences at distinct positions.
            unchanged = kind == "comparison" and role == "read" and seen.get(compact) == "baseline"
            if compact in seen and not unchanged:
                raise ValueError("each step needs distinct evidence")
            roles.append(role)
            seen[compact] = role
        if kind == "comparison" and len(roles) != len(REQUIRED[kind]):
            raise ValueError("use a separate comparison for each change and baseline")
        if set(roles) != REQUIRED[kind] or any(
                roles.index(a) >= roles.index(b) for a,b in BEFORE[kind]):
            raise ValueError("missing or reversed dependency in "+t["id"])
        normalized.append(t)
    return normalized


def enabled(node):
    return node is not None and node.get(WORD+"val", "1").lower() not in {"false", "off", "0"}


def docx_blocks(path):
    """Read body paragraphs in document order. Exclude revisions, field instructions and hidden runs."""
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    with ZipFile(path) as file:
        if sum(info.file_size for info in file.infolist()) > 512 * 1024**2:
            raise ValueError("expanded package exceeds 512 MiB")
        body = etree.fromstring(file.read("word/document.xml"), parser).find(WORD+"body")
        styles, default, defaults = {}, {}, None
        if "word/styles.xml" in file.namelist():
            root = etree.fromstring(file.read("word/styles.xml"), parser)
            defaults = root.find(WORD+"docDefaults/"+WORD+"rPrDefault")
            for style in root.findall(WORD+"style"):
                sid = style.get(WORD+"styleId")
                if sid:
                    styles[sid] = style
                    if style.get(WORD+"default") in {"1", "true", "on"}:
                        default[style.get(WORD+"type")] = sid
    if body is None:
        raise ValueError("Word body missing")

    def val(node, child):
        x = node.find("/".join(WORD+p for p in child.split("/")))
        return x.get(WORD+"val") if x is not None else None

    def family(key):
        seen = set()
        while key and key in styles and key not in seen:
            seen.add(key)
            yield styles[key]
            key = val(styles[key], "basedOn")

    def hidden(run, lineage):
        # A style toggles vanish. Local formatting explicitly turns it on or off.
        character = val(run, "rPr/rStyle") or default.get("character")
        family_styles = [*lineage, *family(character)]
        for flag in ("vanish", "specVanish"):
            path = WORD+"rPr/"+WORD+flag
            direct = run.find(path)
            state = defaults is not None and enabled(defaults.find(path))
            for s in family_styles:
                if enabled(s.find(path)):
                    state = not state if flag == "vanish" else True
            if direct is not None:
                state = enabled(direct)
            if state:
                return True
        return False

    blocks = []
    skip = {WORD+x for x in ("del","moveFrom","txbxContent")}
    for p in body.iter(WORD+"p"):
        if any(parent.tag in skip for parent in p.iterancestors()):
            continue
        key = val(p, "pPr/pStyle") or default.get("paragraph")
        lineage = list(family(key))
        names = {s.get(WORD+"styleId", "").lower() for s in lineage}
        names.update((val(s, "name") or "").lower() for s in lineage)
        if "answer" in names or (key or "").lower().startswith("toc"):
            continue
        level = 0
        for style in [p, *lineage]:
            outline = val(style, "pPr/outlineLvl")
            if outline is not None:
                level = 1+int(outline) if 0 <= int(outline) < 9 else 0
                break
        if "question" in names:
            level = 99  # Boundary only. Never treated as a chapter or as evidence.
        for run in list(p.iter(WORD+"r")):
            if hidden(run, lineage):
                run.getparent().remove(run)
        text = word_paragraph(p)
        lines = [text] if level else text.splitlines()
        blocks.extend((level, norm(line)) for line in lines if line.strip())
    return [(None, blocks)]


def browser_blocks(path, browser):
    helper = Path(__file__).with_name("reading_blocks.cjs")
    command = ["node", str(helper)]
    if browser:
        command.append(browser)
    # A pipe carries the requested document only. The child does not open local file URLs.
    result = subprocess.run(command, input=path.read_bytes(), capture_output=True, timeout=120)
    if result.returncode:
        raise ValueError("offline browser reading failed. Check Playwright and TEACHING_BROWSER")
    return [(page["width"], page["blocks"]) for page in json.loads(result.stdout)]


def check(blocks, task):
    matches = [i for i, (level, text) in enumerate(blocks)
               if 1 <= level <= 9 and norm(text) == norm(task["heading"])]
    if len(matches) != 1:
        return 0, {"code":"heading"}
    start = matches[0]
    chapter = []
    for level, text in blocks[start+1:]:
        if level and level <= blocks[start][0]:
            break
        chapter.append((level, norm(text)))
    if "before" in task:
        marker = norm(task["before"])
        if sum(text.count(marker) for _, text in chapter) != 1:
            return 0, {"code":"boundary"}
        end = next(i for i, (_, text) in enumerate(chapter) if marker in text)
        level, text = chapter[end]
        chapter = chapter[:end] + [(level, text.split(marker, 1)[0])]
    # Never create a match by joining different cells, lines or paragraphs.
    body = "\n".join(text for level,text in chapter if not level)
    if task["kind"] == "concept":
        definition = body.find(norm(task["core"]["definition"]))
        for role, quote in task["steps"][2:]:
            if 0 <= body.find(norm(quote)) < definition:
                return 0, {"role":role, "code":"premature"}
    cursor = 0
    for i, (role, quote) in enumerate(task["steps"]):
        needle = norm(quote)
        # Do not pass off an exponent, its sign or the mantissa as a reading.
        first = ""
        if needle[0].isdigit():
            first = r"(?<!\d)(?<!\d[.,])(?<![-−－负])(?<![-−－负] )(?<!\d[eE])(?<!\d[eE][+＋])"
        elif re.match(r"[+＋−－-]\d", needle):
            first = r"(?<!\d[eE])(?<!\d)"
        last = r"(?!\d|[.,]\d|-[A-Za-z0-9]|[eE][+＋−－-]?\d)" if needle[-1].isdigit() else ""
        pattern = re.compile(first+re.escape(needle)+last)
        hit = pattern.search(body, cursor)
        if hit is None:
            reason = "order" if pattern.search(body) else "missing"
            return i, {"role":role, "step":i+1, "code":reason}
        cursor = hit.end()
    return len(task["steps"]), None


def inspect(document, plan, browser=None):
    document, plan = Path(document), Path(plan)
    before = fingerprint(document), fingerprint(plan)
    tasks = validate(read_json(plan))
    ext = document.suffix.lower()
    if ext == ".docx":
        pages = docx_blocks(document)
    elif ext in (".htm", ".html"):
        pages = browser_blocks(document, browser or os.getenv("TEACHING_BROWSER"))
    else:
        raise ValueError("use a DOCX or HTML copy")
    checks, issues = [], []
    if not pages:
        raise ValueError("no reading surface")
    for width, blocks in pages:
        for task in tasks:
            matched, issue = check(blocks, task)
            key = {"id":task["id"], "width":width}
            checks.append(dict(key, matched=matched))
            if issue:
                issues.append(dict(key, **issue))
    if before != (fingerprint(document), fingerprint(plan)):
        raise ValueError("input changed during review")
    return dict(status="revise" if issues else "reader_required", document=before[0], plan=before[1],
                checks=checks, issues=issues,
                pending=["inventory", "semantic_review", "rendering", "independent_reader", "execution"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("document", type=Path)
    cli.add_argument("plan", type=Path)
    cli.add_argument("--browser")
    try:
        report = inspect(**vars(cli.parse_args()))
        print(json.dumps(report, ensure_ascii=False))
        sys.exit(2 if report["issues"] else 0)
    except (ValueError, TypeError, OSError, KeyError, BadZipFile, etree.XMLSyntaxError,
            subprocess.TimeoutExpired) as exc:
        print(json.dumps({"error":str(exc)}, ensure_ascii=False))
        sys.exit(2)
