# 经验功能与动词词典

经验功能分析对应 Halliday 与 Matthiessen 的 *Halliday’s Introduction to Functional Grammar* 第四版第 5 章。六大过程类型按小句中的实际构形判断。程序使用表 5-5、5-9、5-12、5-20 的区分细化物质、心理和关系过程，并参照表 5-41 与 5-45 分配两套参与者功能。表 5-20 尤其影响 *Heating caused expansion* 的分析，此处名词组之间的致因关系由谓词本身实现。

## 数据和许可

本程序随附的英语动词词元共 11,529 个，其中 8,700 个不含空格，2,829 个是多词条目。来源是 Princeton WordNet 3.0 的动词索引及同义词集的词典编纂类别。词元涵盖不同频率的词，原数据没有提供自然语料频次排名。每行保存一个词元、义项数和按 WordNet 义项顺序去重的类别编号。另附 2,401 行不规则形式与原许可文本。归档来源为 [NLTK Data 的 WordNet 归档](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip)。词典编纂类的定义见 [Princeton WordNet 文档](https://wordnet.princeton.edu/documentation/lexnames5wn)，授权条款见 [WordNet 许可](https://wordnet.princeton.edu/license-and-commercial-use)。软件分发时保留 `halliday/data/WORDNET-LICENSE.txt`。

原归档 SHA-256 为 `cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59`。安装包已含离线所需数据。重建时可在包根目录用以下命令将词典输出到新目录。

```powershell
python .\tools\build_experiential_lexicon.py 'D:\语料\wordnet.zip' '.\重建词表'
```

## 判定顺序

程序先定位小句实际谓词，并识别动词短语中的连续多词项和可分离小品词。优先应用用户的 `process_lexicon`，然后检查虚位 *there*、系词加补语、使役、认知及交流等构式。其余动词使用 WordNet 类别和词汇优先级生成候选，多义词保留替代项。例如 WordNet 的 possession 类既含物品转移又含静态领属，程序根据实际谓词及成分判断。依存关系和词典都是分析依据。它们不构成人工金标准。

| 实例 | 可复核的配置 |
|---|---|
| *The water was heated by Anna.* | *the water* 为 Goal、Medium，*Anna* 为 Actor、Agent。 |
| *The meeting is on Monday.* | *on Monday* 可以作环境型关系过程的 Attribute，避免额外建立时间环境。 |
| *The news pleased Anna.* | 在作用型心理过程候选中，名词组 *Anna* 作 Senser，*the news* 作 Phenomenon。 |
| *It is raining.* | 表天气的 *it* 充当语法主语，经验层只记录天气过程。 |
| *The small bed was slept in.* | 介词保留在谓词后，床可标为环境受动式中提升的地点。 |

词典覆盖的词元数量与可靠标注实例数分开计算。以 *see* 为例，认知和感知读法要在上下文中判断。抽象物质过程、拟人、隐喻及省略施事会增加歧义。文段中的 Q&A 支持部分 Identified/Identifier 判定；当上下文不足时，工具保留已有过程分析和可解释的角色，释放尚无证据的角色。词组级与小句级使动也存在替代分析。语料中一旦句法模型误分词、误判词性、误分小句，后续经验分析可能级联出错。

## 验证

在 Universal Dependencies 的 English Web Treebank r2.15 中，对三个分集所有 UPOS 为 VERB 的整数词编号，按词元转小写与默认词表精确匹配。去掉 AUX、多词表面编号与空节点。该语料含邮件、博客、论坛、评论和问答等网络体裁。原语料的词元由程序赋值并经部分人工修订。语料版本固定于 [UD English EWT r2.15 的提交](https://github.com/UniversalDependencies/UD_English-EWT/tree/4dc8e10cf32352e11ab2c46e024b19853b91546e)，注释流程与署名见 [树库说明](https://universaldependencies.org/treebanks/en_ewt/index.html)。

| 分集 | 收录词元 / 见于语料的词元 | 命中出现次数 / VERB 出现次数 |
|---|---:|---:|
| train | 1,780 / 1,842 | 22,503 / 22,577 |
| dev | 592 / 606 | 2,693 / 2,707 |
| test | 561 / 570 | 2,594 / 2,605 |
| 合并并对词元去重 | 1,926 / 2,006（96.01%） | 27,790 / 27,889（99.65%） |

按出现次数降序排列，并对同频词按字母序打破平局，前 100、500、1,000、2,000 个词元依次命中 100、499、994、1,920。未收录的例子有技术用语 *blackline*、动词 *text* 和拼写变体 *persue*。以上覆盖率只衡量给定原有 lemma 后能否查表。口语实时识别、spaCy 的词元识别、短语动词切分和语义消歧均需单独评估。

包根目录运行 `python .\tools\check_experiential_coverage.py` 可复核。已有该固定版本的本地目录时，可加 `--corpus 'D:\语料\UD_English-EWT'`。结果中包含各 CoNLL-U 输入与词表的 SHA-256 以及每个分集的覆盖统计。树库原文不随包分发。

附带的 `examples/35_` 至 `39_` 是原创报告、工作记录、证词和对话，用于引出 F/G/H/I 各分支。在本机现有英语小模型 `en_core_web_sm` 上，以命令行批处理五篇且未加载自定义配置，121 个工作簿条目均至少出现一次。这里统计的是主标签，不把 alternatives 算作命中。部分条目本身为交叉组合或元说明，如 I-012 是对同一成分两种功能的比较。该验证检查规则能否在文本中触发；各体裁的精确率、召回率和角色跨度误差需要独立人工标注语料评估。更改模型会改变测试语篇的命中情况。
