# 把录像和零散总结写成能独立学习的讲义

## 先分清三类材料

- 录像可以直接读出某一时刻的操作、字段和现象。按时间先浏览，挑能解释变化的前后画面。只有抽帧时写明抽帧范围，不宣称听完原声。需要依赖口头前提、否定词或条件时，回到相应音轨对听。听不清就保留疑点。
- AI 总结帮助找线索。按原段取最短、保留上下文含义的片段，分别标明「核对一致」「补充条件」「纠正」「不采用」，并给出能让读者自己复查的理由及依据。没有总结也能写。禁止把总结加工成引号内的讲师原话，禁止用总结给定义背书。
- 核心知识从标准、教材、机构文件或对应版本的官方手册核定。记录精确条款、小节、图号或页码，区分原文与综合解释。不同设备、软件版本和适用条件须说明。把概念、出处、白话、具体事件放在同一处。原帧说明这一例发生了什么，标准解释可否推广。两者不一致时先核对前提，不覆盖原始记录。

## 围绕一次实际判断来写

先问读者要作出哪一个选择。往回拆到读者能认的数字、单位、图标或动作。随后按因果次序带读。「温度从 20 变到 26」还不能比较升温快慢，先标两个读数分别属于哪一分钟，算时间差，说明为何要把总变化换到每分钟，再解释读数间隔翻倍怎样影响结论。公式、命令和界面按钮都要有来由。

图前提出可以在画面上回答的问题，指出位置和对象。图中保留标题、字段、单位、上下文与原标记。图后先报实际读数，再解释它能排除什么、剩下什么、下一项该查哪里。原图字小时另排可复制的字段或局部放大，保留完整原图。每章安排一题改变条件的独立判断，答案里写出判断、每一步理由、交叉复核或反例。筛选和导航不能提前露出该题答案。按 [迁移检查](transfer.md) 区分网页内的自测和外部盲测。

## 在任务私有目录准备材料

需要 Python、lxml、FFmpeg 和 FFprobe。用当前机器可信的本地媒体文件。输入路径相对清单所在目录或本机绝对路径。原件、清单、图像和私人笔记都留在任务目录。检查录像的使用范围，未经授权不把课堂内容上传到公开仓库。以下为自拟练习格式，实际填写时从原件取得段号、引文和时间。

```json
{"units":[{"target":"heat1","terms":["平均升温速率"],"video":"heat.mp4",
"seconds":[42,81.5],"notes":[{"doc":"notes.docx","paragraph":6,
"quote":"温度升得更快","verdict":"补充条件","basis":"平均升温速率",
"reason":"先查两次的时间跨度，再比较每分钟的温度变化。"}]}]}
```

`terms` 按成品中首次定义的顺序列出。段号从 1 开始，DOCX 按主文档非空段，包含表内段落。TXT 和 MD 按非空行。用 `course.paragraphs(Path(...))` 预览实际编号。公式提取只为搜索定位，常见上下标、分数保留括号，多项求和等不支持的结构标明需复核，仍须对照原版。无总结可省略 notes。截帧点用互不重复的秒数，精确到毫秒，必须小于片长。时间是请求的取帧点，不能用它推断帧级时延。

```text
python -B scripts/course.py prepare lesson/outline.json lesson/material
python -B scripts/course.py verify lesson/outline.json lesson/material lesson/final.html lesson/reading.json
node scripts/teaching.cjs lesson/final.html lesson/reading.json
node scripts/runtime.cjs lesson/final.html lesson/runtime.json
```

第一步仅准备新目录的 JPEG 和 map.json，逐帧亲自读清后再编写 HTML 和阅读计划。调整取帧点时另建新目录。验证时使用同一份最终交付的 HTML，前两个内容检查共用 reading.json，交互检查按[工具说明](tools.md#交互检查)另写 runtime.json，不能用另一个检查专用网页代替。复核时对原视频重取帧、对笔记重取段落并比对文件指纹，需同一套 FFmpeg 环境。重编码、替图、重新套壳后重验。只传给读者 HTML 也应可用。

## 成品与阅读计划的约定

沿用 [逐节核对](tools.md#讲义逐节核对)。将 reading.json 顶层 mode 设为 course。每个单元都要有 concepts、chain、bridges、figures、question、transfer，并把 map.json 与 target 对应的单元完整复制到该单元的 material。transfer 包含 answer、why、verify 三个能在解答中按顺序找到的不同片段。跨章节前提用 depends 显式回接。

- 每章用 `<article data-course id="heat1">`，与清单顺序相同。核心概念用 data-core 和四个 data-part。不要把术语解释藏到点击之后。
- 前导段后放 `<figure><img data-frame="heat1-f1" src="data:image/jpeg;base64,…" alt="…"><figcaption>… 00:00:42</figcaption></figure>`，紧接解读段。每张图唯一，图题、前导句、解读句都在 figures 登记。课堂原帧要在对应图的 frameIds 依展示顺序登记，例如 `["heat1-f1"]`，合并对照的两张图按序写两个标识。按帧的先后顺序，图注中每张图只写对应的一个时间。对照图不得互换、重复或漏标时间。不得用 srcset 置换图像。
- 采用的摘要片段用 `<div data-note="heat1-n1" data-basis="平均升温速率">`，未指定 display 时采用 annotated，可见文字须含「AI 总结」「第6段」、原片段、处理结论与解释。面向读者的连续讲义推荐在 outline 的对应笔记加 `"display":"integrated"`，在相同标记内把 reason 作为通顺的正文讲出来。原句、来源、判断和段号保留在私有清单，不必打断读者。不采用的原说法不要在正文当结论复述。依据链接回同一单元的定义或与其相邻，原段的章节标题和适用条件需人工核对。
- 每章一处 `<details data-exercise><summary>变式题全文</summary>…</details>`。先合上解答，展开后分段写出结果、推理、验证。其他练习可另用普通 details。HTML 无脚本时全部正文、图和自测仍可顺序阅读。

验收工具的无错误结果均为 reader_required。程序检查已登记的来源、显示、相邻和次序，无法判定是否漏掉重要主题、理由是否有效、画面是否看得清、出处是否真的支持定义。逐节回到成品，开启脚本试目录、搜索、回跳、缩放、分步演示和答案，窄屏与打印另验。不能拿命中关键词或能展开答案证明读者已经会做。
