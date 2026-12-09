"""Table reading aids. Examples and Chinese explanations are editorial, keyed by edition."""
from __future__ import annotations

FAMILIES = dict(A="理论维度与级阶", B="情境与语域", C="主位与信息", D="交换与语气", E="情态与评注",
                F="过程类型", G="参与者角色", H="环境成分", I="作格与语态", J="词组与短语", JT="时态组合",
                K="小句复合与扩展", L="投射", M="词组复合", N="语篇连接", O="照应、省略与替代",
                P="词汇衔接", Q="语法隐喻与实现", R="语调与人际意义")

# Each row pairs a source distinction with a practical question and an authored illustration.
TABLES = {
"t1-4":[["级阶","哪个单位由哪些更小单位构成？","three small keys 是一个名词组，内部有三个词。"],["层次","一种意义通过什么措辞实现？","请求归还钥匙可以用 Could you return the keys? 实现。"]],
"t2-7":[["经验","辨认过程及参与者","The gate was painted by Mia 中，Mia 是动作者，the gate 是目标。"],["人际","辨认对命题承担有效性责任的成分","the gate 是主语，was 是限定成分。"],["语篇","找出消息出发点","同一句以 The gate 为主位。"]],
"t3-2":[["陈述式","看主语是否也是主位","The lights went out. 从 the lights 出发。"],["是非问","检查操作词和主语的位置","Did the lights go out? 先出现 did。"],["特指问","找承载待填信息的 WH 成分","Which light went out? 以 which light 发问。"]],
"t4-1":[["给予信息","陈述","The gate is open."],["索取信息","提问","Is the gate open?"],["给予物品或服务","提供","Shall I open the gate for you?"],["索取物品或服务","命令或请求","Please open the gate."]],
"t4-10":[["限定操作词","结合主语、时态和极性找限定成分","Lea may leave. 中 may 兼有语气结构和情态意义。"],["语气附加语","找可能性、通常性等评估的实现","Lea probably left. 中 probably 评估离开的概率。"],["评注附加语","确定被评注的命题或言语行为","Frankly, I prefer the first plan. 中 frankly 限定当前发言。"]],
"t4-14":[["精确性 · E-042","发言者以什么标准使用当前措辞？","Strictly speaking, this is a loan. 说话者限定 loan 的用词标准。"],["试探性 · E-043","发言者把哪项说法留作暂定？","Tentatively, I call this a pause. 暂定的是命名。"],["坦诚 · E-039","发言者如何向听者呈现这次告知？","Frankly, I expected a delay. 坦率针对告知这件事。"]],
"t5-12":[["内涵关系","性质归属／身份识别","The room is quiet. ／ The winner is Kim."],["环境关系","用时空等关系归属或识别","The meeting is on Friday. ／ Tomorrow is the deadline."],["领属关系","用拥有关系归属或识别","Lee has a bicycle. ／ The bicycle is Lee’s."]],
"t6-15":[["现在","相对说话时点定位","It works."],["现在中的过去","从现在回看先前事件","It has worked."],["将来中的过去","从将来参照点回看","It will have worked."]],
"t7-17":[["言辞 · 并列","直接呈现所说措辞","Mia said, ‘It is late.’"],["言辞 · 主从","转述言说内容","Mia said it was late."],["思想 · 并列","直接呈现思想","‘It is late,’ Mia thought."],["思想 · 主从","报告思想内容","Mia thought it was late."]],
"t8-1":[["组级并列","两个同级单位共同填一个小句功能位置","Mia and her sister arrived. 两个名词组共同充当主语。"],["组级主从","后一个过程依赖前一动词组","She began to sing. 此处 began 标示 sing 的起始阶段。"]],
"t9-6":[["详述","后文如何重述或举例？","The line is dormant. In other words, no trains run."],["延伸","后文追加哪一项？","The road was steep. Moreover, it was icy."],["增强","后文与前文有哪种环境关系？","The bridge closed. Consequently, we took a detour."]],
"t10-8":[["主观隐式","寻找承担概率评估的操作词","She may arrive today."],["客观隐式","寻找概率附加语","She will probably arrive today."],["主观显式","定位说话者承担判断责任的小句","I think she has arrived."],["客观显式","定位独立表达概率的小句","It is likely that she has arrived."]],
"t10-9":[["概率","同一命题在可能与确定之间分级","possibly → probably → certainly"],["通常性","比较不同场合出现的频度","sometimes → usually → always"],["义务","比较对行动的许可、期待和强制","allowed → supposed → required"],["意愿","比较行动者的愿意程度","willing → keen → determined"]]}
MAP_SOURCES = {
"overview":"t1-4 t2-7","speech":"t4-1 t4-2 f4-1 f4-3 f4-10 f4-12 f4-13","mood":"f4-24 f4-13 f4-25 f4-26 t4-10",
"modality":"f4-23 f10-5 f10-7 t10-8 t10-9","comment":"f4-26 t4-10 t4-14","process":"f5-4 f5-46 t5-12",
"agency":"f5-41 f5-42 f5-46","theme":"f3-12 t3-2","groups":"f6-1 f6-19 t6-13 t6-15 t8-1","complex":"f7-3 f7-19 t7-17 t7-12",
"cohesion":"f9-2 f9-3 t9-5 t9-6 t9-8 t9-14 t9-17","metaphor":"f10-2 f10-5 f10-7 t10-8 t10-9","appraisal":"t10-6"}
MAP_SOURCES.update(moodadj="f4-25 t4-11 t4-12 t4-13",material="f5-10 t5-5",mental="f5-16",relation="f5-17 f5-22 t5-12",determination="f6-2 t6-3",projection="f7-19 t7-17 t7-18",vgcomplex="f8-15 t8-1 t8-6 f8-11")
R_TESTS="定位调核并听取音高从核部向低处移动。|从调核听辨向较高音区的移动。|比较核后低平延续与小幅上扬。|在同一轮廓中依次记录下降和回升。|沿同一调核记录先升后降的转折。|定位前后两个突显音节，分别记录降与低平或低升。|定位前后两个突显音节，分别记录升降与低平或低升。|将陈述式与核部的无标记调型对读。|结合转折处和前后话轮，判断哪项断言附带保留。|定位重申同一断言的语段并听取调核。|核对陈述措辞怎样借语调向听者试探确认。|结合前一发言定位遭到抗议的内容，比较调型。|先定位待填的 WH 项，再记录其所在调群。|将试探的信息请求与同一问句的无标记读法对照。|定位重现前文的 WH 项并记录突显。|用录音对照是非问的未标记调型。|从话轮中辨认催促立即回答的位置并听核部变化。|固定祈使措辞，比较调型怎样体现命令。|观察邀请接受的行动并听取祈使措辞的调型。|定位请求中被突显的极性并结合核重音判断。|结合请求的重复、话轮与核部音高解释恳求读法。".split("|")
# Explain the specific spans in these catalogue examples; all explanations are editorial.
EXAMPLE_NOTES = {
"F-029":"问句已给出红灯这个信号，回答确定其所指的指令。Token 同时是 Identified。",
"F-030":"问句已给出停机指令，回答确定承载它的信号。同一句 The red light means stop 在这个话轮里编码；Value 同时是 Identified。",
"J-005":"all 限定全体，a 表示部分且非选择；this 与 the 同属特指的指示性陈示路径，this 标示选择，the 标示非选择。",
"C-001":"Well 接续话轮，perhaps 表示人际立场，this gas 是第一个经验成分。三者合起来构成多重主位，will expand 在述位中展开消息。",
"C-003":"In the tube 给过程定位，并占据消息开头。这个环境既有经验功能，又在同一小句中充当话题主位。",
"D-013":"expanded 一个词同时实现过去时的限定功能和 expand 的述谓功能。改写为 did expand 即可把两个功能位置显现出来。",
"D-022":"You 在 can 前面，给出典型陈述式的主语—限定次序。它在具体会话中表达断言、许可或挑战，可结合上下文另行解释。",
"E-001":"may 表示说话者对判断成立可能性的估计；评估范围是 the result be wrong 这一内容。",
"E-003":"must 把穿护目镜呈现为对受话者的要求。行动承担者是 you，量值可用 is required to 改述。",
"E-042":"Strictly speaking 限定的是把对象称为 an approximation 的这次表述。比较 The instrument measured the gap accurately：accurately 在后句说明测量过程的执行方式。",
"E-043":"Tentatively 把 call this a threshold 这一命名交给对方讨论，命名仍可修订。比较 She stepped tentatively onto the ice：后句描写迈步的方式。",
"F-001":"heated 把加热构建为作用于水的物质过程，the teacher 是动作者，the water 是受影响的目标。",
"I-001":"在 The gas expanded 里，气体是膨胀赖以发生的中介。改为 The heat expanded the gas 时，gas 仍是中介，heat 另承担施事。",
"K-003":"两个小句各自组织主语和过程。并列地位可记作 1、2，然后再判定 and 在该语境连接的是添加、时间后续还是其他意义。",
"O-002":"第二句的 It 沿前文指向 a sample。记录两个跨度，才能把代词形式落实为一条可核查的语篇衔接关系。",
"Q-023":"第一种措辞以动词 evaporated 表达过程；后一种把过程重组为名词 evaporation，使整项事件可以充当另一小句的参与者。",
"R-001":"ROSE 标出示意的调核位置，降调是该例声明的读法。分析实际录音时，应独立确认这一音节及其后段的音高走向。"}
