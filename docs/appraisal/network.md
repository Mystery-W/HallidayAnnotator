# 评价理论与投射

理论目录依据 Martin 与 White（2005）《The Language of Evaluation》。态度分类见表 2.1–2.9，明示与唤起见图 2.3，介入见图 3.4，级差见图 3.8。每个节点提供英文、中文定义和原书定位。第 4–5 章讨论如何从整篇语篇中的选择解释立场、声音与评价基调。工作台提供语言证据，整篇解读由研究者结合体裁和情境完成。[原书](https://doi.org/10.1057/9780230511910)

## 同一小句中的三种资源

在 *Perhaps the index is very useful* 中，*perhaps* 标为介入中的“容许其他可能”，*very* 标为语势中的“品质程度 · 上调”，*useful* 标为对 *index* 的正向鉴赏，子类是“价值”。横向图上的每条记录都可以定位原文、检查理论路径并进入体系图。IFG 的语法项目仍可同时出现，例如名词组中的人际修饰语 J-010。IFG4 §10.2.2 表 10-6 展示同类评估的不同语法实现。

## 评价名词与命题立场

0.5.0rc2 的明示态度词典含 135 个名词词元。*You are a fool* 中，*fool* 对 *you* 作负向能力判断。*She called him a charlatan* 的判断对象为 *him*；*I met a charlatan* 则由名词本身指称受评者。*You aren't a fool* 保留负向词义，并记录说话人否认这一判断。*godsend*、*eyesore*、*anticlimax* 等可以评价事物的价值、品质或引起的反应。对 *gem* 等多义名词，程序优先在表语、宾补等命名构式中取评价读法。领域词典可覆盖具体名词的默认读法。

介入识别另有 62 个动词词元。Martin 与 White 在 §3.14 用 *I contend* 说明说话人如何显式介入并坚持主张，§3.7 讨论归属。项目据此区分 *I argue that the rule holds* 中说话人的宣告、*she argues that the rule holds* 中对外部观点的引述，以及 *I might argue that…* 中带情态限定的立场。*We argued about the rule* 只给出争论话题。对于仅输入 *I argue that* 的情况，输出记录明确的立场框架并设 `scope_status="incomplete"`、`scope_clause=null`。词项的细类是结合当前语法证据给出的候选，复杂引语、实际词义及论证力度仍需结合语篇复核。[原书](https://doi.org/10.1057/9780230511910)

## 输出和设置

JSON 与 XML 使用同一数据结构。评价记录保存在 `appraisal` 版本 1.2；旧字段 `mentions`、`changes`、`contrasts` 继续使用。`mentions` 增加理论路径、细类和表达方式。`resources` 记录介入与级差的标记、证据、所在小句，并在规则支持时给出来源、调节对象、方向和作用域。`reviews` 保存用户提供的判读。字符跨度按完整原文的 Unicode 码点计算，左闭右开。

在工作台的“语气与评价”内可分别勾选三个子系统。在现有 Python 或 CLI 配置中，`appraisal_systems` 接受 `attitude`、`engagement`、`graduation` 的列表，空列表关闭评价层。已有系统筛选仍以 E 启用这一扩展。自动判定的状态为 candidate。领域词典支持示例配置 `{"appraisal_lexicon":{"modular":{"pos":"ADJ","type":"appreciation","subtype":"valuation","polarity":"positive"}}}`。粗类证据充分但细类不明的词保留在上一级。

例如，针对原文 *An apology of sorts.*，下列配置把一个依赖上下文的解读与自动识别的级差标记分开保存。网页中可将这段 JSON 填入自定义参数。人工条目的 observed 状态表示已有一条用户提供的判读记录。

```json
{"appraisal_review":[{"feature":"afford","span":[0,20],"quote":"An apology of sorts.","evidence":"结合前文反复回避责任的行为，读者可推知批评态度。"}]}
```

单声、隐含态度、融合式强度和语篇总体立场尤其依赖上下文。缺少词汇线索时程序保留空缺。少数固定事件构式会生成唤起态度的候选，不能据此推及一般事件描写。配置可用 source_sha256 校验整篇原文。不同工具的 UTF-16 或字节偏移须先转换。

## 投射与跨句引语

IFG4 §7.5.1 描述言语过程直接引述的关系，第 307 页讨论可接受 Target 的评价性言语动词。分析器先在原文上配对引号，再检查内外的小句、邻近谓词和话轮边界。*He praised me* 可以只描写称赞；跟随明确引语时，程序可以把 *praised* 与引用内容相连。这一读法标记为候选，语境中也可把引语解释为对称赞行为的举例。

投射关系在 relations 中记录。L-005 为直接引述言辞，L-006 为间接转述言辞，L-007 为直接引述思想。对于配对的引语，source_span 指向投射谓词，target_span 覆盖引号内部原话，quotation_span 包括引号。quoted_clause_ids 和 quoted_sentence_ids 列出引文内部的单位。projector 是可从主语定位的文本形式，例如 he；代词的人名所指需要另有证据。

一对引号可覆盖多个书写句。跨书写句的引述保存在 discourse_projection 层，单独保留原有句段和语法复合体计数。跨空行时需要相邻的投射框架，新标记的话轮会截断归属搜索。游离引语、无引号自由间接话语、复杂插入性报道和多位潜在来源的歧义仍需核查。回归测试检查的是明确构造及对照例，未测得一般语料上的投射召回率。
