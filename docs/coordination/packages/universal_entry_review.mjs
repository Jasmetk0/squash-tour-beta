// Docs-only, read-only audit of existing pinned 2024/25 research profiles.
// No player data or source table output. No downloading or modification.
// Run on authorized local copies only:
// node universal_entry_review.mjs <crosswalk.md> <research-checkout-root>
// or node universal_entry_review.mjs --self-test
// Audit output is lexical metadata, never a historical approval.
function audit(sections,rows){
 if(sections.length!==rows.length || new Set(rows.map(r=>r.id)).size!==rows.length || new Set(sections.map(r=>r.id)).size!==sections.length || sections.some(p=>!rows.some(r=>r.id===p.id)||!p.section))throw Error('Incomplete or duplicate crosswalk');
 function dates(t){return [...t.matchAll(/(?<!\d)(?:(20\d\d)-(\d{1,2})-(\d{1,2})|(\d{1,2})\.\s*(\d{1,2})\.\s*(20\d\d))(?!\d)/g)].map(m=>{const [y,mo,d]=m[1]?[m[1],m[2],m[3]]:[m[6],m[5],m[4]];const dt=new Date(Date.UTC(+y,+mo-1,+d));return dt.getUTCFullYear()==+y&&dt.getUTCMonth()==+mo-1&&dt.getUTCDate()==+d?dt.toISOString().slice(0,10):null}).filter(Boolean)}
 function one(p,phase){const vals=p.section.split("\n").filter(l=>l.startsWith("|")).map(l=>({key:l.split("|")[1].trim(),value:l.split("|")[2]?.trim()??""})).filter(l=>new RegExp("^"+phase+"\\b","i").test(l.key)&&!/^Main\/Q|^Q\/Main/i.test(l.key)&&/rank(?:ing)?\s*date|datum.*žebř|datum rankingu|rank date|vstupní datum žebříčku/i.test(l.key));const ds=[...new Set(vals.flatMap(l=>dates(l.value)))];return {n:vals.length,ds,qualified:vals.some(l=>/neověř|odvozen|pravidlov|neznám|pravděp|nejist|neprokáz|nedolož|pouze|nepotvrz|chybí|rozpor|není dolož|není prokáz|nepodař|nezísk|nikoli rank|ne potvrzen/i.test(l.value))}}
 return sections.map(p=>{const row=rows.find(r=>r.id===p.id);const m=one(p,"Main"),q=one(p,"Q");const special=["atp_finals","next_gen_finals","grand_slam"].includes(row.category);const status=special?"special":(!m.n||!q.n)?"missing_label":m.ds.length!==1||q.ds.length!==1?"nonunique_date":m.ds[0]===q.ds[0]?"same":"different";return {id:p.id,category:row.category,status,qualified:m.qualified||q.qualified,days:status==="different"?(Date.parse(q.ds[0])-Date.parse(m.ds[0]))/86400000:null}})}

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
function parseProfile(id,source){
 const start=source.match(/^### 2\..*$/m),end=source.match(/^### 3\..*$/m);
 const meta=source.match(/^<!-- tennis-profile (.+) -->$/m);
 if(!start||!end||start.index>=end.index||!meta)throw Error("Profile shape not found: "+id);
 return {id,section:source.slice(start.index,end.index),header:JSON.parse(meta[1]).coverage};
}
function summarize(sections,rows){
 const a=audit(sections,rows);
 const years={};
 for(const year of [2024,2025]){
   const byYear=a.filter(x=>x.id.startsWith("atp_"+year+"_"));
   const result={total:byYear.length,entry_gate:{},status:{},different_date_gaps:{},different_with_qualification_marker:0};
   for(const x of byYear){
     const gate=sections.find(s=>s.id===x.id).header.split("|").map(t=>t.trim())[6];
     if(!["✓","✓*","?"].includes(gate))throw Error("Unexpected entry gate");
     result.entry_gate[gate]=(result.entry_gate[gate]??0)+1;
     result.status[x.status]=(result.status[x.status]??0)+1;
     if(x.status==="different"){
       result.different_date_gaps[x.days]=(result.different_date_gaps[x.days]??0)+1;
       result.different_with_qualification_marker+=Number(x.qualified);
     }
   }
   years[year]=result;
 }
 return years;
}
function selfTest(){
 const row={id:"synthetic",category:"atp_250"};
 const check=(section,expected,category="atp_250",qualified=false,days=null)=>{
   const a=audit([{id:row.id,section}],[{...row,category}])[0];
   if(a.status!==expected||a.qualified!==qualified||a.days!==days)throw Error(JSON.stringify(a));
 };
 check("| Main rank date | 2090-01-02 |\n| Q rank date | 2090-01-09 |","different","atp_250",false,7);
 check("| Main rank date | 2.1.2090 |\n| Q rank date | 2.1.2090 |","same");
 check("| Main rank date | 2090-01-02 |\n| Q list date | 2090-01-09 |","missing_label");
 check("| Main rank date | 2090-01-02 |\n| Q rank date | 9.1. |","nonunique_date");
 check("| Main rank date | 2090-01-02 |\n| Q rank date | 2090-02-31 |","nonunique_date");
 check("| Main rank date | 2090-01-02 |\n| Q rank date | 2090-01-09 or 2090-01-10 |","nonunique_date");
 check("| Main/Q rank date | 2090-01-02 / 2090-01-09 |","missing_label");
 check("| Main rank date | 2090-01-02 |\n| Q rank date | neověřeno 2090-01-09 |","different","atp_250",true,7);
 check("| Other | 2090-01-02 |","special","atp_finals");
 let rejected=false;try{audit([{id:"a",section:"x"},{id:"a",section:"y"}],[{id:"a"},{id:"b"}])}catch(e){rejected=true}
 if(!rejected)throw Error("Duplicate source identity accepted");
 return 10;
}
// NODE_CLI (not executed in connector-side V8)
export {parseProfile,audit};
import {pathToFileURL} from "node:url";
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
if (process.argv[2]==="--self-test") {
  process.stdout.write(JSON.stringify({self_tests:selfTest()})+"\n");
} else {
  if(process.argv.length!==4)throw Error("Expected <crosswalk.md> <research-checkout-root>");
  const {readFile}=await import("node:fs/promises");
  const {join}=await import("node:path");
  const rows=parseCrosswalk(await readFile(process.argv[2],"utf8"));
  const profiles=await Promise.all(rows.map(async r=>parseProfile(r.id,await readFile(join(process.argv[3],"docs",r.path),"utf8"))));
  process.stdout.write(JSON.stringify({self_tests:selfTest(),years:summarize(profiles,rows)},null,2)+"\n");
}
}
