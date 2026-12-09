"use strict";
const D = JSON.parse(document.querySelector("#payload").textContent);
const $ = s => document.querySelector(s);
const chapterNames = ["","语言的架构","迈向功能语法","小句作为消息","小句作为交换","小句作为表征","小句以下","小句复合体","组与短语复合体","衔接与语篇","语法隐喻"];
const state = {mode:"maps", hash:"", title:"", root:null, expanded:new Set(), selected:"0", zoom:100, chapter:"", type:"", pdf:"", trees:{}};
const text = (tag,content="",cls="") => { const e=document.createElement(tag);e.textContent=content;if(cls)e.className=cls;return e; };
function btn(label, action, cls=""){const b=text("button",label,cls);b.type="button";b.onclick=action;return b;}
function go(id){if(location.hash.slice(1)===id)route();else location.hash=id;}
function srcName(id){return (id[0]==="f"?"图 ":"表 ")+id.slice(1);}
function related(id){return Object.entries(D.maps).filter(([,v])=>v.refs.includes(id));}
function strip(s){return s.toLowerCase().replace(/[\s．.·]/g,"").replace(/[－—–]/g,"-");}
function familyTree(fam){
  if(state.trees[fam])return state.trees[fam];
  function make(label){return {label,kind:"查阅",children:[],codes:[],note:"",go:"",gloss:D.branches[fam][label]};}
  const root=make(D.families[fam]);
  for(const [code,entry] of Object.entries(D.codes)){
    if(code.split("-")[0]!==fam)continue;
    // A coded choice can itself license a further system. Reuse its node in either insertion order.
    for(const path of [entry.path,...(entry.other_paths||[])]){
      let parent=root;
      const parts=path.split(/\s*[>＞]\s*/).filter(Boolean);
      // The six process types already constitute this family's first choice.
      if(fam==="F"&&parts[0]==="六类过程")parts.shift();
      for(const part of [...parts,entry.zh]){
        let child=parent.children.find(n=>n.label===part);
        if(!child){child=make(part);parent.children.push(child);}
        parent=child;
      }
      parent.code=code;parent.codes=[code];parent.codePath=path;
    }
  }
  state.trees[fam]=root;return root;
}
function walk(n,callback,path="0"){callback(n,path);n.children.forEach((kid,i)=>walk(kid,callback,path+"."+i));}
function panelMode(mode){state.mode=mode;$("#query").value="";catalog();}
function catalog(){
  const box=$("#catalog"), q=strip($("#query").value.trim());box.replaceChildren();
  document.querySelectorAll("[data-mode]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.mode===state.mode)));
  if(state.mode==="sources"&&!q){
    const bar=text("div","","filters");
    function filter(values,val,change,label){const s=document.createElement("select");s.setAttribute("aria-label",label);for(const [v,t] of values){const o=text("option",t);o.value=v;s.append(o);}s.value=val;s.onchange=()=>{change(s.value);catalog();};bar.append(s);}
    filter([["","全部章节"],...chapterNames.slice(1).map((n,i)=>[String(i+1),"第"+(i+1)+"章 · "+n])],state.chapter,v=>state.chapter=v,"按章节筛选");
    filter([["","图和表"],["f","仅图"],["t","仅表"]],state.type,v=>state.type=v,"按图表类型筛选");box.append(bar);
  }
  const list=text("div","","navlist"), rows=[];
  if(q||state.mode==="maps")for(const [key,m] of Object.entries(D.maps))rows.push(["fig-"+key,m.name,"",m.name+" "+m.ref]);
  if(q)walk(D.maps.appraisal.tree,n=>{
    if(n.feature)rows.push(["fig-appraisal?feature="+n.feature,n.label,n.gloss.en,"评价 "+n.feature]);
  });
  if(q)for(const [key,v] of Object.entries(D.codes))rows.push([key,key+"　"+v.zh,v.en,v.path]);
  else if(state.mode==="codes")for(const [f,name] of Object.entries(D.families))rows.push(["group-"+f,f+"　"+name,"",name]);
  if(q||state.mode==="sources")for(const [key,v] of Object.entries(D.sources)){
    if(!q&&((state.chapter&&v.chapter!==Number(state.chapter))||(state.type&&key[0]!==state.type)))continue;
    rows.push([key,srcName(key),v.title,srcName(key)+" "+key]);
  }
  const filtered=q?rows.filter(r=>strip([...r,...r.map(IFGLocale.english)].join(" ")).includes(q)):rows;
  if(q){
    const exact=row=>strip(row[0])===q||strip(row[1])===q||strip(IFGLocale.english(row[1]))===q;
    filtered.sort((a,b)=>Number(exact(b))-Number(exact(a)));
  }
  box.append(text("p",q?filtered.length+" 项匹配":(state.mode==="maps"?Object.keys(D.maps).length+" 条研读路线":state.mode==="codes"?Object.keys(D.families).length+" 组 · "+Object.keys(D.codes).length+" 项":filtered.length+" 个编号"),"meta"),list);
  for(const [id,title,sub] of filtered){
    const b=btn(title,()=>{go(id);if(innerWidth<=750)$("#context").scrollIntoView();},"navlink");
    if(sub)b.append(text("small",sub));if(id===state.hash||(id==="group-"+state.hash.split("-")[0]&&D.codes[state.hash])){b.classList.add("active");b.setAttribute("aria-current","true");}list.append(b);
  }
}
function titleBlock(kicker,title,description){
  const head=$("#context");head.replaceChildren(text("p",kicker,"meta"),text("h2",title));head.querySelector("h2").id="canvas-title";
  if(description)head.append(text("p",description));const link=text("a","查看当前注解 ↓","mobilejump");link.href="#inspector";link.onclick=e=>{e.preventDefault();$("#inspector").scrollIntoView();};head.append(link);
}
function readStart(label,title,desc=""){
  const p=$("#inspector");p.replaceChildren(text("p",label,"meta"),text("h2",title));if(desc)p.append(text("p",desc,"intro"));return p;
}
function field(p,label,value,en){if(value){const v=text("p",value);if(en)v.dataset.english=en;p.append(text("h3",label),v);}}
function links(p,label,pairs){
  if(!pairs.length)return;
  p.append(text("h3",label));const row=text("div","","pills");p.append(row);
  for(const [id,title] of pairs){row.append(btn(title,()=>go(id)));}
}
const srcPairs=ids=>ids.map(id=>[id,srcName(id)]);
const codePairs=ids=>ids.map(id=>[id,id+" "+D.codes[id].zh]);
function mapsFor(code){
  const result=[];
  for(const [key,m] of Object.entries(D.maps)){
    let match=false;walk(m.tree,node=>{if(node.codes.includes(code))match=true;});
    if(match)result.push(["fig-"+key,m.name]);
  }
  return result;
}
function codeNotes(id){
  const c=D.codes[id],p=readStart("项目代码　/　"+id,c.zh,c.en+"　·　"+c.unit);
  p.querySelector("h2").dataset.english=c.en;
  field(p,"定义",c.definition);field(p,"判定条件",c.test);if(c.form)field(p,"形式与证据",c.form);
  if(c.example)p.append(text("h3","例子"),text("blockquote",c.example));
  if(c.reading)field(p,"例释",c.reading);
  const paths=[c.path,...(c.other_paths||[])],active=paths[state.entryIndex]||paths[0];
  const glossary=D.branches[id.split("-")[0]];
  field(p,"项目路径",active.split(">").join(" › "),active.split(">").map(part=>glossary?.[part]?.en||IFGLocale.english(part)).join(" › "));
  links(p,"其他入口",paths.flatMap((path,i)=>path===active?[]:[[id+(i?"?entry="+i:""),path.split(">").join(" › ")]]));
  field(p,"原书定位",c.reference+"　"+c.pdf_pages);
  links(p,"对读原书图表",srcPairs(c.refs));links(p,"相关系统网络",mapsFor(id));
  const peers=Object.keys(D.codes).filter(k=>k!==id&&k.split("-")[0]===id.split("-")[0]&&D.codes[k].path===c.path);
  if(peers.length){const group=document.createElement("details");group.append(text("summary","同一项目路径下的 "+peers.length+" 项"));links(group,"对照阅读",codePairs(peers));p.append(group);}
}
function nodeNotes(node,path){
  if(node.code){codeNotes(node.code);return;}
  const map=D.maps[state.mapKey],gloss=node.gloss;
  const entry=node.codes.length===1?D.codes[node.codes[0]]:null;
  const kind=gloss?.editorial?"项目导读分组":node.kind==="概念"?"网络节点":node.kind;
  const p=readStart(kind,node.label,gloss?.en||entry?.en);
  if(gloss?.en||entry?.en){
    p.querySelector("h2").dataset.english=gloss?.en||entry.en;
    p.querySelector(".intro")?.classList.add("node-en");
  }
  field(p,"定义",gloss?.definition||entry?.definition);
  if(node.feature){field(p,"原书定位",node.source);field(p,"识别方式",node.coverage);}
  if(node.note)field(p,"读法",node.note);
  if(entry)field(p,"判定条件",entry.test);
  if(gloss?.example){
    const quote=text("blockquote");
    gloss.example.split("**").forEach((part,i)=>quote.append(i%2?text("strong",part):part));
    p.append(text("h3","自拟例句"),quote);
  }
  if(gloss?.refs)links(p,"原书定位",srcPairs(gloss.refs));
  if(node.children.length){const set=text("div","","pills");p.append(set);
    node.children.forEach((c,i)=>set.append(btn(c.label,()=>selectNode(c,path+"."+i,true))));}
  if(node.go)links(p,"继续展开",[["fig-"+node.go,D.maps[node.go].name]]);
  if(state.mapKey==="appraisal" && (path==="0" || node.feature==="appreciation"))
    links(p,"词组层的实现示例",codePairs(["J-010"]));
  links(p,"标注项目",codePairs(node.codes));if(map){links(p,"继续研读",(map.routes||[]).map(k=>["fig-"+k,D.maps[k].name]));links(p,"对读原书图表",srcPairs(map.refs));}
  if(!map&&path==="0")field(p,"目录依据","分组沿用项目代码本的路径，可逐项查看定义、例句和原书位置。");
}
function selectNode(node,path,open){
  const parts=path.split(".");while(parts.length>1){parts.pop();state.expanded.add(parts.join("."));}
  if(open&&node.children.length)state.expanded.add(path);
  state.selected=path;draw();nodeNotes(node,path);
  const sel=$("#graph .selected");if(sel)sel.focus({preventScroll:true});
}
function draw(){
  const graph=$("#graph");graph.replaceChildren();graph.style.zoom=state.zoom+"%";$("#scale").value=state.zoom+"%";
  function branch(n,path){
    const t=text("div","","twig"),head=text("div","","head");t.append(head);
    const b=btn("",()=>{
      if(n.code){
        const i=(D.codes[n.code].other_paths||[]).indexOf(n.codePath);
        go(n.code+(i>=0?"?entry="+(i+1):""));
      }
      else selectNode(n,path,true);
    },"node");b.append(text("span",n.code||(n.children.length?n.kind:(n.go?"关联网络":"选择项")),"rel"),text("strong",n.label));
    const english=n.code?D.codes[n.code].en:n.gloss?.en;
    if(english)b.querySelector("strong").dataset.english=english;
    if(n.children.length&&english&&!n.label.toLowerCase().includes(english.toLowerCase())){
      const term=text("small",english,"node-en");term.lang="en";b.append(term);
    }
    head.append(b);
    if(path===state.selected){b.classList.add("selected");b.setAttribute("aria-current","true");}
    if(n.children.length){
      const open=state.expanded.has(path);const f=btn(open?"−":"+",()=>{if(open)state.expanded.delete(path);else state.expanded.add(path);draw();$("#graph [data-fold='"+path+"']").focus({preventScroll:true});},"fold");f.dataset.fold=path;f.setAttribute("aria-label",(open?"收起":"展开")+n.label);f.setAttribute("aria-expanded",String(open));head.append(f);
      if(open){const kids=text("div","","children branches-"+n.kind);const glyph=text("span",({"择一":"［","并选":"｛","有条件进入":"→","结构组成":"◇","查阅":"·"})[n.kind]||"","join");glyph.setAttribute("aria-hidden","true");kids.prepend(glyph);n.children.forEach((c,i)=>{const a=text("div","","arm");a.append(branch(c,path+"."+i));kids.append(a);});t.append(kids);}
    }
    return t;
  }
  graph.append(branch(state.root,"0"));
}
function openGraph(hash){
  $(".canvas").classList.remove("source-mode");state.selected="0";state.expanded=new Set(["0"]);state.mapKey="";
  if(hash.startsWith("fig-")){
    const key=hash.slice(4),m=D.maps[key];state.mapKey=key;state.root=m.tree;
    titleBlock("系统网络　/　"+m.ref,m.name,m.note);
  }else{
    const code=D.codes[hash]?hash:"",fam=code?code.split("-")[0]:hash.slice(6);
    state.root=familyTree(fam);titleBlock("项目代码　/　"+fam,D.families[fam],"依项目路径展开。选择末端项目可读定义、判据与原书例证。");
    if(code){
      const entry=D.codes[code],target=[entry.path,...(entry.other_paths||[])][state.entryIndex]||entry.path;
      walk(state.root,(node,path)=>{if(node.code===code&&node.codePath===target)state.selected=path;});
      const a=state.selected.split(".");
      while(a.length>1){a.pop();state.expanded.add(a.join("."));}
      state.expanded.add(state.selected);
    }
  }
  draw();
  if(D.codes[hash]){codeNotes(hash);requestAnimationFrame(()=>{const stage=$("#stage"), el=$("#graph .selected");if(el){const r=el.getBoundingClientRect(),s=stage.getBoundingClientRect();stage.scrollLeft+=r.left-s.left-stage.clientWidth/2+el.clientWidth/2;stage.scrollTop+=r.top-s.top-stage.clientHeight/2;}});}
  else {
    const feature=new URLSearchParams(location.hash.split("?")[1]).get("feature");
    let found=false;
    if(feature && state.mapKey==="appraisal")walk(state.root,(n,p)=>{
      if(n.feature===feature){found=true;selectNode(n,p,true);}
    });
    if(!found)nodeNotes(state.root,"0");
  }
}
function originalImage(source){
  const img=document.createElement("img");img.alt=srcName(source.id)+"　"+source.title;
  if(source.preview==="f4-24.png"){
    const svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="714" height="593" viewBox="0 0 714 593"><image width="593" height="714" transform="translate(714 0) rotate(90)" xlink:href="'+D.media[source.preview]+'"/></svg>';
    img.src="data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg);
  }else img.src=D.media[source.preview];
  return img;
}
function modal(title,content){$("#viewtitle").textContent=title;$("#viewbody").replaceChildren(content);$("#viewer").showModal();}
function sourceView(id){
  const s=D.sources[id], table=D.tables[id],maps=related(id);$(".canvas").classList.add("source-mode");state.root=null;
  titleBlock("原书图表　/　第 "+s.chapter+" 章 · "+chapterNames[s.chapter],srcName(id),s.title);
  const graph=$("#graph");graph.style.zoom="100%";const card=text("article","","article");graph.replaceChildren(card);
  if(table){
    card.append(text("h3","对照导读"),text("p","依原表的分类选取对照项，中文说明与英语示例用于练习判定。","muted"));
    const grid=document.createElement("table"),tr=document.createElement("tr");for(const label of ["选项","判定视角","实现与例释"]){const th=text("th",label);th.scope="col";tr.append(th);}const thead=document.createElement("thead");thead.append(tr);grid.append(thead);const body=document.createElement("tbody");for(const row of table){const r=document.createElement("tr");row.forEach(cell=>r.append(text("td",cell)));body.append(r);}grid.append(body);card.append(grid);
  }
  card.append(text("h3","原书预览"));
  if(s.preview){const img=originalImage(s);img.className="artimg";const b=btn("",()=>modal(srcName(id)+" · "+s.title,originalImage(s)),"preview");b.append(img,text("small","放大原图"));card.append(b);}
  const pdfURL=state.pdf||(location.protocol==="file:"?D.localBook:"");
  if(pdfURL){
    const a=text("a","打开原书 PDF · 第 "+s.page+" 页 ↗","paper");a.href=pdfURL+"#page="+s.page;a.target="_blank";a.rel="noopener";card.append(a);
    card.append(btn("在本页预览 PDF",()=>{const frame=document.createElement("iframe");frame.title=s.title;frame.src=pdfURL+"#page="+s.page;modal(srcName(id),frame);}));
  }else{
    card.append(btn("关联本机第四版 PDF，查看第 "+s.page+" 页",()=>$("#book").click(),"paper"));
  }
  const p=readStart(id.startsWith("f")?"原书图　/　FIGURE":"原书表　/　TABLE",srcName(id),s.title);
  field(p,"定位","第 "+s.chapter+" 章 · "+chapterNames[s.chapter]+"，PDF 第 "+s.page+" 页（印刷页 "+(s.page-19)+"）。");
  links(p,"进入相关网络",maps.map(([key,m])=>["fig-"+key,m.name]));
  const matches=Object.keys(D.codes).filter(code=>D.codes[code].refs.includes(id));
  if(matches.length){const first=(id==="t4-14"||id==="t4-10"||id==="f4-26")?["E-042","E-043",...matches.filter(k=>!["E-042","E-043"].includes(k))]:matches;links(p,"查阅相关标注",codePairs(first.slice(0,10)));if(first.length>10){const detail=document.createElement("details");detail.append(text("summary","其余 "+(first.length-10)+" 项"));links(detail,"项目代码",codePairs(first.slice(10)));p.append(detail);}}
  if(!matches.length&&!maps.length)field(p,"原书阅读","可从本章图表目录继续核对相邻例图、分析表与章节正文。");
}
function route(){
  const [fragment,query]=location.hash.slice(1).split("?");
  let id=decodeURIComponent(fragment)||"fig-overview";
  state.entryIndex=Number(new URLSearchParams(query).get("entry"))||0;
  if(!D.sources[id]&&!D.codes[id]&&!(id.startsWith("fig-")&&D.maps[id.slice(4)])&&!(id.startsWith("group-")&&D.families[id.slice(6)]))id="fig-overview";
  state.hash=id;state.mode=D.sources[id]?"sources":id.startsWith("fig-")?"maps":"codes";
  catalog();$("#stage").scrollTo(0,0);$("#inspector").scrollTop=0;
  if(D.sources[id])sourceView(id);else openGraph(id);
}
document.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>panelMode(b.dataset.mode));
$("#query").oninput=catalog;
$("#more").onclick=()=>{let depth=Infinity;walk(state.root,(n,p)=>{if(n.children.length&&!state.expanded.has(p))depth=Math.min(depth,p.split(".").length);});walk(state.root,(n,p)=>{if(n.children.length&&p.split(".").length<=depth)state.expanded.add(p);});draw();};
$("#less").onclick=()=>{const depth=Math.max(0,...[...state.expanded].map(p=>p.split(".").length));for(const p of [...state.expanded])if(p.split(".").length===depth)state.expanded.delete(p);draw();};
for(const [selector,step] of [["#down",-10],["#up",10]])$(selector).onclick=()=>{state.zoom=Math.min(180,Math.max(50,state.zoom+step));draw();};
$("#closeview").onclick=()=>$("#viewer").close();
$("#viewer").addEventListener("close",()=>$("#viewbody").replaceChildren());
$("#book").onchange=e=>{const f=e.target.files[0];if(!f)return;if(!/\.pdf$/i.test(f.name)&&f.type!=="application/pdf"){$("#status").textContent="请选择第四版 PDF 文件";return;}if(state.pdf)URL.revokeObjectURL(state.pdf);state.pdf=URL.createObjectURL(f);$("#status").textContent="已关联 "+f.name;if(D.sources[state.hash])sourceView(state.hash);};
window.addEventListener("hashchange",route);route();
