# 让读者用一张图做出判断

读者遇到“连接没问题”时通常还缺三件事。哪一行能证明哪一段相通？两个值怎样对应？若相同，什么仍然不确定？把这三件事安排在实际操作和下一步判断之间。读者需要看原件时，给局部、完整原图和必要的文字。需要复习时再给变式。

## 先看哪一处

举例，仪器 A 和 B 都显示 12。只给两张显示数字的近照不能说明 A 与 B 的读数相同。请读者先找到每台仪器的单位。若 A 的单位为分钟，B 的单位为秒，就把 12 分钟换算成 720 秒。接着看是不是同一段计时，换算无法补上起止点的不同。正文解释变了什么、能判断什么、哪一步仍需复查。

先用可信阅读器看过整幅图，核对原始文件、来源和权利。明确哪一行需要放大，选区要保留定位所必需的行名、方向、时间或单位。把读者要读的数值和判断写进解释。若是重排文字、模拟画面或教学示例，照实标明。记录实际图像的 SHA-256，再写成下面的 JSON。示例中的摘要和选区必须按本次材料填写。

~~~json
{
  "key": "timer-a",
  "title": "图 3　仪器 A 的读数",
  "question": "先看 12 右边的单位。这是几秒？",
  "source": "实训记录，第一次计时，仪器 A 显示区",
  "alt": "右下角液晶显示 12 min",
  "explanation": "12 后面是 min，表示分钟。1 分钟有 60 秒，12 乘 60 得 720 秒。下一步去 B 的记录确认起止动作一致。",
  "sha256": "此处替换成已核图像的六十四位十六进制摘要",
  "box": [20, 130, 480, 160]
}
~~~

~~~text
python -c "from pathlib import Path; import hashlib; print(hashlib.sha256(Path('timer.png').read_bytes()).hexdigest())"
python -B scripts/focus.py timer.png note.json output/timer
~~~

box 从原图左上角起算，依次为横坐标、纵坐标、宽、高，单位是整像素。key 以英文字母或数字开头，仅包含英文字母、数字、短横线和下划线，整篇唯一。支持单幅静态 PNG、JPEG，方向为正，不超过 24 MiB、2500 万像素，单边至多 16384 像素。记录采用 UTF-8 单行字段，整份 JSON 至多 64 KiB。需要 Pillow 和 lxml。输出目录须尚不存在。

**交付前核对整张图和元数据。** 选区以外的像素、原始文件中附带的元数据都保留。涉及姓名、令牌、地址、条码或未授权材料时，先用获准的去敏副本，重新核对选区、摘要和出处。不能靠裁窗隐藏隐私。

## 嵌进正文，查最终画面

1. 打开 read.html 看选区。长文可在相关段落中插入 fragment.html，把 focus.css 放入 style，正文结束后把 focus.js 放入 script。多幅图只放一份样式和一份脚本。保持图内结构，确认宿主样式没有拉伸、覆盖或遮挡读数。
2. 在[教学计划](tools.md#在真实窗口检查讲解过程)对应单元的 figures 里加入 reading-item.json 的对象。minWidth 留空是为了等读者按最小可辨认宽度实测后填写正数。此处测量的是局部窗口宽度。图题、图前问题和解释要完整登记，focus 保留独立核对过的 key、box、sha256、source 和 alt。不要从改写后的网页重抄期望。
3. 教学 HTML 执行 teaching.cjs。它检查解码、原图摘要、选区和文图位置。普通教学页内，这种已登记图的直属提问、解读可以作为推理步骤。图注、装饰文字和未登记图都不能补正文。课堂录像仍按 [course 规则](video.md)登记帧与时间。每幅重点局部只对应一张图，不能同时用作 pair 或替代 course 的原帧登记。
4. 在报告或自制网页中可以直接用 Python 的 frame(raw, spec) 生成每幅图，并对最终副本调用 verify。下面的代码用于自己生成、已经检查过的本地 HTML，检查一条登记与一幅图。多图时再对读完整清单、顺序和图号。verify 查字节、文字与结构，不能替代屏幕和纸面核验。

~~~python
from pathlib import Path
import sys
from lxml import html
sys.path.insert(0, "scripts")
from focus import verify
from json_input import read_json

spec = read_json(Path("note.json"))
source = Path("output/timer/read.html").read_text("utf8")
page = html.fromstring(source, parser=html.HTMLParser(huge_tree=True))
found = page.xpath("//figure[@data-focus=$key]", key=spec["key"])
if len(found) != 1:
    raise ValueError("图号必须唯一且可定位")
verify(found[0], spec)
~~~

5. 断网看一次原始局部，进入“查看原图”，在全图中重新认出同一行。放大、滚动、转向、回到局部，按 Esc 返回。检查键盘焦点、细小文字、关闭脚本和 A4 打印。把图给第一次见到的人看，问他会依据哪个值做什么。若读者只能说“看图即可”，补上行列、原值、条件与判断。

## 先让读者自己回答

适用于用户选择复习或学习的情况。每个主题给两个能独立作答的问题。第一题让人说出判断依据。第二题更换一个关键条件，要求判断结论是否还成立。写题时就确定哪些答案能区分理解和猜中。完成复述后再让读者对照答案。

使用随包的 [样式](../assets/review/rehearse.css) 和 [脚本](../assets/review/rehearse.js)，正文标记如下。启动按钮与对话框各放一次。每个主题一个独立容器，id 唯一，data-study 为可见主题名。完整解释放在该节，按钮和弹窗不改变原文。

~~~html
<button type="button" hidden data-practice-start>抽一道题</button>
<section id="batches" data-study="合并两个批次">
  <h2>合并两个批次</h2>
  <details data-recall>
    <summary>甲合格 9/10，乙合格 18/30，两批互斥。总合格率是 75% 吗？</summary>
    <p data-answer>总合格率是 67.5%。</p>
    <p data-why>合格件数是 9 加 18，共 27 件。受检共 40 件。27 除以 40 得 0.675。</p>
    <p data-check>若按 75% 倒推，40 件应有 30 件合格，比记录多 3 件。</p>
  </details>
  <details data-variant>
    <summary>如果乙批也只检 10 件，其中 6 件合格，合并后呢？</summary>
    <p data-answer>这次得到 75%。</p>
    <p data-why>两批都检了 10 件。15 件合格除以 20 件，结果为 0.75。</p>
    <p data-check>两批件数相等时，组内合格率才正好各占一半权重。</p>
  </details>
</section>
<dialog data-practice-panel aria-label="回想和变式">
  <form method="dialog"><button>关闭</button></form>
  <div data-deck></div><button type="button" data-next>下一题</button>
</dialog>
~~~

单文件网页将 CSS 内嵌进 style，正文后加一次含脚本内容的 script。每道题的题面、判断、理由、复查各只有一项。保留原生折叠块，即使脚本不可用也能自测。简单上下标会转成带括号的文本。含图、表、公式或特殊排版的字段需另写等价、经核实的纯文本，例为 `<p data-why data-practice-text="面积等于边长的平方">…</p>`。无法等价转换时改成能用文字答的题，正文仍保留原图。缺字段、题面重复或无法提取时启动按钮可能保持隐藏。必须在最终页试开、试答和检查题面，再核对打印是否展开了题解。

“还想练”会再次排入这个主题，交替使用两道题。三个及以上主题时至少间隔两次抽题，只有两个主题时隔一次，只有一个主题时直接切换。页面关闭后不保存记录。不会计分、跨日提醒或推断记忆水平。若要证明能迁移，另用未见题和[闭卷复核](transfer.md)。

设计参考了 [IES 教学指南](https://ies.ed.gov/ncee/wwc/PracticeGuide/1)、[W3C 复杂图说明](https://www.w3.org/WAI/tutorials/images/complex/)、[W3C 模态对话框](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)和 [GitHub 的截图规范](https://docs.github.com/en/contributing/writing-for-github-docs/creating-screenshots)。
