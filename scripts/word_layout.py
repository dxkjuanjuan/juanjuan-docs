"""Editable Chinese first drafts. Never use these defaults to replace a supplied template."""
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


def field(p, code):
    item = OxmlElement("w:fldSimple")
    item.set(qn("w:instr"), code)
    item.set(qn("w:dirty"), "true")
    p._p.append(item)


def style_for(doc, name, east, size, ink, bold, before, after, leading):
    if name in doc.styles:
        style = doc.styles[name]
    else:
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor.from_string(ink)
    style.font.bold = bold
    style.font.italic = False
    fonts = style.element.rPr.rFonts
    for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn("w:"+key), None)
    fonts.set(qn("w:eastAsia"), east)
    fmt = style.paragraph_format
    fmt.line_spacing = leading
    fmt.space_before, fmt.space_after = Pt(before), Pt(after)
    fmt.widow_control = True
    return style


def create(draft):
    lesson = draft.get("kind") == "lesson" or (
        draft.get("kind") != "report" and any(s.get("definition") for s in draft["sections"]))
    ink, accent, secondary = ("182939","154D62","455B66") if lesson else ("000000",)*3
    profile = draft.get("profile")
    if profile == "lab":
        ink, accent, secondary = "182F3C", "155453", "3F535B"
    doc = Document()
    doc.core_properties.title = draft["title"][:255]
    page = doc.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = Cm(2.5)
    page.top_margin, page.bottom_margin = Cm(2.35), Cm(2.25)
    if profile == "paper":
        page.left_margin, page.right_margin = Cm(3), Cm(2.5)
        page.top_margin = page.bottom_margin = Cm(2.5)
    page.footer_distance = Cm(1.15)
    for spec in (
        ("Normal", "宋体", 12, ink, False, 0, 5, 1.5),
        ("Title", "黑体", 22, ink, True, 0, 7, 1.22),
        ("Heading 1", "黑体", 16, accent, True, 10, 6, 1.32),
        ("Caption", "宋体", 10.5, secondary, False, 3, 4, 1.26),
        ("Definition", "宋体", 12, ink, True, 3, 3, 1.45),
        ("Reasoning", "宋体", 12, ink, False, 3, 4, 1.42),
        ("Question", "黑体", 12, accent, True, 9, 4, 1.43),
        ("Answer", "宋体", 12, ink, False, 0, 6, 1.48),
        ("Reading Cue", "黑体", 11.5, accent, False, 5, 3, 1.4),
        ("Evidence Note", "宋体", 10.5, secondary, False, 2, 5, 1.28),
        ("Table Text", "宋体", 11, ink, False, 3, 3, 1.25),
        ("Folio", "宋体", 10.5, secondary, False, 0, 0, 1),
    ):
        style_for(doc, *spec)
    title = doc.styles["Title"]
    for border in title.element.xpath("./w:pPr/w:pBdr"):
        border.getparent().remove(border)
    title.paragraph_format.keep_with_next = True
    doc.styles["Heading 1"].paragraph_format.keep_with_next = True
    doc.styles["Caption"].paragraph_format.keep_with_next = False
    steps = doc.styles["Reasoning"].paragraph_format
    steps.left_indent, steps.first_line_indent = Pt(23), Pt(-23)
    steps.tab_stops.add_tab_stop(Pt(23))
    footer = page.footer.paragraphs[0]
    footer.style, footer.alignment = "Folio", 1
    field(footer, "PAGE")
    heading = doc.add_heading(draft["title"], 0)
    heading.alignment = 0 if lesson or profile == "lab" else 1
    return doc


def step(doc, n, title, explanation):
    row = doc.add_paragraph(style="Reasoning")
    prefix = row.add_run(f"{n}.\t")
    prefix.bold = True
    prefix.font.color.rgb = doc.styles["Heading 1"].font.color.rgb
    row.add_run(title).bold = True
    row.add_run("　"+explanation)


def table_style(table, color):
    """Use rules above, below and under the header. Keep native cells and repeated headings."""
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    edges = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom","right","insideH","insideV"):
        edge = OxmlElement("w:"+side)
        enabled = side in {"top","bottom"}
        edge.set(qn("w:val"), "single" if enabled else "nil")
        if enabled:
            edge.set(qn("w:sz"), "10")
            edge.set(qn("w:color"), color)
        edges.append(edge)
    table._tbl.tblPr.insert_element_before(edges, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook")


def header_rule(cell, ink):
    borders = OxmlElement("w:tcBorders")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "5")
    bottom.set(qn("w:color"), ink)
    borders.append(bottom)
    cell._tc.get_or_add_tcPr().append(borders)
