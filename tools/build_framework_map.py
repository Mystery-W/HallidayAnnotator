"""Build the portable Chinese IFG reading map from curated relations and the project's actual catalogue.

Run this script from any directory with Python 3.10+. All content and interactions are
embedded in the HTML, so the distributed copy also works without the Python service.
"""
from __future__ import annotations

from collections import defaultdict
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = {
    "A":"理论维度与级阶","B":"情境与语域","C":"主位与信息","D":"交换与语气","E":"情态与评注",
    "F":"过程类型","G":"参与者角色","H":"环境成分","I":"作格与语态","J":"词组与短语","JT":"时态组合",
    "K":"小句复合与扩展","L":"投射","M":"词组复合","N":"语篇连接","O":"照应、省略与替代",
    "P":"词汇衔接","Q":"语法隐喻与实现","R":"语调与人际意义",
}
# Each branch is a reading path. The link labels carry their own relation semantics.
BRANCHES = [
    ("意义从哪里来","语境、系统与实例","§1.1–1.6，§2.2–2.5",[
        ("社会情境 → 语域","语场 field、语旨 tenor、语式 mode 共同刻画情境。它们分别与概念、人际、语篇意义有典型关联；同一种情境仍容许多种措辞。","B-001 B-002 B-003"),
        ("实现 · 意义怎样成为措辞","语义通过词汇语法实现，措辞再由声音或书写表达。请求行动可以用祈使句，也可以用疑问句。措辞内部还可从一般语法走向具体词汇。","A-001 Q-001 Q-002"),
        ("实例化 · 系统怎样成为语篇","语言系统提供意义潜势；语域体现特定情境下的选择倾向；一篇实际语篇是一次实例。选择在展开的语篇中逐步累积。","A-002 A-027"),
        ("系统与结构 · 可选什么，怎样实现","系统网络写出进入条件与备选项；同一系统可进一步精细化，多个系统也可同时选择。结构写出这些选择如何通过成分、次序等体现。","A-007 A-008 A-009"),
    ]),
    ("一个小句同时做什么","三大元功能","§2.6–2.7，第3–5、7章",[
        ("概念 · 经验功能","把经验建构为过程、参与者和环境。及物性描述过程类型及相应角色；作格从中介和外部施事再看同一事件。","F-001 G-001 H-004 I-001"),
        ("概念 · 逻辑功能","表达单位之间的关系。小句联结可同时选择并列／主从，以及扩展／投射；扩展又可分为详述、延伸、增强。","K-003 K-004 K-006 K-007 L-001"),
        ("人际 · 把小句作为交换","从给予／索取与信息／物品和服务辨认言语功能；考察语气类型、Mood 与 Residue、极性和情态怎样协同实现立场。","D-001 D-003 D-011 E-001"),
        ("语篇 · 把小句作为消息","主位是消息的出发点，述位是其余展开。已知／新信息属于信息单位，口语中涉及调群与调核；它可以与主位／述位交叉。","C-001 C-002 C-021 C-026"),
    ]),
    ("在哪里观察语言","级阶、复合与语篇","第6–9章",[
        ("组成 · 从小句向下看","英语的语法级阶包括小句、词组／短语、词和语素。名词组可在小句中实现 Subject、Actor 等不同功能；组内另有自己的结构。","A-010 A-011 A-012 A-013 J-001 JT-001"),
        ("联结与嵌入 · 向上、向内看","同一级阶的单位可构成复合体。嵌入则让一个单位充当另一个单位内部的成分，如 the gates that opened 中的关系小句修饰 gates。","A-014 A-015 K-001 M-001"),
        ("衔接 · 跨过结构边界看","连接、照应、省略与替代、词汇衔接可在多句间形成意义联系。识别信号后还要寻找两端；连贯还涉及情境与读者推理。","N-001 O-002 O-022 P-001"),
    ]),
    ("同一意义怎样重述","跨层实现、隐喻与证据","第1、4、10章",[
        ("语法隐喻 · 改变表达方式","将 The liquid evaporated 改为 the evaporation of the liquid，过程意义被重新组织进名词组。人际隐喻也可改变言语功能的典型语气实现。","Q-001 Q-002 Q-013 Q-023"),
        ("表达层 · 声音提供什么证据","调群划分、调核位置和调型分别回答怎样分组、焦点落在哪里、音高怎样变化。单看标点不足以恢复实际语调。","A-024 A-025 A-026 R-001"),
        ("理论、英语描写与程序输出","原书给出理论和英语系统描写；项目代码本为研究操作分配编号。界面的“观察、规则推断、候选、未定”说明证据状态，横向排版只决定怎样显示。","A-018 A-020 A-030"),
    ]),
]
MODULES = [
    ("级阶与结构","A","定位 → 分析","先定分析单位及边界。c1 是一处小句的记录号，cx1 是一个小句复合体的记录号；嵌入的小句也可有独立编号。"),
    ("词与词组","J JT M","整体 → 内部；同阶联结","先辨词组或短语，再看组内经验／逻辑成分。JT 细化限定动词组的时态选择，M 处理多个组或短语的联结。"),
    ("经验与作格","F G H I","条件细化 ＋ 平行视角","F 选过程类型，约束 G 可用的参与者角色；H 增补环境。I 独立从致使关系重述同一构型，再按施事性细分语态。"),
    ("语气与评价","D E","跨层实现 ＋ 成分组成","D 分开记录交换内容、言语功能、语气类型及结构。E 描述情态、量值和评注。自动态度词、评价对象、评价转变由项目扩展层另行输出。"),
    ("主位与信息","C","并行的两种组织","按小句找主位和述位，按信息单位找已知和新。前置成分可以是有标记主位；信息焦点需要独立证据。"),
    ("复合与投射","K L","两个同时选择的轴","先确定两个单位是否联结，再分别判相互依存和逻辑语义。投射进一步区分言辞／思想与引述／转述。"),
    ("语篇衔接","N O P","跨跨度连边","N 连接消息，O 找所指或可恢复的措辞，P 追踪词汇关系。源端与目标端可以分隔数句。"),
    ("语义、语境与韵律","B Q R","跨层参照","B 描写情境，Q 比较意义与措辞的实现方式，R 描写语调及人际意义。这个界面模块把三个观察范围并置。"),
]
# Explicit explanations for the visible portion of the supplied screenshot.
ROWS = [
    ("经验与作格 1","地点候选／动作者／物质过程／目标／载体／属性","同一横行混放 H 的环境、G 的参与者、F 的过程。先读标记覆盖的词与所属小句。"),
    ("经验与作格 2","位置细化／施事／中介／关系类型","位置细化依赖位置判断；施事、中介属于作格；关系类型则细化关系过程。"),
    ("经验与作格 3–4","有效或使动型／归属型／施动式","前两项来自不同系统；在作格模型中，有效过程可再辨施动或受动。"),
    ("经验与作格 5–7","实体型属性／关系阶段／中动态","前两类是关系过程分析中的不同问题；中动态回答有无外部施事。它们不构成三级递进。"),
    ("语气与评价 1","直陈：陈述式","此处覆盖对应小句，值为 D-022，回答采用哪种语气。换句、过滤标注或切换词列，第一排可显示其他内容。"),
    ("语气与评价 2–4","自由／依赖、陈述、信息／命题、Mood、主语","分别涉及小句地位、言语功能、交换内容、语气结构与其成分。陈述这一交际动作与陈述式这一语法选择须分开。"),
    ("语气与评价 5–8（可见部分）","Residue、环境附加语、主语、述谓成分、补语、义务、中值、限定成分","例如 should 可同时承载 Finite、义务情态和中值候选。其纵向邻接来自重叠避让。"),
    ("词组 1–2","介词短语、介词组、名词组等","可有真实的包含关系，如介词短语中的名词组。应按边界与内部结构判断，行数本身无法证明包含。"),
]
def network(rows: list[tuple[str,str,str]]) -> str:
    """Label edges explicitly so composition and simultaneous selections remain distinguishable."""
    return '<dl class="edges">'+''.join(f'<div><dt>{a}</dt><dd><em>{rel}</em> → {b}</dd></div>' for a,rel,b in rows)+'</dl>'


CSS = """
:root{color-scheme:light;--ink:#20382f;--muted:#4f625b;--line:#c7d4c8;--green:#215c49;--paper:#f8f8f2;--serif:Georgia,'Songti SC',SimSun,serif}*{box-sizing:border-box}html{scroll-padding-top:1rem}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.65 system-ui,'Microsoft YaHei',sans-serif}main,header,footer{width:min(1240px,94%);margin:auto}header{padding:2.6rem 0 1.1rem;border-bottom:1px solid var(--line)}h1,h2,h3{font-family:var(--serif);line-height:1.25}h1{font-size:clamp(2rem,5vw,3.6rem);margin:0}h2{font-size:1.75rem;margin:0 0 .8rem}section{margin:2.4rem 0}p{margin:.55rem 0}a{color:#145a48;text-underline-offset:.18em}nav,.links{display:flex;gap:.5rem 1rem;flex-wrap:wrap}nav{margin-top:.9rem}button,input,summary{font:inherit}button,input{padding:.45rem .72rem;border:1px solid #9caea1;border-radius:.35rem;background:white;color:var(--ink)}button,summary{cursor:pointer}summary{padding:.45rem .2rem;font-weight:630}a:focus-visible,summary:focus-visible,input:focus-visible,button:focus-visible{outline:3px solid #b46519;outline-offset:2px}small,.sub{color:var(--muted)}.root{text-align:center;margin:1rem auto 0;padding:.8rem 1.5rem;background:var(--green);color:white;width:fit-content;border-radius:.3rem;font-family:var(--serif);font-size:1.25rem}.tree{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem;padding-top:1.4rem;position:relative}.tree:before{content:"";position:absolute;top:0;bottom:0;left:50%;height:.75rem;border-left:1px solid #86a28e}.branch{position:relative;border-top:4px solid var(--accent);background:#fff;padding:.75rem .9rem;border-radius:.3rem;box-shadow:0 1px 3px #18362616}.branch:before{content:"";position:absolute;top:-.9rem;height:.65rem;border-left:1px solid #86a28e;left:50%}.branch:after{content:"";position:absolute;top:-.9rem;left:-.5rem;right:-.5rem;border-top:1px solid #86a28e}.branch:first-child:after{left:50%}.branch:last-child:after{right:50%}.branch h3{margin:.2rem 0 .1rem}.branch>p{font-size:.85rem}.branch details{margin:.55rem 0;border-left:2px solid var(--line);padding-left:.65rem}.branch details p{font-size:.92rem}.links a{font: .84rem/1.75 Consolas,monospace}.box{background:white;border:1px solid var(--line);padding:1rem 1.2rem;border-radius:.4rem}.twocol{display:grid;grid-template-columns:1fr 1fr;gap:1rem}.box h3{margin:.15rem 0}.edges{border-left:2px solid #96b4a2;padding-left:.8rem}.edges div{position:relative;padding:.1rem 0 .5rem}.edges div:before{content:"";position:absolute;left:-.8rem;top:.85rem;width:.6rem;border-top:1px solid #96b4a2}.edges dt{font-weight:650}.edges dd{margin:0}.edges em{font-style:normal;color:#475d53;font-size:.87em}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:.94rem}th,td{text-align:left;padding:.55rem .65rem;border-bottom:1px solid var(--line);vertical-align:top}th{background:#e8eee5}td:first-child{font-weight:640;min-width:7rem}blockquote{border-left:3px solid var(--green);padding-left:1rem;margin:1rem 0;font:1.2rem/1.5 var(--serif)}.family{background:#fff;border:1px solid var(--line);border-radius:.3rem;padding:0 .8rem;margin:.4rem 0}.entry{border-top:1px solid var(--line);padding:.15rem .45rem}.entry p{margin:.25rem 0}.entry summary{font-weight:500}.entry:target{background:#fff4d8}input{width:min(100%,27rem)}footer{margin-bottom:2rem;border-top:1px solid var(--line);padding:1rem 0}[hidden]{display:none!important}
@media(max-width:850px){.tree{grid-template-columns:1fr 1fr}.branch:after,.branch:before,.tree:before{display:none}}
@media(max-width:560px){.tree,.twocol{grid-template-columns:1fr}.tree{gap:.65rem;padding:.8rem 0 .2rem .65rem;border-left:2px solid var(--line)}header{padding-top:1.4rem}.box{padding:.8rem}th,td{padding:.4rem}td:first-child{min-width:4rem}nav{gap:.45rem .8rem}}
"""
JS = """
const query=document.querySelector('#find'), families=[...document.querySelectorAll('.family')], count=document.querySelector('#matches');
function filter(){
 const term=query.value.trim().toLowerCase();let n=0;
 for(const family of families){let hits=0;
  for(const entry of family.querySelectorAll('.entry')){entry.hidden=!!term&&!entry.dataset.search.includes(term);if(!entry.hidden)hits++;}
  family.hidden=!hits;if(term)family.open=hits>0;n+=hits;
 }
 count.textContent=term?'匹配 '+n+' 项':'共 '+n+' 个项目代码';
}
function jump(){const target=document.getElementById(location.hash.slice(1));if(!target)return;
 if(target.matches('.entry,.family')){query.value='';filter();for(let e=target;e;e=e.parentElement){if(e.tagName==='DETAILS')e.open=true;} target.scrollIntoView();}
}
query.addEventListener('input',filter);window.addEventListener('hashchange',jump);
document.querySelector('#all').onclick=()=>{const nodes=[...document.querySelectorAll('.branch details')];const open=nodes.some(n=>!n.open);nodes.forEach(n=>n.open=open);};
filter();jump();
"""


def links(keys: str) -> str:
    """Render code/family fragment links supported by local files and HTTP."""
    return '<div class="links">'+''.join(f'<a href="#{k}">{k}</a>' for k in keys.split())+'</div>'


def table(headers: list[str], rows: list) -> str:
    """Build a header-associated table. Row cells may contain our own trusted fragments."""
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th scope="col">{h}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{v}</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'


def main() -> None:
    """Combine chapter-level explanations, screenshot reading and all current codes."""
    catalog=json.loads((ROOT/'halliday/data/systems.json').read_text('utf8'))
    branches=[]
    for (name,tag,ref,nodes),color in zip(BRANCHES,["#38695b","#825473","#9c672d","#536991"]):
        leaves=''.join(f'<details><summary>{label}</summary><p>{body}</p>{links(keys)}</details>' for label,body,keys in nodes)
        branches.append(f'<article class="branch" style="--accent:{color}"><h3>{name}</h3><p>{tag}<br><small>{ref}</small></p>{leaves}</article>')
    groups=defaultdict(list)
    for code,rec in catalog.items():
        body=''.join(f'<p><b>{name}</b>　{escape(rec[k])}</p>' for k,name in
                     [('path','代码本路径'),('definition','定义'),('diagnostic','怎样判定'),('constraint','进入条件或并标说明'),('example','例子'),('confusion','辨析'),('reference','原书定位')])
        keywords=escape((code+' '+rec['zh']+' '+rec['en']+' '+rec['path']).lower(),quote=True)
        groups[code.split('-')[0]].append(f'<details class="entry" id="{code}" data-search="{keywords}"><summary>{code}　{escape(rec["zh"])} · {escape(rec["en"])}</summary>{body}</details>')
    directory=''.join(f'<details class="family" id="{f}"><summary>{f}　{name} · {len(groups[f])} 项</summary>{"".join(groups[f])}</details>' for f,name in FAMILIES.items())
    modules=table(["工作台模块","关系性质","怎样读"],[(label+links(keys),kind,body) for label,keys,kind,body in MODULES])
    old=table(["截图旧行名","截图中的部分内容","解释"],ROWS)
    example=table(["词或词组","经验与作格","人际分析"],[
        ("we","动作者 Actor；以外部施事 Agent 的身份促成毁坏。","Subject，和限定成分 should 共同构成 Mood。"),
        ("should","承载情态的限定操作词；经验过程的词汇核心在 destroy。","Finite；在规范性读法下表示义务，程序还给出中值候选。"),
        ("destroy","物质过程；作格上可读为有效过程，其施事显现于施动式。","Predicator，属于 Residue。"),
        ("our souls","物质过程中的目标 Goal；作格模型中的中介 Medium，毁坏体现于它。","Complement，属于 Residue。"),
        ("which are hot","关系归属小句；which 为 Carrier，hot 为 Attribute。","回到这个小句另判 Subject 和 Finite。其在较大名词组中的地位须结合完整原文确定。"),
    ])
    exp_net=network([
        ("过程类型","选择后再细分","物质／心理／关系／行为／言语／存在"),
        ("物质过程","约束参与者角色","动作者，可有目标、范围等"),
        ("关系过程","两轴同时选择","内涵／环境／领属 × 归属／识别"),
        ("同一经验构型","另作作格分析","中介；有效构型另涉及外部施事"),
    ])
    mood_net=network([
        ("交换角色 × 交换内容","交叉选择","陈述／提问／提供／命令"),
        ("言语功能","典型语法实现","陈述常取陈述式；命令常取祈使式"),
        ("典型限定小句","结构组成","Mood〔Subject + Finite〕＋ Residue"),
        ("情态评估","不同维度同时描述","类型（如义务）＋ 量值（如中值）"),
    ])
    html=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>韩礼德功能语法 · 体系思维导图</title><style>{CSS}</style></head><body>
<header><h1>韩礼德功能语法 · 体系思维导图</h1><p>从“语言提供哪些意义选择”出发，追踪选择怎样成为一段具体的措辞。点开分支查看分析问题，点代码查看项目定义与原书位置。</p><nav aria-label="页内导航"><a href="#map">总图</a><a href="#relations">子系统关系</a><a href="#numbers">截图行号</a><a href="#example">逐词对读</a><a href="#codes">代码索引</a></nav></header><main>
<section id="map"><h2>从语言潜势到实际语篇</h2><button type="button" id="all">展开／收起全部图中分支</button><div class="root">语言是社会符号系统</div><div class="tree">{''.join(branches)}</div></section>
<section id="relations"><h2>哪些关系可以从上往下读？</h2><div class="twocol">
<article class="box"><h3>经验与作格</h3>{exp_net}<p><b>进入条件</b>　先判断为物质过程，才能细分创造／转化，并据相应构型查找动作者、目标等；心理过程则改查感知者与现象。环境成分另行识别。</p><p><b>同时选择</b>　关系过程可同时选内涵／环境／领属，以及归属／识别。例如 <i>the souls are hot</i> 可同时是内涵型与归属型。</p><p><b>平行分析</b>　及物性问“谁参与什么过程”，作格问“过程在哪里实现，有无外部施事”。<i>The gate opened</i> 和 <i>Anna opened the gate</i> 中，gate 都是中介；第二句另有施事 Anna。</p>{links('F-001 F-003 F-022 F-025 G-001 I-001 I-002 I-006')}</article>
<article class="box"><h3>交换、语气与评价</h3>{mood_net}<p><b>典型实现</b>　给予信息通常是陈述，英语常用陈述式实现。索取服务也可以用疑问句，如 <i>Could you open the gate?</i>。言语功能与语气类型分别判定。</p><p><b>组成</b>　在典型英语限定小句中，Mood 由 Subject 和 Finite 构成，Residue 可含 Predicator、Complement 和 Adjunct；某些形式可融合，省略时也可不显现。</p><p><b>条件与并标</b>　命题常涉及概率或通常性，提议常涉及义务或意愿。选定情态后还可判断高／中／低。项目的态度、对象、转变是扩展分析；其理论参照还包括 Martin 与 White 的评价理论。</p>{links('D-003 D-011 D-012 D-013 D-014 D-022 E-003 E-006')}</article></div><h3>八个工作台模块</h3>{modules}</section>
<section id="numbers"><h2>截图里的“语气与评价 1”指什么？</h2><div class="box"><p><b>在这张截图中，第一排显示“直陈：陈述式”，对应 D-022。</b> 旧版先将同一模块内的标注按起始词排序，同一起点优先放较宽的色带，再放入第一条容得下的横行。标号只在该次布局中有效。</p><p><b>三种编号有不同用途。</b> “语气与评价 1”定位显示行；c1、cx1 指本次分析中的小句和复合体；D-022 指项目代码本中的语气类型。原书章节另标为 §4.4。</p></div>{old}</section>
<section id="example"><h2>用截图中的小句对读</h2><blockquote lang="en">Under no circumstances should we destroy our souls which are hot, or we would …</blockquote><p>省略号表示截图右侧还有文字。以下解读只使用可见部分。前置否定环境引发 <i>should we</i> 倒装；它仍可实现陈述，并以情态表达强烈规约。</p>{example}<p><b>一处需要复核的候选</b>　截图把 <i>Under no circumstances</i> 标为“位置：地点”。这里通常相当于“在任何情况下都绝不”，应优先核对否定范围及条件义。介词 <i>under</i> 的空间用法不能单独确立地点标签。</p></section>
<section id="codes"><h2>项目代码索引</h2><label for="find">按代码、名称或系统路径查找</label><br><input id="find" type="search" placeholder="例如 D-022、施事或 Finite">　<span id="matches" role="status"></span>{directory}</section></main>
<footer><p>理论依据为 Halliday 与 Matthiessen《Halliday’s Introduction to Functional Grammar》第四版（2014）。章、节号采用原书；A–R、JT 与数字是项目代码。导图是按分析问题重组的阅读路线。</p><p><a href="https://doi.org/10.4324/9780203431269">IFG 第四版</a>　<a href="https://doi.org/10.1057/9780230511910">Martin 与 White（2005）评价理论</a></p></footer>
<script>{JS}</script></body></html>'''
    (ROOT/'workbench/framework.html').write_text(html,encoding='utf8',newline='\n')


if __name__=='__main__':
    main()
