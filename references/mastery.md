# 一次可复查的试读

读者要能自己判断、推导并操作时使用。只核某个要点沿用[单项试读](transfer.md)。只交报告、代做排版，不强制学生闭卷。教学测试预先分开下面五件事，按承诺写题，允许某一项失败。

| 能力 | 要看到的行为 | 常见假象 |
|---|---|---|
| 复述 retell | 换自己的话讲定义、边界和一个反例，指出没读懂的地方 | 直接抄原句 |
| 判断 judgment | 两种解释中作选择，并说哪条观察能排除另一种 | 只给结论 |
| 推导 calculation | 给出条件、每步根据、代入、单位或中间推断和复核 | 套答案，没有来由 |
| 操作 procedure | 从规定入口构造可复查的操作，核对实际输出，解释异常 | 能说查什么，找不到在哪做 |
| 迁移 transfer | 在没参与改稿的新任务中识别相同原理与发生变化的条件 | 记住同一道题 |

非计算课程可以用判据应用、史料辨析、句法还原等可复核推导。操作可以是查档案、标注文本或实地观测。没有合法适用的五类任务时，就只报告已检验的能力。

## 先冻结，再发题

把[练习计划](../assets/mastery.json)另存到评审者工作区。该文件含答案标准，不能放在读者能翻到的目录、网页源码或 ZIP 里。示例只演示结构，公开题不能当新题。每题有唯一小写英文开头的 id、kind、prompt、rubric。恰好一题 retell，其他各至少一题。迁移题用 change 解释条件差别。实操题用 case 说明输入，expected 逐项列出预期结果。空结果可表示为一项记录，例如 `[{"行数":0}]`。不得运行读者来历不明或未经审阅的代码。

~~~text
python -B scripts/mastery.py seal reader.txt private/plan.json private/trial-a
python -B scripts/mastery.py release reader.txt private/plan.json private/trial-a
python -B scripts/mastery.py grade reader.txt private/plan.json private/trial-a
~~~

1. reader.txt 是实际交到读者手里的材料，亦可为 Markdown、HTML 或 DOCX。图片讲义需另查图片和交互。仅发渲染正文文字时，对照原件确认首尾、章节和正文都在，只记文字试读。仅在用户授权时调用独立代理，使用新上下文，不能把评审答案带过去。
2. seal 固定材料和题单，只发送第一道复述题。把第一次原答完整放进新目录的 retell.txt，再运行 release。把输出中的其余问题一次性发给同一读者。不得提前给提示或开放答案。闭卷时禁止回读和调用工具。需要现场动手的，交答案后单设操作环节。
3. 评审者按冻结的标准逐项判断，保留原答和不足，逐一查阅实际可见调用。日志缺失或越权都要照实记录。只有读者自述，不能算已审查。换卷、修改正文、补提示后新开一轮，旧答和旧记录保留。
4. 题单内已有的整题与复述记录会做文字核对。后发题的完整文字若已在复述原答里出现，先核实暴露范围，再换新题重测。程序无法查清同义改写、材料是否真的首次见到、审查者是否诚实、读者有无课外经验或回答是否专业正确。任何一项缺证都要在结论中单列。

## 实操加一道能戳破巧合的验证

预先问自己，错方法在什么条件下也能碰到对的结果。例如 A1 固定为 30，B1 从 45 改为 15。正确的绝对距离两次都是 15，直接输入常数 15 也过关。把 B1 改到 20，距离应变 10，接着只把 A1 改到 32，距离应变 12。这样还能发现把其中一边写死的公式。

当目标是“公式能随输入变化”“换组数据能重复处理”或“查出实际故障”时，给 procedure 题另加 probes。每项按原先顺序填 case、expected。输入各不相同。大小写和内部空白原样核对，不能把 mW 和 MW 当成同一条件。至少一项预期与原题不同。可加一个应保持不变的边界对照。例子见[力学题](../assets/mastery.json)。核对查询时可以先增加一行未出分记录，再增加一行真正的零分。语言或史料题可替换限定语、补入冲突证据，先登记能观察到的归类与变化，理由另读。一次性观察或不能安全重做的现场工作按原始证据登记，勿强行变更真实设备。

完整首答冻结后，由核验者在获准环境用同一份操作方法换输入，只改变待测条件。把每次实际运行写进对应的 run 文件，在基础 observed 旁再放 probes 数组，逐项给 case、observed。没跑、输入对不上、遗漏一组或结果不同，都不能登记实操一致。按原始十进制数比较，不自动容差或舍入。精度是题目的一部分时先规定计量单位和舍入方法，保留原数据。程序无法看出换输入时是否偷改了答法，仍要核对实际执行记录。

## 给 grade 的三个文件

同一试读目录内，reading.json 按[评分和访问核查](transfer.md)填写。retell 字段和该题的 answer 均为 retell.txt 的完整文字，去除首尾空白。每题一项 answers，给出 id、answer、grade、basis。grade 为 independent、partial 或 blocked，后两者另填 gap。记录 reader 为 model 或 human，mode 为 blind、reread 或 assisted。access 在原有 result、closed_calls、basis 之外，还须用 trace 填 access.json 文件字节的 SHA-256。

access.json 是评审者核过真实记录后的摘要，包含 trial 和 lesson，分别对应 lock.json 的本轮编号和实际材料摘要。source 填能重新定位的调用记录，reviewer 填复核者。落实 hints 布尔值和 new_case 布尔值。calls 按次序如实登记。文档模式的独立路径只有一次读取，格式如下。

~~~json
[{"phase":"study","kind":"read","sha256":"实际收到的材料摘要"}]
~~~

图片模式另照 transfer 的 pages 要求，逐页登记实际返回的摘要。多读、看题、回读、断页、提示都要如实写进证据。不能从预期值生成观察值。缺记录时不要硬填，标为待审查。

每个操作题的实测在对应的 `题目id.run.json` 内登记。只在核过真实执行记录后填写。trial、id、case 必须对应冻结的题，engine 是环境和版本，answer_sha256 是该题完整 answer 的 UTF-8 摘要，observed 记实际结果数组。actor 为 reader 代表观察到该读者操作，replay 代表复核者依据原答另行运行。不要为了相等把实测改写成预期。结果需按原题规定处理行序、列序和精度。逐行比较，数组的列按位置，JSON 对象的列按写入时的键名与顺序。不要用会自动排序键的工具转存原始记录，数字 8 与 8.0 等价，字符串、布尔值和数字分开。用户的敏感原始记录不进入公开示例。

~~~text
python -B -c "from hashlib import sha256;from pathlib import Path;print(sha256(Path('private/trial-a/access.json').read_bytes()).hexdigest())"
~~~

状态 revise、audit_required、fresh_reader_required 和 operation_required 都不是独立通过。simulation 表示模型模拟，replay 只表明复核者的运行记录匹配，reader_record_only 也只表示记录相符。脚本不能认证真实身份、排除一切提示、自动判卷或证明真人已学会。逐项报告五种能力、未教的前置、越界、答题后操作及复测。不要合并为虚假的掌握率或把模型耗时称作学习分钟数。
