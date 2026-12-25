"""Check declared landmarks in a rendered PDF and bind a separate page-by-page reading."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import unicodedata

from evidence import digest
from json_input import read_json
from profiles import PROFILES
from inspect_doc import page_reading_flags

RULES = {"below", "align_left", "align_right", "same_page", "near", "beside", "after"}
SCALE = 1.6


def text(v):
    if not isinstance(v, str) or not v.strip():
        raise ValueError("请补齐文字说明")
    return v.strip()


def norm(s):
    return "".join(unicodedata.normalize("NFKC", s).split())


def validate(plan):
    profile = plan["profile"]
    limits = PROFILES[profile].copy()
    if set(plan) - {"profile", "anchors", "relations", "min_pt", "template", "pages"}:
        raise ValueError("核对版面检查字段")
    if "min_pt" in plan:
        text(plan["template"])
        for role, size in plan["min_pt"].items():
            if role not in limits or type(size) not in (int,float) or not 1 <= size <= 150:
                raise ValueError("无效的字号要求")
            limits[role] = size
    def positive(v):
        return type(v) is int and v > 0
    if "pages" in plan and not positive(plan["pages"]):
        raise ValueError("页数应为正整数")
    keys = set()
    if not isinstance(plan["anchors"], list) or len(plan["anchors"]) < 2:
        raise ValueError("请登记至少两处可从纸面读回的文字")
    for a in plan["anchors"]:
        key = text(a["id"])
        if (key in keys or key != a["id"] or a["role"] not in limits
                or set(a) - {"id", "role", "text", "page", "occurrence", "keep"}
                or type(a.get("keep",False)) is not bool
                or not all(positive(a.get(k, 1)) for k in ("page","occurrence"))):
            raise ValueError("定位名称、角色或页码有误")
        text(a["text"])
        keys.add(key)
    if not isinstance(plan["relations"], list) or not plan["relations"]:
        raise ValueError("请明确读者需要并排比较或按顺序读到的内容")
    for pair in plan["relations"]:
        if (set(pair) != {"a","b","rule"} or pair["rule"] not in RULES or pair["a"] == pair["b"]
                or not {pair["a"],pair["b"]} <= keys):
            raise ValueError("未登记的关系或位置")
    return limits


def find_anchors(items, page, image, index):
    letters, glyphs = [], []
    for char in page.chars:
        token = norm(char["text"])
        letters.append(token)
        glyphs.extend([char] * len(token))
    line = "".join(letters)
    hits = {}
    for a in items:
        if a.get("page",index) != index:
            continue
        key = a["id"]
        pattern = norm(a["text"])
        start = 0
        while (at := line.find(pattern, start)) != -1:
            row = glyphs[at:at+len(pattern)]
            x = min(c["x0"] for c in row)
            y = min(c["top"] for c in row)
            right = max(c["x1"] for c in row)
            bottom = max(c["bottom"] for c in row)
            small = min(c["size"] for c in row)
            inside = x >= 0 and y >= 0 and right <= page.width+1 and bottom <= page.height+1
            # A text layer can remain under an opaque cover. Check rendered patches too.
            patches = []
            for c in row:
                b = (max(0,math.floor(c["x0"]*SCALE)),max(0,math.floor(c["top"]*SCALE)),
                     min(image.width,math.ceil(c["x1"]*SCALE)),min(image.height,math.ceil(c["bottom"]*SCALE)))
                if b[2] > b[0] and b[3] > b[1]:
                    lo,hi=image.crop(b).getextrema()
                    patches.append(hi-lo)
            info = dict(page=index,box=[round(v,2) for v in (x,y,right,bottom)],pt=round(small,2),
                        inside=inside,visible=sum(p>=36 for p in patches),glyphs=len(row))
            hits.setdefault(key,[]).append(info)
            start = at + len(pattern)
    return hits


def relation_ok(rule, a, b):
    if a["page"] != b["page"]:
        return rule == "after" and b["page"] > a["page"]
    x, y, r, d = a["box"]
    u, v, w, h = b["box"]
    return {"after": v >= d-2 or (u >= r-1 and abs(v-y) <= 3),
            "same_page": True, "near": -2 <= v-d <= 72, "below": v >= d-2,
            "align_left": abs(x-u) <= 3, "align_right": abs(r-w) <= 3,
            "beside": min(h,d) > max(v,y) and u >= r-1}[rule]


def analyze(source, request, destination):
    import pypdfium2 as pdfium
    import pdfplumber
    if source.stat().st_size > 128*1024*1024:
        raise ValueError("请按章节分册复核")
    raw = source.read_bytes()
    plan_digest = digest(request)
    plan = read_json(request)
    limits = validate(plan)
    pages, matches, issues, printed = [], {}, [], []
    def issue(code, where):
        issues.append(dict(issue=code, location=where))
    pdf = pdfium.PdfDocument(raw)
    try:
        with pdfplumber.open(BytesIO(raw)) as text_pdf:
            if not len(pdf) or len(pdf) != len(text_pdf.pages):
                raise ValueError("页数不一致")
            if len(pdf) != plan.get("pages", len(pdf)):
                issue("pages", len(pdf))
            for n, layer in enumerate(text_pdf.pages,1):
                page = pdf[n-1]
                width,height = page.get_size()
                if not (0 < width <= 2400 and 0 < height <= 2400):
                    raise ValueError("异常页面尺寸")
                if plan["profile"] == "defense" and width <= height:
                    issue("orientation", n)
                if abs(width-layer.width)>1 or abs(height-layer.height)>1:
                    raise ValueError("显示与提取范围不一致，请先核对裁切框")
                bitmap = page.render(scale=SCALE)
                image = bitmap.to_pil().convert("RGB")
                bitmap.close()
                page.close()
                gray = image.convert("L")
                ink = sum(gray.histogram()[:220])/(gray.width*gray.height)
                if ink < .00015:
                    issue("nearly_blank", n)
                name = f"page-{n:03}.png"
                data = BytesIO()
                image.save(data, format="PNG")
                if destination is not None:
                    (destination/name).write_bytes(data.getvalue())
                pages.append(dict(page=n,image=name,sha256=sha256(data.getvalue()).hexdigest(),
                                  ink_fraction=round(ink,5),size=[round(width,2),round(height,2)]))
                for k,items in find_anchors(plan["anchors"],layer,gray,n).items():
                    matches.setdefault(k,[]).extend(items)
                printed.append(layer.extract_text() or "")
                layer.close()
    finally:
        pdf.close()
    found = {}
    for a in plan["anchors"]:
        key=a["id"]
        choices=matches.get(key,[])
        occurrence=a.get("occurrence",1)
        if occurrence>len(choices):
            issue("missing",key)
            continue
        if len(choices)>1 and "occurrence" not in a:
            issue("ambiguous",key)
            continue
        candidate=found[key]=choices[occurrence-1]
        if a.get("keep") and candidate["box"][3]-candidate["box"][1]>candidate["pt"]*1.55:
            issue("split",key)
        if not candidate["inside"]:
            issue("outside",key)
        if candidate["pt"]+.08 < limits[a["role"]]:
            issue("small",key)
        if candidate["visible"] != candidate["glyphs"]:
            issue("no_ink",key)
    for pair in plan["relations"]:
        left,right=pair["a"],pair["b"]
        if left in found and right in found and not relation_ok(pair["rule"],found[left],found[right]):
            issue(pair["rule"],[left,right])
    if digest(request) != plan_digest or digest(source) != sha256(raw).hexdigest():
        raise ValueError("核对时原件发生变动")
    return dict(status="revise" if issues else "read_pages", profile=plan["profile"], issues=issues,
                document=sha256(raw).hexdigest(),plan=plan_digest, anchors=found,pages=pages, warnings=page_reading_flags(printed),
                pending=["read_all_pages","semantic_alignment","source_fidelity","unmarked_regions"])


def render(source, request, output):
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)/"review"
        stage.mkdir()
        result=analyze(source,request,stage)
        (stage/"layout.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        os.rename(stage,output)
    return result


def review(source, request, output, log):
    report=read_json(output/"layout.json")
    if report != analyze(source,request,None) or report["issues"]:
        raise ValueError("当前渲染与留存版本不一致，或仍有问题需修正")
    entry=read_json(log)
    text(entry["reviewer"])
    if (entry["document"] != report["document"] or entry["profile"] != report["profile"]
            or entry.get("plan") != report["plan"]
            or len(entry["pages"]) != len(report["pages"])):
        raise ValueError("请逐页复查同一版本")
    for page, check in zip(report["pages"],entry["pages"]):
        if (check["sha256"] != page["sha256"] or type(check["page"]) is not int
                or check["page"] != page["page"] or check["judgment"] != "legible"
                or digest(output/page["image"]) != page["sha256"]):
            raise ValueError("检查记录与页图不一致或需修正")
        text(check["reason"])
        text(check["readback"])
    return dict(status="review_record_only",document=report["document"],plan=report["plan"],log=digest(log),
                pages=len(report["pages"]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("render","review"))
    for key in ("source","request","output"):
        cli.add_argument(key, type=Path)
    cli.add_argument("--log",type=Path)
    args=cli.parse_args()
    try:
        if args.stage=="review":
            if not args.log:
                cli.error("请提供逐页复核记录 --log")
            result=review(args.source,args.request,args.output,args.log)
        else:
            result=render(args.source,args.request,args.output)
        print(json.dumps(result,ensure_ascii=False))
        if result["status"]=="revise":
            sys.exit(2)
    except (OSError,ValueError,TypeError,AttributeError,KeyError,ImportError) as exc:
        cli.error(str(exc))
