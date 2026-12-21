"""Snapshot a scoped review, then recheck file identities and required evidence."""
import argparse
import json
import sys
from pathlib import Path
from json_input import read_json as read


def digest(path):
    from hashlib import sha256
    h = sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def unique_strings(obj, key):
    values = obj[key]
    if (not isinstance(values, list) or not values or
            not all(isinstance(x, str) and x.strip() for x in values) or len(set(values)) != len(values)):
        raise ValueError(f"{key} must be a nonempty list of unique identifiers")
    return values


def snapshot(spec):
    plan = read(spec)
    sources = unique_strings(plan, "sources")
    outputs = unique_strings(plan, "outputs")
    unique_strings(plan, "inventory")
    if not isinstance(plan["checks"], list):
        raise ValueError("checks must be a list")
    files = [spec, *((spec.parent / p).resolve() for p in sources + outputs)]
    if len(files) != len(set(files)):
        raise ValueError("manifest, sources and outputs must be separate files")
    return {"manifest": spec.name, "sha256": [digest(p) for p in files]}


def bind(spec, lock):
    if spec.parent != lock.parent:
        raise ValueError("keep the lock next to its manifest")
    state = snapshot(spec)
    with lock.open("x", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    return {"bound": len(state["sha256"]) - 1, "review": "unchecked"}


def check(lock):
    state = read(lock)
    spec = lock.with_name(state["manifest"])
    if snapshot(spec) != state:
        return {"issues": ["changed files or manifest"], "review": "stale"}
    plan = read(spec)
    issues = []
    remaining = set(plan["inventory"])
    for row in plan["checks"]:
        key = row["id"]
        if key not in remaining:
            issues.append([key, "duplicate or undeclared"])
            continue
        remaining.remove(key)
        for name in ("location", "target", "method", "evidence"):
            if not isinstance(row.get(name), str) or not row[name].strip():
                issues.append([key, "missing " + name])
        if row.get("source") not in plan["sources"] or row.get("output") not in plan["outputs"]:
            issues.append([key, "unbound source or output"])
        if row.get("status") != "pass":
            issues.append([key, row.get("status", "unknown")])
    issues.extend([key, "missing"] for key in sorted(remaining))
    for kind in ("source", "output"):
        for item in plan[kind + "s"]:
            if not any(row.get(kind) == item for row in plan["checks"]):
                issues.append([item, "no checks"])
    if snapshot(spec) != state:
        issues.append("files changed during review")
    return {"issues": issues, "review": "incomplete" if issues else "recorded_checks_only"}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="cmd", required=True)
    binder = commands.add_parser("bind")
    binder.add_argument("manifest", type=Path)
    binder.add_argument("lock", type=Path)
    commands.add_parser("check").add_argument("lock", type=Path)
    args = cli.parse_args()
    try:
        result = bind(args.manifest.resolve(), args.lock.resolve()) if args.cmd == "bind" else check(args.lock.resolve())
        print(json.dumps(result))
        sys.exit(2 if result.get("issues") else 0)
    except (ValueError, TypeError, OSError, KeyError, AttributeError) as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)
