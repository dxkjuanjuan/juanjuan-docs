"""Conservative preflight for editable 16:9 drafts. Always render in the target viewer."""
import io
import math
import re
import unicodedata

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.util import Inches, Pt

from concepts import citation


def line_cost(text, width, points):
    """Estimate lines from the usable width, reserving room for word boundaries."""
    def advance(c):
        if unicodedata.east_asian_width(c) in "WFA" or c in "MW@#":
            return 1.0
        return .62
    per_line = width * 72 * .88 / points
    return sum(max(1, math.ceil(sum(map(advance, row)) / per_line)) for row in text.split("\n"))


def paginate(parts, width, capacity=9):
    """Prefer whole paragraphs. Only split overlong prose at sentence boundaries."""
    pages, block, used = [], [], 0
    for role, text in parts:
        pieces = [text]
        if line_cost(text, width, 21) > capacity and role not in ("reference", "point"):
            pieces = re.split(r"(?<=[。！？])|(?<=\.)(?=\s)", text)
        for part in pieces:
            if not part:
                continue
            cost = line_cost(part, width, 21)
            if cost > capacity:
                raise ValueError(f"split oversized slide {role} at a meaningful boundary")
            if used + cost > capacity:
                pages.append(block)
                block, used = [], 0
            block.append((role, part))
            used += cost
    if block:
        pages.append(block)
    return pages


def slide_body(row, talk):
    parts = []
    if row.get("definition"):
        parts += [("definition",row["definition"]), ("reference",citation(row)),
                  ("plain",row["plain"]), ("event",row["event"])]
    if row.get("lead_in"):
        parts.append(("lead_in",row["lead_in"]))
    if talk:
        if not row.get("point"):
            raise ValueError("a talk slide needs an authored point")
        parts.append(("point",row["point"]))
    else:
        parts.extend(("text",line) for line in row["text"].splitlines() if line.strip())
        for key in ("question","answer"):
            if row.get(key):
                parts.append((key,row[key]))
    return parts


def box(slide, text, left, top, width, height, size, bold=False, color="1E334D"):
    frame = slide.shapes.add_textbox(*map(Inches, [left, top, width, height])).text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.text = text
    for p in frame.paragraphs:
        p.font.name, p.font.size, p.font.bold = "Microsoft YaHei", Pt(size), bold
        p.font.color.rgb = RGBColor.from_string(color)
        p.space_before = Pt(0)
        p.space_after = Pt(5)
        p.line_spacing = 1.12
    return frame


def reading_pages(parts, width):
    """Begin a new problem on its own page, with its explanation immediately after."""
    split = next((i for i, (k, _) in enumerate(parts) if k == "question"), len(parts))
    return paginate(parts[:split], width) + paginate(parts[split:], width)


def page_title(row, page, index):
    if page is None and index > 1 and line_cost(row["caption"], 11.7, 29) <= 2:
        return row["caption"]
    if index > 1 and page:
        if page[0][0] == "question" and len(page) > 1 and line_cost(page[0][1], 11.7, 29) <= 2 and "\n" not in page[0][1]:
            return page.pop(0)[1]
        if page[0][0] == "text" and "table" in row and line_cost(row.get("point", ""), 11.7, 29) <= 2:
            return row.get("point") or row["title"]
    return row["title"]


def comparison(slide, row, heading, *, with_point=False):
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    grid = row["table"]
    data = [grid["headers"], *grid["rows"]]
    columns = len(grid["headers"])
    cell_width = 11.8 / columns
    if len(data)>6 or columns>6 or line_cost(row["lead_in"],11.7,22)>2:
        raise ValueError("split a large table into focused slides and repeat the headings")
    if any(line_cost(t,cell_width-.24,19)>2 for r in data for t in r):
        raise ValueError("shorten the table cell or give it a separate slide")
    if line_cost(row["caption"],11.7,17)>1:
        raise ValueError("shorten the slide table caption")
    box(slide,row["lead_in"],.72,1.49,11.7,.86,22,True)
    if heading != row["caption"]:
        box(slide,row["caption"],.72,2.55,11.7,.4,17)
    available = 3.4
    if with_point:
        if line_cost(row["point"],11.7,22)>2:
            raise ValueError("shorten the table conclusion and put the reasoning in the notes")
        available = 2.50
    h = min(.92,available/len(data))
    if h<.78 and any(line_cost(t,cell_width-.24,19)>1 for r in data for t in r):
        raise ValueError("split tall table rows across slides")
    grid_shape = slide.shapes.add_table(len(data), columns, Inches(.72), Inches(3.08),
                                        Inches(11.8), Inches(h*len(data)))
    table = grid_shape.table
    table.first_row = True
    if with_point:
        box(slide,row["point"],.72,3.28+h*len(data),11.7,.89,22,True,"153F78")
    for i, r in enumerate(data):
        for j, t in enumerate(r):
            c = table.cell(i,j)
            c.text = t
            c.margin_top = c.margin_bottom = Pt(2)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid()
            c.fill.fore_color.rgb = RGBColor.from_string("164675" if not i else "EDF3F9" if i%2 else "F7F9FD")
            p = c.text_frame.paragraphs[0]
            if j+1 in grid.get("numeric", []):
                p.alignment = PP_ALIGN.RIGHT
            p.font.name, p.font.size, p.font.bold = "Microsoft YaHei", Pt(19), i==0
            p.font.color.rgb = RGBColor.from_string("FFFFFF" if not i else "1B3551")


def as_slides(draft, output):
    mode = draft.get("slide_mode","reading")
    if mode not in ("reading","talk"):
        raise ValueError("slide_mode must be reading or talk")
    talk = mode == "talk"
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    blank = deck.slide_layouts[6]
    slide = deck.slides.add_slide(blank)
    if line_cost(draft["title"], 11, 38) > 3:
        raise ValueError("shorten the cover title")
    box(slide, draft["title"], 1, 2.2, 11, 3, 38, True, "133F72")
    for row in draft["sections"]:
        image = "bytes" in row
        left = 6.60 if image else .72
        width = 12.60 - left
        parts=slide_body(row,talk)
        with_point = draft.get("profile") == "defense" and "table" in row
        if "table" in row:
            split=next(i for i,(role,_) in enumerate(parts) if role=="lead_in")
            pages=paginate(parts[:split],width)+[None]
            if not with_point:
                pages += reading_pages(parts[split+1:],width)
        else:
            pages=reading_pages(parts,width)
        for index, page in enumerate(pages,1):
            slide = deck.slides.add_slide(blank)
            heading = page_title(row, page, index)
            if line_cost(heading,11.7,29)>2:
                raise ValueError("shorten the slide heading")
            box(slide,heading,.72,.32,11.7,1.16,29,True,"153F78")
            if image:
                w,h = row["size"]
                factor = min(5.36/w,3.98/h)
                slide.shapes.add_picture(io.BytesIO(row["bytes"]),
                    Inches(.72+(5.36-w*factor)/2), Inches(1.59+(3.98-h*factor)/2),
                    Inches(w*factor), Inches(h*factor))
                if line_cost(row["caption"],5.36,14)>3:
                    raise ValueError("move long image explanations into body text")
                box(slide,row["caption"],.72,5.68,5.36,.88,14)
            if page is None:
                comparison(slide,row,heading,with_point=with_point)
                page=[]
            # PowerPoint makes one paragraph for every newline, including blank lines.
            lines=[(role,line) for role,part in page for line in part.split("\n")]
            paragraphs=()
            if lines:
                paragraphs=box(slide,"\n".join(t for _,t in lines),left,1.61,width,4.93,21).paragraphs
            for p,(role,text) in zip(paragraphs,lines,strict=True):
                if role in {"point","definition"}:
                    p.font.bold=True
                    p.font.color.rgb=RGBColor.from_string("153F78")
                if role=="reference":
                    p.font.size=Pt(15)
                    if text and row.get("url"):
                        p.runs[0].hyperlink.address=row["url"]
            if row.get("source"):
                if line_cost(row["source"],10.9,13)>2:
                    raise ValueError("move long source notes into the body")
                box(slide,row["source"],.72,6.75,10.9,.60,13,color="44596D")
            if len(pages)>1:
                box(slide,f"{index} / {len(pages)}",11.82,6.75,.9,.45,13)
            if talk and index==len(pages):
                slide.notes_slide.notes_text_frame.text="\n".join(
                    row[k] for k in ("text","question","answer","source") if row.get(k))
    deck.save(output)
