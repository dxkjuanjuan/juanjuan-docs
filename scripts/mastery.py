"""Five separate reader tasks. Verify evidence consistency, never auto-grade explanations."""
import argparse
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unicodedata

from evidence import digest
from json_input import parse_json, read_json
import transfer

KINDS = ("retell", "judgment", "calculation", "procedure", "transfer")


def normalized(value):
    return "".join(unicodedata.normalize("NFKC", value).casefold().split())


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False)


def source_text(path):
    if path.suffix.lower() == ".docx":
        from docx import Document
        doc = Document(path)
        return "\n".join([p.text for p in doc.paragraphs] +
                         [c.text for t in doc.tables for r in t.rows for c in r.cells])
    raw = path.read_text("utf-8-sig")
    if path.suffix.lower() in {".html", ".htm"}:
        from lxml.html import HTMLParser, fromstring
        return fromstring(raw, parser=HTMLParser(huge_tree=True)).text_content()
    if path.suffix.lower() not in {".txt", ".md"}:
        raise ValueError("请提供读者实际使用的 HTML、DOCX、Markdown 或文本")
    return raw


def measured(path):
    # Convert from the source token. Rounding a float first loses low-order monetary digits.
    try:
        return parse_json(path.read_text("utf-8-sig"), parse_float=Decimal)
    except InvalidOperation as exc:
        raise ValueError("请核对数值的范围和精度") from exc


def procedure_cases(question):
    probes = question.get("probes", [])
    if not isinstance(probes, list) or ("probes" in question and not probes):
        raise ValueError("对照应至少有一组变动")
    seen = set()
    for item in [question, *probes]:
        key = transfer.required(item,"case")
        if key != item["case"]:
            raise ValueError("请去掉对照说明首尾的空白，保留内部空白和大小写")
        if key in seen:
            raise ValueError("请使用不同的对照输入")
        seen.add(key)
        expected = item.get("expected")
        if not isinstance(expected, list) or not expected or not same_result(expected, expected):
            raise ValueError("实操题需预先登记有效的结果清单。零行可记为含行数的记录")
    if probes and all(same_result(question["expected"], p["expected"]) for p in probes):
        raise ValueError("至少一个对照结果要能区分公式与固定答案")


def checks(lesson, plan):
    questions = transfer.unique(measured(plan)["questions"])
    keys = [q["kind"] for q in questions.values()]
    if set(keys) != set(KINDS) or keys.count("retell") != 1:
        raise ValueError("需要一题首次复述，其余四类各至少一题")
    material = normalized(source_text(lesson))
    prompts, rubrics = set(), set()
    if not material:
        raise ValueError("材料为空")
    for key, q in questions.items():
        if (q["id"] != key or not re.fullmatch("[a-z][a-z0-9-]{0,50}", key)
                or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", key)):
            raise ValueError("题目标识只用小写字母、数字与连字符，不能用设备名")
        prompt = normalized(transfer.required(q, "prompt"))
        rubric = normalized(transfer.required(q, "rubric"))
        if prompt in prompts or prompt in material or rubric in prompt:
            raise ValueError("题目重复、已在课文内出现或包含完整判据")
        prompts.add(prompt)
        rubrics.add(rubric)
        if q["kind"] == "retell":
            first = prompt
        if q["kind"] == "transfer":
            transfer.required(q, "change")
        if q["kind"] == "procedure":
            procedure_cases(q)
    if any(p != first and p in first for p in prompts) or any(
            rubric in p for rubric in rubrics for p in prompts):
        raise ValueError("请将后发题和全部评分依据与首次复述分开")
    return questions


def question(q):
    return {"id": q["id"], "prompt": q["prompt"]}


def seal(lesson, plan, folder):
    before = transfer.identity(lesson, plan)
    items = checks(lesson, plan)
    first = next(q for q in items.values() if q["kind"] == "retell")
    folder.mkdir(parents=True, exist_ok=False)
    opened = transfer.prepare(lesson, plan, folder / "lock.json")
    if before != transfer.identity(lesson, plan):
        raise ValueError("试读底稿有改动，请重开")
    return {"trial": opened["trial"], "question": question(first)}


def phase(lesson, plan, folder):
    lock = read_json(folder / "lock.json")
    trial = transfer.required(lock, "trial")
    if lock != dict(transfer.identity(lesson, plan), trial=trial):
        raise ValueError("冻结后修改了材料或问题")
    items = checks(lesson, plan)
    first = (folder / "retell.txt").read_text("utf-8-sig").strip()
    if not first:
        raise ValueError("请先保存读者第一次复述的原答")
    rest = [question(q) for q in items.values() if q["kind"] != "retell"]
    response = normalized(first)
    for task in rest:
        if normalized(task["prompt"]) in response:
            raise ValueError("首次复述已出现未发题 "+task["id"]+"，请核实泄题并换题重测")
    return items, first, dict(trial=trial, lock=digest(folder / "lock.json"),
                              retell=digest(folder / "retell.txt"), questions=rest)


def release(lesson, plan, folder):
    _, _, record = phase(lesson, plan, folder)
    with (folder / "released.json").open("x", encoding="utf8") as stream:
        stream.write(canonical(record))
    return {"trial": record["trial"], "questions": record["questions"]}


def access_reviewed(folder, lesson, record):
    """The reviewer must examine the original trace separately. We check their record."""
    src = folder / "access.json"
    access = record.get("access")
    if (not isinstance(access, dict) or not src.is_file() or access.get("trace") != digest(src)
            or access.get("result") != "within_scope" or not transfer.delivery_verified(access)
            or type(access.get("closed_calls")) is not int or access["closed_calls"] != 0
            or not transfer.required(access, "basis")):
        return False
    log = read_json(src)
    if (log["trial"] != record["trial"] or log["lesson"] != digest(lesson)
            or log["hints"] is not False or log["new_case"] is not True):
        return False
    transfer.required(log, "source")
    transfer.required(log, "reviewer")
    calls = log["calls"]
    if access.get("delivery", "document") == "pages":
        expected = [p["received"] for p in access["pages"]]
    else:
        expected = [log["lesson"]]
    return calls == [{"phase": "study", "kind": "read", "sha256": h} for h in expected]


def same_result(expected, actual):
    """Compare JSON structures without coercing text, booleans or column order."""
    if type(expected) in (int, float, Decimal) and type(actual) in (int, float, Decimal):
        a, b = Decimal(str(expected)), Decimal(str(actual))
        return a.is_finite() and b.is_finite() and a == b
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, list):
        return len(expected) == len(actual) and all(
            same_result(x, y) for x, y in zip(expected, actual))
    if isinstance(expected, dict):
        return list(expected) == list(actual) and all(
            same_result(expected[k], actual[k]) for k in expected)
    return expected == actual


def operation(folder, trial, task, answer):
    """Check the recorded outcome against a predeclared case, without executing supplied code."""
    receipt = folder / (task["id"] + ".run.json")
    if receipt.is_file():
        data = measured(receipt)
        probes, runs = task.get("probes", []), data.get("probes", [])
        if (data["trial"] == trial and data["id"] == task["id"] and data["case"] == task["case"]
                and data["actor"] in ("reader", "replay") and transfer.required(data, "engine")
                and data["answer_sha256"] == sha256(answer.encode("utf8")).hexdigest()
                and same_result(task["expected"], data["observed"])
                and isinstance(runs,list) and len(probes) == len(runs)
                and all(isinstance(r,dict) and p["case"] == r.get("case")
                        and same_result(p["expected"], r.get("observed")) for p,r in zip(probes,runs))):
            return "recorded" if data["actor"] == "reader" else "replayed"
    return "unverified"


def grade(lesson, plan, folder):
    items, first, record = phase(lesson, plan, folder)
    if record != read_json(folder / "released.json"):
        raise ValueError("首次复述或发题记录已经改变")
    path = folder / "reading.json"
    initial = digest(path)
    reading = read_json(path)
    base = transfer.check(lesson, plan, folder / "lock.json", path)
    answers = transfer.unique(reading["answers"])
    key = next(k for k, q in items.items() if q["kind"] == "retell")
    if reading["retell"] != first or answers[key]["answer"] != first:
        raise ValueError("评分中的复述与首答不一致")
    flags = {k: [] for k in KINDS}
    audit = access_reviewed(folder, lesson, reading)
    blind = reading["mode"] == "blind" and audit
    for k, q in items.items():
        line = answers[k]
        grade = line["grade"]
        if grade == "independent":
            if not blind:
                grade = "unaudited"
            elif q["kind"] == "procedure":
                grade = operation(folder, record["trial"], q, line["answer"])
        flags[q["kind"]].append(grade)
    # A high score elsewhere cannot cancel a missing step.
    rank = ["blocked", "partial", "unaudited", "unverified", "replayed", "recorded", "independent"]
    abilities = {k: min(v, key=rank.index) for k, v in flags.items()}
    op = abilities["procedure"]
    if not audit:
        status = "audit_required"
    elif not blind:
        status = "fresh_reader_required"
    elif base["gaps"]:
        status = "revise"
    elif op == "unverified":
        status = "operation_required"
    elif base["reader"] == "model":
        status = "simulation_with_replay" if op == "replayed" else "simulation_record_only"
    else:
        status = "reader_with_replay" if op == "replayed" else "reader_record_only"
    if initial != digest(path) or phase(lesson, plan, folder)[2] != record:
        raise ValueError("审查过程中记录有变更")
    return dict(trial=record["trial"], status=status, reader=base["reader"], abilities=abilities,
                learner_operation_observed=op == "recorded" and base["reader"] == "human",
                gaps=base["gaps"], pending=["source_review", "trace_authenticity", "rubric_review"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("seal", "release", "grade"))
    for name in ("lesson", "plan", "folder"):
        cli.add_argument(name, type=Path)
    args = vars(cli.parse_args())
    try:
        f = {"seal": seal, "release": release, "grade": grade}[args.pop("stage")]
        result = f(**args)
        print(canonical(result))
        if result.get("status") in {"audit_required", "fresh_reader_required", "revise", "operation_required"}:
            sys.exit(2)
    except (ValueError, TypeError, AttributeError, KeyError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
