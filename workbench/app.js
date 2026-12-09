"use strict";
// The diagram is a projection of the engine JSON. All offsets are Unicode code points.
const $=id=>document.getElementById(id);
const layers=[
  ["rank","级阶与结构",["A"]],["group","词与词组",["J","JT","M"]],
  ["experience","经验与作格",["F","G","H","I"]],["exchange","语气与评价",["D","E"]],
  ["theme","主位与信息",["C"]],["logic","复合与投射",["K","L"]],
  ["cohesion","语篇衔接",["N","O","P"]],["semantics","语义、语境与韵律",["B","Q","R"]]
];
const familyLayer=new Map(layers.flatMap(([id,,fs])=>fs.map(f=>[f,id])));
const layerNames=Object.fromEntries(layers.map(([id,name])=>[id,name]));
const colors={研读:["#fbecd6","#805323"],复合体:["#e4eaf7","#435986"],小句:["#e7eaf5","#4c567c"],词组:["#e8ecf1","#4f6178"],exchange:["#f0e7f3","#704f79"],theme:["#f4edd9","#786027"],logic:["#e6eaf7","#475c89"],cohesion:["#e9ecd9","#546834"]};
const statuses={candidate:"候选",inferred:"规则推断",observed:"观察记录",undetermined:"未定"};
// Only translate grammatical choices. An unrestricted value may contain a quotation or a token.
const selections={
  positive:"肯定",negative:"否定",free:"自由",bound:"依赖",finite:"限定",nonfinite:"非限定",
  active:"主动",passive:"被动",neutral:"中性",mutative:"变化型",phased:"阶段化",
  quality:"质量型属性",entity:"实体型属性",assigned:"外部赋予",unassigned:"无外部赋予",
  overt_agent:"有显性施事",no_overt_agent:"无显性施事",written_do:"书面助动词 do 对比线索",
  first:"第一人称",second:"第二人称",third:"第三人称",singular:"单数",plural:"复数",
  unspecified:"未指定",absolute:"绝对",relative:"相对",rest:"静止",motion:"运动",
  near:"近",remote:"远",towards:"向",away:"离",undetermined:"待定",
  transitive:"及物",intransitive:"不及物",speaker:"说话者","speaker-plus":"含说话者复数",
  addressee:"受话者","non-interactant":"非互动者",selective:"有选择性","non-selective":"无选择性",
  partial:"部分",total:"全体","non-specific":"非特指","specific.demonstrative.determinative":"特指指示",
  locution:"言辞",idea:"思想",subjective:"主观",objective:"客观",implicit:"隐式",explicit:"显式",
  decline:"拒绝提供",accept:"接受提供",refuse:"拒绝执行",undertake:"承诺执行",contradict:"反驳",acknowledge:"承认",
  answer:"回答",disclaim:"无法提供所需回答",perfective:"完整体",imperfective:"非完整体",
  to:"带 to 不定式",zero:"零不定式",lexical_ellipsis:"词汇省略"
};
const choiceCodes=new Set(["D-007","D-008","D-009","D-010","D-027","D-028","D-029","D-030",
  "F-007","F-027","F-028","F-031","I-009","J-024","J-025","J-026","J-033","J-034","J-035","J-036"]);
const facetNames={reference:"定位",motion:"动静",direction:"方向",distance:"远近",person:"人称",number:"数",
  extent:"范围",entry:"入口",selectivity:"选择性",orientation:"取向",manifestation:"显隐"};
function selectionLabel(a){
  if(a.facets)return Object.entries(a.facets).map(([k,v])=>(facetNames[k]??k)+"·"+(selections[v]??v)).join("，");
  if(a.status==="undetermined"&&a.value==null)return "待定";
  if(typeof a.value==="number")return a.zh+" "+Number(a.value.toFixed(3));
  return choiceCodes.has(a.code)&&Object.hasOwn(selections,a.value)?selections[a.value]:a.zh;
}
const groupNames={nominal_group:"名词组",prepositional_phrase:"介词短语",preposition_group:"介词组",verbal_group_core:"动词组核心",verbal_group_complex:"动词组复合体",conjunction_group:"连词组",adverbial_group:"副词组"};
const extraKeys=new Set(["token_rules","process_lexicon","appraisal_lexicon","appraisal_window","appraisal_review","lexical_relations","register","prosody","review","source_sha256"]);
groupNames.single_verbal_group="动词组";
const size=36;
let setup, result, cps=[], activeLayers=new Set(), index, pageIndex=0, visibleItems=[],downloadURL,editVersion=0;
function elem(tag,txt){const x=document.createElement(tag);if(txt!=null)x.textContent=txt;return x;}
function button(txt,fn,cls){const b=elem("button",txt);b.type="button";b.onclick=fn;if(cls)b.className=cls;return b;}
function opt(value,label){const o=elem("option",label);o.value=value;return o;}
function surface(spans){
  // Render consecutive members with their original whitespace. An ellipsis marks an actual omission.
  let previous=null,out="";
  for(const [a,b] of spans){
    if(previous!==null){const gap=a>=previous?cps.slice(previous,a).join(""):null;out+=gap!==null&&!gap.trim()?gap:" … ";}
    out+=cps.slice(a,b).join("");previous=b;
  }
  return out;
}
function error(msg){$("error").textContent=msg;$("error").hidden=!msg;}
function showRaw(parent,obj){const d=elem("details");d.append(elem("summary","原始记录"),elem("pre",JSON.stringify(obj,null,2)));parent.append(d);}
function codeFamily(code){return code?.split("-")[0];}
function spans(row){return row.segments?.length?row.segments:[[row.start,row.end]];}
function putMap(map,k,value){if(!map.has(k))map.set(k,[]);map.get(k).push(value);}
function endpoint(r,key){
  if(r[key+"_words"]?.length){
    const starts=new Set(r[key+"_words"]);
    return (index.units.get(r[key])?.tokens??[]).filter(t=>starts.has(t.start)).map(t=>[t.start,t.end]);
  }
  // Some thematic relations identify a clause but carry no more precise lexical anchor.
  return r[key+"_span"]?[r[key+"_span"]]:(index.units.get(r[key])?.segments??[]);
}
function hit(a,b){return a[0]<b[1]&&b[0]<a[1];}
function isCore(a){
  return /^(F-00[1-6]|[GH]-\d+|I-00[12]|C-00[123679]|D-0(12|13|19|21|22|23|24|25|26|27|28|29)|E-\d+|J-010|J-024)$/.test(a.code)
    || Boolean(a.reviewer||a.origin==="user_rule")
    || result.configuration.token_rules.some(r=>r.code===a.code&&r.evidence===a.evidence)
    || result.configuration.review.some(r=>r.code===a.code&&r.evidence===a.evidence);
}
function addLesson(items,s){
  if(!$("reading").checked||result.text!==setup.lesson.text)return;
  for(const n of setup.lesson.notes){
    const i=result.text.indexOf(n.quote);
    if(i<0)continue;
    const start=Array.from(result.text.slice(0,i)).length, range=[start,start+Array.from(n.quote).length];
    if(hit(range,[s.start,s.end]))items.push({track:"研读",label:n.label,ranges:[range],evidence:n.note,status:"本例的语境解读",raw:n});
  }
}
function makeIndex(){
  const units=new Map(result.units.map(u=>[u.id,u])), relations=new Map(),complexes=new Map(),figures=new Map();
  for(const r of result.relations){for(const id of new Set([r.source,r.target,...(r.quoted_clause_ids??[])]))putMap(relations,id,r);}
  for(const cx of result.clause_complexes??[]){for(const id of cx.unit_ids)putMap(complexes,id,cx);}
  for(const f of result.realization_network?.figures??[])figures.set(f.clause,f);
  const opinions=new Map(), changes=new Map(), byID=new Map();
  const appraisalResources=new Map();
  for(const r of result.appraisal?.resources??[])putMap(appraisalResources,r.sentence,r);
  for(const r of result.appraisal?.reviews??[])for(const sid of r.sentences)putMap(appraisalResources,sid,r);
  for(const m of result.appraisal?.mentions??[]){byID.set(m.id,m);putMap(opinions,m.sentence,m);}
  for(const change of [...(result.appraisal?.changes??[]),...(result.appraisal?.contrasts??[])]){
    const old=byID.get(change.from), current=byID.get(change.to);
    for(const sid of new Set([old.sentence,current.sentence]))putMap(changes,sid,{change,old,current});
  }
  return {units,relations,complexes,figures,opinions,changes,appraisalResources};
}
function gather(s){
  const items=[],tokens=new Map(),relations=new Set(),complexes=new Set(),all=$("density").value==="all";
  const add=(track,label,ranges,raw,more={})=>items.push({track,label,ranges,raw,status:statuses[raw.status]??"结构记录",...more});
  addLesson(items,s);
  const signs={positive:"正向",negative:"负向"},kind={attitude:"态度",appreciation:"鉴赏",judgement:"判断",affect:"情感"};
  const modes={asserted:"陈述",question:"疑问",conditional_or_modal:"条件或情态",negated_attribution:"转述立场被否定",multiple_negation:"多重否定"};
  for(const m of index.opinions.get(s.id)??[]){
    const parts=[m.span,...m.negators].sort((a,b)=>a[0]-b[0]);
    const subtype=setup.appraisal_network?.[m.feature]?.zh;
    const label=[signs[m.polarity],kind[m.type],subtype!==kind[m.type]?subtype:null].filter(Boolean).join(" · ");
    const targets=m.targets??(m.target?[m.target]:[]);
    const target=targets.map(t=>t.text).join("、")||m.target_clause||"未定", source=m.holder.text;
    const note="评价对象 "+target+"；观点来源 "+source+"；词典方向 "+signs[m.base_polarity]+
      (m.negators.length?"；否定形式 "+surface(m.negators)+"（方向按否定读法估计）":"")+"；表述环境 "+(modes[m.commitment]??m.commitment);
    add("态度评价",label,parts,m,{evidence:note});
    for(const t of targets)add("评价对象",t.text+" ← "+m.expression,[t.span],m,{evidence:note});
  }
  for(const r of index.appraisalResources.get(s.id)??[]){
    const name=setup.appraisal_network[r.feature].zh;
    const label=name+(r.direction==="up"?" · 上调":r.direction==="down"?" · 下调":"");
    const fields=[r.evidence,r.scope_clause&&"关联小句 "+r.scope_clause,r.source&&"来源 "+r.source.text,r.target&&"修饰对象 "+r.target.text];
    const reviewed=r.origin==="human_review";
    add(({engagement:"介入",graduation:"级差",attitude:"态度评价"})[r.system],label+(reviewed?" · 人工":""),
      [r.span],r,{evidence:fields.filter(Boolean).join("　")});
  }
  for(const {change,old,current} of index.changes.get(s.id)??[]){
    const parts=[old,current].filter(m=>m.sentence===s.id).map(m=>m.span);
    const names={holder_revision:"评价者修正看法",state_change:"对象状态变化",coexisting:"维度并存",temporal_contrast:"前后方向对照"};
    add(change.relation_type==="coexisting"?"评价反差":"评价转变",(names[change.relation_type]??"评价转变")+" · "+signs[old.polarity]+" → "+signs[current.polarity],parts,change,
      {evidence:old.expression+" ("+old.sentence+") → "+current.expression+" ("+current.sentence+")；目标 "+change.target+"；线索 "+change.cue,
       link:{source:old.clause,target:current.clause,source_span:old.span,target_span:current.span}});
  }
  for(const a of result.annotations){
    const track=familyLayer.get(codeFamily(a.code));
    const localized=a.start>0||a.end<result.end||a.origin==="supplied_annotation"||track==="semantics"&&a.code.startsWith("R-");
    if(localized&&activeLayers.has(track)&&hit([a.start,a.end],[s.start,s.end])&&(all||isCore(a)||a.status==="observed")){
      add(track,selectionLabel(a),spans(a),a,{code:a.code,evidence:a.evidence});
    }
  }
  for(const id of s.clause_ids){
    const u=index.units.get(id);if(!u)continue;
    for(const t of u.tokens)tokens.set(t.start,t);
    const classification=u.infinitive_analysis;
    const embedded=["embedded","embedding_candidate"].includes(u.rank_status);
    const unitName=embedded?"嵌入小句":classification?.rank==="purpose"?"目的依赖小句":
      classification?.rank==="projection"?"被投射小句":u.rank_status==="rank_undetermined"?"不定式 · 级阶待定":"小句";
    if(activeLayers.has("rank")&&!["group_complex_member","conjunctive_expression"].includes(u.rank_status))
      add(u.rank_status==="rank_undetermined"?"级阶待定":"小句",id+" · "+unitName,spans(u),
        {id,segments:u.segments,rank_status:u.rank_status,parent_clause_id:u.parent_clause_id,classification},
        {status:"级阶候选",evidence:classification?.evidence??"直接归属的文本片段按原文位置排列。"});
    if(activeLayers.has("group"))for(const g of u.groups){
      const starts=new Set(g.word_starts);
      const parts=u.tokens.filter(t=>starts.has(t.start)).map(t=>[t.start,t.end]);
      add("词组",groupNames[g.kind]??g.kind,parts,g,{code:g.code,evidence:g.evidence});
    }
    for(const a of u.annotations){
      const track=familyLayer.get(codeFamily(a.code));
      if(activeLayers.has(track)&&(all||isCore(a))){
        const clauseChoice=["D-027","D-028","D-029"].includes(a.code);
        add(track,(clauseChoice?id+" · ":"")+selectionLabel(a),clauseChoice?spans(u):spans(a),a,
          {code:a.code,evidence:a.evidence,evidenceRanges:spans(a),owner:id});
      }
    }
    for(const r of index.relations.get(id)??[])relations.add(r);
    for(const cx of index.complexes.get(id)??[])complexes.add(cx);
    const f=index.figures.get(id);
    if(f&&activeLayers.has("semantics")&&all)add("semantics","语义配置 "+id,f.segments,f,{code:f.code});
  }
  for(const cx of complexes)if(activeLayers.has("logic")||activeLayers.has("rank")){
    const parts=cx.unit_ids.flatMap(id=>index.units.get(id)?.segments??[]).sort((a,b)=>a[0]-b[0]);
    add("复合体",cx.id+" · "+cx.unit_ids.join(" + "),parts,cx,{code:cx.code,evidence:"复合体成员按同一记录编号关联。"});
  }
  for(const r of relations){
    const codes=[r.code,...Object.values(r.axis_codes??{})];
    const matched=codes.find(c=>activeLayers.has(familyLayer.get(codeFamily(c))));if(!matched)continue;
    const projecting=r.family==="projection",track=projecting?"投射关系":familyLayer.get(codeFamily(matched));
    const label=setup.catalogue[matched]?.zh??r.zh;
    for(const [key,name] of [["source",projecting?"投射端":"源"],["target",projecting?"被投射内容":"目标"]]){
      const parts=endpoint(r,key);if(!parts.some(part=>hit(part,[s.start,s.end])))continue;
      const scope=r[key+"_span"]?"":"（本端仅定位到小句）";
      add(track,r.id+" "+name+" · "+label,parts,r,{code:matched,evidence:r.evidence+" "+scope,link:r});
    }
  }
  return {items,tokens:[...tokens.values()].sort((a,b)=>a.start-b.start)};
}
function highlighted(s,ranges){
  const p=$("original");p.replaceChildren();let pos=s.start;
  const sorted=ranges.map(([a,b])=>[Math.max(s.start,a),Math.min(s.end,b)]).filter(([a,b])=>a<b).sort((a,b)=>a[0]-b[0]);
  for(const [a,b] of sorted){if(b<=pos)continue;p.append(surface([[pos,Math.max(pos,a)]]),elem("mark",surface([[Math.max(pos,a),b]])));pos=b;}
  p.append(surface([[pos,s.end]]));
}
function inspect(item){
  const pane=$("inspect"),s=result.sentences[Number($("sentence").value)];pane.replaceChildren();
  for(const b of $("chart").querySelectorAll(".band"))b.setAttribute("aria-pressed",String(visibleItems[Number(b.dataset.key)]===item));
  const ranges=item?.ranges??[];highlighted(s,ranges);
  for(const b of $("chart").querySelectorAll(".word"))b.classList.toggle("active",ranges.some(r=>hit(r,[+b.dataset.start,+b.dataset.end])));
  if(!item){pane.append("点击词查看它承载的标注，或点击色带查看原文范围、证据和状态。");return;}
  pane.append(elem("strong",item.label+"　"),elem("small",[item.code,item.status].filter(Boolean).join(" · ")));
  if(item.raw?.feature && setup.appraisal_network?.[item.raw.feature]){
    const r=item.raw,entry=setup.appraisal_network[r.feature];
    pane.append(elem("p",r.path.map(id=>setup.appraisal_network[id]?.zh??"评价").join(" › ")),elem("p",entry.definition));
    if(r.realisation)pane.append(elem("p","表达方式　"+setup.appraisal_network[r.realisation].zh));
    const link=elem("a","理论网络 · "+entry.en+" · "+entry.source);
    link.href="/framework#fig-appraisal?feature="+encodeURIComponent(r.feature);link.target="_blank";link.rel="noopener";pane.append(link);
  }
  if(item.code && setup.catalogue[item.code]){
    const entry=setup.catalogue[item.code];
    pane.append(elem("p",readingAxis(item,setup.catalogue)+" ｜ "+entry.definition));
    const scope=entry.analysis_scope;
    if(scope)pane.append(elem("p","判定对象　"+scope.target+(item.owner?"（"+item.owner+"）":"")+"　参考范围　"+scope.context),
                         elem("p","输出方式　"+scope.output));
    if(item.evidenceRanges)pane.append(elem("p","判定依据所在原文　"+surface(item.evidenceRanges)));
    const a=elem("a","查看体系位置与判据（"+item.code+"）");
    const alt=(entry.other_paths||[]).indexOf(item.raw?.system_path);
    a.href="/framework#"+encodeURIComponent(item.code)+(alt>=0?"?entry="+(alt+1):"");a.target="_blank";a.rel="noopener";pane.append(a);
  }
  const quote=elem("p","“"+surface(ranges)+"”");quote.lang="en";pane.append(quote);
  if(item.evidence){
    const note=elem("p",item.evidence);
    if(item.raw?.reviewer||["user_rule","human_review"].includes(item.raw?.origin))note.translate=false;
    pane.append(note);
  }
  if(item.link){const r=item.link;
    pane.append(elem("p",r.source+" “"+surface(endpoint(r,"source"))+"” → "+r.target+" “"+surface(endpoint(r,"target"))+"”"));
    if(r.projector)pane.append(elem("p","投射者　"+r.projector.text));
    const destinations=new Set([index.units.get(r.source)?.sentence_id,index.units.get(r.target)?.sentence_id,...(r.quoted_sentence_ids??[])]);
    for(const id of destinations){if(!id||id===s.id)continue;
      pane.append(button("转到 "+id,()=>goTo(result.sentences.findIndex(z=>z.id===id)),"wordchoice"));}
  }
  if(item.token){
    const others=visibleItems.filter(x=>x.ranges.some(r=>hit(r,ranges[0])));
    for(const other of others)pane.append(button((other.code?other.code+" ":"")+other.label,()=>inspect(other),"wordchoice"));
  }
  pane.append(elem("small","全文字符区间 "+ranges.map(([a,b])=>"["+a+", "+b+")").join(" ∪ ")));
  if(item.raw)showRaw(pane,item.raw);
}
// Map a discontinuous record to contiguous runs of visible token columns. A gap never gets its label.
function runsFor(item,ts){
  const groups=[];let run=null;
  for(let i=0;i<ts.length;i++){const t=ts[i];if(item.ranges.some(r=>hit(r,[t.start,t.end]))){
    if(run&&run[1]===i)run[1]=i+1;else{run=[i,i+1];groups.push(run);}
  }}
  return groups;
}
// A cell can share records only within one reading axis and one visible word span.
// Partially overlapping spans need separate rows to keep their endpoints legible.
function axisRows(bars,compact){
  const rows=[];
  let previous;
  for(const bar of bars.sort((x,y)=>x.a-y.a||y.b-x.b)){
    if(compact && previous?.a===bar.a && previous.b===bar.b){
      previous.bars.push(bar);
      continue;
    }
    previous={a:bar.a,b:bar.b,bars:[bar]};
    let row=rows.find(cells=>cells[cells.length-1].b<=bar.a);
    if(!row){row=[];rows.push(row);}
    row.push(previous);
  }
  return rows;
}
function draw(){
  const s=result.sentences[+$("sentence").value];if(!s)return;
  const checks=$("clauseChecks");checks.replaceChildren();
  if(!activeLayers.has("exchange"))checks.textContent="语气与评价未运行。";
  else if(result.configuration.statuses.length)checks.textContent="已筛选证据状态；完整判定汇总可在全部状态下查看。";
  else for(const id of s.clause_ids){
    const values=index.units.get(id)?.checks;
    if(!values)continue;
    const parts=Object.entries(values).map(([code,v])=>{
      const value=selections[v.value]??({not_applicable:"不适用",undetermined:"待定",not_detected:"未检出",detected:"检出 "+v.count+" 处"})[v.state];
      return ({"D-021":"呼语","D-027":"自由度","D-028":"小句限定性","D-029":"极性"})[code]+" · "+value;
    });
    checks.append(elem("p",id+"　"+parts.join("　")));
  }
  const {items,tokens}=gather(s),pages=Math.max(1,Math.ceil(tokens.length/size));
  pageIndex=Math.min(pageIndex,pages-1);
  const ts=tokens.slice(pageIndex*size,(pageIndex+1)*size),t=$("chart");t.replaceChildren();t.parentElement.scrollTo(0,0);
  const columns=elem("colgroup");const col=w=>{const c=elem("col");c.style.width=w+"px";columns.append(c);return w;};
  const compact=$("rowMode").value==="compact";
  t.classList.toggle("compact",compact);
  $("layoutHint").textContent=compact
    ?"每行对应一种分析功能。同一功能覆盖相同词列的标注共用一格，可分别点选；范围部分重叠时另起续行。"
    :"每行对应一种分析功能。同一功能的标注在词列上重叠时另起续行。";
  let width=col(innerWidth<680?132:compact?166:191);
  for(const token of ts)width+=col(Math.max(66,Math.min(235,token.text.length*10+28)));
  t.style.width=width+"px";t.append(elem("caption",s.id+" 词与多层标注横向对齐图"),columns);
  const hr=t.createTHead().insertRow(),corner=elem("th","层次 / 词");corner.scope="col";hr.append(corner);
  for(const token of ts){const h=elem("th");h.scope="col";const word=button(token.text,()=>inspect({label:token.text,
    ranges:[[token.start,token.end]],token:true,status:token.pos+" · "+token.dep,raw:token,evidence:"当前视图中覆盖该词的标注"}),"word");
    word.lang="en";word.dataset.start=token.start;word.dataset.end=token.end;h.append(word);hr.append(h);}
  const tb=t.createTBody(),tracks=new Map();
  visibleItems=[];
  for(const item of items){const runs=runsFor(item,ts);if(!runs.length)continue;
    const k=visibleItems.push(item)-1;for(const [a,b] of runs)putMap(tracks,item.track,{a,b,item,k});}
  const order=["态度评价","评价对象","介入","级差","评价转变","评价反差","研读","复合体","小句","投射关系","级阶待定","词组","experience","exchange","theme","logic","cohesion","rank","group","semantics"];
  for(const track of order){
    const bars=tracks.get(track);if(!bars)continue;
    const axes=new Map();
    for(const bar of bars)putMap(axes,readingAxis(bar.item,setup.catalogue),bar);
    for(const [axis,group] of axes){
      for(const [i,lane] of axisRows(group,compact).entries()){
        const tr=tb.insertRow(),name=layerNames[track]??track,h=elem("th");h.scope="row";tr.append(h);
        // With a concise header the rank rows still identify clauses versus complexes.
        const heading=compact && axis==="级阶单位"?name:axis;
        if(!compact && axis!==name)h.append(elem("small",name));
        h.append(elem("span",heading+(i?"（续行）":"")));
        let pos=0;const gap=n=>{if(n>0)tr.insertCell().colSpan=n;};
        for(const cell of lane){
          gap(cell.a-pos);
          const td=tr.insertCell();td.colSpan=cell.b-cell.a;
          for(const {item,k} of cell.bars){
            const label=button(item.label,()=>inspect(item),"band");label.dataset.key=k;
            label.title=[item.label,axis,item.code,surface(item.ranges)].filter(Boolean).join(" · ");
            label.setAttribute("aria-label",label.title);label.setAttribute("aria-pressed","false");
            const [bg,fg]=colors[track]??["#e6f0e9","#2e6254"];label.style.setProperty("--bg",bg);label.style.setProperty("--fg",fg);
            td.append(label);
          }
          pos=cell.b;
        }
        gap(ts.length-pos);
      }
    }
  }
  inspect(null);
  const hint=$("hint");hint.replaceChildren();
  if(pages>1){
    const p=button("← 上一段词列",()=>{pageIndex--;draw();}),n=button("下一段词列 →",()=>{pageIndex++;draw();});
    p.disabled=pageIndex===0;n.disabled=pageIndex+1===pages;hint.append(p,"　词列 "+(1+pageIndex*size)+"–"+Math.min(tokens.length,(pageIndex+1)*size)+" / "+tokens.length+"　",n,"　");
  }
  hint.append(visibleItems.length+" 条可见记录。色带跨过的词列对应原文范围；同一记录的分离片段可分别点击。");
  syncPan();
}
function syncPan(){
  const box=$("chart").parentElement;
  $("panTools").hidden=box.scrollWidth<=box.clientWidth+1;
  $("panLeft").disabled=box.scrollLeft<1;
  $("panRight").disabled=box.scrollLeft+box.clientWidth>=box.scrollWidth-1;
}
function goTo(i){
  if(i<0||i>=result.sentences.length)return;$("sentence").value=String(i);pageIndex=0;
  $("prev").disabled=i===0;$("next").disabled=i===result.sentences.length-1;draw();
}
function present(d,ids){
  result=d;activeLayers=new Set(ids);cps=Array.from(d.text);index=makeIndex();$("results").hidden=false;
  $("readingLabel").hidden=d.text!==setup.lesson.text;
  const summary=d.summary;
  const count=(n,word)=>n+" "+word+(n===1?"":"s");
  $("counts").dataset.english=count(summary.sentences,"sentence")+" · "+count(summary.clause_candidates,"clause candidate")+
    (summary.ranking_verbal_clauses!=null?" (ranking verbal clauses: "+summary.ranking_verbal_clauses+
      ", embedded clauses: "+summary.embedded_clauses+")":"")+
    (summary.rank_undetermined?" · "+count(summary.rank_undetermined,"unresolved rank"):"")+" · "+count(summary.relations,"relation");
  $("counts").textContent=summary.sentences+" 个书写句 · "+summary.clause_candidates+" 个小句候选"+
    (summary.ranking_verbal_clauses!=null?"（其中级阶动词小句 "+summary.ranking_verbal_clauses+"，嵌入小句 "+summary.embedded_clauses+"）":"")+
    (summary.rank_undetermined?" · 另有 "+summary.rank_undetermined+" 处级阶待定":"")+" · "+summary.relations+" 条关系";
  const options=document.createDocumentFragment();
  d.sentences.forEach((s,i)=>options.append(opt(i,(i+1)+" / "+d.sentences.length+"　"+surface([[s.start,Math.min(s.end,s.start+32)]]))));
  $("sentence").replaceChildren(options);
  const extra=$("document");extra.replaceChildren();
  for(const a of d.annotations){const x=elem("p",a.code+" · "+selectionLabel(a)+"　"+(statuses[a.status]??a.status)+"　"+(a.denominator!=null?a.numerator+" / "+a.denominator:a.value??a.evidence));x.className="docitem";extra.append(x);}
  if(d.lexical_phonology)showRaw(extra,d.lexical_phonology);
  if(d.discourse_metrics)showRaw(extra,d.discourse_metrics);
  for(const w of d.warnings)extra.append(elem("p",w.type==="prosody_unobserved"?"没有提供语调观察，调核与调型留待音频或外部标注。":(w.reason??JSON.stringify(w))));
  if(d.sentences.length)goTo(0);else{$("chart").replaceChildren();$("clauseChecks").replaceChildren();$("inspect").textContent="没有可定位的句子。";$("original").textContent=d.text;$("prev").disabled=$("next").disabled=true;$("hint").textContent="";}
  if(downloadURL)URL.revokeObjectURL(downloadURL);downloadURL=null;
}
function config(ids){
  const raw=$("custom").value.trim(),custom=raw?JSON.parse(raw):{};
  if(!custom||typeof custom!=="object"||Array.isArray(custom)||Object.keys(custom).some(k=>!extraKeys.has(k)))throw Error("请检查自定义参数。层次、回看窗口和状态请使用相应控件指定。");
  return {...custom,systems:layers.filter(([id])=>ids.includes(id)).flatMap(x=>x[2]),
    appraisal_systems:[...$("appraisalSystems").querySelectorAll("input:checked")].map(x=>x.value),
    statuses:$("status").value?[$("status").value]:[],speaker_labels:$("speakers").checked,
    cohesion_window:Number($("window").value),pronunciations:$("pronunciations").checked};
}
async function run(){
  error("");const source=$("source").value,version=editVersion;
  const ids=[...$("layers").querySelectorAll("input:checked")].map(c=>c.value);
  if(!source.trim()||!ids.length){error("请输入原文，并至少选择一个分析层次。");return;}
  let cfg;try{cfg=config(ids);}catch(e){error(e.message);return;}
  // Empty family filter means all families to the engine and preserves its complete supplementary outputs.
  if(ids.length===layers.length)cfg.systems=[];
  $("submit").disabled=true;$("progress").textContent="本机正在分析…";$("editor").setAttribute("aria-busy","true");
  try{const r=await fetch("/api/analyze",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text:source,config:cfg})});
    const d=await r.json();if(!r.ok)throw Error(d.error??"请求失败");present(d,ids);
    $("progress").textContent=editVersion===version?"分析完成":"分析完成，当前输入或参数已更改";
  }catch(e){error(e.message);$("progress").textContent=result?"分析失败，下方保留上次结果":"分析失败";}
  finally{$("submit").disabled=false;$("editor").removeAttribute("aria-busy");}
}
async function init(){
  for(const [id,name] of layers){const label=elem("label"),c=elem("input");c.type="checkbox";c.checked=true;c.value=id;label.append(c,name);$("layers").append(label);}
  const exchange=$("layers").querySelector('input[value="exchange"]');
  exchange.addEventListener("change",()=>{$("appraisalSystems").disabled=!exchange.checked;});
  $("editor").onsubmit=e=>{e.preventDefault();if(!$("submit").disabled)run();};
  $("editor").oninput=()=>{editVersion++;if(result)$("progress").textContent="输入或参数已修改，运行后更新结果";};
  $("appraisalExample").onclick=()=>{
    if($("custom").value.trim()&&!confirm(IFGLocale.text("用领域评价词典示例替换编辑框中的配置？")))return;
    $("custom").value=JSON.stringify({appraisal_window:3,appraisal_lexicon:{modular:{pos:"ADJ",type:"appreciation",polarity:"positive"}}},null,2);
    editVersion++;$("progress").textContent="已填入评价词典，运行后生效";
  };
  $("sample").onchange=()=>{if(setup){$("source").value=setup.examples[$("sample").value];$("progress").textContent="已载入例文，可调整参数后运行";}};
  $("dictionary").onclick=()=>{if($("custom").value.trim()&&!confirm(IFGLocale.text("用评价词规则示例替换编辑框中的配置？")))return;
    $("custom").value=JSON.stringify({token_rules:[{code:"J-010",pattern:[{lemma:"despicable",pos:"ADJ"}],evidence:"自定义词典将 despicable 列为人际修饰语候选。"}]},null,2);
    editVersion++;$("progress").textContent="已填入规则，运行后生效";};
  $("sentence").onchange=()=>goTo(+$("sentence").value);
  $("prev").onclick=()=>goTo(+$("sentence").value-1);$("next").onclick=()=>goTo(+$("sentence").value+1);
  $("rowMode").onchange=$("density").onchange=$("reading").onchange=()=>draw();
  const scroll=$("chart").parentElement;
  scroll.onscroll=syncPan;window.addEventListener("resize",syncPan);
  for(const [id,direction] of [["panLeft",-1],["panRight",1]])$(id).onclick=()=>scroll.scrollBy({left:direction*Math.max(120,scroll.clientWidth-115)});
  $("download").onclick=()=>{if(!downloadURL)downloadURL=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:"application/json"}));
    const a=elem("a");a.href=downloadURL;a.download="halliday-analysis.json";a.click();};
  try{const r=await fetch("/api/setup");if(!r.ok)throw Error("无法获取本地目录");setup=await r.json();
    const key=location.hash.slice(1);$("sample").value=Object.hasOwn(setup.examples,key)?key:"apology";
    $("source").value=setup.examples[$("sample").value];await run();
  }catch(e){error(e.message);$("progress").textContent="请检查本地服务后刷新。";}
}
init();

