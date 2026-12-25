"""Separate unseen tasks from their rubric and validate a version-bound reading record."""
import argparse
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

from evidence import digest
from json_input import read_json


def required(item, field):
    value = item.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing {field}")
    return value.strip()


def unique(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("nonempty list required")
    result = {}
    for row in rows:
        key = required(row, "id")
        if key in result:
            raise ValueError(f"duplicate {key}")
        result[key] = row
    return result


def identity(lesson, plan):
    return {"lesson": digest(lesson), "plan": digest(plan)}


def prepare(lesson, plan, lock):
    before = identity(lesson, plan)
    questions = unique(read_json(plan)["questions"])
    prompts = []
    for key, row in questions.items():
        required(row, "rubric")
        required(row, "kind")
        prompts.append({"id": key, "prompt": required(row, "prompt")})
    if before != identity(lesson, plan):
        raise ValueError("inputs changed during preparation")
    trial = uuid4().hex
    with lock.open("x", encoding="utf8") as out:
        json.dump(dict(before, trial=trial), out, indent=2)
    return {"trial": trial, "questions": prompts}


def delivery_verified(access):
    """Check declared page evidence, not the contents of the image or the log."""
    if access.get("delivery", "document") == "document" and not any(
        field in access for field in ("pages", "page_count", "coverage")
    ):
        return True
    rows = access.get("pages")
    count = access.get("page_count")
    coverage = access.get("coverage")
    if (access.get("delivery") != "pages" or type(count) is not int or count < 1
            or not isinstance(rows, list) or len(rows) != count
            or not isinstance(coverage, str) or not coverage.strip()):
        return False
    seen = set()
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or type(row.get("index")) is not int or row["index"] != index:
            return False
        section, sent = row.get("expected"), row.get("sent")
        if (not isinstance(section, str) or not section.strip() or section != row.get("observed")
                or not isinstance(sent, str) or not re.fullmatch(r"[a-f0-9]{64}", sent)
                or sent != row.get("received") or sent in seen):
            return False
        seen.add(sent)
    return True


def check(lesson, plan, lock, reading):
    state = read_json(lock)
    trial = required(state, "trial")
    if state != dict(identity(lesson, plan), trial=trial):
        raise ValueError("lesson or plan changed, start a new trial")
    questions = unique(read_json(plan)["questions"])
    record = read_json(reading)
    if required(record, "trial") != trial:
        raise ValueError("trial mismatch")
    mode = required(record, "mode")
    reader = required(record, "reader")
    if mode not in {"blind", "reread", "assisted"} or reader not in {"model", "human"}:
        raise ValueError("invalid reader or mode")
    required(record, "retell")
    answers = unique(record["answers"])
    if answers.keys() != questions.keys():
        raise ValueError("answer IDs differ from plan")
    gaps, independent, procedures, extensions = [], [], [], []
    for key, question in questions.items():
        entry = answers[key]
        required(entry, "answer")
        basis = required(entry, "basis")
        grade = required(entry, "grade")
        if grade not in {"independent", "partial", "blocked"}:
            raise ValueError("invalid grade")
        if question["kind"] == "procedure":
            procedures.append(key)
        if question["kind"] == "extension":
            extensions.append(dict(id=key, grade=grade, basis=basis,
                                   gap=required(entry, "gap") if grade != "independent" else None))
        elif grade != "independent":
            gaps.append(dict(id=key, basis=basis, grade=grade, gap=required(entry, "gap")))
        elif mode == "blind":
            independent.append(key)
    if state != dict(identity(lesson, plan), trial=trial):
        raise ValueError("lesson or plan changed during review")
    # This validates the reviewer’s declaration. It cannot observe tools or grade prose.
    access = record.get("access")
    recorded = (isinstance(access, dict) and access.get("result") == "within_scope"
                and type(access.get("closed_calls")) is int and access["closed_calls"] == 0
                and isinstance(access.get("basis"), str) and access["basis"].strip()
                and delivery_verified(access))
    if mode == "blind" and not recorded:
        independent, extensions = [], []
        status = "audit_required"
    elif gaps:
        status = "revise"
    elif mode != "blind":
        status = "fresh_reader_required"
    else:
        status = "simulation_only" if reader == "model" else "reader_record_only"
    return dict(trial=trial, status=status, reader=reader, mode=mode, independent=independent,
                gaps=gaps, practice_unverified=procedures, extensions=extensions)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(required=True)
    for func in (prepare, check):
        parser = sub.add_parser(func.__name__)
        parser.set_defaults(func=func)
        for name in ("lesson", "plan", "lock"):
            parser.add_argument(name, type=Path)
        if func is check:
            parser.add_argument("reading", type=Path)
    args = vars(cli.parse_args())
    try:
        result = args.pop("func")(**args)
        print(json.dumps(result, ensure_ascii=False))
        if result.get("status") in {"revise", "fresh_reader_required", "audit_required"}:
            sys.exit(2)
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)
