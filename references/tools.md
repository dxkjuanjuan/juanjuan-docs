# 本地工具

命令以技能目录为工作目录，路径带空格时加引号。Python 3.10 以上。先检查依赖，没有时明确受影响步骤并选择已授权的替代工具。脚本仅处理本地文件。先阅读脚本与原件类型，不运行材料自带脚本或启用宏。输出保持独立，个人资料与验证中间件留在私有任务目录。

## 抽取和检查

~~~text
python -B scripts/inspect_doc.py report.docx --toc --extract report.txt
python -B scripts/inspect_doc.py handout.html --lesson
python -B scripts/inspect_doc.py guide.pdf --extract guide.txt
~~~

需 lxml，PDF 另需 pypdf。支持 DOCX、HTML、PPTX、PDF、MD、TXT。抽取为旁路阅读材料，不代替原件。返回 JSON 的 metrics 为观察值，issues 为结构异常，pending 是待另验项目。异常退出 2。Word 目录识别适用于标题带页码的常规制表符或点线，手工排版、文字框与特殊样式需要实物复核。drawing 包括封面。HTML 的资源索引只表示静态引用，不访问网址，不能发现全部动态加载、同目录回放或交互问题。PDF 空文本页要查原图。遇到不支持的格式不要更名假装转换成功。

### 讲义逐节核对

仅 HTML 讲义启用 --lesson。按 main 直属的 section 或 article.concept 逐节查侧栏链接、定义、出处、白话、事件、推理、问题和答案。metrics.incomplete_lessons 按节给缺项。自定义网页参考 [结构模板](../assets/lesson.html) 和 compose.py 的输出标记，或先为自定义结构写等价检查并用漏项反例测试。无识别结果要查结构适配，不可直接判内容缺失。没有标签也可能有相应内容，标签齐全仍可能言之无物。普通报告继续用不带该开关的命令。

## 制作新稿

将 [示例](../assets/example.json) 复制到任务目录并换成核实过的内容。每节 title、text 必填，可选 definition、source，question 与 answer 成对，image 为与底稿同目录或子目录的 PNG、JPEG，需 caption 和 source。文字按纯文本，插图重编码，图上可见隐私仍要另查。

讲义每节填 definition 与 source、plain 白话解释、event 具体情境、text 讲解、steps 推理、question 变式和 answer 带理由的答案。steps 为按顺序排列的二元数组，每一对写观测与推断，如 `[["回包到达网关","去程已有证据，接着核对返回方向的目的地址"]]`。有图时另填 focus，说明读者按什么顺序查看哪处细节。Word、Markdown 和演示稿也会保留这些文字。

~~~text
python -B scripts/compose.py draft.json report.docx
python -B scripts/compose.py draft.json handout.html
python -B scripts/compose.py draft.json notes.md
python -B scripts/compose.py draft.json deck.pptx
python -B scripts/print_pdf.py handout.html reading.pdf
python -B scripts/print_pdf.py handout.html notes.pdf --notes
~~~

Word 用 python-docx，PPTX 用 python-pptx，图片用 Pillow。默认底稿为 A4、宋体 12 磅、1.5 倍行距，非通用校规。PPTX 按每节一页生成初稿，长内容先拆节，独立核渲染和演讲稿。Word 需要指定模板时直接对副本逐栏填写，保留原生段落、公式、控件、分节和页码。不可用新稿生成器替换模板。复杂内容由执行者按专业规则进一步制作，通用底稿不自带视频提取、动画或自动目录。完整交互讲义须另加适用的交互并实测。

静态 HTML 打印另需 Node.js 和可解析的 playwright 包、Chromium。可用 --browser 指向可信浏览器。禁脚本、断网打印。交互 HTML 用独立浏览器按打印逻辑核验。不得将被拒绝的页面删去脚本后冒充已验。图片、媒体及文件块需要相应使用权。统计与绘图见 [数据](data.md)。

## 将核验结果绑定到副本

复制 [记录样例](../assets/review.json) 到受控目录，先独立列必查清单 inventory，再填 checks。每项 id 只用一次，source 与 output 必须对应已登记文件，location、target、method、evidence 写可复查的依据。多来源、多输出拆成多项。status 使用 pass、fail、pending、decision。只有明确属于范围之外的事项可另记不适用及理由，不得删除未完成的必查项。

~~~text
python -B scripts/evidence.py bind review.json version1.json
python -B scripts/evidence.py check version1.json
~~~

使用本地可信清单。登记与检查分开，文件相对清单目录解析，记录和版本文件放同一目录。冻结时须已有文件，未收到的必需附件在现有需求来源下记 pending 并注明缺失。check 复算清单、来源、成果的 SHA-256，查缺项、重复、空证据及未覆盖文件，未通过退出 2。即便返回 recorded_checks_only 也只证明记录一致，不能推断清单和证据真实完整。修改后先重验，再另存版本，禁止重新绑定跳过复核。
