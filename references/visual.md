# 以读者能读回什么验收版面

模板、学校和期刊的具体要求优先。保留原稿，从任务开始就选定需要检查的地方。例如能填对表中哪两格，证据和图在哪，读者能否看到单位和例外。在实际阅读器中逐页察看，不能只检查样式名、字数或截一张首页。

## 在编写阶段选择

无模板时在 [compose](tools.md) 底稿顶层选 profile。沿用原有底稿时可不设。看分隔是否与问题的变化一致，避免每段一张卡、一套相同的口号。纸上让层次靠字号、留白和线条成立，重要判断要能脱离颜色读懂。

| 版面与格式 | 编排和生成 | 交付前读回 |
|---|---|---|
| lecture 讲义 DOCX 或[三册网页](series.md) | Word 选 lecture，用行距和小标题分开推导。HTML 以阅读列为中心，目录靠边，先提观察问题再贴图 | 不来回翻页，能从图或上下文说出第二步依据。检查新术语先修与公式引入 |
| paper 论文 DOCX | 题名居中，黑色正文，左边留 3 cm，右和上下各 2.5 cm，段首与引用分明 | 抽查目录对应页、标题后首段、图号和文献编号，追踪结论到表中原值 |
| lab 实验报告 DOCX | 题名左齐，层级用深色区分，表头写量和单位。按题目区分现象、测量、计算和解释 | 从一行原始值算回结论，辨认截图字段、精度、异常与环境，不允许把编号当数值 |
| defense 答辩 PPTX | 选择 talk，讲者备注承载扩展推理。表格页让 point 紧跟原生表，保留 lead_in、caption 和 source。判断或表格放不下时拆小问题。每页一个能说清的判断，可直接比较的证据同屏 | 在投影比例看标题、图例、数字和来源，另读备注和演讲顺序，核对结论未越出数据 |

表格可在 table 中指定 numeric 数组，列号从 1 起。例如 `"numeric":[2,3]` 让量值靠右。相同单位、精度与小数位要在底稿里统一，编号或字符串按文字处理。模板单独改副本，勿用生成器重建复杂模板。

## HTML 在不同窗口重读

~~~text
node scripts/layout.cjs handout.html work/static
node scripts/layout.cjs handout.html work/live --trusted
~~~

可用 `<span data-keep>15 cm</span>` 标出数字和单位这类应在一行的短语。脚本在渲染后报告被拆开的标记和侧栏序号。移动端再展开目录，核对序号、长标题和跳转。

只把第二条用于自己制作并审查过的本地文件。使用 Playwright、Chromium，浏览器路径可由 TEACHING_BROWSER 指定。默认禁用页面脚本，离线渲染单文件内联资源。核查 320、390、768、1024、1440 像素，生成窗口图、重点区域图及 print.pdf。关注边缘被遮、断行、错列、小字和能计算的文字对比度。顶栏、横向滚动区、透明背景、放大后的图、折叠答案、长表和字体替换另查。截图有取样上限，按 warnings 补看。read_screens 要求打开图片核读。在真实文件上另做[交互检查](tools.md#交互检查)。

## 导出后再查成品

在交付端的 Word、PowerPoint 或目标浏览器更新目录和域、嵌入图像、导出 PDF。保留可编辑稿，确认字体及修订显示状态。注明实际导出软件，转换结果不能替代对目标阅读器的检查。用 pdfplumber 提取文字位置，用 pypdfium2 和 Pillow 渲染成图，复查需同一套依赖与字体。

~~~text
python -B scripts/visual.py render work/proof-1/print.pdf assets/visual.json work/pages
python -B scripts/visual.py review work/proof-1/print.pdf assets/visual.json work/pages --log work/readback.json
~~~

[检查样例](../assets/visual.json)对应[力学三册](series.md)第一册。换材料时先登记高风险的相邻关系。至少两处 anchors，每处给唯一 id、可从页中读出的 text 和 role。重复表达可加 page 或 occurrence，均从 1 开始。把短的数字与单位、不可拆的编号写成一个锚点，加 `"keep":true`。计划可限定总页数 pages。默认字号为复查起点，单位磅。

| profile | title | heading | body | caption | cell |
|---|---:|---:|---:|---:|---:|
| lecture | 17 | 13 | 10 | 9 | 9 |
| paper | 16 | 13 | 11 | 9 | 9 |
| lab | 16 | 13 | 10.5 | 9 | 9 |
| defense | 28 | 24 | 18 | 12 | 16 |

明确的模板可在计划中写 template 的来源，并用 min_pt 覆盖相应角色，例如 `"min_pt":{"caption":8.5}`。勿根据成品字号倒推降低标准。relations 中每一项写 a、b 两个 id 与 rule。same_page 同页，below 在其下，near 在下方且间隔至多 72 磅，beside 同行右侧，align_left 或 align_right 同页边缘相差至多 3 磅。after 允许在后页。多栏、旋转和复杂嵌套请另做人工复核。

render 有问题返回 revise。对照 layout.json 定位到原稿修改，另存并重新导出。read_pages 时仍要看每一页，特别是 warnings。按原顺序给每页一条记录，写出实际读回的内容和判断理由。下面仅示意单页结构。review 会再渲染并绑定原件、计划、页码与图片。review_record_only 仅说明记录相符。

~~~json
{
  "profile": "lab", "reviewer": "实际复核者", "document": "layout.json 中的文档摘要",
  "plan": "layout.json 中的计划摘要",
  "pages": [{
    "page": 1, "sha256": "该页 PNG 的摘要", "judgment": "legible",
    "readback": "末行均值为 88.5 分，旁列为 90 分。",
    "reason": "单位与数字同一行，均值和门槛分列，图后解释留在本页。"
  }]
}
~~~

检查锚点中的每个字形是否能在页图中找到明暗变化。尤其要读清负号、小数点、等号和量纲。机器不能辨认所有遮挡、错误字体、嵌在图片里的小字或错配题注。PDF 文本层也可能重排。扫描件、图像型 PDF 及提取异常先看页图，记录无法自动验证的项目。图前、图后和数据表一起读，逐条核对原题、数值、出处和结论。文字可以读回而解释仍不通时，按[独立试读](mastery.md)改讲法。
