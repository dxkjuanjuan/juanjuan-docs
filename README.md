# 卷卷文档 · juanjuan-docs

一个可携带的中文文档技能。入口为 [SKILL.md](SKILL.md)，同一任务可以分别交付正式报告、讲义、技术方案和作业。工具在本地处理副本，重要结论与格式仍需结合原件、实际阅读器与专业判断验收。

## 使用

保留仓库目录结构。在允许读取本地技能的 Agent 中指定本目录的 SKILL.md 并附任务与材料，也可以把整个 juanjuan-docs 目录放入客户端支持的技能目录。无需项目工作台或远程模型密钥。只读取说明不代表已启用脚本。

- “按指导书、模板和评分表做数据库实验报告，只交 Word。逐题检查，单列未实测项。”
- “把这组视频整理成能独立排障的离线讲义。保留原帧、教材页和自测，打印也能看懂。”
- “核对补遗对这份标书的影响。涉及价格和承诺的部分先留待决定。”

## 工具

Python 3.10+。可在隔离环境中按需安装 [依赖](requirements.txt)。静态 PDF 导出、讲义检查和交互测试另需 Node.js、Playwright 和 Chromium。视频来源核对需要本机的 FFmpeg 和 FFprobe。命令在本目录执行。

~~~text
python -m pip install -r requirements.txt
python -B scripts/compose.py assets/example.json example.html
python -B scripts/inspect_doc.py example.html --lesson
node scripts/teaching.cjs example.html assets/reading.json
node scripts/runtime.cjs example.html assets/runtime.json
python -B -m unittest discover -s tests -v
~~~

详见[本地工具](references/tools.md)、[统计分析](references/data.md)、[修改与验收](references/review.md)。请核对跳过的测试及实际客户端能力，勿将通用底稿当作模板成品。输入、输出和证据留在私有任务目录，不要提交到仓库。

## 版本 1.9.0

第一组例子从一把尺开始。支点在 30 cm，手指在 45 cm，为什么只用 15 cm 计算？把手指移到 15 cm，距离没有变。如果把答案写死成 15，也能连对两次。再把手指移到 20 cm，真正引用单元格的公式才会跟着变。这条读者路径用来试验下面四项功能。

- [三册](references/series.md)共用一份经过核对的底稿。详解从定义、出处讲到推导。同一对象的数值或状态变化时，可以并列给出各阶段的原始行和读法。归纳让读者先回忆再查对照和解法。操作册按本节对象检索，列出准备步骤、输入、原因、读数和纠错。三者可离线互跳。公式、查询、设备操作和手工观察可以混用。
- [四种版面](references/visual.md)分别服务讲义、论文、实验报告和答辩。先确定要读回什么，在实际导出的 PDF 和多种窗口中检查，再记录每页看到的结果。模板与课程要求优先。
- [十种图](references/instruments.md)中新增分压电路、杠杆、IPv4 路由器、采样与斜率。可切换输入并核对条件、图形和结果，保留静态图与数值表。实际部署和测量仍需独立证据。
- [五项试读](references/mastery.md)分开复述、判断、推导、操作和迁移。先收首答，再发变式。可另登记会使结果发生变化的对照输入。试读助手的原答、复核人代跑和真人操作分开报告。

### 在本地生成力学三册

在仓库根目录运行。三册使用 Python 3.10+、lxml、Pillow 和 Node.js 20.10+。检查网页用 Node 可解析的 playwright 和 Chromium。已有浏览器可设置 TEACHING_BROWSER。只对审查过的本地 HTML 使用 --trusted。复制测试使用模拟剪贴板，不会运行页面内的操作原文。

~~~text
python -B scripts/series.py build assets/series.json work/forces
python -B scripts/series.py verify work/forces --plan assets/series.json
node scripts/teaching.cjs work/forces/01-learn.html work/forces/reading.json
node scripts/series_check.cjs assets/series.json work/forces --trusted
node scripts/layout.cjs work/forces/01-learn.html work/proof-1 --trusted
python -B scripts/series_paper.py assets/series.json learn work/proof-1/print.pdf
python -B scripts/visual.py render work/proof-1/print.pdf assets/visual.json work/pages
~~~

在 work/forces 打开 01-learn.html。分发时只取 books.zip，接收方先把三份 HTML 解压到同一文件夹。重做请换新目录。跨册跳转、直接定位、按键、点击复制和手动复制都应在目标阅读器中实试。鼠标停留复制只对允许此动作的条目生效，还需读者主动勾选。

### 检查新功能

~~~text
node --test tests/principles.test.mjs tests/principles.browser.mjs tests/series_check.browser.cjs
node tests/series.browser.cjs work/forces
node tests/layout.browser.cjs
~~~

上面的 series.browser.cjs 专门回归力学示例。换成自己的课程，用 series_check.cjs 对照自己的底稿和成品。纸面核验按[操作说明](references/series.md)覆盖另两册。read_screens、read_pages 与 reader_required 都在提醒还要看实际内容。不能从脚本状态推断真人已经学会。

## 版本 1.8.0

这次要解决的场景是“知道看哪张图，依然不知道读哪一行、为什么这样判断”。有三种用法，均可和原有的讲义、报告与演示流程组合。

- [器件与数据图](references/instruments.md)从一份 JSON 或指定格式的 CSV 生成独立 HTML、静态 SVG、各步读数与可嵌入片段。可选 Word 输出，首态为图，其余状态保留在原生表格中。比较比例先写分母和重复口径。区分严格门槛与含等号的边界。实体图采用 [Anatomy 的部分几何函数](references/provenance.md)，同时保留[原许可](scripts/figure/vendor/LICENSE)。
- [截图局部与回忆练习](references/practice.md)支持从原图定位到一行，读完解释后可回看整张。图内外全部像素与元数据都可能随文件分发，必须先检查权限和隐私。复习时按主题换条件，错误与把握程度由读者判断，无外部成绩服务。
- [前后对照](references/walkthrough.md)新增 comparison 检查。先登记原始观察、改变条件、再读、判断和复查。结果没变时，两处读数仍要分别出现。程序只核对已登记的要点，语义、来源与实验仍需另行验证。

在技能目录执行。换自己的数据时先读[字段与边界](references/instruments.md)，每次另选输出目录。前三条用 Node.js 20.10+ 和 Python 3.10+。最后的 Word 命令还需 Python 依赖、Node 可解析的 playwright 和 Chromium。

~~~text
python -B scripts/figures.py assets/figures/scale.json out/meter
python -B scripts/figures.py assets/figures/bundle.json out/links
python -B scripts/figures.py assets/figures/threshold-csv.json out/time --data assets/figures/timing.csv
python -B scripts/figures.py assets/figures/ratio.json out/batches --word
~~~

打开每个子目录下的 figure.html 看对照。Word 输出在 out/batches/figure.docx。若要嵌入报告，可用 --template 指向含独占正文段落 {{figure}} 的工作副本。先比对修订和分节，再用正式阅读器检查页码、题注和换行。

使用本地可信浏览器时可设置 TEACHING_BROWSER 为可执行文件的完整路径。回归用例另需 FFmpeg、FFprobe、Playwright 和对应浏览器。请核对跳过项。

~~~text
node --test tests/figure.test.mjs tests/rehearse.test.cjs
node --test tests/teaching.test.cjs tests/figure.browser.mjs tests/rehearse.browser.mjs tests/focus.browser.mjs
~~~

## 版本 1.7.0

读者看完知道要查什么，却找不到入口或不会读结果时，先核对[正文中的关键步骤](references/walkthrough.md)。给每项读者任务登记出发条件、动作、可辨认的字段、判断、限制和复验。计算和实验报告沿各自的顺序检查。知识点沿用完整定义、具体出处、通俗解释和事件。

~~~text
python -B scripts/compose.py assets/example.json demo.docx
python -B scripts/walkthrough.py demo.docx assets/walkthrough.json
python -B scripts/walkthrough.py example.html assets/walkthrough.json
~~~

- 同一份[核对计划](assets/walkthrough.json)可检查 Word 和 HTML 成品。网页离线关闭页面脚本，Word 仅解析副本。遇到漏项、次序改变或定位含糊，报告对应任务和位置。命中原句仍需检查语义、引文、排版和独立操作。
- Word 新稿区分正式报告与讲解稿。问题、解答、定义、步骤和图注使用独立段落样式，表格可编辑，带重复表头及页码域。用户提供的模板继续在副本上填写。
- 对渲染后的 PDF，inspect_doc.py 可提示部分中文短尾行的位置。提示只用于逐页复核，勿用自动缩字代替重新排版。

## 版本 1.6.0

先确定读者要做出的判断，再决定讲法、图和交付格式。用[写作与验收目标](references/editorial.md)选样段，按[读图方法](references/figures.md)把问题、原图和解释放在一起。专业报告、学习讲义和[答辩演示](references/slides.md)保留各自的阅读顺序。

- [录像讲义](references/video.md)可以复核本地视频帧、时间、原材料段落与成品的对应。AI 总结只提供线索。可以在正文里讲清纠正后的内容，把原句和核对过程留在任务目录。
- 示例支持原生表格、定义出处链接、图前提问和图后解读。可生成 Word、网页、Markdown、独立阅读或带备注的讲述型 PPTX 底稿。
- [改稿比对和交互检查](references/tools.md)可发现部分数字、单位、状态、内联代码、引用或界面变化。交互检查执行脚本，仅用于自行创作或已经审查并信任的离线页面。
- 测试通过仍需回到材料和成品。实际授课、读者迁移能力和设备实验须另行验证。视频、私人笔记及真实报告不随包分发。

## 版本 1.5.0

每个核心知识点依次提供完整定义、精确出处、通俗拆解与情境实例。跨学科共用同一份[字段说明与迁移指引](references/tools.md#逐项核对核心知识)。旧讲义输入与阅读计划需要补齐字段。教学网页会检查缺项、错序、错引链接与隐藏内容。来源的可信度、实际支持范围和讲解效果还要逐项复核。

## 版本 1.4.0

[讲义检查](references/tools.md)支持跨节先修关系和回接检查。要求读者对照两张原图时，可检查两张可见图片是否来自不同地址。图中字段是否真实、能否对应仍需实读。

[独立试读](references/transfer.md)增加分页核查，分别登记章节、顺序和收发图片摘要。探边题单列，模拟排障只按读者的请求返回预先保存的记录。程序校验申报的一致性，不代替访问审查和真实操作。

## 版本 1.3.1

零基础讲义在第一次计算前交代为什么需要这一步、已有条件和待求量。计算后回到同一事件作出判断。为易跳步的地方登记 [bridges](references/tools.md)，用 teaching.cjs 检查正文先后顺序，防止把必要基础藏进折叠答案或只在后文补讲。旧计划兼容，未登记的步骤仍需人工检查。

## 版本 1.3.0

新增[闭卷迁移验收](references/transfer.md)，用单独保管的判据检查学习材料能否帮助读者解决陌生问题。transfer.py 将原稿、题目和轮次绑定，区分独立作答、复读和操作复测。模型试读缺少访问核查时不计独立成绩。teaching.cjs 可标记题干前已经出现的答案。脚本校验记录一致性，实际工具越权和答题质量仍由审查者核实。

## 版本 1.2.0

核心概念从前置知识讲起，嵌入原图并逐步解读。增加离线阅读检查，需要 Node.js、Playwright 与 Chromium。在上面的 example.html 生成后运行以下命令。

~~~text
node scripts/teaching.cjs example.html assets/reading.json
node --test tests/teaching.test.cjs
~~~

[按节登记推理和读图任务](references/tools.md)。程序会定位被跳过的步骤、漏登记的图、图文分离和展示尺寸问题。reader_required 表示仍须安排真实阅读和迁移题检查，不代表内容已经教会读者。

## 版本 1.1.0

[讲义工作流](references/lesson.md)增加侧栏目录、中文行宽、图注阅读指引、通俗解释、事件推演和变式练习。生成 HTML 后用 --lesson 定位每节缺项，再用实际阅读器核对内容、交互和分页。检查器无法判断解释是否正确、学习者是否理解。旧 JSON 仍可制作普通草稿。

## 版本 1.0.0

包含四类工作流程、结构检查、可编辑草稿生成、静态打印、测量分析和按文件版本核对证据。测试使用合成数据。本地真实样本不随包分发。适配目标与实测分开，当前仅核验 Codex 本地执行路径。见[来源说明](references/provenance.md)与[许可](LICENSE)。
