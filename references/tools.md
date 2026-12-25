# 本地工具

命令以技能目录为工作目录，路径带空格时加引号。Python 3.10 以上。先检查依赖，没有时明确受影响步骤并选择已授权的替代工具。脚本仅处理本地文件。先阅读脚本与原件类型，不运行材料自带脚本或启用宏。输出保持独立，个人资料与验证中间件留在私有任务目录。

离线多册、逐步组装公式与操作检索见[三册联动](series.md)。定量原理演示见[器件与读数](instruments.md)。Word、答辩、PDF 及网页尺寸和逐页复核见[实际版面](visual.md)。读者能否独立解决新问题用[五项试读](mastery.md)。每一项都保留原材料核对与未验证处。

## 抽取和检查

~~~text
python -B scripts/inspect_doc.py report.docx --toc --extract report.txt
python -B scripts/inspect_doc.py handout.html --lesson
python -B scripts/inspect_doc.py guide.pdf --extract guide.txt
~~~

需 lxml，PDF 另需 pypdf。支持 DOCX、HTML、PPTX、PDF、MD、TXT。抽取为旁路阅读材料，不代替原件。返回 JSON 的 metrics 为观察值，issues 为结构异常，pending 是待另验项目。异常退出 2。Word 目录识别适用于标题带页码的常规制表符或点线，手工排版、文字框与特殊样式需要实物复核。drawing 包括封面。HTML 的资源索引只表示静态引用，不访问网址，不能发现全部动态加载、同目录回放或交互问题。PDF 空文本页要查原图。metrics.line_review 以页码和提取行号提示可能单独落在尾行的中文短句。对照排版原图复核。表格和脚注可能误报，也可能漏检。遇到不支持的格式不要更名假装转换成功。

### 讲义逐节核对

有本地录像的 HTML 讲义按[原帧与笔记核对](video.md)准备材料、绑定成品并启用 course 模式。Word 的公式提取保留常见上下标和分数。遇到公式用原始版面复查，不能通过文本提取验收排版。网页、Word、演示稿和 Markdown 底稿保留已提供的 HTTP(S) 定位链接。普通报告用 kind=report，可同时含教学和非教学栏目。

仅 HTML 讲义启用 --lesson。按 main 直属的 section 或 article.concept 逐节查侧栏链接、定义、出处、白话、事件、推理、问题和答案。metrics.incomplete_lessons 按节给缺项。自定义网页参考 [结构模板](../assets/lesson.html) 和 compose.py 的输出标记，或先为自定义结构写等价检查并用漏项反例测试。无识别结果要查结构适配，不可直接判内容缺失。没有标签也可能有相应内容，标签齐全仍可能言之无物。普通报告继续用不带该开关的命令。

### 逐项核对核心知识

先独立列清单。不限学科，讲义、作业解析和报告中的教学段落都适用。compose.py 每个讲解条目填写 term、definition、form、authority、locator、plain、event，分别为概念名、含名称的完整定义、引述方式、来源名称与版本、具体位置、通俗拆解、发生在具体条件下的实例。form 从原文、译文、中文释义、综合释义中选择。locator 写到 §2.1、第43页、条目名称或具体小节。source 另记插图或数据来源。普通非教学条目保持原流程。导出 Word、演示稿或 Markdown 后复核原件，检查定义是否被截掉或挤到出处后。

所有教学 HTML 在阅读计划 units 内逐项登记 concepts 数组，包含以上七项。公开网页建议另填 url，须与可见链接一致。应用或练习节只有复用前文概念时可用 applies 数组写明名称。旧计划须迁移。每个概念在对应节内用 data-core 标识名称，内部依次用 data-part="definition"、"source"、"plain"、"event" 标记可见正文。出处按 form、authority、locator 顺序紧跟定义。参阅 [样例](../assets/reading.json)。先运行结构检查，再比对来源原段、课纲和最终界面。断网检查无法核实链接内容、概念遗漏或例子是否恰当。检查通过也需逐条核实，未核实不能交付为正式定义。

### 在交付副本核对完整步骤

对 Word 或 HTML 的知识点、操作、计算或实证段落，执行[正文核对](walkthrough.md)。同一份任务清单可用于两种格式。原生标题用于界定范围，段落、表格、命令示范承担解释。脚本只检查已登记的短语，不给作品打分。

~~~text
python -B scripts/walkthrough.py example.docx assets/walkthrough.json
python -B scripts/walkthrough.py example.html assets/walkthrough.json
~~~

### 在真实窗口检查讲解过程

使用 Node.js、Playwright 和 Chromium。先按读者目标列出问题及必经的推理步骤，保留原始问题。制稿后为每一步标记正文中可定位的核心短语。给每张教学图标出图号、紧邻的读图提示、图后解释、实测能辨认关键细节的最小展示宽度。保留计划与文件摘要，改稿时禁止为过检删掉问题。私有记录留在任务目录。

~~~text
node scripts/teaching.cjs example.html assets/reading.json
node --test tests/teaching.test.cjs
~~~

可在命令末尾追加可信浏览器可执行文件路径。测试可设 TEACHING_BROWSER。计划中的 units 以 target 指向章节 id，question 是闭卷变式，chain 是依次出现的正文短语。以 [样例](../assets/reading.json) 为起点。图文讲义在 figures 中逐图填写对象，例如 `{"caption":"图 2-1","before":"先找左侧","after":"读数差了两格","minWidth":290}`。用可见的 figure 和 figcaption 包裹图片、SVG 或带可访问名称的图示。自动检查只覆盖登记项目，另对照原始材料清点，不能用空清单绕过读图。纯文字示例可保留空 figures。

检查器在断网、禁脚本的浏览器里用 360、768、1024、1440 像素宽度查看正文，检查步骤顺序、被隐藏或越界的文字、未加载或过小的图片、图前图后缺解释和大幅分离。异常退出 2。输出 reader_required 时仍须人工实读，不能宣称学习有效。检查结果只适用于给定 HTML 和计划。关键词命中不能判断逻辑是否成立。动态生成的内容另用可信环境运行并保存渲染后的静态副本，交互和原始文件再单测。

按问题遮住答案，用未演示的条件尝试独立解题。记录第一处读不懂的原句、要补的知识、回读位置和哪些答案靠已有知识猜出。只有得到授权才使用独立子代理，限制其只看目标材料。分别报告首次阅读和复读，模型耗时与真人估时须分开，无实测不得宣称真实掌握。失败时把缺失的中间推导加入计划，再重验成品。

零基础教学的核心计算和易跳步判断在相应 unit 写入 bridges。例子为 `[{"need":"会不会溢出","basics":["剩余空间是五格","每分钟上升两格"],"use":"两格乘三分钟","result":"应该提前关阀"}]`。need 取尚未解决的问题，basics 列出算前必须懂的前提，use 取第一次真正应用的短语，result 取结果改变了什么决定。用同一节正文中的不同原文片段。检查器按首个 use 截断，折叠答案、图内文字和后文补讲不能顶替前提。只检查登记内容，不能识别同义改写或遗漏的知识点。没有新推理时可省略此字段。旧计划仍可运行。

跨节依赖在使用处的 unit 增加 `"depends":[{"from":"scale","taught":"每格一升","recall":"沿用刻度","use":"每分钟上升"}]`。from 是先修章节的 target，taught 取其中明确教过的内容，recall 取本节唤回旧知识的正文，use 取本节第一次用它的短语。检查依据实际 DOM 顺序，不按计划排列顺序。章节应分别使用独立容器。插入过渡词无法替代因果说明，仍要对照读者首答。

要求比较两处独立图片的 figure 可增填 `"pair":true`。应在一个 figure 中给出至少两个不同来源的可见 img，仍按原规则登记图前问题和图后讲解。它只能发现少图或重复使用同一来源。内容相同但编码不同、同一文件中的两块区域、图中文字可辨程度和两条记录能否配对，必须打开核对。单幅合成图不套此开关。

每个 unit 可选填 prompts，例如 `[{"ask":"新水位是多少","spoilers":["水位升至四格"]}]`。把 ask 设为本节唯一的题面短语。检查题干与此前可见的标题、表格、图注、正文是否提前出现登记的答案片段。改写、图内文字、其他章节或脚本生成的答案还需人工核查。

讲义要求独立解决问题时，接着用 [transfer.py](transfer.md) 记录闭卷试答及审核，不能以版面检查通过替代。

### 可操作的图与读图局部

按[器件与数据图](instruments.md)将已核实的输入转换为独立 HTML、可嵌入图、首态 SVG，或在 Word 副本里插入带操作说明、读数与原生表格的图。在[局部读图与自测](practice.md)查看原图、局部窗口、读图问题和按主题再练的标记。Python 路径沿用本节开头的设置。器件生成另需 Node.js 20.10+。Word 插图还需 Pillow、python-docx、lxml 和带 Chromium 的 Playwright。

~~~text
python -B scripts/figures.py assets/figures/bundle.json output/ports
python -B scripts/figures.py assets/figures/threshold-csv.json output/mean --data assets/figures/timing.csv --word
python -B scripts/focus.py picture.png notes.json output/close-up
~~~

最后一条使用自己的图片和[读图说明](practice.md)，输出的 reading-item.json 是单幅图的登记记录。按实际可读性填写 minWidth 后加入对应 unit 的 figures。普通插图、前后两帧和单幅局部各自登记。禁脚本仍应能读到初态、条件、全部读数与限制。

### 交互检查

只运行自己编写或已经审查并信任的页面。工具会执行内联脚本。它使用新建的浏览器上下文、禁止外部资源并检查页面异常。不要把它当成安全沙箱处理未知网页。安装 Node.js、Playwright 和 Chromium，或在命令末尾传入可信浏览器的路径。

```text
node scripts/runtime.cjs example.html assets/runtime.json
```

参照 [交互计划](../assets/runtime.json)。每个窗口独立，窗口内按 states 顺序操作。默认宽度为 320、390、768、1024、1440，可用 widths 限定某些步骤。每个状态命名并列出 steps 和 expect。动作可选 click、press、fill、scroll、wait，键入或按键另传 value。页面进入最终状态后，用 contains 查可见文字，attributes 查实际属性，SVG 矩形声明无单位的 x、y、width、height 时也核对其本地几何边界，changed 可查 text、value、class、expanded 的改变。用 inView 查中心点遮挡，focus 查焦点，oneLine 查不可折断标签，pan 只用于需要横向拖动的局部，hidden 列出应当不可见的选择器。

原理演示必须既有读数又有目标图元的预期。例子中水箱初始液柱高 60，把水量减半后检查显示数字与 SVG 液柱的真实高度。登记初态、变更、反例和复位。另核对色彩、图像清晰度、手势、键盘、打印和推理的正确性。

```json
{"name":"水量减半","steps":[{"click":"#half"}],"expect":[
  {"selector":"#amount","contains":"30 升","changed":"text"},
  {"selector":"#water","attributes":{"height":"30","y":"30"}}
]}
```

### 修订比对

```text
python -B scripts/revision.py original.docx edited.docx --protect "仅适用于室温"
```

支持正文 TXT、MD、HTML、DOCX 和 PPTX。反复给 --protect 可指定必须原样保留的短语。每个 changes 记录标明改动前后的文本块，flags 提醒引用、数字与常见单位、括号表头中的单位、阈值、否定和状态、链接或代码片段发生变动。标记后退出 2，需要人回原文逐项核定，不能自动回填。style 只提示可能需要具体事实的句子，不计算 AI 概率。结果为空也不能证明语义、单位、引文归属或语气不变。图中文字、复杂公式、注释、链接目标、动态状态及讲稿另查。

## 制作新稿

将 [示例](../assets/example.json) 复制到任务目录并换成核实过的内容。每节 title、text 必填，可选 definition、source，question 与 answer 成对，image 为与底稿同目录或子目录的 PNG、JPEG，需 caption 和 source。图片前用 lead_in 提出明确观察目标，focus 可补图注中的位置，text 在图后解读。原帧需保留原始字节时走[视频讲义](video.md)流程。普通底稿的插图会重编码，图上可见隐私仍要另查。

原生表格用 table 提供 headers 和 rows，例如 `{"headers":["批号","合格件数"],"rows":[["甲","9"],["乙","18"]]}`。每格为非空单行文字，缺测要明示。表格需要 lead_in、caption、source。与图片分开放置，正文解释读数与推断。宽表在投影中先按问题拆开。steps 是成对的观察和解释。每节可写 point 概括该节的判断。全稿为报告且只有部分章节承担讲解时，设 kind 为 report，教学部分仍要完整登记。

讲义每节填 definition 与 source、plain 白话解释、event 具体情境、text 讲解、steps 推理、question 变式和 answer 带理由的答案。steps 为按顺序排列的二元数组，每一对写观测与推断，如 `[["回包到达网关","去程已有证据，接着核对返回方向的目的地址"]]`。有图时另填 focus，说明读者按什么顺序查看哪处细节。Word、Markdown 和演示稿也会保留这些文字。

~~~text
python -B scripts/compose.py draft.json report.docx
python -B scripts/compose.py draft.json handout.html
python -B scripts/compose.py draft.json notes.md
python -B scripts/compose.py draft.json deck.pptx
python -B scripts/print_pdf.py handout.html reading.pdf
python -B scripts/print_pdf.py handout.html notes.pdf --notes
~~~

Word 新稿按用途区分正文与标题、引文、步骤、题干、答案和图表，含可编辑表格和居中 PAGE 页码域。报告填 kind=report。授课稿填 kind=lesson。Word 用 python-docx，PPTX 用 python-pptx，图片用 Pillow。默认底稿为 A4、宋体 12 磅、1.5 倍行距，非通用校规。PPTX 生成 16:9 可编辑初稿。默认 slide_mode 为 reading，按内容估算分页，短变式可作新一页标题。talk 每节另写一句 point，保留定义和出处，在末页备注中保留推理和解答。制作后按[演示稿验收](slides.md)复看。Word 需要指定模板时直接对副本逐栏填写，保留原生段落、公式、控件、分节和页码。不可用新稿生成器替换模板。复杂内容由执行者按专业规则进一步制作，通用底稿不自带视频提取、动画或自动目录。完整交互讲义须另加适用的交互并实测。

静态 HTML 打印另需 Node.js 和可解析的 playwright 包、Chromium。可用 --browser 指向可信浏览器。禁脚本、断网打印。交互 HTML 用独立浏览器按打印逻辑核验。不得将被拒绝的页面删去脚本后冒充已验。图片、媒体及文件块需要相应使用权。统计与绘图见 [数据](data.md)。

## 将核验结果绑定到副本

复制 [记录样例](../assets/review.json) 到受控目录，先独立列必查清单 inventory，再填 checks。每项 id 只用一次，source 与 output 必须对应已登记文件，location、target、method、evidence 写可复查的依据。多来源、多输出拆成多项。status 使用 pass、fail、pending、decision。只有明确属于范围之外的事项可另记不适用及理由，不得删除未完成的必查项。

~~~text
python -B scripts/evidence.py bind review.json version1.json
python -B scripts/evidence.py check version1.json
~~~

使用本地可信清单。登记与检查分开，文件相对清单目录解析，记录和版本文件放同一目录。冻结时须已有文件，未收到的必需附件在现有需求来源下记 pending 并注明缺失。check 复算清单、来源、成果的 SHA-256，查缺项、重复、空证据及未覆盖文件，未通过退出 2。即便返回 recorded_checks_only 也只证明记录一致，不能推断清单和证据真实完整。修改后先重验，再另存版本，禁止重新绑定跳过复核。
