"use strict";
const {shape,generate,record,build,anchor,checkRoot,readPage,compare,view,hex,
       HDR,ROW,PAGE,REF,SEG,MiB,MAX_ROWS}=require("./inventory.cjs");
const check=(v,m)=>{if(!v) throw Error(m);};
function floor(count,le) {
  let lo=0,hi=count;
  while(lo<hi) {
    const mid=lo+Math.floor((hi-lo)/2);
    if(le(mid)) lo=mid+1; else hi=mid;
  }
  return lo-1;
}
// Directory is held privately. Only a previously fully audited image may
// establish the external pin. Every page fetch authenticates its own bytes.
function open(set,sha,pin) {
  shape(set);
  const snapshot={n:set.n,total:set.total,refs:new Uint8Array(set.refs),
    plans:set.plans.map(s=>({cap:s.cap,table:new Uint8Array(s.table)}))};
  checkRoot(snapshot,sha,pin);
  return function find(key,load) {
    check(key instanceof Uint8Array && key.length===32,"key");
    const page=floor(snapshot.refs.length/REF,i=>compare(snapshot.refs,i*REF,key,0)<=0);
    if(page<0) return null;
    const bytes=readPage(snapshot,page,sha,load), v=view(bytes);
    const k=floor((bytes.length-HDR)/ROW,j=>compare(bytes,HDR+j*ROW,key,0)<=0);
    const pos=HDR+k*ROW;
    if(k<0 || compare(bytes,pos,key,0)!==0) return null;
    const offset=v.getBigUint64(pos+64,true),len=v.getUint32(pos+72,true);
    const ranges=snapshot.plans.map(s=>{
      const a=view(s.table);
      const ix=floor(s.table.length/SEG,j=>a.getBigUint64(j*SEG,true)<=offset);
      check(ix>=0 && offset+BigInt(len)<=a.getBigUint64(ix*SEG+8,true),"detached");
      return {segment:ix,start:Number(offset-a.getBigUint64(ix*SEG,true)),length:len};
    });
    return {row:page*PAGE+k,offset:String(offset),packed:hex(bytes.subarray(pos+32,pos+64)),ranges};
  };
}
// One interruption at a uniformly selected payload byte. No ZIP headers
// charged. Re-sending prefix of current unit only; no recovery validation I/O.
function retry(plan,total) {
  const v=view(plan.table);
  const penalty=n=>n*(n-1n)/2n;
  const windows=[0n,1048576n,262144n];
  let max=0,normal=0,over=0n;
  const costs=windows.map(window=>{
    let mass=0n;
    for(let i=0;i<plan.table.length;i+=SEG) {
      const n=v.getBigUint64(i+8,true)-v.getBigUint64(i,true);
      if(!window) {
        max=Math.max(max,Number(n));
        if(n<=BigInt(plan.cap)) normal=Math.max(normal,Number(n)); else over+=n;
      }
      mass+=window?(n/window)*penalty(window)+penalty(n%window):penalty(n);
    }
    return Number((mass+total/2n)/total);
  });
  return {capMiB:plan.cap/MiB,max,normal,exceptionBytes:String(over),
    meanRepeatedBytes:{member:costs[0],oneMiB:costs[1],quarterMiB:costs[2]}};
}
function exercise(sha,expected) {
  const set=build(MAX_ROWS,sha);
  check(anchor(set,sha)===expected.pin,"different model");
  const find=open(set,sha,expected.pin);
  const requested=new Set([0,1,2,3,4,5,6,7,8,PAGE-1,PAGE,PAGE+1,2*PAGE-1,
    2*PAGE,MAX_ROWS-1,Math.floor((MAX_ROWS-1)/PAGE)*PAGE,200000]);
  for(const plan of set.plans) {
    const t=view(plan.table);
    for(const i of [Math.floor(plan.table.length/(2*SEG)),plan.table.length/SEG-1]){
      const row=t.getUint32(i*SEG+16,true);
      requested.add(row-1);requested.add(row);
    }
  }
  const bytes=new Map();
  let total=0n,above=0;
  for(let i=0;i<MAX_ROWS;i++) {
    if(requested.has(i)) bytes.set(i,total);
    total+=BigInt(record(i).bytes);
  }
  let reads=0,readBytes=0,maxRead=0;
  const load=(first,count,offset,n)=>{
    reads++;readBytes+=n;maxRead=Math.max(n,maxRead);
    return generate(first,count,offset);
  };
  for(const [row,offset] of bytes) {
    const original=generate(row,1,offset);
    const prior=reads;
    const value=find(original.slice(HDR,HDR+32),load);
    check(reads===prior+1 && row===value.row && value.offset===String(offset) &&
      value.packed===hex(original.subarray(HDR+32,HDR+64)),"result");
    if(offset>4294967295n) above++;
    for(const [j,r] of value.ranges.entries()) {
      const v=view(set.plans[j].table),s=r.segment*SEG;
      check(v.getUint32(s+16,true)<=row &&
        v.getUint32(s+16,true)+v.getUint32(s+20,true)>row &&
        v.getBigUint64(s,true)+BigInt(r.start)===offset &&
        r.length===view(original).getUint32(HDR+72,true),"range");
    }
  }
  for(const [j,plan] of set.plans.entries()) {
    const single=open({...set,plans:[plan]},sha,expected.layouts[j].layoutPin);
    const key=generate(MAX_ROWS-1,1,0n).slice(HDR,HDR+32);
    check(JSON.stringify(single(key,generate).ranges)===JSON.stringify([find(key,generate).ranges[j]]),"single layout");
  }
  const missing=generate(PAGE,1,0n).slice(HDR,HDR+32);
  missing[31]^=1;
  for(const key of [missing,new Uint8Array(32).fill(255),new Uint8Array(32)]) {
    const prior=reads;
    check(find(key,load)===null && reads-prior<=1,"absence");
  }
  return {hits:bytes.size,above4GiB:above,misses:3,reads,readBytes,maxRead,
    costs:set.plans.map(s=>retry(s,set.total))};
}
module.exports={open,exercise};
if(require.main===module) {
  const sha=x=>require("node:crypto").createHash("sha256").update(x).digest();
  const actual=exercise(sha,require("./inventory.json"));
  require("node:assert/strict").deepStrictEqual(actual,require("./inventory_lookup.json"));
  console.log(JSON.stringify(actual,null,2));
}
