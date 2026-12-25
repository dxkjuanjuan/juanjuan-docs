"""Shared facts for an explanation, a recall sheet and an annotated procedure."""
import re
import unicodedata
from concepts import FIELDS, validate_concept


def fields(item, required, optional=""):
    need, allow = set(required.split()), set(optional.split())
    if not isinstance(item, dict) or not need <= item.keys() <= need | allow:
        raise ValueError(f"请核对必填项 {required} 和可选项 {optional or '（无）'}")


def array(value, minimum=1, maximum=500):
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise ValueError(f"此处应有 {minimum} 至 {maximum} 项")
    return value


def plain(value, *, code=False):
    if (not isinstance(value, str) or value != value.strip() or not value or
            len(value) > (8192 if code else 2400) or
            any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value) or
            re.fullmatch(r"待补.*|待确认|[.。…?？]+|TBD|TODO|略", value, re.I)):
        raise ValueError("请补全单行可读文本，去掉控制字符、占位和首尾空白")
    return value


def prose(item, keys):
    for name in keys.split():
        plain(item[name])


def distinct(items):
    if len(set("".join(t.split()) for t in items)) != len(items):
        raise ValueError("应提供含义不同的内容，不能重复填写")


def identifier(value, seen):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,55}", plain(value)) or value in seen:
        raise ValueError(f"标识须唯一且以小写字母开头 {value}")
    seen.add(value)


def table(records, width):
    for record in array(records):
        for cell in array(record, width, width):
            plain(cell)


def state_tables(items):
    """Small read-along snapshots, where the same object can legitimately recur."""
    for item in array(items, 2, 4):
        fields(item, "title columns records read")
        prose(item, "title read")
        distinct([item["title"], item["read"]])
        columns = array(item["columns"], 1, 6)
        distinct([plain(c) for c in columns])
        table(array(item["records"], maximum=8), len(columns))
    distinct([item["title"] for item in items])


def procedure(work, jump, all_steps):
    fields(work, "setting columns records links steps")
    plain(work["setting"])
    columns = array(work["columns"], 2, 8)
    for col in columns:
        plain(col)
    distinct(columns)
    table(work["records"], len(columns))
    objects = [r[0] for r in work["records"]]
    distinct([x.casefold() for x in objects])
    if array(work["links"], 0):
        table(work["links"], 3)
        for start, _, end in work["links"]:
            if start not in objects or end not in objects:
                raise ValueError("关系的两端必须能在表中定位")
    for step in array(work["steps"], maximum=3000):
        fields(step, "id at action note expect ifWrong copy", "code requires whyFirst")
        if "requires" in step or "whyFirst" in step:
            prerequisites = array(step.get("requires"))
            plain(step.get("whyFirst"))
            for key in prerequisites:
                if plain(key) not in all_steps:
                    raise ValueError("准备步骤应当已经讲过，不能向后引用")
            distinct(prerequisites)
        identifier(step["id"], all_steps)
        prose(step, "at action note expect ifWrong copy")
        distinct([step[k] for k in ("action", "note", "expect", "ifWrong")])
        if step["at"] not in objects:
            raise ValueError("操作对象不在本节表格第一列")
        if step["copy"] not in ("off", "click", "hover"):
            raise ValueError("请选择 off、click 或 hover")
        if "code" in step:
            plain(step["code"], code=True)
        elif step["copy"] != "off":
            raise ValueError("仅单行原文可以复制")
    if jump not in [s["id"] for s in work["steps"]]:
        raise ValueError("请将 jump 指向本节关键步骤")


def operation_labels(spec):
    """Unambiguous setup instructions even when different chapters reuse a verb."""
    return {op["id"]: f'{chapter:02d} 节 · {index:02d} 步 · {op["at"]} · {op["action"]}'
            for chapter, unit in enumerate(spec["units"], 1)
            for index, op in enumerate(unit["work"]["steps"], 1)}


def assemble(unit, job):
    """Show how an expression is built; the last line must equal the real operation."""
    fields(job, "step title parts")
    prose(job, "step title")
    target = next((s for s in unit["work"]["steps"] if s["id"] == job["step"]), None)
    if not target or not target.get("code"):
        raise ValueError("逐步推演需要本节内有原文的操作")
    previous = ""
    stages = []
    for index, item in enumerate(array(job["parts"], 2, 12)):
        fields(item, "frame why")
        frame = plain(item["frame"], code=True)
        plain(item["why"])
        if frame.count("{{prev}}") != int(index > 0) or frame == "{{prev}}":
            raise ValueError("首步直接写片段，后续每步必须恰好承接一次上一步")
        left, _, right = frame.partition("{{prev}}")
        stages.append((left, previous, right, item["why"]))
        previous = left + previous + right
    if previous != target["code"]:
        raise ValueError("推演末步须与操作原文逐字相同")
    return stages


def validate(spec):
    fields(spec, "title intro units")
    prose(spec, "title intro")
    steps, images, terms, lessons, models = set(), set(), set(), set(), set()
    for u in array(spec["units"], maximum=150):
        fields(u, "id title lead bridge contrast takeaway question answer why verify jump work",
               "concepts applies prior image model assembly variants stages")
        prose(u, "title lead takeaway question answer why verify jump")
        distinct([u[k] for k in ("question", "answer", "why", "verify")])
        if "prior" in u:
            prior = u["prior"]
            fields(prior, "id recall")
            prose(prior, "id recall")
            if prior["id"] not in lessons:
                raise ValueError("回接的先修课必须已经出现")
        identifier(u["id"], lessons)
        if "applies" in u:
            applied = array(u["applies"], maximum=20)
            if any(plain(term) not in terms for term in applied):
                raise ValueError("应用节只能引用此前已定义的概念")
            distinct(applied)
        if "concepts" not in u and "applies" not in u:
            raise ValueError("请登记新概念或引用此前学过的概念")
        concepts = array(u["concepts"], maximum=20) if "concepts" in u else []
        for c in concepts:
            fields(c, " ".join(FIELDS), "url")
            for v in c.values():
                plain(v)
            validate_concept(c)
            if c["term"] in terms:
                raise ValueError("请合并同一知识点的首次定义")
            terms.add(c["term"])
        b = u["bridge"]
        fields(b, "need basics use result")
        prose(b, "need use result")
        for p in array(b["basics"], maximum=20):
            plain(p)
        distinct([b["need"], *b["basics"], b["use"], b["result"]])
        if "stages" in u:
            state_tables(u["stages"])
        if "model" in u:
            item = u["model"]
            fields(item, "before spec after")
            prose(item, "before after")
            distinct([item["before"], item["after"]])
            if not isinstance(item["spec"], dict):
                raise ValueError("请提供器件底稿")
            identifier(item["spec"].get("id"), models)
        if "image" in u:
            f = u["image"]
            fields(f, "key title question explanation source alt sha256 box")
            prose(f, "key title question explanation source alt sha256")
            if f["key"] in images:
                raise ValueError("读图定位重复")
            images.add(f["key"])
        table(u["contrast"], 3)
        if len(u["contrast"]) < 2:
            raise ValueError("请至少对照两种情形")
        procedure(u["work"], u["jump"], steps)
        jobs = ([u["assembly"]] if "assembly" in u else []) + array(u.get("variants", []), 0, 10)
        for job in jobs:
            assemble(u, job)
        distinct([job["step"] for job in jobs])
    return images
