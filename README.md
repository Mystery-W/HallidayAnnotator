# Halliday IFG4 英语语篇标注器

输入一篇英语原文或对话转写，输出可回查原文的 JSON 或 XML。程序按 Halliday 与 Matthiessen 的第四版《Halliday’s Introduction to Functional Grammar》组织分析，使用随附代码本的双语标签。书籍导航覆盖十章的 73 个编号小节，代码本包含 19 张专题表、585 个条目。运行时使用本地模型和词典。

## 第一次运行

工作台顶部的“系统网络与图表”可查阅 20 条研读路线、585 个项目代码，以及全书十章的 228 幅图和 175 张表。可直接打开[离线研读页](workbench/framework.html)，或用标注工作台跳转到某个代码的定义与判据。页面可关联本机第四版 PDF，原书页码以该版为准。用 Python 3.10+ 运行 `python tools/build_framework_map.py` 可从项目数据重建离线页。

[英语显性衔接实验 0.4.0rc1、三组对照与词表](docs/cohesion/04/README.md)

[字面评价实验 0.3.0rc1 的使用、留出评测与逐篇错误](docs/appraisal/experiment-03/README.md)

[下载 Windows 工作台](https://github.com/Mystery-W/HallidayAnnotator/releases/tag/v0.2.0) · [评价层、词典及留出评测](docs/appraisal/README.md) · [原创语篇准确性抽查及判分口径](docs/原创语篇准确性抽查/核对说明.md) · [逐条核对数据](docs/原创语篇准确性抽查/逐条核对.csv)

### 横向标注工作台

从 0.4.2rc1 起，横向图在小句上显示自由度、限定性和极性的本次选值。点击色带可核对所属小句、判据和具体证据词。“本句的自由度、限定性、极性与呼语”汇总可区分不适用、证据待定和呼语未检出。关闭分析层或筛选证据状态时，界面单独说明。比如 *Close the door.* 的小句为自由祈使式，D-028 的依赖小句分支不适用，动词组 *Close* 的 J-024 为非限定。

JSON 和 XML 保留项目代码、原文偏移及证据状态。读取结果时，同一维度的选值见 `value`，人称与数等独立维度见 `facets`，所属容器见 `owner_id`；具体证据位置仍用 `start/end` 和可选的 `segments`。未筛选证据状态且选择 D 时，`units[].checks` 给出上述四项检查。文档的 `output_scope` 记录输出层与筛选条件。词典发音默认关闭，外部韵律标注和假设示意保留来源。目录接口 `/api/setup` 和 CLI 的 `catalogue` 命令可查每项的判定对象、参照范围、建议输出及纯文本条件（`analysis_scope`）。

在 Windows 上解压完整发行包，双击同目录的 **启动标注工作台.cmd**。也可在已有 NLP 环境中运行以下命令。服务默认在本机 8769 端口提供页面，另选端口可加 `--port 8770`。保持启动窗口打开，按 Ctrl+C 停止服务。

~~~powershell
conda activate NLP
python webapp.py --open
~~~

首页预载本次的道歉语篇。输入英语原文，展开“分析层次与参数”选择体系、证据状态、衔接窗口和自定义词典，再运行。每个词占据一列，小句复合体、小句、词组和功能标注占据不同的行。用“左移 / 右移”查看较长句子。点击色带可核对字符范围和原始记录，点击词可列出当前视图中覆盖它的标注。选择“全部标注”可查看当前参数返回的更多条目；跨句关系的详情可跳到另一句。

“本例研读”只对原始道歉语篇显示，是随例编写的语境解释。自定义词项规则和研究者提交的复核记录都带来源。导出 JSON 保存本次参数与引擎结果，配套研读另存于 `workbench/apology.json`。源文本在本机内存中处理。右上角可进入原来的 585 项代码目录与四例树图。

### 命令行

解压完整发行包，在有 spaCy 3.8 的 Python 环境中进入含本 README 的目录。本机已实测可用的 Conda 环境名为 NLP。发行 ZIP 自带 en_core_web_sm 3.8.0 及其许可。通常无需安装项目，也无需下载模型。

~~~powershell
conda activate NLP
python -m halliday annotate --input ".\samples\courtyard.txt" --output ".\我的结果\庭院.json"
python -m halliday annotate --input ".\examples\02_valve_lesson.txt" --format xml --output ".\我的结果\课堂.xml"
~~~

PowerShell 也可直接传入一段文字。长文优先使用 UTF-8 文件，以避开操作系统的命令行长度上限。默认保留物理换行。带 BOM 的 UTF-8 文件可以直接打开。

~~~powershell
python -m halliday annotate --text "The water was heated by Anna. Then it expanded." --output ".\我的结果\示例.json"
python -m halliday batch --input ".\examples" --output ".\我的结果\纯文本"
python -m halliday batch --input ".\examples" --profiles ".\profiles" --output ".\我的结果\含情境"
python -m halliday catalogue --code F-002
python -m halliday book --output ".\我的结果\原书导航.json"
~~~

批处理递归读取 .txt，保留子目录，逐文件报告成功或异常，最后返回成功、失败数及输出目录。已有结果默认受覆盖保护。显式传入 --overwrite 才会替换派生文件。也可通过 --stdin 读取 UTF-8 标准输入。

在另一台电脑，先检查现有环境是否已有兼容的 Python 和 spaCy。没有合适环境时，随包的 environment.yml 可用来单独创建 halliday-ifg 环境。Python 要求 3.10 或以上，实际测试版本见验证说明。模型可通过 --model 切换为已安装的英语 spaCy 包名或模型目录。使用源码目录时优先加载随包小模型。通过 pyproject 安装为库时，主包包含词典，默认模型需由环境提供，或显式指向发行包内的 models/en_core_web_sm。

## 按层阅读

从 hierarchy 进入段落或话轮，再进入句子、小句与词组。其 parallel_analyses 给出相应小句 annotations 中的索引。groups 的成员坐标指向该小句 tokens。词条记录原形、词性、依存、形态特征以及可用的词典音系读法。书写句与段落提供导航，小句、结构联结和语义单位保有各自的边界。

- **单位和级阶**。passages、sentences、units 以稳定 ID 对齐。同一小句可能被嵌入成分打断。start/end 是外包范围，segments 保存直接归属的文本段。parent_clause_id 是句法分析的候选宿主，rank_status 与关系层给出进一步解释。
- **并行的元功能**。同一片段可以有多个代码。例如受动小句的主语可以同时是 Goal 和 Medium，主位还可以由另一处地点环境承担。每条功能记录都保存 code、双语标签、system_path、实际范围、判定依据及状态。
- **关系**。relations 用 ID 和跨度关联小句、词位或消息。小句联结把主从地位、逻辑语义类型、投射方式等作为同一条边的不同维度。clause_complexes 保留复合体，lexical_chains 保留有联系的词位。
- **语义与跨层实现**。realization_network 记录 figure、element 和 sequence 与小句及关系边的联系。语法隐喻可附 unpacking，列出一致式谓词候选和文本明示的论元。缺失的参与者保持未定。词汇密度和语法复杂度用 discourse_metrics 中的分子、分母和排除政策解释。
- **层次与原文坐标**。位置均为 Python Unicode 字符的零起点、左闭右开区间。source_sha256 对去除文件 BOM 后的 UTF-8 原文计算。不同文件的 c1、r1 只在各自文档内有效。XML 按层保存数组、对象和数据类型，不能直接放入 XML 文本的字符会附 base64-utf8 编码说明。

观察状态 observed 用于可直接查到的形式或明确提供的观察，inferred 用于语法分析推断，candidate 保留有待判断的读法。缺证通过系统警告、局部 unresolved 或没有该项观察表达。undetermined 是可交换的状态值。一个代码没有输出，也可能是规则漏识。alternatives 是备选分析。metadata 和候选均可与证据一同复核。

## 调节系统行为

~~~powershell
python -m halliday annotate --input ".\examples\45_glossary_meeting.txt" --config ".\configs\domain_dictionary.json" --systems F,G,Q --output ".\我的结果\专题.json"
python -m halliday annotate --input ".\examples\33_voice_coach.txt" --config ".\profiles\33_voice_coach.json" --output ".\我的结果\朗读设定.json"
~~~

| 参数或配置 | 用途 |
|---|---|
| process_lexicon | 将词元或多词谓词映射到按优先级排列的六大过程类型代码。见 configs/domain_dictionary.json。 |
| lexical_relations / cohesion_window | 增补领域词对，调节语篇关联中的局部检索范围。重复词项还可跨更远距离形成链。 |
| token_rules | 按 text、lemma、pos、tag、dep 的连续条件增加自定义候选，记录规则依据。 |
| systems / statuses | 对最终标注项和关系视图选层、选状态；内部仍可使用其他层推理。JT 指代码本的 J2 时态专题表。多轴关系可因其副轴入选。基础结构、原文和审计信息仍可回查。 |
| register | 提供已知语场、语旨、语式、媒介、互动方式或社会活动；人工提供的属性会标明来源。 |
| prosody | 输入独立标定的调群范围、调型及可选 tonic/given/new。虚构读法使用 basis 为 illustration。只有文字时不生成实测重音或实际 KEY。 |
| review | 手动导入分析者认可的代码、span、evidence、reviewer，与机器分析并存。 |
| source_sha256 | 将带绝对坐标的配置绑定到精确原文，防止错用观察。 |
| speaker_labels | 默认识别单独一行开头的英语姓名或角色标签，如 Teacher:。遇到标题近似说话者标签，可设为 false。 |
| chunk_chars | 每次句法解析的目标字符数，默认 20000。优先选标点或空白边界，记录人工切块位置。各块共享全文坐标，后续模块读取全文。 |
| pronunciations | 默认关闭。设为 true 或勾选“附加词典读音”可查 CMUdict 的美式词典读音、词重音与音节数。实际话语的语调由独立的 prosody 参数提供。 |

批处理时 profiles 下同名 JSON 可描述该篇的创作场景或朗读设定。若有通用配置，同名文档配置优先；显式命令行的 model/systems/statuses 优先级最高。

## Python API

~~~python
"""Print experiential roles and the words to which each assignment refers."""
from halliday import annotate


def main() -> None:
    """Analyze two linked English clauses and locate participant-role evidence."""
    text = "The water was heated by Anna. Then it expanded."
    document = annotate(text, {"systems": ["F", "G", "I"]})
    for clause in document["units"]:
        for item in clause["annotations"]:
            if item["code"].startswith("G-"):
                fragment = text[item["start"]:item["end"]]
                print(clause["id"], fragment, item["label"], item["status"])


if __name__ == "__main__":
    main()
~~~

## 运行证据和研究边界

[验证结果与覆盖口径](docs/验证说明.md)解释了原创例文、默认文字输入与带情境输入的差别，以及原书已分析实例的对照结果。[原书与程序对照](docs/book_map.csv)逐节说明实现和证据边界。[代码覆盖表](docs/code_coverage.csv)列出每个代码的首次例文、跨度或关系 ID、来源类别及数量。[语篇索引](docs/example_index.csv)列出书面独白、书面对话、口语独白和口语对话。口语示例是原创转写式文本，演出指示是构造资料。

- [原书主位边界的逐行对照](docs/external_validation.md)
- [人际、主位、时态与语调实现](docs/interpersonal_and_tense.md)
- [经验功能词表、EWT 检验和角色判定](docs/experiential_lexicon.md)
- [语篇关系、统计词汇资源和一致式重构](docs/语篇关系与词汇资源.md)
- [来源与分发内容](docs/来源与分发.md)

本版实现英语描述。级阶切分、词义和主位边界会受 spaCy 解析误差影响，语域活动、自由间接引语、外指及一致式重构等尤其需要语境复核。文本长度没有程序设定的全文词数上限，一篇文档的文本、分析图和导出仍需能放入本机可用内存。书中历时演变、理论坐标、现场指向和音系观察有各自的证据要求。对任意语篇逐项输出唯一正确的整套分析，目前没有这样的验证结果。
