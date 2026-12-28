"use strict";
// Standalone lab, synthetic descriptors only. No career paths or engine imports.
// Offsets are relative to the concatenated STORED payload, excluding ZIP headers.
const MiB=1048576, LIMIT=256*MiB, ROW=84, HDR=32, PAGE=768, REF=80, SEG=24;
const MAX_ROWS=400000, MAX_SEG=8192, MAGIC=0x30384c53;
const check=(v,m)=>{if(!v) throw Error(m);};
const view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength);
const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
function compare(a,p,b,q) {
  for(let i=0;i<32;i++) if(a[p+i]!==b[q+i]) return a[p+i]-b[q+i];
  return 0;
}
function mix(x) {
  x=Math.imul(x^(x>>>16),0x7feb352d);
  x=Math.imul(x^(x>>>15),0x846ca68b);
  return (x^(x>>>16))>>>0;
}
function record(i) {
  // Fixed boundary witnesses plus mixed small, medium and large bodies.
  const h=mix(i+653), at=i%100;
  const bytes=i<8 ? [16,64,256][Math.floor(i/3)]*MiB+i%3-1 :
    at<85?128+h%8192:at<99?8192+h%262144:262144+h%4718592;
  return {bytes,raw:bytes*(1+h%4),codec:h%8===0?2:1};
}
function generate(first,count,offset) {
  const b=new Uint8Array(HDR+count*ROW),v=view(b);
  v.setUint32(0,MAGIC,true); v.setUint32(4,first,true); v.setUint32(8,count,true);
  v.setUint32(12,ROW,true); v.setBigUint64(16,offset,true);
  for(let j=0;j<count;j++) {
    const p=HDR+j*ROW,i=first+j,{bytes,raw,codec}=record(i);
    // Sorted, synthetic 32-byte keys. No claim to hash absent blob bodies.
    v.setUint32(p,10007*i+mix(i)%10007,false);
    for(let k=1;k<16;k++) v.setUint32(p+4*k,mix(16*i+k),false);
    v.setBigUint64(p+64,offset,true);
    v.setUint32(p+72,bytes,true);v.setUint32(p+76,raw,true);v.setUint8(p+80,codec);
    offset+=BigInt(bytes);
  }
  v.setBigUint64(24,offset,true);
  return b;
}
function split(cap) {
  const table=new Uint8Array(SEG*MAX_SEG),v=view(table);
  let fill=0,first=0,index=0,start=0n,count=0,oversized=0,max=0;
  function flush() {
    if(!fill) return;
    check(index<MAX_SEG,"segment budget");
    const at=index++*SEG;
    v.setBigUint64(at,start,true);v.setBigUint64(at+8,start+BigInt(fill),true);
    v.setUint32(at+16,first,true);v.setUint32(at+20,count-first,true);
    if(fill>cap){check(count-first===1,"not isolated");oversized++;}
    max=Math.max(fill,max);
    start+=BigInt(fill);first=count;fill=0;
  }
  return {
    add(n) {
      check(Number.isSafeInteger(n)&&n>0&&n<=LIMIT,"packed limit");
      if(fill+n>cap) flush();
      fill+=n;count++;
      if(fill>=cap) flush();
    },
    finish(){flush();return {cap,table:table.slice(0,index*SEG),oversized,max};}
  };
}
function build(n,sha) {
  check(Number.isInteger(n) && n>0 && n<=MAX_ROWS,"row budget");
  const plans=[16,64,256].map(x=>split(x*MiB));
  const refs=new Uint8Array(Math.ceil(n/PAGE)*REF),d=view(refs);
  let offset=0n,jsonBytes=-1,highOffsets=0,over64=null,over128=null;
  for(let i=0;i<n;i+=PAGE) {
    const page=generate(i,Math.min(PAGE,n-i),offset),p=view(page),r=(i/PAGE)*REF;
    refs.set(page.subarray(HDR,HDR+32),r);refs.set(sha(page),r+32);
    d.setBigUint64(r+64,offset,true);d.setBigUint64(r+72,p.getBigUint64(24,true),true);
    for(let k=HDR;k<page.length;k+=ROW) {
      const len=p.getUint32(k+72,true),codec=page[k+80]===1?"zlib":"xz";
      for(const plan of plans) plan.add(len);
      // v1 blob-only contribution to pre-existing entries + initially empty blobs.
      const id=hex(page.subarray(k,k+32)),packed=hex(page.subarray(k+32,k+64));
      const size=JSON.stringify({path:"blobs/"+id,size:len,sha256:packed}).length+
        JSON.stringify({digest:id,codec,packed_size:len,packed_sha256:packed}).length+2;
      check(size===353+String(len).length*2+codec.length,"length oracle");
      jsonBytes+=size;
      const ordinal=i+(k-HDR)/ROW+1;
      if(!over64 && jsonBytes>64*MiB) over64=ordinal;
      if(!over128 && jsonBytes>128*MiB) over128=ordinal;
      // Lower bound, ignoring the three preceding v1 metadata members.
      if(offset+BigInt(100*(ordinal-1))>2147483647n) highOffsets++;
      offset+=BigInt(len);
    }
    check(offset===p.getBigUint64(24,true),"writer offset");
  }
  return {refs,n,total:offset,jsonBytes,over64,over128,highOffsets,plans:plans.map(x=>x.finish())};
}
function anchor(set,sha) {
  return hex(sha(JSON.stringify(["SL08",set.n,String(set.total),ROW,PAGE,hex(sha(set.refs)),
    set.plans.map(x=>[x.cap,hex(sha(x.table))])])));
}
function shape(set) {
  check(Number.isSafeInteger(set.n) && set.n>0 && set.n<=MAX_ROWS &&
        set.refs instanceof Uint8Array && typeof set.total==='bigint' &&
        set.refs.length===Math.ceil(set.n/PAGE)*REF && set.total>0n &&
        set.total<=BigInt(set.n)*BigInt(LIMIT),"directory");
  const caps=[16*MiB,64*MiB,256*MiB];
  check(Array.isArray(set.plans) && (set.plans.length===1 || set.plans.length===3),"layouts");
  for(let i=0;i<set.plans.length;i++) {
    const s=set.plans[i];
    check(s && (set.plans.length===1?caps.includes(s.cap):s.cap===caps[i]) &&
          s.table instanceof Uint8Array && s.table.length>0 && s.table.length%SEG===0 &&
          s.table.length<=MAX_SEG*SEG,"layouts");
  }
}
function checkRoot(set,sha,pin) {
  shape(set);
  check(anchor(set,sha)===pin,"anchor");
}
function readPage(set,index,sha,load) {
  const r=index*REF,d=view(set.refs),first=index*PAGE,count=Math.min(PAGE,set.n-first);
  check(Number.isSafeInteger(index)&&index>=0&&count>0,"page number");
  const start=d.getBigUint64(r+64,true),end=d.getBigUint64(r+72,true);
  const bytes=HDR+count*ROW;
  const b=load(first,count,start,bytes);
  check(b instanceof Uint8Array && b.length===bytes,"page size");
  check(compare(set.refs,r+32,sha(b),0)===0,"page hash");
  const v=view(b);
  check(v.getUint32(0,true)===MAGIC && v.getUint32(4,true)===first &&
        v.getUint32(8,true)===count && v.getUint32(12,true)===ROW,"page header");
  check(start===v.getBigUint64(16,true) && end===v.getBigUint64(24,true) &&
        compare(set.refs,r,b,HDR)===0,"page bounds");
  return b;
}
// Independent reader. Consume each row once while walking all three layouts.
function audit(set,sha,pin,load=generate) {
  checkRoot(set,sha,pin);
  const cursors=set.plans.map(s=>({v:view(s.table),pos:0,cap:s.cap,until:0,end:0n,size:0}));
  let previous=null, offset=0n, rows=0;
  for(let j=0;j<set.refs.length/REF;j++) {
    const page=readPage(set,j,sha,load),v=view(page);
    for(let p=HDR;p<page.length;p+=ROW) {
      if(p===HDR) check(!previous || compare(previous,0,page,p)<0,"page order");
      else check(compare(page,p-ROW,page,p)<0,"row order");
      check(v.getBigUint64(p+64,true)===offset,"offset");
      const len=v.getUint32(p+72,true),raw=v.getUint32(p+76,true);
      check(len>0 && len<=LIMIT && raw>0 && raw<=2147483648,"lengths");
      check([1,2].includes(v.getUint32(p+80,true)),"codec");
      for(const c of cursors) {
        if(c.until===rows) {
          check(c.end===offset && c.pos+SEG<=c.v.byteLength,"segment missing");
          check(rows===0 || c.size+len>c.cap,"noncanonical split");
          const start=c.v.getBigUint64(c.pos,true);
          c.end=c.v.getBigUint64(c.pos+8,true);
          const first=c.v.getUint32(c.pos+16,true),count=c.v.getUint32(c.pos+20,true);
          check(start===offset && first===rows && count>0 && count<=set.n-rows &&
                c.end>offset && c.end<=set.total,"segment range");
          c.size=Number(c.end-start);
          check(c.size<=c.cap || (count===1 && c.size===len),"segment overflow");
          c.until=first+count;c.pos+=SEG;
        }
        check(rows+1===c.until?offset+BigInt(len)===c.end:offset+BigInt(len)<c.end,"coverage");
      }
      offset+=BigInt(len);rows++;
    }
    previous=new Uint8Array(page.subarray(-ROW,32-ROW));
    check(v.getBigUint64(24,true)===offset,"page end");
  }
  check(offset===set.total && rows===set.n &&
    cursors.every(c=>c.pos===c.v.byteLength && c.end===offset && c.until===rows),"terminal");
}
function summary(set,sha,pin) {
  const count=set.refs.length/REF;
  const pagesBytes=ROW*set.n+HDR*count;
  const layouts=set.plans.map(({cap,table,oversized,max})=>{
    const v=view(table),segments=table.length/SEG;
    let offset=0n,central=0,local=0;
    // Data first, then index pages and a directory. ASCII 19-byte member
    // names, ZIP_STORED, ZIP64 offsets using the same profile as stage 7.
    function member(len) {
      central+=65+(offset>2147483647n?12:0);
      local+=49;offset+=49n+BigInt(len);
    }
    for(let i=0;i<table.length;i+=SEG) member(v.getBigUint64(i+8,true)-v.getBigUint64(i,true));
    check(offset===set.total+49n*BigInt(segments),"payload sum");
    for(let j=0;j<count;j++) member(HDR+ROW*Math.min(PAGE,set.n-j*PAGE));
    member(set.refs.length+table.length);
    return {segmentMiB:cap/MiB,segments,oversized,max,zipEntries:segments+count+1,
      directory:table.length+set.refs.length,indexBytes:pagesBytes+set.refs.length+table.length,
      central,local,zipOverhead:local+central+98,overPayload:pagesBytes+set.refs.length+table.length+local+central+98,
      segmentTableHash:hex(sha(table)),layoutPin:anchor({...set,plans:[{cap,table}]},sha)};
  });
  return {rows:set.n,total:String(set.total),pages:count,maxPageBytes:HDR+ROW*PAGE,pagesBytes,
    refs:set.refs.length,allLayoutTables:set.plans.reduce((n,x)=>n+x.table.length,0),
    v1:{jsonContribution:set.jsonBytes,over64:set.over64,over128:set.over128,
        blobLocal:100*set.n,blobCentralMin:116*set.n+12*set.highOffsets,blobCentralMax:128*set.n},
    layouts,pin};
}
function experiment(sha,n=MAX_ROWS) {
  check(hex(sha("abc"))==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","SHA-256");
  const set=build(n,sha),pin=anchor(set,sha);
  audit(set,sha,pin);
  return summary(set,sha,pin);
}
module.exports={shape,generate,record,build,anchor,audit,summary,experiment,checkRoot,readPage,split,compare,view,hex,
  HDR,ROW,PAGE,REF,SEG,MiB,LIMIT,MAX_ROWS,MAX_SEG};
if(require.main===module) {
  const sha=x=>require("node:crypto").createHash("sha256").update(x).digest();
  const result=experiment(sha);
  require("node:assert/strict").deepStrictEqual(result,require("./inventory.json"));
  console.log(JSON.stringify(result,null,2));
}
