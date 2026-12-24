"""Bind an authored course outline, local stills and optional AI notes to a handout.

Inputs are private authoring data. Never treat a note as the authority for a
definition. This check can verify traceability, not the truth of a paraphrase.
"""
import argparse
import base64
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from lxml import etree, html

from inspect_doc import fingerprint, word_paragraph, FORMULA_REVIEW
from json_input import read_json, parse_json

FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,flv,asf,mpeg,mpegts"
LABELS = {"核对一致", "补充条件", "纠正", "不采用"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def local(root, name):
    require(isinstance(name, str) and name.strip() and
            not re.search(r"^[a-z]+://|^[/\\]{2}", name, re.I), "local path required")
    path = (root / name).resolve(strict=True)
    require(path.is_file() and not str(path).startswith(("//", "\\\\")), "local file required")
    return path


def paragraphs(path):
    """Number nonempty main-story paragraphs, including cells in document order."""
    if path.suffix.lower() in {".txt", ".md"}:
        return [s.strip() for s in path.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    require(path.suffix.lower() == ".docx", "notes must be DOCX, TXT or MD")
    with ZipFile(path) as z:
        info = z.getinfo("word/document.xml")
        require(info.file_size < 64 * 1024**2, "oversize notes XML")
        doc = etree.fromstring(z.read(info), etree.XMLParser(resolve_entities=False, no_network=True))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines = []
    for p in doc.xpath("//w:body//w:p", namespaces=ns):
        text = word_paragraph(p)
        if text:
            lines.append(text)
    return lines


def stamp(t):
    ms = round(t * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}" + (f".{ms%1000:03}" if ms%1000 else "")


def media(program, args):
    result = subprocess.run([program, "-v", "error", "-protocol_whitelist", "file,pipe",
                             "-format_whitelist", FORMATS, *args], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=120)
    if result.returncode or not result.stdout:
        raise ValueError(f"{program} failed: {result.stderr[:240].decode('utf8','replace')}")
    return result.stdout


def capture(path, t):
    return media("ffmpeg", ["-nostdin", "-ss", str(t), "-threads", "2", "-i", str(path),
                            "-map", "0:v:0", "-frames:v", "1", "-an", "-sn", "-dn",
                            "-c:v", "mjpeg", "-q:v", "2", "-threads", "1", "-f", "image2pipe", "-"])


def notes_for(row, root):
    notes = []
    for i, n in enumerate(row.get("notes", []), 1):
        doc = local(root, n["doc"])
        lines = paragraphs(doc)
        p = n["paragraph"]
        key = f'{row["target"]}-n{i}'
        require(type(p) is int and 1 <= p <= len(lines) and isinstance(n["quote"], str)
                and n["quote"].strip() and FORMULA_REVIEW not in n["quote"] and n["quote"] in lines[p-1], f"{key}: quote / paragraph mismatch")
        require(n["verdict"] in LABELS and isinstance(n["reason"], str) and n["reason"].strip()
                and n["reason"].strip() != n["quote"].strip(), f"{key}: review needs an explanation")
        require(n["basis"] in row["terms"], f"{key}: identify an independent concept reference")
        display=n.get("display","annotated")
        require(display in {"integrated","annotated"}, f"{key}: unknown note display")
        notes.append(dict(id=key, sha256=fingerprint(doc), display=display,
                          **{k:n[k] for k in ("paragraph", "quote", "verdict", "reason", "basis")}))
    return notes


def materialize(path, output, existing=None):
    rows = read_json(path)["units"]
    require(isinstance(rows, list) and rows, "empty course")
    keys = [r["target"] for r in rows]
    require(all(isinstance(k, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", k)
                for k in keys) and len(keys) == len({k.casefold() for k in keys}), "unsafe or duplicate target")
    units = []
    if existing is not None:
        require(existing.get("outline") == fingerprint(path), "outline changed")
    for number, row in enumerate(rows):
        key, terms, times = row["target"], row["terms"], row["seconds"]
        require(isinstance(terms, list) and terms and all(isinstance(t, str) and t.strip() for t in terms)
                and len(set(terms)) == len(terms), f"{key}: list the intended concepts")
        require(isinstance(times, list) and times and all(type(t) in (float, int) and math.isfinite(t)
                and 0 <= t < 10**7 and round(t, 3) == t for t in times)
                and len(set(times)) == len(times), f"{key}: unique capture points required")
        notes = notes_for(row, path.parent)
        film = local(path.parent, row["video"])
        digest = fingerprint(film)
        if existing is not None:
            prior = existing["units"][number]
            require(prior["video"] == digest and notes == prior["notes"], f"{key}: source changed")
        duration = float(media("ffprobe", ["-show_entries", "format=duration", "-of", "csv=p=0", str(film)]))
        require(math.isfinite(duration) and max(times) < duration, f"{key}: timestamp outside recording")
        frames = []
        for i, t in enumerate(times, 1):
            frame_id = f"{key}-f{i}"
            name = frame_id + ".jpg"
            data = capture(film, t)
            if existing is None:
                (output / name).write_bytes(data)
            else:
                require(data == (output / name).read_bytes(), f"{frame_id}: source frame changed")
            frames.append(dict(id=frame_id, file=name, stamp=stamp(t), sha256=fingerprint(output / name)))
        units.append(dict(target=key, terms=terms, duration=duration, video=digest, frames=frames, notes=notes))
    return dict(outline=fingerprint(path), units=units)


def prepare(path, output):
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as scratch:
        temp = Path(scratch) / "sources"
        temp.mkdir()
        index = materialize(path, temp)
        (temp/"map.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf8")
        temp.rename(output)
    return index


def match_html(index, page_bytes, plan, folder):
    doc = html.document_fromstring(page_bytes.decode("utf-8-sig"),
                                   parser=html.HTMLParser(no_network=True, huge_tree=True))
    targets = [u["target"] for u in index["units"]]
    require(plan.get("mode") == "course" and [u["target"] for u in plan["units"]] == targets,
            "reading plan and source inventory differ")
    require(doc.xpath("//*[@data-course]/@id") == targets and
            len(doc.xpath("//*[@data-course]")) == len(targets), "unmapped or missing chapter")
    frames = notes = 0
    for unit, chapter, reading in zip(index["units"], doc.xpath("//*[@data-course]"), plan["units"]):
        key = unit["target"]
        require(reading.get("material") == unit, f"{key}: reading material differs from reviewed sources")
        require(chapter.xpath(".//*[@data-core]/@data-core") == unit["terms"] ==
                [c["term"] for c in reading["concepts"]], f"{key}: missing or reordered concept")
        planned = [f for f in reading["figures"] if f.get("frameIds")]
        shown = chapter.xpath(".//figure[.//img[@data-frame]]")
        require(len(shown) == len(planned), f"{key}: frame and figure count mismatch")
        ordered = []
        stamps = {f["id"]: f["stamp"] for f in unit["frames"]}
        for rule, figure in zip(planned, shown):
            actual = figure.xpath(".//img[@data-frame]/@data-frame")
            captions = figure.xpath("./figcaption")
            require(actual == rule["frameIds"] and len(captions) == 1 and rule["caption"].strip()
                    and rule["caption"] in captions[0].text_content(), f"{key}: figure and frames differ")
            times = re.findall(r"(?<![\d:.])\d{2,}:\d\d:\d\d(?:\.\d+)?(?![\d.]|:\d)",
                               captions[0].text_content())
            require(times == [stamps.get(i) for i in actual], f"{key}: frame time order differs")
            ordered.extend(actual)
        require(ordered == [f["id"] for f in unit["frames"]], f"{key}: frame order differs")
        for frame in unit["frames"]:
            ref = frame["id"]
            images = chapter.xpath(".//figure//img[@data-frame=$id]", id=ref)
            require(len(images) == 1, f"{ref}: frame missing or duplicated")
            img = images[0]
            require(not img.get("srcset") and not img.xpath("ancestor::picture"),
                    f"{ref}: alternate image requires separate review")
            src = "data:image/jpeg;base64," + base64.b64encode((folder/frame["file"]).read_bytes()).decode()
            require(img.get("src") == src, f"{ref}: embedded image differs from capture")
            frames += 1
        for note in unit["notes"]:
            ref = note["id"]
            nodes = chapter.xpath(".//*[@data-note=$id]", id=ref)
            require(len(nodes) == 1 and nodes[0].get("data-basis") == note["basis"],
                    f"{ref}: missing note or basis")
            visible = nodes[0].text_content()
            phrases = [note["reason"]]
            if note["display"] == "annotated":
                phrases.extend(["AI 总结", f'第{note["paragraph"]}段', note["quote"], note["verdict"]])
            require(all(p in visible for p in phrases), f"{ref}: missing origin, decision or reason")
            notes += 1
    require(frames == len(doc.xpath("//*[@data-frame]")) and notes == len(doc.xpath("//*[@data-note]")),
            "extra frame or note")
    return dict(status="reader_required", units=len(targets), frames=frames, notes=notes,
                html=sha256(page_bytes).hexdigest(), outline=index["outline"],
                pending=["coverage", "source_fidelity", "teaching.cjs", "independent_transfer"])


def verify(path, folder, page, reading):
    files = (path, folder/"map.json", page, reading)
    before = tuple(map(fingerprint, files))
    registered = read_json(folder/"map.json")
    index = materialize(path, folder, registered)
    require(index == registered, "capture map changed")
    raw = reading.read_bytes()
    result = match_html(index, page.read_bytes(), parse_json(raw.decode("utf-8-sig")), folder)
    result["reading"] = sha256(raw).hexdigest()
    require((result["html"], result["reading"]) == before[2:] and tuple(map(fingerprint, files)) == before,
            "files changed during inspection")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    for cmd in ("prepare", "verify"):
        parser = sub.add_parser(cmd)
        parser.add_argument("outline", type=Path)
        parser.add_argument("folder", type=Path)
        if cmd == "verify":
            parser.add_argument("html", type=Path)
            parser.add_argument("reading", type=Path)
    args = cli.parse_args()
    try:
        if args.cmd == "prepare":
            result = prepare(args.outline, args.folder)
            print(json.dumps(dict(status="prepared", units=len(result["units"]), outline=result["outline"])))
        else:
            print(json.dumps(verify(args.outline,args.folder,args.html,args.reading),ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError, IndexError, BadZipFile, etree.Error,
            subprocess.TimeoutExpired) as exc:
        print(json.dumps({"status":"revise", "error":str(exc)},ensure_ascii=False))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
