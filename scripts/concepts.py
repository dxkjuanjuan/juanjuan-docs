"""Validate the declared structure; editorial review must verify the cited source."""
import re
from urllib.parse import urlsplit

FIELDS = ("term", "definition", "authority", "locator", "form", "plain", "event")
FORMS = ("原文", "译文", "中文释义", "综合释义")
LOCATOR = (r"§\s*\d|第[一二三四五六七八九十百千零〇至\d.～–-]+[章节条页款]"
           r"|\b(?:pages?|p\.|section|chapter)\s*\d|(?:条目|小节|章节)\s*[^\s，。、：:]+"
           r"|(?:图|表)\s*[一二三四五六七八九十百千零〇\d]|(?:附录|appendix)\s*[A-Z\d]")
UNVERIFIED = re.compile(
    r"(?:AI|机器|大模型|自动)(?:生成的?|整理的?)?(?:摘要|总结|笔记|纪要|概括)"
    r"|待核实|有待查证|暂缺|请补充|尚未验证|待确认|待补|TBD\b|TODO\b", re.I)


def weak_reference(value):
    compact = re.sub(r"[\s_·-]", "", value)
    return bool(UNVERIFIED.search(compact) or
                re.fullmatch(r"(?:参考资料|资料|网络|网上|教材|课本|AI|网络搜索)[\d号]*", compact, re.I))


def validate_url(url):
    if not isinstance(url, str) or re.search(r'[\s\x00-\x1f<>"\\]', url):
        raise ValueError("use a public HTTP(S) citation URL")
    parts = urlsplit(url)
    if parts.scheme not in {"https", "http"} or not parts.hostname or parts.username is not None:
        raise ValueError("no credentials, scripts or local files in citations")
    if parts.port is not None and parts.port == 0:
        raise ValueError("invalid port")


def validate_concept(item):
    for key in FIELDS:
        value = item.get(key)
        if not isinstance(value, str) or not value.strip() or re.fullmatch(
                r"待.*|略|参考资料|未知|无|TBD|TODO|N/A|[.。…?？-]+", value.strip(), re.I):
            raise ValueError(f"core concept requires {key}")
    if "url" in item:
        validate_url(item["url"])
    if weak_reference(item["authority"]) or weak_reference(item["locator"]):
        raise ValueError("AI notes and placeholders cannot be the cited authority")
    if item["form"] not in FORMS or not re.search(LOCATOR, item["locator"], re.I):
        raise ValueError("specify citation form and exact locator")
    if item["term"].strip() not in item["definition"] or len({
        "".join(item[k].split()) for k in ("term", "definition", "plain", "event")
    }) != 4:
        raise ValueError("name the term and supply distinct definition, explanation and example")


def citation(item):
    return "　".join(item[key].strip() for key in ("form", "authority", "locator"))
