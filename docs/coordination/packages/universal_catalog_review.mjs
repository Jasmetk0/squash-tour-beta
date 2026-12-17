// Read-only documentation-side aggregate geometry reviewer.
// Existing authorized local source copies only; never fetch or write data.
// node universal_catalog_review.mjs <crosswalk.md> <research-root> <installed-profiles.json>
// node universal_catalog_review.mjs --self-test
// Labels and leading numbers are conservative source-text projections.
// Output: aggregate geometry, review flags and installed shape/table equality; no edition records.
function parseCrosswalk(source){
 const rows=source.split("\n").filter(x=>/^\| `?\[\`atp_202[45]_/.test(x)).map(x=>{
   const cells=x.split("|").map(t=>t.trim());
   const id=cells[1].match(/\`([^\`]+)\`/)[1];
   const path=cells[1].split("/docs/")[1].split(")")[0];
   if(!/^data\/tennis_research\/seasons\/202[45]\/profiles\/[a-z_0-9]+\.md$/.test(path))throw Error("Invalid source path");
   return {id,path,category:cells[2]};
 });
 if(rows.length!==127)throw Error("Pinned pilot crosswalk changed");
 return rows;
}
function inspectGeometry(p,row){
 const category=row.category;
 if(category==="atp_finals"||category==="next_gen_finals"){
   const g=p.struct.split("\n").filter(l=>l.startsWith("|")).map(l=>l.split("|").slice(1,-1).map(z=>z.trim()));
   const groups=g.find(l=>l[0]==="Skupiny"),ko=g.find(l=>l[0]==="KO"||l[0]==="SF/F"),advance=g.find(l=>l[0]==="Postup"||l[0]==="Postup ze skupiny");
   const advanceEvidence=advance?/(dva|dv[aě]|2)/i.test(advance[1]):/první dva z každé skupiny postupují/i.test(p.struct);
   if(!groups||!/^2\s*(?:[×x]|po)\s*4\b/.test(groups[1])||!ko||!advanceEvidence||!/(?:2 SF\s*\+\s*1 F|^2\s*\/\s*1$)/i.test(ko[1]))return {id:p.id,category,status:"unresolved",why:"group_shape"};
   return {id:p.id,category,status:"group",geometry:"G2x4->KO4",main:8};
 }
 const lines=p.struct.split("\n").filter(l=>l.startsWith("|")).map(l=>l.split("|").slice(1,-1).map(z=>z.trim()));
 const take=re=>lines.filter(l=>re.test(l[0]));
 const num=s=>{let m=s?.match(/^(\d+)(?!\d)/);return m?Number(m[1]):null};
 const pair=s=>{let m=s?.match(/^(\d+)\s*\/\s*(\d+)(?!\d)/);return m?[Number(m[1]),Number(m[2])]:null};
 const cap=x=>Number.isSafeInteger(x)&&x>=2&&x<=128&&(x&(x-1))===0;
 const err=why=>({id:p.id,category,status:"unresolved",why});
 const one=rows=>rows.length===1?rows[0]:null;
 const bye=one(take(/^BYE(?: bez PB)?$/));
 const spots=one(take(/^(Řádné Q postupy|Q postupy|Q postupová místa|Řádní kvalifikanti|Plánovaná řádná postupová místa Q do Main|Postupující z Q)$/));
 const seeds=one(take(/^(Nasazení|Nominální seedy|Nasazených|Nominální nasazení|Nasazení nominálně|Seedy)$/));
 if(!bye||!spots||!seeds)return err("missing_or_multiple_required_rows");
 const mb=num(bye[1]),qb=num(bye[2]),qs=num(spots[1]),qcheck=num(spots[2]),ms=num(seeds[1]),qseed=num(seeds[2]);
 if([mb,qb,qs,qcheck,ms,qseed].some(x=>x===null)||qb!==0||qs!==qcheck||qs<1)return err("inconsistent_q_bye_seed_rows");
 let M=[],Q=[],C=[];
 for(const l of take(/^(Kapacita.*|Účastníci.*|Plánovaný počet účastníků|Plánovaní účastníci|Cílový počet účastníků|Cíloví účastníci|Hráči \/ pozice.*|Pozice.*|Obsazené pozice v konečném losu|Počet účastníků)$/)){
   let m=pair(l[1]),q=pair(l[2]);
   if(/^Kapacita (\/|a )/.test(l[0])){
     if(m){C.push(m[0]);M.push(m[1])}else{const v=num(l[1]); C.push(v);M.push(v-mb)}
     if(q){if(q[0]!==q[1])return err("q_capacity_vs_entrants");Q.push(q[1])}else Q.push(num(l[2]));
   }else if(/^Kapacita(?: pavouka)?$|^Pozice(?: pavouku)?$/.test(l[0])){
     C.push(num(l[1]));Q.push(num(l[2]));
   }else if(/^(Hráči|Účastníci)\s*\/\s*pozice/.test(l[0])){
     if(m){M.push(m[0]);C.push(m[1])}else{if(mb!==0)return err("ambiguous_players_positions");M.push(num(l[1]));C.push(num(l[1]))}
     if(q&&q[0]!==q[1])return err("q_positions_conflict");
     Q.push(q?q[0]:num(l[2]));
   }else{
     M.push(num(l[1]));Q.push(num(l[2]));
   }
 }
 const unique=x=>{const s=[...new Set(x)];return s.length===1&&s[0]!==null?s[0]:null};
 const main=unique(M), q=unique(Q), physical=C.length?unique(C):main===null?null:main+mb;
 if(main===null||q===null||physical===null||!cap(physical)||main<2||main+mb!==physical||q<qs*2||q%qs||qs>main||ms>main||qseed>q)return err("inconsistent_geometry");
 const qsection=q/qs;
 if(!cap(qsection))return err("nonbinary_q_no_bye");
 const canonicalMain=Math.min(main-qs,Math.max(1,physical/4|0));
 const canonicalQ=Math.min(q,qs*Math.max(1,qsection/4|0));
 const wc=one(take(/^(WC|Běžné WC|WC rezervované|Plánovaná kvóta WC)$/));
 const wcMain=wc&&/^\d+$/.test(wc[1])?Number(wc[1]):null;
 const wcQ=wc&&/^\d+$/.test(wc[2])?Number(wc[2]):null;
 return {id:p.id,category,status:"ko",geometry:"M"+main+"/"+physical+" Q"+q+"/"+qs,main,physical,q,qs,qsection,mb,ms,qseed,canonicalMain,canonicalQ,mainSeedAligned:ms===canonicalMain,qSeedAligned:qseed===canonicalQ,sourceSeedQualifier:!/^[0-9]+$/.test(seeds[1])||!/^[0-9]+$/.test(seeds[2]),wcMain,wcQ,conditionalBye:!/^\d+$/.test(bye[1])&&/PB|podmín|rozpor|rezerv/i.test(bye[1])};
}
function parseGeometryProfile(id,source){
  // Two Wimbledon files put the nominal structure in section 3; others use 4.
  const sec=id.endsWith("_grand_slam_wimbledon")?3:4;
  const start=source.match(new RegExp("^### "+sec+"\\..*$","m"));
  const end=source.match(new RegExp("^### "+(sec+1)+"\\..*$","m"));
  if(!start||!end||start.index>=end.index)throw Error("No recognized structure section");
  return {id,struct:source.slice(start.index,end.index)};
}
function stableTable(x){
  if(!x||typeof x!=="object"||Array.isArray(x))throw Error("Missing point table");
  return Object.entries(x).sort(([a],[b])=>a.localeCompare(b));
}
function report(profiles,rows,installed){
 if(profiles.length!==rows.length||new Set(rows.map(r=>r.id)).size!==rows.length||new Set(profiles.map(p=>p.id)).size!==profiles.length||profiles.some(p=>!rows.some(r=>r.id===p.id)||!p.struct))throw Error("Incomplete pilot sources");
 const all=profiles.map(x=>inspectGeometry(x,rows.find(r=>r.id===x.id)));
 const KO=all.filter(x=>x.status==="ko"),groups=all.filter(x=>x.status==="group");
 const n=x=>x.length;
 const inc=(o,k)=>{o[k]=(o[k]??0)+1};
 const out={total:all.length,ko:n(KO),groups:n(groups),unresolved:n(all.filter(x=>x.status==="unresolved")),geometry:{},category:{},seed_pairs:{},both_wc_exact:0,main_wc_exact:0,q_wc_exact_positive:0,conditional_bye:0,seed_text_qualifiers:0,year:{},installed:{ko:0,group:0,geometry_match:0,q_seed_field_missing:0,q_seed_mismatch:0,ko_award_signatures:0,group_award_signatures:0}};
 for(const x of all){
   const year=x.id.match(/^atp_(202[45])_/)[1];const yr=out.year[year]??={ko:0,groups:0,unresolved:0,q_seed_review:0,geometry:{}};
   if(x.status==="unresolved"){yr.unresolved++;continue}
   inc(out.geometry,x.geometry);inc(yr.geometry,x.geometry);
   if(x.status==="group"){yr.groups++;continue}
   yr.ko++;
   const c=out.category[x.category]??={ko:0,q_seed_review:0,main_seed_aligned:0,q_wc_exact_positive:0};
   c.ko++; c.q_seed_review+=Number(!x.qSeedAligned);yr.q_seed_review+=Number(!x.qSeedAligned);c.main_seed_aligned+=Number(x.mainSeedAligned);c.q_wc_exact_positive+=Number(x.wcQ>0);
   inc(out.seed_pairs,x.qseed+"/"+x.canonicalQ);
   out.main_wc_exact+=Number(x.wcMain!==null);out.both_wc_exact+=Number(x.wcMain!==null&&x.wcQ!==null);out.q_wc_exact_positive+=Number(x.wcQ>0);out.conditional_bye+=Number(x.conditionalBye);out.seed_text_qualifiers+=Number(x.sourceSeedQualifier);
 }
 if(!Array.isArray(installed)||new Set(installed.map(x=>x.occurrence_id)).size!==installed.length)throw Error("Invalid installed profile inputs");
 const ks=new Set(),gs=new Set();
 const i=out.installed;
 for(const x of installed){
   const y=all.find(p=>p.id===x.occurrence_id);
   if(!y||y.status==="unresolved")throw Error("Installed profile cannot join to recognized source shape");
   if(x.schema_version.startsWith("atp_squash_knockout")){
     i.ko++;
     if(y.status==="ko"&&x.main_entrants===y.main&&x.qualification_entrants===y.q&&x.qualifier_spots===y.qs&&x.byes===y.mb&&x.seeds_count===y.ms)i.geometry_match++;
     i.q_seed_field_missing+=Number(!Object.hasOwn(x,"qualification_seeds_count"));
     i.q_seed_mismatch+=Number(!y.qSeedAligned);
     ks.add(JSON.stringify([stableTable(x.main_points),stableTable(x.qualification_points)]));
   }else if(x.schema_version.startsWith("atp_squash_groups")||x.schema_version.startsWith("atp_squash_group")){
     i.group++;
     if(y.status==="group"&&x.group_count===2&&x.group_size===4&&x.advancing_per_group===2)i.geometry_match++;
     gs.add(JSON.stringify([x.ranked,x.played_group_win_points,stableTable(x.knockout_stage_points)]));
   }else throw Error("Unknown installed profile schema");
 }
 i.ko_award_signatures=ks.size;i.group_award_signatures=gs.size;
 return out;
}
function selfTest(){
 const row={category:"synthetic"};
 const base="| Parametr | Main | Q |\n| Účastníci / pozice | 28 / 32 | 16 / 16 |\n| BYE | 4 | 0 |\n| Q postupy | 4 | 4 |\n| Nasazení | 8 | 8 |\n| WC | 3 | 2 |";
 const test=(s,expected)=>{const a=inspectGeometry({id:"synthetic",struct:s},row);if(!Object.entries(expected).every(([k,v])=>a[k]===v))throw Error(JSON.stringify(a));};
 test(base,{status:"ko",geometry:"M28/32 Q16/4",qSeedAligned:false,canonicalQ:4,mainSeedAligned:true,wcQ:2});
 test(base.replace("| 8 | 8 |","| 8 | 4 |"),{status:"ko",qSeedAligned:true});
 test(base.replace("28 / 32","28 / 64"),{status:"unresolved"});
 test(base.replace("| 4 | 4 |","| 4 | 6 |"),{status:"unresolved"});
 test(base.replace("16 / 16","14 / 16"),{status:"unresolved"});
 test(base.replace("| BYE | 4 | 0 |","| BYE | 4 | 2 |"),{status:"unresolved"});
 test(base.replace("| WC | 3 | 2 |","| WC | 3 + conditional | 2 |"),{status:"ko",wcMain:null,wcQ:2});
 test(base.replace("28 / 32","32").replace("| BYE | 4 | 0 |","| BYE | 0 | 0 |"),{status:"ko",geometry:"M32/32 Q16/4"});
 test(base.replace("28 / 32","32"),{status:"unresolved"});
 test(base.replace("| Q postupy | 4 | 4 |","| Q postupy | 3 | 3 |"),{status:"unresolved"});
 test(base+"\n| Nasazení | 8 | 8 |",{status:"unresolved"});
 let g=inspectGeometry({id:"synthetic",struct:"| Skupiny | 2 po 4 |\n| SF/F | 2/1 |\n| Postup ze skupiny | 2 |"},{category:"atp_finals"});
 if(g.geometry!=="G2x4->KO4")throw Error("Group shape missing");
 return 12;
}
// NODE_CLI (not executed in connector-side V8)
export {parseCrosswalk,parseGeometryProfile,inspectGeometry};
import {pathToFileURL} from "node:url";
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
if(process.argv[2]==="--self-test"){
  process.stdout.write(JSON.stringify({tests:selfTest()})+"\n");
}else{
  if(process.argv.length!==5)throw Error("Expected <crosswalk.md> <research-root> <installed-profiles.json>");
  const {readFile}=await import("node:fs/promises");
  const {join}=await import("node:path");
  const rows=parseCrosswalk(await readFile(process.argv[2],"utf8"));
  const profiles=await Promise.all(rows.map(async r=>parseGeometryProfile(r.id,await readFile(join(process.argv[3],"docs",r.path),"utf8"))));
  const installed=JSON.parse(await readFile(process.argv[4],"utf8")).profiles;
  process.stdout.write(JSON.stringify({report:report(profiles,rows,installed),tests:selfTest()},null,2)+"\n");
}
}
