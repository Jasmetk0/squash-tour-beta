// Documentation-only nominal point-pattern reviewer. No network or data writes.
// Use only authorized local research copies. Report contains no point values,
// source excerpts, edition IDs, signatures, or mappings to editions.
// A recognized pattern is NOT a complete or approved award policy.
function findPointTables(source){
 const all=[],ls=source.split("\n");
 for(let i=0;i<ls.length;i++){
  if(ls[i].startsWith("|")&&i+1<ls.length&&/^\|\s*:?-{2,}/.test(ls[i+1])){
   const head=ls[i].split("|").slice(1,-1).map(l=>l.trim());let j=i+2,body=[];
   while(j<ls.length&&ls[j].startsWith("|")){body.push(ls[j].split("|").slice(1,-1).map(l=>l.trim()));j++}
   if(head.some(v=>/bod|point/i.test(v)))all.push({head,body});
   i=j-1;
  }
 }
 return all;
}
function cell(v){
 if(typeof v!=="string")return null;
 const n=s=>/^[0-9]+$/.test(s)&&Number.isSafeInteger(Number(s))?Number(s):null;
 if(n(v)!==null)return {base:n(v),kind:"plain"};
 let m=v.match(/^(\d+)(\*{1,2})$/);
 if(m&&n(m[1])!==null)return {base:n(m[1]),kind:"star",mark:m[2]};
 m=v.match(/^(\d+) \((\d+) [^()]*BYE[^()]*\)$/i);
 if(m&&n(m[1])!==null&&n(m[2])!==null&&n(m[2])<=n(m[1]))return {base:n(m[1]),kind:"bye",alternate:n(m[2])};
 m=v.match(/^(\d+) \(WC (\d+)\)$/i);
 if(m&&n(m[1])!==null&&n(m[2])!==null&&n(m[2])<=n(m[1]))return {base:n(m[1]),kind:"wc",alternate:n(m[2])};
 return null;
}
function stage(label,g){
 const direct={"Vítěz":"champion","W":"champion","Main vítěz":"champion","Finalista":"finalist","F":"finalist","Main poražený finalista":"finalist","SF":"semifinal","Main poražený semifinalista":"semifinal","QF":"quarterfinal","Main poražený čtvrtfinalista":"quarterfinal","Q postupující":"qualifier","Q postup":"qualifier"};
 if(Object.hasOwn(direct,label))return direct[label];
 const r=label.match(/^(?:Main poražený v )?R(16|32|64|96|128)$/);
 if(r){
  if(r[1]==="96")return g.main===96&&g.physical===128?"round_of_128":null;
  return "round_of_"+r[1];
 }
 const q=label.match(/^Q([1234567]) (?:prohra|poražený)$/);
 return q?"round_"+q[1]+"_loss":null;
}
function inspectKO(t,g){
 const i=t.head.findIndex(v=>/bod|point/i.test(v)),err=why=>({status:"unresolved",why});
 if(t.head.filter(v=>/bod|point/i.test(v)).length!==1)return err("point_column");
 const main=["champion","finalist","semifinal","quarterfinal","round_of_16","round_of_32","round_of_64","round_of_128"].slice(0,1+Math.log2(g.physical));
 const n=Math.log2(g.qsection);
 if(!Number.isInteger(n)||n<1)return err("q_geometry");
 const q=["qualifier",...Array.from({length:n},(_,i)=>"round_"+(n-i)+"_loss")];
 const by={},sourceAliases=[];
 for(const l of t.body){const k=stage(l[0],g),v=cell(l[i]);if(!k||!v||Object.hasOwn(by,k))return err("unknown_duplicate_or_non_numeric_cell");by[k]=v;if(l[0]==="R96")sourceAliases.push(k)}
 if(Object.keys(by).length!==main.length+q.length||[...main,...q].some(k=>!Object.hasOwn(by,k)))return err("stage_coverage");
 if([main,q].some(keys=>keys.some((k,i)=>i>0&&by[k].base>by[keys[i-1]].base)))return err("ascending_value");
 let flags={bye:0,wc:0,star:0,bye_equal_first:0,bye_diff_first:0},conditions=[];
 for(const [k,v] of Object.entries(by)){
  if(v.kind==="plain")continue;
  flags[v.kind]++;
  if(v.kind==="bye"){
    const first=main.includes(k)?main.at(-1):q.at(-1);
    flags[v.alternate===by[first].base?"bye_equal_first":"bye_diff_first"]++;
  }
  conditions.push([k,v.kind,v.alternate??v.mark]);
 }
 const mk=Object.fromEntries(main.map(k=>[k,by[k].base]));
 const qk=Object.fromEntries(q.map(k=>[k,by[k].base]));
 const signature=JSON.stringify([main.map(k=>[k,by[k].base]),q.map(k=>[k,by[k].base])]);
 return {status:"ko",signature,main:mk,q:qk,flags,conditions,alias:sourceAliases.length,qualifier_gt_loss:by.qualifier.base>by[q[1]].base};
}
function inspectGroup(t,category){
 const i=t.head.findIndex(v=>/bod|point/i.test(v)),err=why=>({status:"unresolved",why});
 if(t.head.filter(v=>/bod|point/i.test(v)).length!==1)return err("group_point_column");
 let base={},extra=[];
 for(let l of t.body){
  const v=cell(l[i]);if(!v||v.kind!=="plain")return err("group_point_value");
  const k=/^(Každá )?RR výhra$/.test(l[0])?"group_win":l[0]==="SF výhra"?"semi_win":l[0]==="F výhra"?"final_win":/^Neporažený vítěz/.test(l[0])?"top_total":null;
  if(k){if(Object.hasOwn(base,k))return err("duplicate_group_stage");base[k]=v.base}
  else if(/^(Alternate|Účast|Plná účast)/.test(l[0]))extra.push(v.base);
  else return err("unknown_group_stage");
 }
 if(["group_win","semi_win","final_win","top_total"].some(k=>!Object.hasOwn(base,k))||extra.some(x=>x!==0)||base.top_total!==3*base.group_win+base.semi_win+base.final_win)return err("group_composition");
 const ranked=category==="atp_finals";
 if(!ranked&&Object.values(base).some(x=>x!==0))return err("unranked_has_points");
 const main=ranked?{champion:base.semi_win+base.final_win,finalist:base.semi_win,semifinal:0}:{};
 return {status:"group",ranked,group_win:base.group_win,main,signature:JSON.stringify([ranked,base.group_win,base.semi_win,base.final_win]),flags:{bye:0,wc:0,star:0},alias:0};
}
function inspectPoints(p,g,category){
 const tables=findPointTables(p.source);
 if(tables.length!==1)return {status:"unresolved",why:"point_table_count"};
 if(g.status==="ko")return inspectKO(tables[0],g);
 if(g.status==="group")return inspectGroup(tables[0],category);
 return {status:"unresolved",why:"geometry"};
}

function reportAwards(profiles,rows,geometry,installed){
 const unique=xs=>new Set(xs.map(x=>x.id)).size===xs.length;
 if(!unique(profiles)||!unique(rows)||!unique(geometry)||profiles.length!==rows.length||geometry.length!==rows.length)throw Error("Non-unique or incomplete input");
 const audit=[];
 for(const r of rows){
   const p=profiles.find(x=>x.id===r.id),g=geometry.find(x=>x.id===r.id);
   if(!p||!g||g.category!==r.category)throw Error("Missing geometry or source join");
   audit.push({id:r.id,category:r.category,...inspectPoints(p,g,r.category)});
 }
 const sum=(xs,k)=>xs.reduce((s,x)=>s+(x.flags?.[k]||0),0);
 const flagged=x=>["bye","wc","star"].some(k=>x.flags?.[k]>0);
 const collect=xs=>{
   let groups=new Map();
   for(const x of xs)if(x.signature){const y=groups.get(x.signature)||[];y.push(x);groups.set(x.signature,y)}
   return {editions:xs.length,recognized:xs.filter(x=>x.signature).length,nominal_patterns:groups.size,
     pattern_sizes:[...groups.values()].map(y=>({editions:y.length,annotated:y.filter(flagged).length})).sort((a,b)=>b.editions-a.editions||b.annotated-a.annotated),
     annotated:xs.filter(flagged).length};
 };
 const byCategory={};
 for(const category of [...new Set(rows.map(r=>r.category))].sort())byCategory[category]=collect(audit.filter(x=>x.category===category));
 const unresolved={};
 for(const x of audit.filter(x=>!x.signature))unresolved[x.why]=(unresolved[x.why]||0)+1;
 const equal=(a,b)=>a&&b&&JSON.stringify(Object.entries(a).sort())===JSON.stringify(Object.entries(b).sort());
 const compare={ko:{count:0,main_equal:0,q_equal:0,ranked_equal:0,annotated:0},group:{count:0,stage_equal:0,group_win_equal:0,ranked_equal:0},unresolved:0};
 if(new Set(installed.map(x=>x.occurrence_id)).size!==installed.length)throw Error("Duplicate installed profile");
 for(const x of installed){
   const y=audit.find(t=>t.id===x.occurrence_id);
   if(!y||y.status==="unresolved"){compare.unresolved++;continue}
   if(y.status==="ko"){
    const k=compare.ko;k.count++;k.main_equal+=Number(!!equal(x.main_points,y.main));k.q_equal+=Number(!!equal(x.qualification_points,y.q));k.ranked_equal+=Number(x.ranked===true);k.annotated+=Number(flagged(y));
   }else{
    const k=compare.group;k.count++;k.stage_equal+=Number(!!equal(x.knockout_stage_points,y.main));k.group_win_equal+=Number(x.played_group_win_points===y.group_win);k.ranked_equal+=Number(x.ranked===y.ranked);
   }
 }
 return {all:collect(audit),ko:collect(audit.filter(x=>x.status==="ko")),group:collect(audit.filter(x=>x.status==="group")),byCategory,unresolved,
  flags:Object.fromEntries(["bye","wc","star"].map(k=>[k,{cells:sum(audit,k),editions:audit.filter(x=>x.flags?.[k]>0).length}])),
  bye_alternate_equals_first:sum(audit,"bye_equal_first"),bye_alternate_differs:sum(audit,"bye_diff_first"),
  r96_aliases:audit.reduce((s,x)=>s+(x.alias||0),0),q_qualifier_gt_terminal_loser:audit.filter(x=>x.qualifier_gt_loss===true).length,q_qualifier_not_gt_terminal_loser:audit.filter(x=>x.qualifier_gt_loss===false).length,installed:compare};
}
function selfTestAwards(){
 let count=0;const check=(v,name)=>{if(!v)throw Error("Synthetic assertion: "+name);count++};
 const g={main:4,physical:4,qsection:4};
 const base={head:["Stage","Body"],body:[["W","97"],["F","54"],["SF","23"],["Q postup","17"],["Q2 prohra","9"],["Q1 prohra","3"]]};
 const copy=()=>JSON.parse(JSON.stringify(base));
 const result=inspectKO(base,g);
 check(result.status==="ko"&&result.qualifier_gt_loss,"basic KO");
 check(cell("0")?.base===0&&cell(null)===null,"zero not unknown");
 check(cell("12 approx")===null&&cell("1.5")===null&&cell("-1")===null,"reject unsupported value");
 check(stage("R96",{main:96,physical:128})==="round_of_128"&&stage("R96",{main:64,physical:64})===null,"R96 physical alias");
 let t=copy();t.body.push(t.body[0]);check(inspectKO(t,g).status==="unresolved","duplicate stage");
 t=copy();t.body.pop();check(inspectKO(t,g).status==="unresolved","missing stage");
 t=copy();t.body[1][1]="100";check(inspectKO(t,g).status==="unresolved","ascending");
 t=copy();t.body[1][1]="54 (23 po BYE)";check(inspectKO(t,g).flags.bye_equal_first===1,"bye floor");
 t=copy();t.body[1][1]="54 (19 po BYE)";check(inspectKO(t,g).flags.bye_diff_first===1,"bye differing floor");
 t=copy();t.body[2][1]="23 (WC 0)";check(inspectKO(t,g).flags.wc===1,"wild-card condition");
 t=copy();t.body[2][1]="23*";check(inspectKO(t,g).flags.star===1,"star retained");
 t=copy();t.body[3][1]="9";check(inspectKO(t,g).qualifier_gt_loss===false,"qualifier not strictly higher");
 const group={head:["Stage","Body"],body:[["RR výhra","11"],["SF výhra","19"],["F výhra","31"],["Neporažený vítěz","83"],["Alternate","0"]]};
 const y=inspectGroup(group,"atp_finals");
 check(y.status==="group"&&y.main.champion===50&&y.main.finalist===19&&y.group_win===11,"incremental to cumulative");
 check(inspectGroup(group,"next_gen_finals").status==="unresolved","unranked nonzero");
 const zero=JSON.parse(JSON.stringify(group));for(const row of zero.body)row[1]="0";
 check(inspectGroup(zero,"next_gen_finals").ranked===false&&Object.keys(inspectGroup(zero,"next_gen_finals").main).length===0,"explicit unranked");
 const bad=JSON.parse(JSON.stringify(group));bad.body[3][1]="84";check(inspectGroup(bad,"atp_finals").status==="unresolved","total must not be extra bonus");
 return count;
}

// NODE_CLI (not executed in connector-side V8)
export {inspectPoints};
import {pathToFileURL} from "node:url";
import {parseCrosswalk,parseGeometryProfile,inspectGeometry} from "./universal_catalog_review.mjs";
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
if(process.argv[2]==="--self-test"){
 process.stdout.write(JSON.stringify({tests:selfTestAwards()})+"\n");
}else{
 if(process.argv.length!==5)throw Error("Expected <crosswalk.md> <research-root> <installed-profiles.json>");
 const {readFile}=await import("node:fs/promises");
 const {join}=await import("node:path");
 const rows=parseCrosswalk(await readFile(process.argv[2],"utf8"));
 const profiles=await Promise.all(rows.map(async r=>({id:r.id,source:await readFile(join(process.argv[3],"docs",r.path),"utf8")})));
 const geometry=rows.map((r,i)=>inspectGeometry(parseGeometryProfile(r.id,profiles[i].source),r));
 const installed=JSON.parse(await readFile(process.argv[4],"utf8")).profiles;
 process.stdout.write(JSON.stringify({report:reportAwards(profiles,rows,geometry,installed),tests:selfTestAwards()},null,2)+"\n");
}
}
