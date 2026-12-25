"""Render reviewed text as inert HTML. Only built-in modules supply script or SVG."""
from html import escape as e
from pathlib import Path

from concepts import citation
from series_input import assemble, operation_labels


ASSETS = Path(__file__).resolve().parents[1] / "assets"
BOOKS = ("01-learn.html", "02-recall.html", "03-practice.html")
LABELS = ("详细讲解", "知识归纳", "动手验证")


def ref(u, page):
    return BOOKS[page] + "#" + ("op-" + u["jump"] if page == 2 else "unit-" + u["id"])


def links(u, page):
    buttons = "".join(f'<a href="{ref(u, p)}">{label} ↗</a>'
                      for p, label in enumerate(LABELS) if p != page)
    return f'<div class="across">{buttons}</div>'


def concept(c, anchor, *, concise=False):
    source = e(citation(c))
    if "url" in c:
        source = f'<a href="{e(c["url"])}" rel="noreferrer" target="_blank">{source}</a>'
    definition = f"""<div id="{anchor}" data-core="{e(c['term'])}">
<h3>{e(c['term'])}</h3>
<p data-part="definition">{e(c['definition'])}</p>
<p data-part="source">{source}</p>"""
    if concise:
        return definition + "</div>"
    return definition + f"""<p data-part="plain">{e(c['plain'])}</p>
<p data-part="event">{e(c['event'])}</p></div>"""


def table(columns, rows, title):
    head = "".join(f'<th scope="col">{e(t)}</th>' for t in columns)
    records = []
    for key, *rest in rows:
        cells = "".join(f'<td data-column="{e(k)}">{e(v)}</td>'
                        for k, v in zip(columns[1:], rest))
        records.append(f'<tr><th scope="row" data-column="{e(columns[0])}">{e(key)}</th>{cells}</tr>')
    return (f'<table class="data"><caption>{e(title)}</caption><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(records)}</tbody></table>')


def mapping(work):
    relations = "".join(f'<li><b>{e(x)}</b> <span>{e(v)} →</span> <b>{e(y)}</b></li>'
                        for x, v, y in work["links"])
    route = f'<ul class="relations">{relations}</ul>' if relations else ""
    return (f'<div class="map"><p>{e(work["setting"])}</p>{route}'
            + table(work["columns"], work["records"], "操作前核对") + "</div>")


def derivation(u, job):
    lines = []
    for left, prior, right, why in assemble(u, job):
        insert = f'<mark>{e(prior)}</mark>' if prior else ''
        lines.append(f'<li><p>{e(why)}</p><code>{e(left)}{insert}{e(right)}</code></li>')
    return (f'<section data-assembly="{job["step"]}"><h3>{e(job["title"])}</h3>'
            f'<ol>{"".join(lines)}</ol><a href="{BOOKS[2]}#op-{job["step"]}">去操作册试这一行 →</a></section>')


def terms(u, index, anchors, *, concise=False):
    blocks = []
    for number, item in enumerate(u.get("concepts", []), 1):
        anchor = f"term-{index}-{number}"
        anchors[item["term"]] = (index, anchor)
        blocks.append(concept(item, anchor, concise=concise))
    if "applies" in u:
        earlier = []
        for term in u["applies"]:
            chapter, anchor = anchors[term]
            earlier.append(f'<a href="#{anchor}">{e(term)}（第 {chapter:02d} 节）</a>')
        blocks.append('<p class="back" data-applies>这一节用到　' + '、'.join(earlier) + '</p>')
    return "".join(blocks)


def lesson(u, media, definitions):
    blocks = [definitions]
    b = u["bridge"]
    if "prior" in u:
        previous = u["prior"]
        blocks.append(f'<p class="back"><a href="#unit-{previous["id"]}">回想上节</a> {e(previous["recall"])}</p>')
    blocks.append(f'<h3>{e(b["need"])}</h3>')
    blocks.extend(f'<p>{e(p)}</p>' for p in b["basics"])
    for index, stage in enumerate(u.get("stages", []), 1):
        body = table(stage["columns"], stage["records"], stage["title"])
        blocks.append(f'<div data-stage="{index}">{body}<p>{e(stage["read"])}</p></div>')
    if "image" in u:
        blocks.append(media["image"])
    blocks.append(f'<p class="derive">{e(b["use"])}</p>')
    blocks.append(f'<p>{e(b["result"])}</p>')
    if "model" in u:
        art = u["model"]
        blocks.append(f'<div class="read-diagram"><p class="before">{e(art["before"])}</p><figure class="diagram">'
                      f'{media["model"]}<figcaption>{e(art["spec"]["title"])}</figcaption></figure>'
                      f'<p class="after">{e(art["after"])}</p></div>')
    if "assembly" in u:
        blocks.append(derivation(u, u["assembly"]))
    blocks.extend(derivation(u, v) for v in u.get("variants", []))
    blocks.extend((f'<p class="conclusion">{e(u["takeaway"])}</p>',
                   f'<p class="ponder">自己试一次　{e(u["question"])}</p>',
                   f'<a href="{ref(u, 1)}">去归纳册核对思路 →</a>'))
    return "".join(blocks)


def recall(u, definitions):
    return (f'<p class="ponder">{e(u["question"])}</p>'
            '<details data-recall><summary>想好以后，核对解法</summary><div data-answer>'
            f'<p><strong>{e(u["answer"])}</strong></p><p>{e(u["why"])}</p>'
            f'<p>{e(u["verify"])}</p></div></details>'
            + table(["容易混淆", "判断依据", "例子或边界"], u["contrast"], "放在一起看")
            + f'<p class="conclusion">{e(u["takeaway"])}</p>'
            + definitions)


def step_view(s, i, actions):
    op_id = "op-" + s["id"]
    preparation = ""
    if "requires" in s:
        routes = "、".join(f'<a href="#op-{key}">{e(actions[key])}</a>' for key in s["requires"])
        preparation = f'<p data-required>{e(s["whyFirst"])}　先看　{routes}</p>'
    code = ""
    if "code" in s:
        button = (f'<button type="button" class="interactive" data-copy="{s["copy"]}" '
                  f'aria-label="复制第 {i} 步原文">复制</button>' if s["copy"] != "off" else "")
        code = f'<div class="snippet"><code>{e(s["code"])}</code>{button}</div>'
    return f"""<section data-step id="{op_id}" tabindex="-1" data-at="{e(s['at'])}">
<div class="step-id"><a href="#{op_id}">{i:02}</a>　{e(s['at'])}</div>
<h3>{e(s['action'])}</h3>{preparation}{code}
<p>{e(s['note'])}</p>
<p class="check"><b>核对</b>{e(s['expect'])}</p>
<p class="fix"><b>若不符</b>{e(s['ifWrong'])}</p></section>"""


def steps(u, actions):
    work = u["work"]
    return mapping(work) + "".join(step_view(s, i, actions) for i, s in enumerate(work["steps"], 1))


def toolbar():
    return """<div class="actions interactive" role="group" aria-label="操作工具">
<button data-show="search">找步骤 <kbd>F</kbd></button>
<button data-show="context">查对象 <kbd>G</kbd></button>
<button id="resume">上次复制 <kbd>R</kbd></button>
<button data-show="help" aria-label="快捷键和复制说明">快捷键 <kbd>?</kbd></button></div>
<label class="toggle interactive"><input type="checkbox" id="dwell"> 鼠标停留 0.55 秒复制</label>"""


def dialogs():
    return """<dialog id="search" aria-label="搜索操作">
<div class="window"><button data-dismiss>关闭</button><h2>找步骤</h2></div>
<label for="term">对象、原文或说明</label><input id="term" type="search" placeholder="输入关键词" autocomplete="off">
<label><input type="checkbox" id="scope"> 仅本节</label>
<p role="status" id="count"></p><ol id="hits"></ol></dialog>
<dialog id="context" aria-label="本节对象"><div class="window"><button data-dismiss>关闭</button><h2>本节对象</h2></div>
<div id="context-body"></div></dialog>
<dialog id="help" aria-label="快捷键和复制说明"><div class="window"><button data-dismiss>关闭</button><h2>快捷键</h2></div>
<p>F 查步骤，G 看本节对象，R 回到本页上次复制成功的位置。J 下一步，K 上一步。按 ? 查看本页帮助，Esc 关闭。</p>
<p>用 Tab 移到复制按钮，按 Enter 或空格复制。只复制原文，注释和序号不会复制。复制前请确认操作对象。</p>
<p>需要连续操作时，勾选停留复制。只对允许停留复制的原文生效。移动鼠标离开或滚动页面可以取消。轻触或按键始终可用。</p>
<p>页面不会执行命令。若浏览器拒绝写入，手动选中原文复制。关闭或重载页面后记录清空。</p></dialog>
<div role="status" aria-live="polite" id="notice"></div>"""


def html(spec, page, media):
    units = spec["units"]
    name = e(spec["title"])
    label = LABELS[page]
    nav, content = [], []
    actions = operation_labels(spec)
    anchors = {}
    for i, u in enumerate(units, 1):
        ident = 'unit-' + u['id']
        title = e(u["title"])
        nav.append(f'<a href="#{ident}"><span>{i:02}</span>{title}</a>')
        lead = f'<p class="lead">{e(u["lead"])}</p>' if page == 0 else ""
        if page == 2:
            view = steps(u, actions)
        else:
            definitions = terms(u, i, anchors, concise=page == 1)
            view = lesson(u, media[i - 1], definitions) if page == 0 else recall(u, definitions)
        content.append(f'<article id="{ident}" tabindex="-1"><div class="stub">{i:02}　/　{label}</div>'
                       f'<h2>{title}</h2>{lead}{view}{links(u, page)}</article>')
    tabs = "".join(f'<a data-page="{p}" href="{ref(units[0], p)}">{l}</a>' if page != p
                   else f'<strong aria-current="page">{l}</strong>' for p, l in enumerate(LABELS))
    extra = page == 2
    styles = [(ASSETS / 'series' / 'series.css').read_text("utf8")]
    scripts = [(ASSETS / 'series' / 'reader.js').read_text("utf8")]
    if extra:
        scripts.append((ASSETS / 'series' / 'steps.js').read_text("utf8"))
    if page == 0 and any('model' in m for m in media):
        diagram = next(m for m in media if "model" in m)
        styles.append(diagram["css"])
        scripts.append(diagram["js"])
    if page == 0 and any('image' in m for m in media):
        styles.append((ASSETS / 'review' / 'focus.css').read_text('utf8'))
        scripts.append((ASSETS / 'review' / 'focus.js').read_text('utf8'))
    intro = (e(spec['intro']), '先合上讲义。说出你的判断和依据，再展开解法，找出改变答案的那个条件。',
             '先核对本节对象和输入条件。按顺序动手，每一步都用实际结果核对。')[page]
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{label} · {name}</title><style>{' '.join(styles)}</style></head>
<body data-volume="{page+1}" data-profile="lecture">
<a class="skip" href="#begin">跳到正文</a><header class="bar">
<button id="menu" aria-expanded="false" aria-controls="rail" class="interactive">目录</button>
<a class="brand" href="#begin">{name}</a><div class="tabs">{tabs}</div></header>
<div class="canvas"><aside id="rail"><div class="rail-name">本册目录</div>
<nav aria-label="章节">{''.join(nav)}</nav></aside>
<main id="begin"><header class="opening"><span>卷 {page+1}　/　共 3 册</span>
<h1>{name}</h1><p>{intro}</p></header>
{toolbar() if extra else ''}{''.join(content)}
<footer><a href="#begin">回到开头 ↑</a>　{label} · {name}</footer></main></div>
{dialogs() if extra else ''}<script>{';'.join(scripts)}</script></body></html>"""
