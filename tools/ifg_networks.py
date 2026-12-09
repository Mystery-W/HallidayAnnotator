"""Editorial readings of selected IFG4 figures. Outgoing edges have explicit meanings.

A project code can occur on several nodes. Nodes used only to express the book's
entry conditions have no invented code. Cross-figure continuations use the map key.
"""
from __future__ import annotations
import json
from pathlib import Path


def node(label, kind="概念", *children, codes="", note="", go=""):
    """Create a bilingual network node with explicit relation to its children."""
    return dict(label=label,kind=kind,children=list(children),codes=codes.split(),note=note,go=go)


def choice(label,*children,**kw):
    """Outgoing branches are alternatives within the named system."""
    return node(label,"择一",*children,**kw)


def parallel(label,*children,**kw):
    """Outgoing branches are simultaneous dimensions, subject to their entry conditions."""
    return node(label,"并选",*children,**kw)


def leaf(label,codes="",note="",go=""):
    return node(label,codes=codes,note=note,go=go)


def group(label,*children,**kw):
    """A reading index has no logical disjunction implied between its children."""
    return node(label,"查阅",*children,**kw)


def enter(label,*children,**kw):
    return node(label,"有条件进入",*children,**kw)


def seq(label,*children,**kw):
    return node(label,"结构组成",*children,**kw)


def items(text):
    """Compact lists of leaves: each line is a label followed by catalogue IDs."""
    return [leaf(*s.split("|",1)) for s in text.strip().split("\n")]


def jump(label,key,note=""):
    return leaf(label,note=note,go=key)


def appraisal_tree() -> dict:
    """Build the source-linked semantic tree from the same feature IDs as the tagger."""
    file = Path(__file__).resolve().parents[1]/"halliday/data/appraisal_network.json"
    entries = json.loads(file.read_text("utf8"))
    manual = {"monogloss","invoked","provoke","invite","flag","afford","infusing","mass",
              "extent","proximity","distribution","normality"}
    def branch(key: str) -> dict:
        row = by_id[key]
        children = [branch(r["id"]) for r in entries if r["parent"]==key]
        kind = "查阅" if key in {"attitude","graduation","force"} else "择一"
        n = node(row["zh"],kind if children else "概念",*children)
        n.update(feature=key,gloss={"en":row["en"],"definition":row["definition"],"example":row.get("example")},
                 source="Martin & White (2005)，"+row["source"],
                 coverage="语境研判" if key in manual else "含下级选项" if children else "规则候选")
        return n
    by_id = {r["id"]:r for r in entries}
    root = parallel("评价 · Appraisal",*[branch(key) for key in ("attitude","engagement","graduation")])
    root["gloss"]={"en":"Appraisal","definition":"语篇人际意义的三个系统可在同一段措辞中共同起作用。",
                   "example":"Perhaps the index is very useful.　perhaps 引入其他可能，very 提高程度，useful 鉴赏索引的价值。"}
    root["note"]="第 4–5 章把局部选择放回语篇，考察不同声音怎样积累为立场和评价基调。应用可定位表达、来源和对象；整篇立场需要结合体裁与语境解释。IFG4 表 10-6 可对读同一评估在不同语法位置的实现。"
    return root


def create_maps():
    """Return the authored systems, their primary printed locators and their reading scope."""
    maps={}
    def put(key,name,ref,description,tree):
        maps[key]=dict(name=name,ref=ref,note=description,tree=tree)
    put("overview","语言系统总览","IFG4 第1–2章，尤见 §1.1–1.4、§2.5–2.7","全书阅读入口。这里的枝条按观察视角组织；进入具体系统后，再读选择、并选、结构组成和实现条件。",group("语言作为社会符号系统",
        group("情境与意义潜势",leaf("语域 · 语场／语旨／语式","B-001 B-002 B-003"),leaf("实例化 · 系统至语篇","A-002 A-027 A-028"),leaf("实现 · 意义、措辞与表达","A-001 A-022")),
        group("概念元功能",jump("经验 · 小句作为表征","process"),jump("作格 · 事件与致使","agency"),jump("逻辑 · 小句复合","complex")),
        group("人际元功能",jump("言语交换与语气","speech"),jump("小句的语气评估","mood"),jump("情态系统","modality"),jump("评注附加语","comment"),jump("语篇评价 · Martin 与 White","appraisal")),
        group("语篇元功能",jump("主位与信息","theme"),jump("消息连接及衔接","cohesion")),
        group("跨级阶与跨层实现",jump("组、短语与复合","groups"),jump("语法隐喻与表达层","metaphor"))))
    put("speech","交换与语气结构","图4-1、4-3、4-10、4-12、4-13；§4.1–4.4","语义层的交换选择与语法层的语气、结构分别观察。典型陈述用陈述式实现，疑问式也可实现行动请求。",group("小句作为交换",
        parallel("言语交换 · SPEECH FUNCTION",choice("交换角色",leaf("给予 giving"),leaf("索取 demanding")),choice("交换内容",leaf("信息","D-001"),leaf("物品与服务","D-002")),note="角色与内容交叉产生陈述、提问、提供与命令。"),
        group("发起动作与预期回应",*[
            enter(label,leaf("下一话轮 · "+response,reply_code),codes=code,
                  note="回应属于受话者的下一步选择；可在实际出现的回应跨度上标注。")
            for label,code,response,reply_code in [
                ("给予信息 · 陈述","D-003","承认／反驳","D-009"),("索取信息 · 提问","D-004","回答／无法回答","D-010"),
                ("给予物品与服务 · 提供","D-005","接受／拒绝","D-007"),("索取物品与服务 · 命令","D-006","承诺／拒绝执行","D-008")]]),
        seq("典型限定小句的人际结构",seq("语气成分 Mood",leaf("主语 Subject","D-012"),leaf("限定成分 Finite","D-013"),codes="D-011"),seq("剩余成分 Residue",leaf("述谓成分","D-015"),leaf("补语","D-016"),leaf("环境附加语","D-017"),codes="D-014"),note="各位置按小句实际配置展开。某些词可以融合实现 Finite 和 Predicator。"),
        jump("继续看 · 语气网络","mood")))
    value=lambda:choice("量值 VALUE",leaf("中值 median","E-006"),choice("外侧值 outer",leaf("高 high","E-005"),leaf("低 low","E-007")))
    def assessment(name,code,*kids):
        return choice(name,enter("有评估 assessed",*kids,codes=code),leaf("无此项评估 non-assessed"))
    moodassessment=assessment("语气评估 MOOD ASSESSMENT","D-018",
        choice("语气附加语所表达的意义",leaf("时间性 temporality","E-011 E-012"),enter("情态 modality",value(),go="modality"),leaf("强度 intensity","E-013 E-014 E-015 E-016 E-017")))
    deixis=choice("限定指示 DEICTICITY",leaf("时间 temporal","D-013 J-027"),parallel("情态 modal",choice("类型",leaf("情态化","E-001 E-002"),leaf("意态调节","E-003 E-004")),value(),note="由情态操作词充当 Finite；量值与所表达的情态类型并选。"))
    speechass=assessment("言语功能评估","D-019",choice("评注的限定",leaf("无限定 unqualified","E-034 E-035 E-036"),leaf("有限定 qualified","E-037 E-038 E-039 E-040 E-041 E-042 E-043",go="comment")))
    propass=assessment("命题评估","D-019",choice("评注的作用域",leaf("整项命题 on whole","E-018 E-021 E-026",go="comment"),leaf("主语所指 on Subject","E-031 E-032 E-033",go="comment")))
    tags=choice("附加问句",leaf("带附加问句 tagged"),leaf("无附加问句 untagged"),note="陈述式与祈使式在原图汇入这一共同选择。")
    shared=parallel("限定小句的评估资源",moodassessment,deixis,note="直陈小句与限定依赖小句在此汇合。附加语承载客观语气评估，限定操作词承载主观指示。")
    put("mood","语气与评估","图4-24，印刷页185；对读图4-13、4-25、4-26","先沿自由度、语气人称和极性三轴阅读。直陈小句与限定依赖小句都通向限定指示，原图汇合的路径在此各自展开。",parallel("主要小句 major clause",
        choice("自由度 FREEDOM",parallel("自由小句 free",choice("呼语 VOCATIVE",leaf("带呼语","D-021"),leaf("无呼语")),
            choice("语气类型 MOOD TYPE",parallel("直陈 indicative",choice("直陈子类",enter("陈述式 declarative",propass,tags,codes="D-022"),leaf("疑问式 interrogative","D-023 D-024")),speechass,shared),enter("祈使 imperative",tags,codes="D-025")),codes="D-027"),
            choice("依赖小句 bound",enter("限定 finite",shared,codes="D-028"),leaf("非限定 non-finite","D-028"),codes="D-027")),
        choice("语气人称 MOOD PERSON",leaf("交际参与者 interactant","D-030"),leaf("非交际参与者 non-interactant","D-030")),
        choice("极性 POLARITY",leaf("肯定 positive","D-029"),leaf("否定 negative","D-029"))))
    put("modality","情态系统","图4-23；图10-5、10-7；表10-9；§4.5.2、§10.3","四个维度共同描述一次情态选择。取向内部再并选主观／客观和显式／隐式。原图星号标示显式表达的分布限制，具体组合须结合第10章。",parallel("情态 modality",
        choice("类型 MODALITY TYPE",choice("情态化 modalization",leaf("概率 probability","E-001"),leaf("通常性 usuality","E-002")),choice("意态调节 modulation",leaf("义务 obligation","E-003"),leaf("意愿 inclination","E-004"))),
        parallel("取向 ORIENTATION",choice("责任定位",leaf("主观 subjective","Q-008 Q-010"),leaf("客观 objective","Q-009 Q-011")),choice("表达的显隐",leaf("显式 explicit","Q-010 Q-011 Q-012",note="例如 I think … 与 It is likely that … 将评估独立表达。显式主观在通常性、意愿中有系统性空缺，见 §10.3。"),leaf("隐式 implicit","Q-008 Q-009"))),
        value(),choice("极性 POLARITY",leaf("肯定 positive","D-029"),choice("否定 negative",leaf("直接否定 direct","E-008","否定落在被评估的内容上，如 It is likely that Kim did not leave."),leaf("转移否定 transferred","E-009","否定落在情态判断上，如 It is not likely that Kim left. 外侧量值的对应关系见表10-9。")))))
    put("comment","评注附加语","图4-26；表4-10、4-14；§4.5.3","先问说话者是在评论所说的内容、主语的行为，还是评论此刻说话的方式。图4-26给出评注的主要网络，表4-14进一步列出个人介入等类别及其典型英语实现。",choice("评注 comment · D-019",
        choice("命题评注 propositional",choice("整项命题",group("断言",*items("自然|E-018\n明显|E-019\n确凿|E-020")),group("判断与反应",*items("预期|E-021 E-022\n判断依据|E-023 E-024 E-025\n可取性|E-026 E-027 E-028\n趣味与重要性|E-029 E-030"))),group("主语所指的行为",*items("明智|E-031\n道德正当性|E-032\n典型性|E-033"))),
        choice("言语功能评注 speech-functional",group("无限定",leaf("劝服 · 保证／承认","E-034 E-035"),leaf("事实性","E-036")),group("有限定",leaf("适用范围","E-037 E-038"),choice("个人介入 personal engagement",*items("坦诚 honesty|E-039\n保密 secrecy|E-040\n个人立场 individuality|E-041\n精确性 accuracy|E-042\n试探性 hesitancy|E-043")))),codes="D-019"))
    put("process","过程与参与者","图5-4、5-46；§5.1–5.7","选择过程类型后读取与它相配的角色。关系过程的类型和模式可以交叉；环境成分提供时间、地点、原因等附加意义。",parallel("经验构型",
        choice("过程类型 PROCESS TYPE",
            enter("物质 material",leaf("动作者／目标／范围／受益者","G-001 G-002 G-003 G-004 G-005 G-006"),jump("创造、转化及结果类型","material"),codes="F-001"),
            enter("心理 mental",leaf("感知者与现象","G-009 G-010"),leaf("感知／认知／欲求／情感","F-013 F-014 F-015 F-016"),codes="F-002"),
            enter("关系 relational",jump("类型、模式及条件分支","relation"),codes="F-003"),
            enter("行为 behavioural",leaf("行为者及行为范围","G-020 G-021"),codes="F-004"),
            enter("言语 verbal",leaf("言说者、受话者、言语内容与目标","G-022 G-023 G-024 G-025"),codes="F-005"),
            enter("存在 existential",leaf("存在者","G-026"),codes="F-006")),
        group("环境成分 · 依具体构型出现",*items("范围与位置|H-001 H-004 H-005\n方式、原因与条件|H-006 H-010 H-013\n伴随、角色、事项与角度|H-016 H-018 H-020 H-021")),
        jump("同一构型的作格解释","agency")))
    put("agency","施事性与语态","图5-41、5-42、5-46；§5.7","图5-41 在有效型下区分施动与受动，再区分施事是否显现。环境受动另见图5-42：地点等环境可作主语，这种构式也见于中动小句。",choice("施事性 AGENCY",
        choice("中动 middle",leaf("无范围成分 non-ranged"),leaf("带范围成分 ranged","I-003"),codes="I-005 I-001"),
        choice("有效 effective",leaf("施动 operative","I-007 I-002 I-001","施事通常作主语，中介作补语。"),choice("受动 receptive",leaf("施事隐去","I-009 I-001"),leaf("施事显现","I-009 I-002 I-001","中介作主语，施事可用 by 短语体现。"),codes="I-008"),codes="I-006")))
    put("theme","主位与信息","图3-12；§3.1–3.9","区分小句的消息出发点与信息单位的重心。语篇、人际主位均可在首个经验成分之前出现。",group("小句作为消息",
       seq("主位结构",seq("主位 Theme",leaf("可前置的语篇成分","C-006 C-007 C-008"),leaf("可前置的人际成分","C-009 C-010 C-011"),leaf("首个经验成分","C-003"),codes="C-001"),leaf("述位 Rheme","C-002")),
       group("主位的选择",leaf("单项／多重","C-004 C-005"),enter("陈述式",choice("主位标记性",leaf("无标记 · 主语为主位","C-012"),leaf("有标记 · 其他经验成分为主位","C-013")),note="其他语气类型有各自的典型主位配置，参见表3-2。"),leaf("主位突出","C-017 C-018")),
       group("信息单位",leaf("已知／新信息","C-021 C-022 C-023"),leaf("调核与信息焦点","C-024 C-025 A-025"))))
    put("groups","词组、短语与复合","图6-1、6-19；表6-13、6-15；第8章","级阶给出结构分析的单位；同一组可分别从经验、逻辑和人际视角观察。限定动词组还能逐层建立相对时间。",group("小句以下",
       group("名词组",seq("经验功能序列",*items("指示|J-002 J-003\n数量|J-007 J-008\n修饰与分类|J-009 J-010 J-011\n事物与限定|J-012 J-013")),leaf("逻辑中心及其修饰","J-014 J-015 J-016"),codes="J-001"),
       group("动词组",seq("功能位置",leaf("限定","J-021"),leaf("助动","J-022"),leaf("事件","J-023")),group("时态的递归",leaf("将来","JT-001"),leaf("现在","JT-013"),leaf("过去","JT-025"),codes="J-027 J-031"),choice("限定性",leaf("限定","J-024"),group("非限定",leaf("完整体／非完整体","J-025"),leaf("不定式 · 带 to／零形式","J-026"),codes="J-024")),
             choice("动词组语态",leaf("主动","J-033"),enter("被动",leaf("中性／变化型","J-034"),codes="J-033")),leaf("对比与省略","J-035 J-036")),
       group("其他组和短语",leaf("副词、连词与介词组","J-039 J-040 J-041"),leaf("介词短语","J-042 J-043")),
       group("同阶复合",choice("依存地位",leaf("并列","M-001 M-006"),leaf("主从","M-007")),leaf("相位、使动和投射","M-009 M-026 M-030 M-035"))))
    put("complex","小句复合与投射","图7-3、7-19；§7.2–7.5","每个联结同时选择依存方式与逻辑语义关系。再选择是否延续联结，形成链式或嵌套结构。降阶另列，见表7-12。",group("小句的联结与降阶",parallel("同阶小句联结 clause nexus",
       choice("相互依存 TAXIS",leaf("并列 parataxis · 1, 2","K-003"),leaf("主从 hypotaxis · α, β","K-004")),
       choice("逻辑语义类型",choice("扩展 expansion",*items("详述 =|K-008\n延伸 +|K-009\n增强 ×|K-010"),codes="K-006"),choice("投射 projection",leaf("言辞 locution","L-001"),leaf("思想 idea","L-002"),codes="K-007")),
       choice("递归 RECURSION",leaf("结束 stop"),leaf("延续 go on","K-011")),codes="K-002"),
       group("降阶／嵌入",leaf("限定成分与核心","K-034 K-035"),leaf("环境关系与扩展名词","K-036 K-037"),leaf("行动小句","K-038"),note="嵌入小句在较大单位内部作成分；依存地位在同阶联结中判断。")))
    put("cohesion","语篇衔接","图9-2、9-3；表9-5、9-6、9-8、9-14、9-17","连接建立消息间的语义关系；照应恢复所指，省略和替代恢复措辞，词汇衔接通过词项关联形成链。",group("形成语篇纹理",
       parallel("连接 conjunction",choice("类型 TYPE",leaf("详述","N-004 N-005 N-006"),leaf("延伸","N-013 N-015 N-018"),leaf("增强","N-019 N-033 N-039")),choice("取向 ORIENTATION",leaf("内部 · 论述组织","N-003"),leaf("外部 · 经验世界","N-002"))),
       group("照应 reference",leaf("前指与后指","O-002 O-003"),leaf("人称、指示、比较","O-004 O-005 O-007")),
       group("省略与替代",leaf("小句","O-014 O-019"),leaf("动词组","O-021 O-024"),leaf("名词组","O-022 O-023")),
       group("词汇衔接",leaf("重复、近义、分类、部分","P-001 P-002 P-004 P-006"),leaf("搭配与词汇链","P-008 P-009"))))
    put("metaphor","跨层实现与语调","图10-2、10-5、10-7；第1、4、10章","将语义配置与实现它的措辞对照；调群、调核和调型给出口语表达层的独立证据。",group("意义及其实现",
       choice("实现方式",leaf("一致式 congruent","Q-001"),leaf("隐喻式 metaphorical","Q-002")),
       group("隐喻的实现域",leaf("人际 · 语气与情态隐喻","Q-010 Q-011 Q-013"),leaf("概念 · 过程或性质事物化","Q-023 Q-024")),
       group("表达层",leaf("调群划分 tonality","A-024"),leaf("调核位置 tonicity","A-025"),leaf("调型 tone","A-026 R-001 R-002 R-003"))))
    put("appraisal","评价理论 · 态度、介入与级差","Martin & White (2005)，图 1.18、2.3、3.4、3.8",
        "选择节点查看中英文定义、原书定位与识别方式。态度的表达方式与方向、级差的调节方向均可与类别同时记录。",appraisal_tree())
    maps["appraisal"]["routes"]=["comment","modality","projection"]
    put("moodadj","语气附加语","图4-25；表4-11–4-13","沿出现语气附加语的分支，再区分时间、情态和强度。",enter("语气附加语 mood Adjunct",
        choice("评估领域",choice("时间性",parallel("相对当下",choice("距离",leaf("远"),leaf("近")),choice("方向",leaf("未来"),leaf("非未来")),codes="E-011"),parallel("相对预期",choice("时限",leaf("自某时起"),leaf("到某时为止")),choice("极性",leaf("肯定"),leaf("否定")),codes="E-012")),
        choice("情态",choice("情态化",leaf("概率","E-001"),leaf("通常性","E-002")),choice("意态调节",leaf("义务","E-003"),leaf("意愿","E-004"))),
        choice("强度",choice("程度",leaf("完全","E-013"),leaf("高","E-014"),leaf("低","E-015")),choice("反预期",leaf("超出","E-016"),leaf("限缩","E-017")))),codes="D-018"))
    def outcomes(label,code,values):
        """Table 5-5 supplies lexical illustrations within the outcome types of Figure 5-10."""
        return enter(label,group("词汇语义例示 · 表5-5",*[leaf(name,f"F-{i:03d}") for i,name in values]),
                     codes=code)
    put("material","物质小句","图5-10；§5.2","图中交叉考虑行动怎样产生结果，以及结果是否涉及目标。此处展开结果、目标及语态的主要路径。",parallel("物质过程 material",
        choice("行动类型",leaf("创造型","F-008"),choice("转化型 · 结果类型",
            outcomes("详述型结果","F-010",enumerate("状态 组成 表面 尺寸 形状 年龄 数量／强度 颜色 光亮 声响 外部覆盖 内部处理 接触 开闭 运作".split(),36)),
            outcomes("延伸型结果","F-011",[(51,"占有转移"),(52,"结合／分离")]),
            outcomes("增强型结果","F-012",[(53,"运动方式"),(54,"位移方向／位置")]),codes="F-009")),
        choice("影响范围 IMPACT",leaf("不及物","F-007"),enter("及物",choice("语态",leaf("施动","I-007"),choice("受动",leaf("显现施事","I-009"),leaf("隐去施事","I-009"),codes="I-008")),codes="F-007 G-002")),codes="F-001"))
    put("mental","心理小句","图5-16；§5.3","先辨认有意识的感知者，再分别问感知的类型、方向和现象的实现。",parallel("心理过程 mental",
        choice("感知类型",choice("高层",leaf("认知","F-014"),leaf("欲求","F-015")),choice("低层",leaf("感官感知","F-013"),leaf("情感","F-016"))),
        choice("感知方向",leaf("发出型 · like","F-017"),leaf("作用型 · please","F-018")),
        choice("现象的明确程度",leaf("现象隐含"),choice("现象显现",leaf("简单现象","F-019"),group("复杂现象 · 依感知类型进入",
            choice("低层感知 ∧ 复杂现象",leaf("行动 · 有界／无界","F-020"),leaf("事实","F-021")),
            choice("高层感知 ∧ 复杂现象",leaf("事实","F-021"),leaf("思想 · 进入投射","L-002",go="projection"))),codes="G-010")),codes="F-002 G-009"))
    intensive_attr=parallel("内涵型 ∧ 归属型",
        choice("成员资格",leaf("实体类别 · a pilot","F-027"),leaf("性质 · patient","F-027")),
        choice("归属阶段",leaf("中性 · is quiet","F-028"),leaf("阶段化 · became quiet","F-028")),
        choice("归属领域",leaf("物质 material"),leaf("符号 semiotic"),note="§5.4.3.2 的理论分支。"),codes="F-055")
    assigned=choice("关系赋予",enter("有外部赋予",group("依已选关系模式实现",
        leaf("归属型 · 属性赋予者 Attributor","G-018"),leaf("识别型 · 身份赋予者 Assigner","G-019")),codes="F-031"),
        leaf("无外部赋予","F-031"))
    put("relation","关系小句","图5-17、5-22；表5-12；§5.4","关系类型和关系模式同时选择。交叉入口从两个方向均可抵达；识别方向由两套参与者功能的对应关系确定。",parallel("关系过程 relational",
        choice("关系类型",enter("内涵 intensive",assigned,intensive_attr,codes="F-022"),
               leaf("环境 circumstantial","F-023"),leaf("领属 possessive","F-024")),
        choice("关系模式",enter("归属 attributive",seq("归属角色",leaf("载体","G-012"),leaf("属性","G-013")),intensive_attr,codes="F-025"),
            enter("识别 identifying",group("两套参与者功能",
                seq("符号与意义",leaf("标记 Token","G-014"),leaf("价值 Value","G-015")),
                seq("识别任务",leaf("被识别项 Identified","G-016"),leaf("识别项 Identifier","G-017"))),
                choice("识别方向",leaf("解码 · Token 为被识别项","F-029"),leaf("编码 · Value 为被识别项","F-030")),codes="F-026")),codes="F-003"))
    specific_select=choice("指示性 ∧ 陈示式",leaf("选择 · this / those","J-005"),leaf("非选择 · the","J-005"))
    put("determination","名词组的指示","图6-2；§6.2","从特指与非特指出发；特指再同时区分指示类型与指示语气。",choice("名词组指示 DEIXIS",
        parallel("特指 specific",choice("指示类型",leaf("人称／领属","J-004"),enter("指示／接近性",specific_select,codes="J-004")),choice("指示语气",enter("陈示 · my / this",specific_select),leaf("询问 · whose / which")),codes="J-002"),
        choice("非特指 non-specific",leaf("全体 total","J-005"),leaf("不限 unrestricted"),choice("部分 partial",leaf("选择 · either / any","J-005"),leaf("非选择 · a / an","J-005"),codes="J-005",note="表6-3还区分 some 的强读和弱读。"),codes="J-003")))
    put("projection","小句投射","图7-19；表7-17、7-18；§7.5","结合话语或思想、引述或转述、被投射的言语功能。小型话语如 Wow! 可作为直接引语。",parallel("投射 projection",
        choice("投射层面与方式的组合",
            choice("言辞 locution",group("引述",leaf("引述言辞","L-005"),enter("被引小型话语",leaf("如 Oh!","L-011"),codes="L-011"),codes="L-003"),
                enter("转述",leaf("转述言辞","L-006"),codes="L-004"),codes="L-001"),
            choice("思想 idea",enter("引述",leaf("引述思想","L-007"),codes="L-003"),enter("转述",leaf("转述思想","L-008"),codes="L-004"),codes="L-002")),
        group("被投射的言语功能",choice("主要小句",leaf("命题","L-009"),leaf("提议","L-010")),
              leaf("小型话语 · 限于言辞引述","L-011",note="表7-18 的小型话语只占言辞引述一格。")),codes="K-007"))
    expansion = choice("扩展",
        group("详述 · 相位",leaf("时间相位","M-009 M-010 M-011"),leaf("现实性相位","M-012 M-013")),
        group("延伸 · 尝试与能力",leaf("尝试／达成","M-014 M-015"),leaf("能力／获得能力","M-016 M-017")),
        group("增强 · 调节",leaf("时间与方式","M-018 M-019"),leaf("原因、目的、让步与伴随","M-020 M-021 M-022 M-023")))
    projection = parallel("投射",
        choice("投射层次",leaf("思想","M-030 M-031 M-032 M-033 M-034 M-038"),leaf("言辞","M-035 M-036 M-037 M-039")),
        choice("被投射的言语功能",leaf("提议","M-030 M-031 M-032 M-033 M-034 M-035 M-036 M-037"),leaf("命题","M-038 M-039")))
    dependent = group("主从",
        choice("非使动构式",expansion,projection),
        group("使动",leaf("使动相位","M-024"),leaf("使动尝试与能力","M-025"),leaf("使动调节","M-026 M-027 M-028 M-029")))
    put("vgcomplex","动词组复合","图8-15；表8-1、8-6；第8章",
        "先判定依存地位。主从动词组的非使动配置见图8-15，使动配置另见§8.7及表8-6。",
        parallel("动词组复合体",choice("依存地位",leaf("并列 · 共享小句位置","M-006"),dependent),
                 choice("递归",leaf("结束"),leaf("继续"))))
    for owner, destinations in {"mood":["moodadj"],"process":["material","mental","relation"],"groups":["determination","vgcomplex"],"complex":["projection"]}.items():
        # Cross-figure continuation is kept apart from formal sibling branches.
        maps[owner]["routes"]=destinations
    return maps
