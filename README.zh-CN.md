# HallidayAnnotator · 英语语篇标注工作台

[English](README.md) · **简体中文**

首次打开标注工作台、系统网络和例句树时默认显示英文。可在页首切换为简体中文，两种界面都分析英语原文。知识库英文释文由本地模型辅助翻译，术语优先沿用代码本。精读时可切换中文并核查原书定位。两种语言的文本都随项目离线提供。

**把英语语篇按词横向展开，查看同一段措辞在不同语法系统中承担的功能。** 工作台以 Halliday 与 Matthiessen 的系统功能语法为骨架，另设 Martin 与 White 的评价层。点击词或色带，可以回到原文，查看标注对象、证据和判定状态。分析在本机运行。

[快速开始](#快速开始) · [读一条例句](#读一条例句) · [批量与编程使用](#批量与编程使用) · [研究验证](#研究验证)

![本机工作台实图：横向标注谱按英语词序对齐评价和小句结构](docs/images/workbench.png)

## 快速开始

需要 **Python 3.10 或更高版本**和 **spaCy 3.8.x**。仓库随附英语模型 `en_core_web_sm 3.8.0`、词典和 43 篇原创示例语篇。在 Windows 的 Anaconda Prompt 或 PowerShell 中运行：

```powershell
git clone https://github.com/Mystery-W/HallidayAnnotator.git
cd HallidayAnnotator
conda activate NLP
python -c "import spacy; print(spacy.__version__)"
python webapp.py --open
```

将 `NLP` 换成自己的兼容环境名。需要单独准备环境时，可运行 `conda env create -f environment.yml`，然后激活 `halliday-ifg`。已配置好 NLP 环境的 Windows 用户也可以双击根目录的 **启动标注工作台.cmd**。默认端口为 `8769`，可用 `--port` 指定其他端口。

1. 在首页粘贴英文原文，或载入“评价与跨段引语”。对话可将每个话轮另起一行，以 `Editor:` 等说话者标签开头。
2. 展开“分析层次与参数”，选择所需系统，再点击“运行分析”。横向图每列对应一个词。初次阅读可使用“按分析功能”，查看同一列中的多种功能。
3. 点击色带核查证据，使用书写句选择器查看上下文。“导出 JSON”保存本次结果。若要查定义，可从色带进入系统网络，逐层展开并阅读判据。

## 读一条例句

> I argue that you are a fool.

| 原文位置 | 研究问题 | 默认评价层的读法 |
|---|---|---|
| *I argue* | 谁在以什么方式表态？ | *argue* 是明确宣告（*pronounce*）候选。*I* 是来源，后接小句是主张的内容。 |
| *a fool* | 说话人如何评价某人？ | *fool* 对 *you* 作负向能力判断（*judgement → capacity*）。 |

将主语改成 *She argues that…*，介入层会记录对外部声音的引述。改成 *You aren't a fool*，态度层保留 *fool* 的负向词义，并记录对该判断的否认。当前源码版 **0.5.0rc3** 的态度词典收录 135 个名词词元，介入规则区分 62 个动词词元及其命题补语用法。[完整新增词表](halliday/appraisal_vocabulary.py) · [评价层的理论依据与输出字段](docs/appraisal/network.md)

## 分析层次

| 观察单位 | 可以检查什么 | 结果入口 |
|---|---|---|
| 语篇、段落与话轮 | 说话者、衔接标记、词汇链、跨句引语与评价转变 | `passages`、`lexical_chains`、`relations`、`appraisal` |
| 小句复合体与小句 | 并列与主从、扩展与投射、嵌入、非限定小句及动词组复合体 | `clause_complexes`、`units`、`verbal_complexes` |
| 同一小句的多种功能 | 过程、参与者和环境；作格角色；语气、情态与极性；主位与信息组织 | `units[].annotations`、`units[].checks` |
| 词组、短语与词 | 组内结构、词元、词性、形态和依存关系 | 小句中的 `groups`、`tokens` |
| 语篇语义评价 | 态度（*attitude*）、介入（*engagement*）、级差（*graduation*），以及可定位的对象和来源 | `appraisal.mentions`、`resources`、`changes`、`contrasts` |

**怎样读数量和范围？** 书写句用于导航。小句候选总数、级阶动词小句数、嵌入小句数分别报告。例如 *We are allowed to extend the licence* 按一个小句分析，*We stopped to rest* 中表目的的 *to rest* 则进入依赖小句计数。字符范围采用 Python 的零起点、左闭右开区间；不连续的成分另存 `segments`。比较两次分析时，可用原文及字符区间对齐。

**怎样读证据状态？** `observed` 表示可直接定位的形式或提供的观察，`inferred` 表示结构推断，`candidate` 表示供复核的读法。语调、实际重音与调核需要独立的韵律观察。仅有文字时可选查 CMUdict 的词典读音。

配套研读页收录 19 组、585 个项目代码，可按理论网络或代码浏览，也可按章节查原书图表。下载仓库后可直接用浏览器打开 `workbench/framework.html`。使用自己的第四版 PDF 可对应印刷页码。[原书小节与程序映射](docs/book_map.csv) · [模块归属说明](docs/IFG4模块归属复核.md)

## 批量与编程使用

命令行适合保留可重复的参数、处理长文本和导出 XML。以下命令在项目根目录执行：

```powershell
python -m halliday annotate --input ".\samples\appraisal_projection.txt" --output ".\results\projection.json"
python -m halliday annotate --input ".\examples\02_valve_lesson.txt" --format xml --output ".\results\lesson.xml"
python -m halliday batch --input ".\examples" --profiles ".\profiles" --output ".\results\corpus"
python -m halliday catalogue --code D-021
```

批处理递归读取 UTF-8 文本，保留子目录，并报告成功与失败的数量。输出文件已存在时需要显式传入 `--overwrite`。源码目录运行时会自动查找随附模型。安装为 Python 库时，可通过配置项 `model` 指向模型目录。

```python
from halliday import annotate

def main() -> None:
    """打印态度表达、评价对象及理论分类。"""
    doc = annotate("You are a fool.")
    for item in doc["appraisal"]["mentions"]:
        target = item.get("target") or {}
        print(item["expression"], target.get("text"), item["feature"], item["base_polarity"])

if __name__ == "__main__":
    main()
```

输出为 `fool You capacity negative`。同一套引擎用于工作台、Python API 和命令行。

<details>
<summary><strong>自定义词典、语境与人工复核</strong></summary>

下面的配置把领域形容词 *modular* 指定为正向价值鉴赏。可粘贴到工作台的自定义参数框，或保存为 UTF-8 JSON 后通过 `--config` 载入。

```json
{
  "appraisal_lexicon": {
    "modular": {"pos": "ADJ", "type": "appreciation", "subtype": "valuation", "polarity": "positive"}
  }
}
```

| 需要调节的行为 | 参数 |
|---|---|
| 分析层、评价分支、证据状态 | `systems`、`appraisal_systems`、`statuses` |
| 领域动词、评价词、连续词项规则 | `process_lexicon`、`appraisal_lexicon`、`token_rules` |
| 词汇关系及跨句检索距离 | `lexical_relations`、`cohesion_window`、`appraisal_window` |
| 说话者、已知语域、韵律观察 | `speaker_labels`、`register`、`prosody` |
| 人工复核及原文绑定 | `review`、`appraisal_review`、`source_sha256` |

批处理可在 `profiles/` 放置与原文同名的 JSON，保存逐篇语境信息。[领域配置示例](configs/domain_dictionary.json) · [评价复核格式](docs/appraisal/network.md)

</details>

## 研究验证

代码目录覆盖、回归测试与人工语料评测回答不同的问题。默认结果保留可回查的文本证据。词义歧义、稀有词形、自由间接引语及隐含评价仍需要人工复核。整套系统在任意英语语篇上的准确率尚无统一估计。

| 想核查的问题 | 可复核的材料 |
|---|---|
| 某项代码在哪篇语料中出现过？ | [逐项覆盖表](docs/code_coverage.csv) · [原创语篇索引](docs/example_index.csv) · [准确性抽查口径](docs/原创语篇准确性抽查/核对说明.md) |
| 评价表达、对象、否定和改观识别得怎样？ | [评价留出实验](docs/appraisal/README.md) · [字面评价实验与外部评论逐项结果](docs/appraisal/experiment-03/README.md) |
| 显性衔接能否找到标记及两端论元？ | [三组对照与 GDTB 检验](docs/cohesion/04/README.md) · [词表与例句](docs/cohesion/04/inventory.csv) |
| 主位、呼语、过程和角色有哪些已知误差？ | [主位边界对照](docs/external_validation.md) · [呼语对话检验](docs/呼语识别与对话检验.md) · [经验功能词表检验](docs/experiential_lexicon.md) |

报告标明了各自的版本、语料与判分单位。例如，0.3.0rc1 在外部 600 句笔记本评论上的“评价对象跨度与方向”精确匹配 F1 为 22.22%。该结果衡量特定版本的特定任务。当前版本的回归测试可在项目根目录用 `python -m unittest discover -s tests -q` 复跑。[验证总览](docs/验证说明.md)

## 理论与资源来源

- **语法体系**采用 Halliday 与 Matthiessen 的 *Halliday’s Introduction to Functional Grammar*（第 4 版，2014）。项目将书中系统操作化为双语目录、判据和可定位的标注。[出版物](https://doi.org/10.4324/9780203431269)
- **评价体系**采用 Martin 与 White 的 *The Language of Evaluation*（2005）。评价资源与 IFG4 词汇语法分别记录，同一片段可同时承载两层分析。[出版物](https://doi.org/10.1057/9780230511910)
- **语言资源**包括随附的 spaCy 英语模型、WordNet 派生词汇资源、CMUdict 及评价形容词词表。来源、许可和构建依据见项目文档。[来源与分发说明](docs/来源与分发.md) · [评价词表来源](docs/appraisal/README.md)
