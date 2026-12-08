/* Stable reading axes for the horizontal score. Codes are project catalogue keys.
   A lane may wrap within one axis; it never mixes unrelated systems in functional view. */
"use strict";
const readingFamilies={
  A:"理论维度", B:"语境与语域", C:"语篇组织", D:"交换与语气", E:"情态与评注",
  F:"及物性", G:"参与者", H:"环境成分", I:"作格", J:"词组结构", JT:"时态组合",
  K:"小句复合", L:"投射", M:"词组复合", N:"连接衔接", O:"照应与省略替代", P:"词汇衔接", Q:"跨层实现", R:"语调"
};
// Inclusive ends are ordered by catalogue number within each family, not by priority.
const readingAxes={
 D:[[2,"交换内容"],[6,"言语功能"],[10,"回应功能"],[11,"Mood 与 Residue"],[13,"Mood 内部成分"],
    [14,"Mood 与 Residue"],[16,"Residue 内部成分"],[20,"附加语功能"],[21,"呼语"],
    [26,"语气类型"],[27,"自由或依赖"],[28,"限定性"],[29,"极性"],[30,"主语人称"],
    [31,"结构省略"],[33,"主语实现"],[34,"语调证据"]],
 E:[[4,"情态类型"],[7,"情态量值"],[9,"否定范围"],[10,"能力或潜能"],[17,"语气附加语意义"],
    [30,"命题评注"],[33,"行为评注"],[43,"言语功能评注"]],
 F:[[6,"过程类型"],[7,"物质 · 影响范围"],[9,"物质 · 创造或转化"],[12,"物质 · 转化结果"],
    [16,"心理 · 感知类型"],[18,"心理 · 方向"],[21,"心理 · 现象"],[24,"关系 · 类型"],
    [26,"关系 · 归属或识别"],[27,"内涵归属 · 属性类别"],[28,"内涵归属 · 阶段"],[30,"识别型 · 识别方向"],
    [31,"内涵关系 · 赋予"],[32,"行为过程细分"],[34,"言语过程细分"],[35,"存在式"],
    [50,"物质转化 · 详述型结果"],[52,"物质转化 · 延伸型结果"],[54,"物质转化 · 增强型结果"],[60,"关系 · 类型与模式组合"]],
 G:[[26,"过程中的参与者"]], H:[[22,"环境意义类别"],[23,"位置细分"]],
 I:[[4,"中介、施事等角色"],[6,"过程的施事性"],[8,"有效过程的语态"],[9,"施事显隐"],[10,"环境受动"],[11,"二阶施事"],[12,"两种分析的对应"]],
 C:[[2,"主位与述位"],[3,"经验主位"],[5,"主位构成"],[11,"主位中的功能成分"],[20,"主位选择与突出"],
    [23,"信息单位与已知／新"],[25,"信息焦点"],[26,"主位与信息的对应"],[31,"主位的语篇运用"]]
};
function readingAxis(item,catalogue){
  const track=item.track,code=item.code||"",family=code.split("-")[0],n=Number(code.split("-")[1]);
  if(track==="复合体"||track==="小句")return "级阶单位";
  if(track==="词组")return groupNames[item.raw?.kind]||"词组或短语";
  if(!readingFamilies[family])return track;
  const entry=catalogue[code],observed=item.raw?.system_path;
  const path=entry?.other_paths?.includes(observed)?observed:entry?.path;
  const axis=readingAxes[family]?.find(([end])=>n<=end)?.[1]||path?.split(">").join(" › ")||"其他记录";
  return readingFamilies[family]+" · "+axis;
}
