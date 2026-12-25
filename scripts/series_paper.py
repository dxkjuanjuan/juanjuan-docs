"""Read the printed series. Keep a solution, short derivation or operation in a single view."""
import argparse
from bisect import bisect_right
from itertools import accumulate
import json
from pathlib import Path
import sys
import unicodedata

from evidence import digest
from json_input import read_json
from series_input import assemble, operation_labels, validate
from series_views import LABELS


def norm(s):
    return "".join(unicodedata.normalize("NFKC", s).split()).replace("−", "-")


def groups(unit, volume):
    key = unit["id"]
    if "applies" in unit:
        yield key+"/applies", ["这一节用到",*unit["applies"]]
    if volume == "learn":
        for index, stage in enumerate(unit.get("stages", []), 1):
            cells = "".join(cell for row in stage["records"] for cell in row)
            block = stage["title"] + "".join(stage["columns"]) + cells
            yield f"{key}/stage-{index}", [block + stage["read"]]
        if "image" in unit:
            f = unit["image"]
            yield key+"/image", [f["question"],f["title"],f["explanation"]]
        if "model" in unit:
            m = unit["model"]["spec"]
            yield key+"/model", [unit["model"]["before"],m["title"],m["question"],m["limit"],unit["model"]["after"]]
        for job in ([unit["assembly"]] if "assembly" in unit else []) + unit.get("variants",[]):
            parts = [job["title"]]
            for left,previous,right,why in assemble(unit,job):
                parts.extend([why, left+previous+right])
            yield key+"/"+job["step"], parts
        for c in unit.get("concepts", []):
            yield key+"/"+c["term"], [c["definition"],c["authority"],c["locator"]]
    elif volume == "recall":
        yield key+"/solution", [unit[k] for k in ("question","answer","why","verify")]
        for c in unit.get("concepts", []):
            yield key+"/"+c["term"], [c[k] for k in ("term","definition","form","authority","locator")]
    else:
        raise ValueError("未知分册")


def in_order(page, parts):
    start = 0
    for p in parts:
        pos = page.find(p,start)
        if pos < 0:
            return False
        start = pos + len(p)
    return True


def chapter_content(unit, volume):
    """Items read in sequence in this chapter. Only the short groups also need to fit on one page."""
    if volume == "learn":
        yield unit["lead"]
        for core in unit.get("concepts", []):
            for field in ("term", "definition", "form", "authority", "locator", "plain", "event"):
                yield core[field]
        if "applies" in unit:
            yield from ["这一节用到", *unit["applies"]]
        if "prior" in unit:
            yield unit["prior"]["recall"]
        b = unit["bridge"]
        yield from [b["need"], *b["basics"]]
        for stage in unit.get("stages", []):
            yield from (stage["title"], stage["read"])
        yield from [b["use"], b["result"], unit["takeaway"], unit["question"]]
    elif volume == "recall":
        yield from [unit["question"], unit["answer"], unit["why"], unit["verify"]]
        for row in unit["contrast"]:
            yield from row
        yield unit["takeaway"]
    else:
        work = unit["work"]
        yield work["setting"]
        yield from work["columns"]
        for row in work["records"]:
            yield from row


def practice(unit, sheet, actions):
    """Stop before the next operation so identical actions cannot share one printed step."""
    body = "".join(sheet)
    ends = list(accumulate(map(len, sheet)))
    found, issues, positions = [], [], []
    cursor = 0
    for index, op in enumerate(unit["work"]["steps"], 1):
        key = unit["id"]+"/"+op["id"]
        marker = norm(f'{index:02d}'+op["at"]+op["action"])
        pos = body.find(marker, cursor)
        if pos < 0:
            issues.append(dict(group=key, issue="missing"))
            continue
        cursor = pos + len(marker)
        prep = ""
        if "requires" in op:
            prep = op["whyFirst"]+"先看"+"、".join(actions[r] for r in op["requires"])
        # Match both edges of the expression, even if the printed line wraps.
        instruction = marker + norm(prep + op.get("code", "") + op["note"])
        positions.append((pos, key, [instruction, norm(op["expect"]), norm(op["ifWrong"])]))
    for index, (pos, key, parts) in enumerate(positions):
        stop = positions[index+1][0] if index+1 < len(positions) else len(body)
        page = bisect_right(ends, pos)
        block = body[pos:stop]
        if not block.startswith(parts[0]):
            issues.append(dict(group=key, issue="instruction"))
        elif block.count(parts[0]) != 1:
            issues.append(dict(group=key, issue="ambiguous"))
        elif in_order(body[pos:min(stop,ends[page])], parts):
            found.append(dict(group=key, page=page+1))
        else:
            problem = "split" if in_order(block, parts) else "missing"
            issues.append(dict(group=key, issue=problem))
    return found, issues


def chapter_pages(spec, volume, sheet, issues):
    """Bound each section to its own heading. Keep the original page indices."""
    number = ("learn", "recall", "practice").index(volume)
    marker = norm(f"卷 {number+1} / 共 3 册"+spec["title"])
    if not sheet or not sheet[0].startswith(marker):
        issues.append(dict(group=volume, issue="wrong_volume"))
    combined = "".join(sheet)
    ends = list(accumulate(map(len, sheet)))
    cursor, starts = 0, []
    for index, unit in enumerate(spec["units"],1):
        header = norm(f"{index:02d}/"+LABELS[number]+unit["title"])
        pos = combined.find(header, cursor)
        if pos < 0 or combined.count(header) != 1:
            issues.append(dict(group=unit["id"], issue="heading"))
            continue
        starts.append((unit,pos))
        cursor = pos + len(header)
    for index, (unit, start) in enumerate(starts):
        stop = starts[index+1][1] if index+1 < len(starts) else len(combined)
        yield unit, start, [combined[max(start,a):min(stop,b)] for a,b in zip([0,*ends],ends)]


def table_blocks(unit, volume):
    key = unit["id"]
    if volume == "practice":
        work = unit["work"]
        yield key + "/setup", [work["columns"], *work["records"]]
    elif volume == "recall":
        yield key + "/contrast", unit["contrast"]
    else:
        for index, stage in enumerate(unit.get("stages", []), 1):
            yield f"{key}/stage-{index}", [[stage["title"]], stage["columns"], *stage["records"], [stage["read"]]]


def table_problem(rows, body, origin, breaks):
    """A value must end at a real text boundary. A changed split can preserve every digit."""
    cells = [norm(value) for row in rows for value in row]
    target = "".join(cells)
    start = body.find(target)
    if start < 0:
        return "table_content"
    if body.find(target, start + 1) >= 0:
        return "table_ambiguous"
    cuts = accumulate(map(len, cells), initial=origin + start)
    if any(pos not in breaks for pos in cuts):
        return "cell_boundary"
    return None


def audit(spec, volume, pages):
    validate(spec)
    sheet = [norm(p) for p in pages]
    located, issues = [], []
    actions = operation_labels(spec)
    breaks = set(accumulate((len(norm(word)) for page in pages for word in page.split()), initial=0))
    for unit, start, section in chapter_pages(spec, volume, sheet, issues):
        body = "".join(section)
        failed = set()
        for table_key, rows in table_blocks(unit, volume):
            problem = table_problem(rows, body, start, breaks)
            if problem:
                issues.append(dict(group=table_key, issue=problem))
                failed.add(table_key)
        if not in_order(body, map(norm, chapter_content(unit, volume))):
            issues.append(dict(group=unit["id"], issue="content"))
        if volume == "practice":
            steps, problems = practice(unit, section, actions)
            located.extend(steps)
            issues.extend(problems)
            continue
        for key, block in groups(unit,volume):
            phrases = list(map(norm,block))
            matches = [n for n,p in enumerate(section,1) if in_order(p,phrases)]
            if len(matches)==1:
                if key not in failed:
                    located.append(dict(group=key,page=matches[0]))
            else:
                problem = ("ambiguous" if matches else "missing" if any(p not in body for p in phrases)
                           else "split" if in_order(body,phrases) else "order")
                issues.append(dict(group=key,issue=problem))
    if not located and not issues:
        raise ValueError("没有可核对的内容")
    return dict(status="revise" if issues else "read_pages",volume=volume,pages=len(pages),
                issues=issues,located=located,pending=["actual_render","complete_inventory","tables","figure_legibility"])


def check(plan, volume, pdf):
    from pypdf import PdfReader
    hashes = (digest(plan), digest(pdf))
    report = audit(read_json(plan), volume, [p.extract_text() or "" for p in PdfReader(pdf).pages])
    if hashes != (digest(plan), digest(pdf)):
        raise ValueError("材料已改变")
    return dict(report,source=hashes[0],document=hashes[1])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("plan",type=Path)
    cli.add_argument("volume",choices=("learn","recall","practice"))
    cli.add_argument("pdf",type=Path)
    try:
        result = check(**vars(cli.parse_args()))
        print(json.dumps(result,ensure_ascii=False))
        if result["issues"]:
            sys.exit(2)
    except (ValueError,OSError,KeyError,TypeError) as exc:
        cli.error(str(exc))
