"use strict";
// Corrupt only fresh synthetic metadata. No file or engine access.
const {PAGE,ROW,HDR,REF,SEG,MiB,LIMIT,MAX_ROWS,MAX_SEG,view,build,generate,readPage,
       anchor,audit,split}=require("./inventory.cjs");
const {open}=require("./inventory_lookup.cjs");
const check=(v,m)=>{if(!v) throw Error(m);};
function test(sha) {
  const size=PAGE+3,base=build(size,sha),pin=anchor(base,sha);
  audit(base,sha,pin);
  const counters={bounds:0,root:0,logical:0,lookup:0};
  function deny(group,why,fn) {
    try{fn();}catch(e){check(e.message===why,"wanted "+why+", got "+e.message);counters[group]++;return;}
    throw Error("accepted "+why);
  }
  const clone=()=>({...base,refs:base.refs.slice(),plans:base.plans.map(s=>({...s,table:s.table.slice()}))});
  const altered=(first,count,offset)=>{const a=generate(first,count,offset);a[HDR+33]^=1;return a;};
  for(const n of [0,-1,1.5,MAX_ROWS+1]) deny("bounds","row budget",()=>build(n,sha));
  for(const n of [0,1.5,LIMIT+1]) deny("bounds","packed limit",()=>split(16*MiB).add(n));
  const tooMany=split(16*MiB);
  for(let i=0;i<MAX_SEG;i++) tooMany.add(16*MiB);
  deny("bounds","segment budget",()=>tooMany.add(16*MiB));
  for(const cap of [16*MiB,64*MiB,LIMIT]) {
    const plan=split(cap);
    plan.add(cap-1);plan.add(1);plan.add(cap);
    if(cap<LIMIT) plan.add(cap+1);
    const r=plan.finish();
    check(r.table.length===(cap===LIMIT?2:3)*SEG && r.oversized===Number(cap<LIMIT),"threshold");
  }
  deny("root","page hash",()=>audit(base,sha,pin,altered));
  deny("root","page size",()=>audit(base,sha,pin,(...args)=>generate(...args).subarray(1)));
  deny("root","anchor",()=>audit(base,sha,"stale"));
  for(const edit of [s=>s.refs[0]^=1,s=>s.refs[REF+32]^=1,
    s=>s.plans[2].table[0]^=1,s=>s.total++]) {
    const s=clone();edit(s);deny("root","anchor",()=>audit(s,sha,pin));
  }
  deny("root","directory",()=>audit({...base,refs:base.refs.slice(0,REF)},sha,pin));
  deny("root","layouts",()=>audit({...base,plans:base.plans.slice(1)},sha,pin));

  // Also reject impossible layouts when a producer hashes its own bad data.
  function damagePage(page,why,edit) {
    const s=clone(),at=page*REF,first=page*PAGE;
    const b=generate(first,Math.min(PAGE,s.n-first),view(s.refs).getBigUint64(at+64,true));
    edit(b,view(b));
    s.refs.set(b.subarray(HDR,HDR+32),at);
    s.refs.set(sha(b),at+32);
    deny("logical",why,()=>audit(s,sha,anchor(s,sha),(i,n,p)=>i===first?b:generate(i,n,p)));
  }
  damagePage(0,"row order",b=>b.copyWithin(HDR+ROW,HDR,HDR+32));
  const last=generate(PAGE-1,1,0n).slice(HDR,HDR+32);
  damagePage(1,"page order",b=>b.set(last,HDR));
  damagePage(1,"page order",b=>b.fill(0,HDR,HDR+32));
  damagePage(1,"page header",b=>b[4]^=1);
  damagePage(0,"page header",b=>b[12]^=1);
  damagePage(0,"page bounds",b=>b[24]^=1);
  for(const shift of [1n,-1n,9007199254740993n]) {
    damagePage(1,"offset",(_,v)=>v.setBigUint64(HDR+64,v.getBigUint64(HDR+64,true)+shift,true));
  }
  for(const [delta,x] of [[72,0],[72,LIMIT+1],[76,0],[76,2147483649]])
    damagePage(0,"lengths",(_,v)=>v.setUint32(HDR+delta,x,true));
  for(const x of [0,3,257]) damagePage(0,"codec",(_,v)=>v.setUint32(HDR+80,x,true));
  function damageLayout(why,edit) {
    const s=clone(),plan=s.plans[0];
    edit(plan,view(plan.table));
    deny("logical",why,()=>audit(s,sha,anchor(s,sha)));
  }
  damageLayout("segment range",(_,v)=>v.setUint32(16,1,true));
  damageLayout("segment range",(_,v)=>v.setUint32(20,0,true));
  damageLayout("segment range",(_,v)=>v.setBigUint64(SEG,1n,true));
  damageLayout("coverage",(_,v)=>v.setBigUint64(8,v.getBigUint64(8,true)-1n,true));
  damageLayout("segment overflow",(_,v)=>v.setBigUint64(8,BigInt(LIMIT),true));
  damageLayout("segment missing",s=>s.table=s.table.slice(0,-SEG));
  damageLayout("terminal",s=>s.table=new Uint8Array([...s.table,...s.table.slice(-SEG)]));
  const key=generate(PAGE,1,0n).slice(HDR,HDR+32);
  const copy=clone(),find=open(copy,sha,pin);
  copy.refs.fill(255);copy.plans[0].table.fill(0);
  check(find(key,generate).row===PAGE,"private directory");
  // Buffer.slice aliases storage. Mimic this even in V8 without Node Buffer.
  class Alias extends Uint8Array { slice(a,b){return this.subarray(a,b);} }
  const alias=clone();
  alias.refs=new Alias(alias.refs);
  for(const plan of alias.plans) plan.table=new Alias(plan.table);
  const immutable=open(alias,sha,pin);
  alias.refs.fill(255);
  for(const plan of alias.plans) plan.table.fill(0);
  check(immutable(key,generate).row===PAGE,"alias");
  deny("lookup","directory",()=>open({...base,refs:new Uint8Array(REF*3)},sha,pin));
  deny("lookup","layouts",()=>open({...base,plans:new Array(3)},sha,pin));
  deny("lookup","layouts",()=>open({...base,plans:[{cap:16*MiB,table:new Uint8Array((MAX_SEG+1)*SEG)}]},sha,pin));
  deny("lookup","anchor",()=>open({...base,plans:[base.plans[1]]},sha,pin));
  for(const plan of base.plans) {
    const s={...base,plans:[plan]};
    const root=anchor(s,sha);
    audit(s,sha,root);
    check(open(s,sha,root)(key,generate).ranges.length===1,"independent directory");
  }
  const shared=new Alias(HDR+ROW*PAGE);
  // Overwrite the complete backing buffer including the old page's last key.
  audit(base,sha,pin,(i,n,p)=>{
    shared.fill(255);shared.set(generate(i,n,p));
    return shared.subarray(0,HDR+n*ROW);
  });
  deny("lookup","page hash",()=>find(key,altered));
  deny("lookup","page size",()=>find(key,()=>new Uint8Array()));
  deny("lookup","key",()=>find(key.slice(1),generate));
  deny("lookup","page number",()=>readPage(base,2,sha,generate));
  return {counters,refused:Object.values(counters).reduce((a,b)=>a+b,0)};
}
module.exports=test;
if(require.main===module) {
  const sha=x=>require("node:crypto").createHash("sha256").update(x).digest();
  const actual=test(sha);
  require("node:assert/strict").deepStrictEqual(actual,require("./inventory_faults.json"));
  console.log(JSON.stringify(actual,null,2));
}
