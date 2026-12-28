"use strict";
// Local experiment, no public API or import format. The producer owns the
// authenticated head, planned matches and complete per-match batch evidence.
function check(ok, reason) { if (!ok) throw Error(reason); }
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const label=x=>typeof x==="string" && x.length>0;
const fingerprint=x=>typeof x==="string" && /^[0-9a-f]{64}$/.test(x);

function reconcile(previous, snapshot) {
  const {head,week,owner,expected,observed}=snapshot;
  check(head.length===2 && head.every(label),"head");
  check(owner.length===3 && owner.every(label),"owner");
  if (previous) {
    check(same(owner,previous.owner),"owner");
    check(!previous.heads.has(head[0]),"stale");
  }
  const plan=new Map();
  for (const r of expected) {
    const [mid,slot,edition,hash]=r;
    check(r.length===4 && label(mid) && Number.isSafeInteger(slot) && slot>0 &&
          label(edition) && fingerprint(hash),"input");
    check(!plan.has(mid),"duplicate plan");
    plan.set(mid,r);
  }
  const records=new Map();
  let live=0, moved=0, added=0;
  for (const r of observed) {
    const [id,slot,edition,hash,area]=r;
    check(r.length===5 && (area==="live" || area==="closed"),"area");
    check(!records.has(id),"duplicate");
    check(same(plan.get(id),[id,slot,edition,hash]),"disagreement");
    const prior=previous?.records.get(id);
    if (prior) {
      check(same(prior.slice(0,4),r.slice(0,4)),"changed");
      check(prior[4]!=="closed" || area==="closed","reopened");
      if (prior[4]!==area) moved++;
    } else added++;
    if (area==="live") live++;
    records.set(id,r.slice());
  }
  check(records.size===plan.size,"incomplete");
  if (previous) for (const id of previous.records.keys()) check(records.has(id),"removed");
  // No in-place update of the preceding revision on success or failure.
  const heads=new Set(previous?.heads);
  heads.add(head[0]);
  return {heads,owner:owner.slice(),records,
          stats:{week:week.slice(),added,moved,live,closed:records.size-live}};
}

function verify(frames) {
  check(frames.length===5,"sample size");
  const history=[];
  let state;
  for (let i=0;i<5;i++) {
    state=reconcile(state,frames[i]);
    const n=i===0?16:40;
    check(same(state.stats.week,[0,i===4?5:4]),"week");
    check(state.records.size===n && state.stats.live===(i===4?0:n),"boundary");
    const editions=new Map();
    for (const [,slot,edition] of state.records.values()) {
      if (!editions.has(edition)) editions.set(edition,[0,0,0,0,0,0]);
      check(slot<=6,"slot");
      editions.get(edition)[slot-1]++;
    }
    const counts=i===0?[4,4,0,0,0,0]:[4,4,5,4,2,1];
    check(editions.size===2 && [...editions.values()].every(xs=>same(xs,counts)),"geometry");
    history.push(state);
  }
  check(history[0].records.size===16 && history[1].records.size===40,"old view");
  return history.map(x=>x.stats);
}

function exercise() {
  const expected=[];
  for (const [i,n] of [4,4,5,4,2,1].entries())
    for (const edition of ["A","B"])
      for (let j=0;j<n;j++)
        expected.push(["m"+expected.length,i+1,edition,(expected.length+1).toString(16).padStart(64,"0")]);
  function frame(i,n,closed=0) {
    const rows=expected.slice(0,n).map(x=>x.slice());
    return {head:["h"+i,"test"+i],week:[0,i===4?5:4],owner:["run","branch","sport"],
            expected:rows,observed:rows.map((r,j)=>[...r,j<closed?"closed":"live"]).reverse()};
  }
  const frames=[frame(0,16),frame(1,40),frame(2,40),frame(3,40),frame(4,40,40)];
  const stats=verify(frames);
  const old=reconcile(undefined,frames[0]);
  const before=JSON.stringify([...old.records]);
  let rejected=0;
  function deny(reason,mutate,index=1) {
    const changed=JSON.parse(JSON.stringify(frames));
    mutate(changed[index]);
    try { verify(changed); }
    catch (e) { check(e.message===reason,"unexpected "+e.message); rejected++; return; }
    throw Error("accepted "+reason);
  }
  deny("stale",f=>f.head=frames[0].head);
  deny("week",f=>f.week=[0,5]);
  deny("owner",f=>f.owner[2]="fork");
  deny("duplicate plan",f=>f.expected.push(f.expected[0]));
  deny("input",f=>f.expected[0][3]="");
  deny("area",f=>f.observed[0][4]="unknown");
  deny("boundary",f=>f.observed[0][4]="live",4);
  deny("removed",f=>{f.expected.shift(); f.observed.pop();},2);
  deny("changed",f=>{f.expected[0][3]=f.observed.at(-1)[3]="a".repeat(64);},2);
  for (let i=0;i<40;i++) {
    deny("incomplete",f=>f.observed.splice(i,1),4);
    deny("duplicate",f=>f.observed.push([...f.observed[i].slice(0,4),"live"]),4);
    deny("disagreement",f=>f.observed[i][0]="foreign");
    deny("disagreement",f=>f.observed[i][1]++);
    deny("disagreement",f=>f.observed[i][2]="other");
    deny("disagreement",f=>f.observed[i][3]="b".repeat(64));
  }
  // Stress independent of the native fixture. Save every single acceptance,
  // then move a row at a time through the archive boundary, without re-adding.
  let partial, steps=0;
  for (let i=1;i<=40;i++) {
    partial=reconcile(partial,frame(100+i,i));
    check(partial.stats.added===1 && partial.stats.moved===0,"single acceptance");
    steps++;
  }
  for (let i=1;i<=40;i++) {
    partial=reconcile(partial,frame(200+i,40,i));
    check(partial.stats.added===0 && partial.stats.moved===1,"single move");
    steps++;
  }
  try { reconcile(partial,frame(300,40)); throw Error("reopened accepted"); }
  catch(e) {check(e.message==="reopened","reopen"); rejected++;}
  const invalid=frame(2,40);
  invalid.observed.pop();
  try { reconcile(old,invalid); throw Error("partial result"); }
  catch(e) {check(e.message==="incomplete","rollback"); rejected++;}
  check(JSON.stringify([...old.records])===before && old.heads.size===1,"old changed");
  return {synthetic:true,stats,steps,rejected};
}

module.exports={exercise,verify};
if (require.main===module) {
  const mode=process.argv.slice(2);
  check(mode.length===0 || same(mode,["--generated"]),"mode");
  if (mode.length) {
    const frames=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
    console.log(JSON.stringify({source:"native-generated",stats:verify(frames)}));
  } else {
    const result=exercise();
    require("node:assert/strict").deepStrictEqual(result,require("./window.json"));
    console.log(JSON.stringify(result,null,2));
  }
}
