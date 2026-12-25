"""Produce three cross-linked offline books, a reading plan and a verifiable distribution."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

from lxml.html import HTMLParser, fromstring
from figures import produce, _number
from json_input import parse_json, read_json
from series_input import validate
from series_views import BOOKS, html, ref


def encode(item):
    return json.dumps(item, ensure_ascii=False, indent=2, allow_nan=False).encode()


def lesson_artifacts(unit, inputs, scratch, earlier):
    b = unit["bridge"]
    item = dict(target="unit-" + unit["id"], question=unit["question"],
                chain=[unit["lead"], b["need"], *b["basics"], b["use"], b["result"], unit["takeaway"]],
                bridges=[b], figures=[])
    for key in ("concepts", "applies"):
        if key in unit:
            item[key] = unit[key]
    if "prior" in unit:
        p = unit["prior"]
        item["depends"] = [dict(taught=earlier[p["id"]], recall=p["recall"],
                                use=b["use"], **{"from": "unit-" + p["id"]})]
    earlier[unit["id"]] = b["result"]
    media = {}
    if "image" in unit:
        import focus
        f = unit["image"]
        path = inputs[f["key"]]
        if path.stat().st_size > focus.LIMIT:
            raise ValueError("单幅图超过 24 MiB")
        media["image"] = focus.frame(path.read_bytes(), f)
        focus.verify(fromstring(media["image"], parser=HTMLParser(huge_tree=True)), f)
        attrs = {k: f[k] for k in ("key", "box", "sha256", "alt", "source")}
        item["figures"].append(dict(focus=attrs, caption=f["title"], minWidth=220,
                                    before=f["question"], after=f["explanation"]))
    if "model" in unit:
        m = unit["model"]
        src = scratch / (unit["id"] + ".json")
        out = scratch / unit["id"]
        src.write_bytes(encode(m["spec"]))
        model = produce(src, out)
        for key, file in (("model","fragment.html"), ("css","figure.css"), ("js","use.js")):
            media[key] = (out / file).read_text("utf8")
        item["figures"].append(dict(caption=model["title"], minWidth=220,
                                    before=m["before"], after=m["after"]))
    return item, media


def check_links(folder, units):
    inventory, targets, stats = {}, [], {"steps": 0, "jumps": 0}
    if not isinstance(units, list) or not units:
        raise ValueError("请核对分册清单")
    for page, name in enumerate(BOOKS):
        doc = fromstring((folder / name).read_text("utf8"), parser=HTMLParser(huge_tree=True))
        ids = doc.xpath('//@id')
        if len(set(ids)) != len(ids) or not ids:
            raise ValueError(f"{name} 有缺失或重复锚点")
        inventory[name] = set(ids)
        lessons = doc.xpath('//main/article')
        if [node.get("id") for node in lessons] != ["unit-"+u["key"] for u in units]:
            raise ValueError("章节顺序或定位不符")
        for u, article in zip(units, lessons):
            dests = u["destinations"]
            expected = [BOOKS[n]+"#"+article.get("id") for n in (0, 1)]
            if (len(dests) != 3 or dests[:2] != expected or not dests[2].startswith(BOOKS[2]+"#op-")
                    or (page == 2 and dests[2].split("#",1)[1] not in article.xpath('.//*[@data-step]/@id'))
                    or article.xpath('./div[@class="across"]/a/@href') != [d for n,d in enumerate(dests) if n!=page]):
                raise ValueError("跨册跳转与本节目标不一致")
        stats["steps"] += len(doc.xpath('//*[@data-step]'))
        for link in doc.xpath('//a/@href'):
            if link.lower().startswith(("https://", "http://")):
                continue
            dest, _, anchor = link.partition("#")
            targets.append((dest or name, anchor))
            if dest:
                stats["jumps"] += 1
    for dest, anchor in targets:
        if anchor not in inventory.get(dest, ()):
            raise ValueError(f"跳转位置不存在 {dest}#{anchor}")
    return stats


def verify(folder, *, plan=None):
    meta = read_json(folder / "manifest.json")
    if plan is not None:
        raw = plan.read_bytes()
        spec = parse_json(raw.decode("utf-8-sig"), parse_float=_number)
        validate(spec)
        if (meta["source"] != sha256(raw).hexdigest() or meta["units"] != destinations(spec)):
            raise ValueError("底稿版本或跨册目标与生成时不一致")
    names = [*BOOKS, "reading.json", "books.zip"]
    actual = {k: sha256((folder / k).read_bytes()).hexdigest() for k in names}
    if meta["outputs"] != actual or meta["navigation"] != check_links(folder, meta["units"]):
        raise ValueError("文件与生成记录不同，需重新核查")
    with ZipFile(folder / "books.zip") as z:
        if sorted(z.namelist()) != sorted(BOOKS):
            raise ValueError("分发包有缺页或多余文件")
        for k in BOOKS:
            if z.getinfo(k).file_size != (folder / k).stat().st_size or sha256(z.read(k)).hexdigest() != actual[k]:
                raise ValueError("压缩包与本地版本不符")
    return meta


def destinations(spec):
    return [dict(key=u["id"], destinations=[ref(u, i) for i in range(3)]) for u in spec["units"]]


def build(job, output, *, images=None):
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if job.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("请按主题拆分超过 16 MiB 的底稿")
    raw = job.read_bytes()
    spec = parse_json(raw.decode("utf-8-sig"), parse_float=_number)
    keys = validate(spec)
    images = images or {}
    if images.keys() != keys:
        raise ValueError("用 --image 图号 路径 逐一指定原图，不能漏传或多传")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder, scratch = Path(tmp) / "set", Path(tmp) / "art"
        folder.mkdir()
        scratch.mkdir()
        earlier = {}
        items, media = zip(*(lesson_artifacts(u, images, scratch, earlier) for u in spec["units"]))
        (folder / "reading.json").write_bytes(encode({"units": items}))
        with ZipFile(folder / "books.zip", "x", compression=ZIP_DEFLATED) as package:
            for page, name in enumerate(BOOKS):
                page_bytes = html(spec, page, media).encode()
                (folder / name).write_bytes(page_bytes)
                package.writestr(name, page_bytes)
        units = destinations(spec)
        meta = dict(source=sha256(raw).hexdigest(), navigation=check_links(folder,units), units=units,
                    outputs={p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())})
        (folder / "manifest.json").write_bytes(encode(meta))
        verify(folder,plan=job)
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        os.rename(folder, output)
    return meta


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(dest="action", required=True)
    create = modes.add_parser("build")
    create.add_argument("job", type=Path)
    create.add_argument("output", type=Path)
    create.add_argument("--image", nargs=2, action="append", metavar=("KEY","PATH"), default=[])
    checker = modes.add_parser("verify")
    checker.add_argument("output", type=Path)
    checker.add_argument("--plan", type=Path)
    args = cli.parse_args()
    try:
        if args.action == "build":
            images = {key: Path(file) for key, file in args.image}
            if len(images) != len(args.image):
                raise ValueError("同一图号只传一次")
            meta = build(args.job, args.output, images=images)
        else:
            meta = verify(args.output,plan=args.plan)
        print(json.dumps({"files": "consistent", **meta["navigation"], "pending":
                          ["teaching", "source", "render", "interaction", "reader"]}, ensure_ascii=False))
    except (OSError, BadZipFile, ValueError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
