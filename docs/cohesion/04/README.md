# 英语显性消息衔接实验 04

只扩词表能找回部分形式，也会引入新的误报。加入位置和上下文规则后，自编短文进步明显，外部自然语料的结果仍低于基线。发布为 0.4.0rc1 实验分支，保留三个可复算版本。

## 三组改变了什么

| 组别 | 推断提交 | 规则 |
|---|---|---|
| 基线 | 6a012ef | 0.3.0rc1 中的 131 个消息连接形式，匹配新消息开头 |
| 只扩词表 | 69d180a | 增至 202 个连续形式；沿用基线的开头匹配、赋类和前项选择 |
| 词表＋语境 | c4ef5dc | 相同 202 个连续形式，加句中和句末判断、同形用法约束、分号、四种成对构式和有条件的多义判别 |

词表原件、两组增补来源及备选义可在代码中追踪。[词表代码](../../../halliday/message_inventory.py) · [位置与上下文规则](../../../halliday/message_context.py) · [Excel 可打开的功能清单与原创例句](inventory.csv)

CSV 共 214 行数据。202 行是主读法，8 行是其他读法（3 行有自动选择条件，5 行仅报告备选），4 行是成对构式。表 9-6 提供 IFG4 原书依据，项目补充与原项目形式表另列。例句用来说明功能，不作准确率证据。与 69 个小句连接形式合并去重，由 185 增为 254；按小写词头精确比对，固定版 DiMLex-Eng 142 个词头里由 85 个增到 104 个。这个数字只衡量形式重合。[外部词形清单的固定版本](https://github.com/discourse-lab/en_dimlex/blob/2ecbab84f5e971d28abecc98780e7e39fb8bc931/en_dimlex.xml)

## 从整篇原文出发的三组结果

项目先提交[协议](protocol.md)（58b32c0），冻结三组实现，再编写并提交[32 篇参考语篇](passages.json)（0397c6c），之后第一次运行。16 篇书面材料和 16 篇对话共有 25 个参考标记。参考由开发方编写，未经独立复标。微平均精确匹配，跨距标记要求两段都对。论元比较两端所有词的位置，排除标记及标点。没有提供金标切句或候选标记。

| 任务，F1 | 基线 | 只扩词表 | 词表＋语境 | 语境组 TP/FP/FN |
|---|---:|---:|---:|---:|
| 标记完整跨度 | 34.29% | 62.75% | 97.96% | 24/0/1 |
| 标记与 IFG 类型 | 34.29% | 62.75% | 93.88% | 23/1/2 |
| 标记与两个论元 | 28.57% | 50.98% | 89.80% | 22/2/3 |
| 标记、类型、两端全部正确 | 28.57% | 50.98% | 85.71% | 21/3/4 |
| 全部正确，仅书面 | 22.22% | 46.15% | 88.00% | 11/1/2 |
| 全部正确，仅对话 | 35.29% | 56.00% | 83.33% | 10/2/2 |

例如，成对构式可以越过插入的第三句话，找回 *on the one hand* 对应的较早论元。但恢复旧话题时，*To return to the lease* 仍连到紧邻的计票句；*We can start, then* 仍按时间先后处理；*as well* 的句尾添加用法漏掉。另一次 *at least* 命中正确类型，但论元跨度与参考不一致。逐篇计数及错误的原文位置见[基线](base-passages.json)、[只扩词表](list-passages.json)、[词表＋语境](context-passages.json)。

## 独立 GDTB 语料

固定公开 GDTB 版本，按预先约定的文件名取新闻、自然会话各 4 篇全文，直接读取原始文本（空格分词，未插入对话人标签）。原标注的所有有字符跨度的 Explicit 信号进入分母，共 172 个唯一标记。输入文件的 SHA-256 保存在各结果中。GDTB 还标句内结构连接；跨框架对照只评标记跨度。[GDTB 来源及数据说明](https://github.com/amir-zeldes/gum/tree/1d999e5a0327ecb83015007774f6a9be23ecbc41/rst/gdtb)

| 外部标记指标 | 基线 | 只扩词表 | 词表＋语境 |
|---|---:|---:|---:|
| 全部精确率 | 68.42% | 50.49% | 58.33% |
| 全部召回率 | 30.23% | 30.23% | 28.49% |
| 全部 F1 | 41.94% | 37.82% | 38.28% |
| 全部 TP/FP/FN | 52/24/120 | 52/51/120 | 49/35/123 |
| 会话 F1 | 52.26% | 46.64% | 47.12% |
| 新闻命中 / 参考 | 0/48 | 0/48 | 0/48 |

会话 artist 的原始金标有 45 条 Explicit 没有实际字符跨度，只给插入位置等信息。三组均跳过这些行；该篇其余有跨度参考及三组全部预测仍进入主结果。初次数据读取因空跨度报错，随后仅修正评分器，保留冻结的推断代码。去掉整篇 artist 后，三组外部 F1 分别为 44.93%、40.32%、41.20%，方向一致。172 个位置逐项与原始词形做了忽略大小写和非字母符号的核对。没有把未锚定行补作金标。

**按语料人工句界做的事后诊断。** 将两端引用的词分别定位到 GUM 官方 UD 句号索引，所有 token 与 raw 原文逐个核对。两端位于不相交的句子集合时归入跨句，完全在同一句时归入句内，其余为混合。会话中 72 个跨句信号，三组依次命中 51、51、48 个；50 个句内信号都只命中 1 个，另有 2 个混合。新闻有 40 个句内和 8 个跨句标记，跨句的 8 个为 also × 4、later × 2、earlier × 2，均未识别。相对基线，语境组丢失两个 so 和一个 but，新增的预测没有换来新的外部命中。标记位置与音/书面用法、上下文和语料分词需要一起诊断；难以单用标签体系差异解释。[句界诊断与排除一篇后的成绩](scope-diagnostic.json) · [基线](base-gdtb.json) · [只扩词表](list-gdtb.json) · [词表＋语境](context-gdtb.json)

## 运行与兼容

Windows 下解压发行包，在现有 NLP 环境运行 python webapp.py --port 8773 --open。正常 API 和 CLI 默认使用语境版。语篇关系沿用 message_conjunction、source、target、source_span、target_span、marker_span 及原 N 编码。新增 marker_spans 记录不连续标记两段，marker_span 保留作当前消息内的标记。alternative_codes 提示其他读法。回看步数沿用 cohesion_window。旧 JSON 可继续查看。两版评价模块一致；本实验没有重测整本书的标注准确率。

使用下列命令复算，分别将 --engine 指向上述三个提交各自的解压目录，每组另取输出名。初次抓取 GDTB 需要联网。复算器和诊断器使用本实验最后提交的版本，输出只保存计数、位置及文件摘要。

~~~powershell
python tools/evaluate_cohesion.py --fetch work/gdtb
python tools/evaluate_cohesion.py --engine . --data docs/cohesion/04/passages.json --out context-passages.json
python tools/evaluate_cohesion.py --engine . --data work/gdtb --out context-gdtb.json
python tools/diagnose_cohesion_gdtb.py work/gdtb docs/cohesion/04
python tools/export_message_inventory.py inventory.csv
python -m unittest discover -s tests
~~~
