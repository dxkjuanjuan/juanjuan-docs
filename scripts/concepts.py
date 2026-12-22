"""Validate the declared structure; editorial review must verify the cited source."""
import re

FIELDS = ("term", "definition", "authority", "locator", "form", "plain", "event")
FORMS = ("原文", "译文", "中文释义", "综合释义")
LOCATOR = r"§\s*\d|第[一二三四五六七八九十百千零〇至\d.～–-]+[章节条页款]|(?:page|p\.|section|chapter|条目|小节|章节|图|表)\s*\S+"


def validate_concept(item):
    for key in FIELDS:
        value = item.get(key)
        if not isinstance(value, str) or not value.strip() or re.fullmatch(
                r"待.*|略|参考资料|未知|无|TBD|TODO|N/A|[.。…?？-]+", value.strip(), re.I):
            raise ValueError(f"core concept requires {key}")
    if item["form"] not in FORMS or not re.search(LOCATOR, item["locator"], re.I):
        raise ValueError("specify citation form and exact locator")
    if item["term"].strip() not in item["definition"] or len({
        "".join(item[k].split()) for k in ("term", "definition", "plain", "event")
    }) != 4:
        raise ValueError("name the term and supply distinct definition, explanation and example")


def citation(item):
    return "　".join(item[key].strip() for key in ("form", "authority", "locator"))
