# 用读数和实体解释一个判断

先把读者卡住的那句话说出来。例如“表里明明有 90，为什么查不到？”先确认统计的是单次值还是平均值、条件里有没有等号。这里让数点和门槛在同一把平面标尺上相遇，比画一台计算机更有用。若问题是“拔掉哪根线，备用灯会亮？”，才需要有位置关系的实体。

## 从已核过的材料开始

下表中的底稿都能直接复制到自己的任务目录。替换示例的题目、范围、数据与出处。输入采用 UTF-8，JSON 和可选 CSV 各不超过 256 KiB。先从原表筛出所需记录，保留筛选依据、原件位置和缺测说明。缺值、零、超量程、重复观测各有不同含义。

| 读者需要判断的事 | 底稿 | 数据与边界 |
|---|---|---|
| 各批有多少件达标、合并后分母变没变 | [比例游标](../assets/figures/ratio.json) | 每组填 name、part、total。整数计数，0 ≤ part ≤ total，total 为 1 到十亿。basis 必填。两组可能重叠用 compare，仅并列。对象互斥才用 disjoint 合并。按次数合并用 events。程序无法自行判断互斥 |
| 温度变化有没有跨过零点 | [带刻度的滑轨](../assets/figures/scale.json) | min、max、unit 与每组的 name、value。左端小于右端，含两端。十个大格等分，必要时图面用格号，旁边保留完整刻度 |
| 条件改动一个等号，哪些结论会变 | [均值和门槛](../assets/figures/threshold.json) | 同上，另填 threshold 和 rule。lt、le、gt、ge 分别对应小于、不大于、大于、不小于。只比较未先行四舍五入的等权算术平均值。2 到 8 项，名称至多 8 个字符，单位至多 6 个字符，数值转文本后至多 10 个字符。条件和门槛要在同一量纲下 |
| 上一帧怎样改变下一帧的去向 | [交换机](../assets/figures/switch.json) | ports 是从左到右直连设备的唯一名称。frames 的每行是一对不同的发送、接收设备名。初始表为空，按源学习，同组固定接线，教学模型中不老化。收发灯是图例 |
| 成员故障时，活动口与总上限怎样改变 | [聚合端口](../assets/figures/bundle.json) | ports 定义口序，各行 name、up 指出可用端口，编号从 1 开始。speed 为等速成员的整数 Mbit/s。1 ≤ minimum ≤ maximum ≤ 端口数。按口号从小到大选，少于下限则停用。设备实际协商、单流速度和分流须另证 |

每份底稿都写 id、kind、title、mode、question、limit、source。id 在同页内唯一，首字符小写英文字母，其后只用小写英文字母、数字、连字符，总长至多 40。标题至多 60 个字符，问题、限制与出处各至多 220 个字符。按原件标明资料性质，mode 取教学示例、材料摘录、实测记录或模拟结果。名称在组内唯一，避免预留的“平均值”“合并”。默认 2 到 24 行，每个端口面板 2 到 8 口。刻度数值绝对值不超过 10¹²，最多 12 位小数。若输入会丢失精度或标签过长，先说明单位换算，保留原值再换算。

## 从实体读到原理

这五种底稿使用整数输入，rows 每行有唯一 name 以及下表列出的变量。每一步先独立计算，再看图。实体投影用来解释口序、位置与测量。原理图保留方向、基准点、符号或同一时刻的对应关系。有测量义务时另取原始记录。图上相近的像素不能证明数值相等。

| 对象与来源 | 输入范围 | 独立对照与边界 |
|---|---|---|
| [分压电路](../assets/figures/divider.json) · [OpenStax §21.1](https://openstax.org/books/college-physics/pages/21-1-resistors-in-series-and-parallel) | vin 为 1 至 1000 V，top、lower 为 1 至 1000000 Ω。每行 load 是同范围的负载或 null，后者表示开路 | 先求并联的等效电阻，再求分压。相同上下臂空载得电源一半，接入等值负载得三分之一。理想元件教学，不作接线或设备选型依据 |
| [杠杆](../assets/figures/lever.json) · [OpenStax §10.6](https://openstax.org/books/university-physics-volume-1/pages/10-6-torque) | 每行 leftN、rightN 为 1 至 1000 N，leftCm、rightCm 为 1 至 100 cm | 水平杆从静止释放，两力竖直向下，忽略杆重和摩擦。左力矩减右力矩。正负对应初始转向，零只说明力矩平衡。位置按比例，箭头只示方向 |
| [路由器](../assets/figures/router.json) · [RFC 1812 §5.2.4.3](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.4.3) | ports 为 2 至 8 个出口名，routes 给 1 至 16 对规范 IPv4 前缀和口号，主机位清零，禁止同一前缀重复。每行 dest 为目的地址 | 同时匹配 /0、/24、/32 时选 /32。移除全部匹配项时没有亮起的出口。模型只从给定可用路由中找最长匹配。实际策略、设备状态和连通性另查 |
| [采样](../assets/figures/sampling.json) · [Analog Devices MT-002](https://www.analog.com/media/en/training-seminars/tutorials/MT-002.pdf#page=5) | rate 每秒 2 至 100000 个样本。每行 hz 从 0 到 2 倍 rate | 单位幅度、零初相的余弦，从时刻 0 等间隔取 13 点。8 Hz 采样时 3 Hz 和 5 Hz 的样本逐点相同，两点之间的曲线仍不同。不能从这些点唯一恢复任意原信号 |
| [两点斜率](../assets/figures/slope.json) · [OpenStax §11.4](https://openstax.org/books/prealgebra/pages/11-4-understand-slope-of-a-line) | x0、y0 给点 A，每行 x、y 给点 B，四项各从 −100 到 100 | 两个差都从 A 到 B。横向差为零时，先区分竖直直线和两点重合。不要把这两种情形当成斜率为零 |

~~~text
python -B scripts/figures.py assets/figures/lever.json output/torque
python -B scripts/figures.py assets/figures/router.json output/route --word
~~~

## 生成与嵌入

在技能目录用 Python 3.10+ 与 Node.js 20.10+。选择一个尚不存在的输出目录。单文件网页和静态 SVG 生成不启动浏览器。命令可单独运行。

~~~text
python -B scripts/figures.py assets/figures/ratio.json output/rate
python -B scripts/figures.py assets/figures/switch.json output/panel --dark
python -B scripts/figures.py assets/figures/threshold-csv.json output/time --data assets/figures/timing.csv
python -B scripts/figures.py assets/figures/scale.json output/reading --word
~~~

外部 CSV 仅供前三种图使用。移除内嵌 rows，在 source 放一个 {{csv}}，生成时替换为实际文件名。表头严格为 name,part,total 或 name,value。使用十进制数值，不附单位、千分位或百分号。程序不读取其他列。换文件时还要改问题、结论、单位和题注，检查文件名能否公开。[配套底稿](../assets/figures/threshold-csv.json)与[计时表](../assets/figures/timing.csv)可一起试用。

- **网页**可直接打开 figure.html。用键盘移动到状态按钮，左右键换条件，Home 和 End 到首尾。放大查看局部。关闭脚本后仍保留初态和逐项对照表。嵌入长文时，把 fragment.html 原样置于正在讲的段落后，在页面 style 中放一次 figure.css，页尾 script 放一次 use.js。图外写明为什么要看它，正文用具体读数说出下一步。教学稿另按[阅读计划](tools.md#在真实窗口检查讲解过程)补外层 figure、figcaption、图前提问和图后判断。保留原有许可。
- **Word** 另需 Pillow、python-docx、Node 可解析的 playwright 和 Chromium，可用环境变量 TEACHING_BROWSER 指定浏览器。输出 figure.docx，首态为带替代文字的图片，各状态的条件、读数和依据为可编辑三线表。必须复看目标阅读器中的页边距、图例、表头、页码、题注与跨页。图像内部不承诺原生可编辑。
- **已有报告**在最新副本的目标位置放一个独占正文段落的 {{figure}}。命令末尾附加 --template "working copy.docx"，自动启用 Word。自定义标记可用 --anchor "{{plot1}}"。仅用于普通单栏正文。图位不能含域、分节符或其他内容。模板中的控件、签章、复杂域、多栏和自动编号要另行处理。检查修订前后的全文和各节，确保最新手改仍在。不要在原件上覆盖。
- **投影与讲稿**可从 first.svg 或 Word 生成时的 first.png 取初态，数值和结论另用原生元素。需要其他状态时，从同一组数据切换到目标状态后另取图并复核。标注当前条件，勿让首态图片代替全部观察。
- **核对**留存 spec.json 和 model.json。前者是本次实际输入，后者含各步结果、图形状态及输入输出的 SHA-256，不含其自身摘要。这两份文件可能含原始数据，仅按授权范围分享。

## 发布前自己做一遍

1. 先用另一种方法算出期望值。9/10 和 18/30 两批互斥时，应得 27/40，即 67.5%。如果两批可能有重复对象，切换到 compare，核对合并项已经消失。
2. 把 10 分钟与 14 分钟取平均。少于 12 分钟不成立，不超过 12 分钟成立。换成 10 和 13，等号的改变不再影响结论。实际值和门槛太接近时依照精确数值判断，避免用像素猜等号。
3. 针对实体图，列出每个部件的作用、接触面和读数含义。核对入口、出口、灯、游标、刻线及遮挡。引擎检查长方体部件的相交、支承和绘制顺序。刻线、装饰、文字、错误数据和实际设备行为仍要独立核实。
4. 完成一次“初值、只改一个条件、读变化、回到初态”的操作。用[正文对照](walkthrough.md)核对如何判读，用[交互检查](tools.md#交互检查)核对可见读数、图元、放大、键盘和打印结果。换到窄屏、深色或纸面后再读。未做实测的内容保留其资料性质。

器件投影使用 [Anatomy 的部分几何函数](provenance.md)。其余建模、数值推导和验收按本技能的读者任务设计。需要解释新的机械结构时，先查实物和原理，做新的数据模型与独立反例。无法核实时用有出处的照片和明确标注的示意图。
