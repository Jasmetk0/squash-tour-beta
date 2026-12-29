// Documentation-only review queue from the existing pinned crosswalk.
// Outputs IDs, categorical review flags and counts, never dates, raw sporting
// parameters, source content or an approved/importable sporting profile.
const topics=["I","T","H","E","D","R","B","P","Z"];
const categories=new Set(["atp_250","atp_500","atp_masters_1000","grand_slam","atp_finals","next_gen_finals"]);
const knownFlags=new Set(["opening-evidence","prior-year Q","planned differs","conflict","3-week review"]);
const refKeys=new Set(["KO28","KO32-WC3","KO32-WC4","G8-ranked","G8-unranked"]);
const sourcePin="c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8";
const commonGates=["source-rights","exact-edition-proposal","exact-owner-approval","compatible-reviewed-policy","approved-W52-phase-projection","native-play-save-reopen"];
function route(row){
 if(row.missing.length)return "source-gap";
 if(row.category==="grand_slam")return "grand-slam";
 if(row.category==="atp_finals"||row.category==="next_gen_finals")return "fixed-selection";
 if(row.phaseFlags.includes("prior-year Q"))return "prior-year-q";
 if(row.phaseFlags.some(f=>["conflict","3-week review","planned differs"].includes(f)))return "phase-exception";
 return row.reference==="installed-reference"?"ordinary-reference":"ordinary-source-only";
}
function parseLine(line){
 const c=line.split("|").map(x=>x.trim());
 if(c.length!==10||c[0]!==""||c[9]!=="")throw Error("Crosswalk column count changed");
 const m=c[1].match(/^\[\`(atp_(2024|2025)_([a-z0-9_]+))\`\]\(https:\/\/github\.com\/Jasmetk0\/squash-tour-beta\/blob\/([a-f0-9]{40})\/docs\/data\/tennis_research\/seasons\/(2024|2025)\/profiles\/([a-z0-9_]+)\.md\)$/);
 if(!m||m[4]!==sourcePin||m[2]!==m[5]||m[3]!==m[6])throw Error("Invalid pinned occurrence link");
 if(!categories.has(c[2]))throw Error("Unknown category");
 const gm=c[6].match(/^(N\*|OPEN [ITHEDRBPZ]) · (.+)$/);
 if(!gm)throw Error("Coverage status missing");
 const marks=gm[2].split(/\s+/);
 if(marks.length!==topics.length||marks.some(x=>!["✓","*","?"].includes(x)))throw Error("Coverage markers changed");
 const missing=topics.filter((_,i)=>marks[i]==="?"),qualified=topics.filter((_,i)=>marks[i]==="*");
 if(missing.length ? gm[1]!=="OPEN "+missing.join("") : gm[1]!=="N*"||!qualified.length)throw Error("Inconsistent coverage summary");
 const phaseFlags=c[8]==="—"?[]:c[8].split(", ");
 if(phaseFlags.some(x=>!knownFlags.has(x))||new Set(phaseFlags).size!==phaseFlags.length)throw Error("Unknown or duplicate calendar flag");
 const reference=c[7]==="—"?"source-only":c[7]==="GS-source"?"gs-source":refKeys.has(c[7])?"installed-reference":null;
 if(!reference)throw Error("Unknown reference class");
 if((reference==="gs-source")!==(c[2]==="grand_slam"))throw Error("GS reference mismatch");
 if(c[2]==="atp_finals"&&c[7]!=="G8-ranked"||c[2]==="next_gen_finals"&&c[7]!=="G8-unranked"||
   /^(G8-)/.test(c[7])&&!["atp_finals","next_gen_finals"].includes(c[2]))throw Error("Fixed selection mismatch");
 const row={id:m[1],year:Number(m[2]),category:c[2],missing,qualified,phaseFlags,reference,state:"review-draft-only",rights:"blocked-ip02"};
 return {...row,route:route(row)};
}
function buildQueue(source){
 const rows=source.split("\n").filter(l=>l.startsWith("| [\`atp_2024_")||l.startsWith("| [\`atp_2025_")).map(parseLine);
 if(rows.length!==127||new Set(rows.map(r=>r.id)).size!==127||
    rows.filter(r=>r.year===2024).length!==66||rows.filter(r=>r.year===2025).length!==61)throw Error("Pinned modern crosswalk changed");
 const summarize=rows=>{
  const routes={},flags={},references={};
  for(const r of rows){
   routes[r.route]=(routes[r.route]||0)+1;
   references[r.reference]=(references[r.reference]||0)+1;
   for(const f of r.phaseFlags)flags[f]=(flags[f]||0)+1;
  }
  return {editions:rows.length,routes,flags,references,explicitGaps:rows.filter(r=>r.missing.length).length,qualified:rows.filter(r=>r.qualified.length).length};
 };
 return {state:"review-draft-only",sourcePin,commonGates,summary:summarize(rows),byYear:{"2024":summarize(rows.filter(r=>r.year===2024)),"2025":summarize(rows.filter(r=>r.year===2025))},rows};
}
function selfTest(){
 const line=(id="fixture",category="atp_250",status="N* · ✓ ✓ * * ✓ * ✓ ✓ *",ref="—",phase="—",year=2024)=>"| [\`atp_"+year+"_"+id+"\`](https://github.com/Jasmetk0/squash-tour-beta/blob/"+sourcePin+"/docs/data/tennis_research/seasons/"+year+"/profiles/"+id+".md) | "+category+" | synthetic | synthetic | synthetic | "+status+" | "+ref+" | "+phase+" |";
 let n=0;const check=(x,msg)=>{if(!x)throw Error(msg);n++};
 const reject=(l,msg)=>{let bad=false;try{parseLine(l)}catch{bad=true}check(bad,msg)};
 check(parseLine(line()).route==="ordinary-source-only","ordinary");
 check(parseLine(line("fixture","atp_250",undefined,"KO28")).route==="ordinary-reference","reference");
 check(parseLine(line("fixture","atp_250",undefined,"—","opening-evidence, prior-year Q")).route==="prior-year-q","prior year");
 check(parseLine(line("fixture","atp_250",undefined,"—","conflict, 3-week review")).route==="phase-exception","phase");
 check(parseLine(line("fixture","grand_slam",undefined,"GS-source","planned differs")).route==="grand-slam","GS distinct");
 check(parseLine(line("fixture","atp_finals",undefined,"G8-ranked","opening-evidence")).route==="fixed-selection","group");
 check(parseLine(line("fixture","atp_250","OPEN E · ✓ ✓ * ? ✓ * ✓ ✓ *","—","conflict")).route==="source-gap","explicit gap precedence");
 check(parseLine(line()).state==="review-draft-only"&&parseLine(line()).rights==="blocked-ip02","no implied approval");
 reject(line().replace(sourcePin,"0".repeat(40)),"changed source pin");
 reject(line().replace("/profiles/fixture.md","/profiles/other.md"),"wrong source ID");
 reject(line("fixture","atp_250",undefined,"—","conflict, conflict"),"duplicate flag");
 reject(line("fixture","atp_250",undefined,"—","new-flag"),"new flag");
 reject(line("fixture","unknown"),"unknown category");
 reject(line("fixture","grand_slam"),"missing GS ref");
 reject(line("fixture","next_gen_finals",undefined,"G8-ranked"),"unranked vs ranked");
 reject(line("fixture","atp_250","N* · ✓ ✓ * ? ✓ * ✓ ✓ *"),"gap not nominal");
 reject(line("fixture","atp_250","OPEN P · ✓ ✓ * ? ✓ * ✓ ✓ *"),"wrong gap");
 reject(line("fixture","atp_250","N* · ✓ ✓ ✓ ✓ ✓ ✓ ✓ ✓ ✓"),"qualified marker absent");
 reject(line("fixture","atp_250",undefined,"other-ref"),"unknown ref");
 let bad=false;try{buildQueue(line())}catch{bad=true}check(bad,"incomplete inventory");
 return n;
}
// NODE_CLI (not executed in connector-side V8)
export {buildQueue};
import {pathToFileURL} from "node:url";
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 if(process.argv[2]==="--self-test")process.stdout.write(JSON.stringify({tests:selfTest()})+"\n");
 else {
  if(process.argv.length!==3)throw Error("Expected <existing-crosswalk.md>");
  const {readFile}=await import("node:fs/promises");
  process.stdout.write(JSON.stringify({report:buildQueue(await readFile(process.argv[2],"utf8")),tests:selfTest()},null,2)+"\n");
 }
}
