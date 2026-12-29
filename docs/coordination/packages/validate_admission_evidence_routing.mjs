// Documentation-side metadata guard. No source download or publication, no engine.
function validateRouting(obj){
 const statuses=new Set(["observed_only","known_gap","candidate_only","normative_candidate","conflicting_source","partial_normative_candidate","inventory_gap","not_classified","edition_candidate_only"]);
 let tests=0;const assert=(b,m)=>{if(!b)throw Error(m);tests++};
 assert(obj.state==="draft"&&obj.rights==="blocked_ip02","overall gate");
 assert(obj.years.length===27&&obj.years.every((y,i)=>y.year===2000+i),"year coverage");
 const ids=new Set(obj.sources.map(x=>x.id));assert(ids.size===obj.sources.length,"unique sources");
 assert(obj.topics.length===10&&new Set(obj.topics).size===10,"topics");
 for(const s of obj.sources)assert(/^[a-f0-9]{40}$/.test(s.commit)&&s.path.startsWith("docs/data/tennis_research/")&&(!s.blob||/^[a-f0-9]{40}$/.test(s.blob)),"source pin");
 for(const y of obj.years){
   assert(y.state==="draft"&&y.publication==="blocked_ip02","year gate");
   const t=y.routing.flatMap(r=>r.topics);
   assert(t.length===obj.topics.length&&new Set(t).size===t.length&&t.every(k=>obj.topics.includes(k)),"topic coverage");
   assert(y.routing.every(r=>statuses.has(r.status)&&r.topics.length),"defined status");
   assert(y.sources.every(s=>ids.has(s)),"year source closure");
   assert(y.sources.length||y.routing.every(r=>r.status==="inventory_gap"),"missing source not declared candidate");
 }
 assert(new Set(obj.boundaries.map(x=>x.id)).size===obj.boundaries.length,"uniq boundaries");
 for(const b of obj.boundaries){
   assert(b.state==="draft"&&b.evidence.length>0&&b.evidence.every(x=>ids.has(x)),"evidence");
   assert(b.years.every(y=>obj.years.some(r=>r.year===y))&&b.topics.every(t=>obj.topics.includes(t)),"scope");
   assert(b.years.every(y=>b.evidence.some(id=>obj.years.find(r=>r.year===y).sources.includes(id))),"year witness");
 }
 return tests;
}
// NODE_CLI (not executed in connector V8)
export {validateRouting};
import {pathToFileURL} from "node:url";
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 if(process.argv.length!==3)throw Error("Expected <routing-index.json>");
 const {readFile}=await import("node:fs/promises");
 const obj=JSON.parse(await readFile(process.argv[2],"utf8"));
 process.stdout.write(JSON.stringify({assertions:validateRouting(obj)})+"\n");
}
