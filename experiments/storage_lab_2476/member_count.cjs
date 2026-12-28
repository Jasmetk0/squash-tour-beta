"use strict";
// Count-only ZIP64 probe. Synthetic member names are not L5 content digests.
// Each file contains a single byte. The random-access view retains no members.
const {reader,tail}=require("./zip64.cjs");
const check=(v,m)=>{if(!v) throw Error(m);};
const L=101,C=116,END=98,MAX=400000;
function fixture(n,crc) {
  check(Number.isSafeInteger(n)&&n>0&&n<=MAX,"fixture limit");
  const byte=Uint8Array.of(120),sum=crc(byte,0)>>>0;
  check(sum===0x8cdc1683,"crc32");
  const base=n*L,size=base+n*C+END,footer=tail(n,BigInt(base),n*C);
  const local=new Uint8Array(L),central=new Uint8Array(C);
  for(const [b,pos] of [[local,4],[central,6]]) {
    const v=new DataView(b.buffer);
    v.setUint32(0,pos===4?0x04034b50:0x02014b50,true);
    v.setUint16(4,45,true);
    v.setUint16(pos,45,true);
    v.setUint16(pos+8,33,true);
    v.setUint32(pos+10,sum,true);
    v.setUint32(pos+14,1,true); v.setUint32(pos+18,1,true);
    v.setUint16(pos+22,70,true);
    b.set(Uint8Array.from("blobs/"+"0".repeat(64),c=>c.charCodeAt(0)),pos===4?30:46);
  }
  local[L-1]=120;
  function read(at,length) {
    check(Number.isSafeInteger(at)&&at>=0 && at<=size &&
          Number.isSafeInteger(length)&&length>=0 && length<=64*1024*1024,"range");
    const end=Math.min(at+length,size),out=new Uint8Array(end-at),v=new DataView(out.buffer);
    let p=at;
    while(p<end) {
      if(p>=size-END) {
        out.set(footer.subarray(p-size+END,end-size+END),p-at); break;
      }
      const cd=p>=base, width=cd?C:L, rel=cd?p-base:p;
      const i=Math.floor(rel/width),inside=rel%width,k=Math.min(width-inside,end-p);
      const b=cd?central:local,full=inside===0 && k===width;
      const dst=full?out:b,off=full?p-at:0;
      if(full) dst.set(b,off);
      if(cd) (full?v:new DataView(b.buffer)).setUint32(off+42,i*L,true);
      let value=i;
      for(let j=0;j<6;j++) {
        const d=value&15;value>>>=4;
        dst[off+(cd?115:99)-j]=d<10?48+d:87+d;
      }
      if(!full) out.set(b.subarray(inside,inside+k),p-at);
      p+=k;
    }
    return out;
  }
  return {size,read};
}
function scan(file) {
  const b=file.read(file.size-END,END),v=reader(b);
  const n=v.q(32),start=v.q(48);
  check(v.d(0)===0x06064b50 && v.q(4)===44n && v.d(16)===0 && v.d(20)===0 &&
        v.q(24)===n && n>0n && n<=BigInt(MAX),"count");
  const classic=Math.min(65535,Number(n));
  check(v.d(56)===0x07064b50 && v.d(60)===0 && v.d(72)===1 &&
    v.d(76)===0x06054b50 && v.d(80)===0 && v.u(84)===classic && v.u(86)===classic &&
    v.d(92)===0xffffffff && v.u(96)===0,"sentinel");
  check(v.q(40)===n*116n && v.d(88)===Number(v.q(40)) && start===101n*n &&
        v.q(64)===start+v.q(40) && v.q(64)+98n===BigInt(file.size),"directory");
  const count=Number(n),page=512;
  let visits=0;
  for(let i=0;i<count;i+=page) {
    const m=Math.min(page,count-i),a=file.read(i*L,m*L),b=file.read(Number(start)+i*C,m*C);
    const x=reader(a),y=reader(b);
    for(let j=0;j<m;j++) {
      const l=j*L,c=j*C;
      check(x.d(l)===0x04034b50 && x.u(l+4)===45 && !x.d(l+6) &&
        x.d(l+14)===0x8cdc1683 && x.d(l+18)===1 && x.d(l+22)===1 && x.u(l+26)===70 &&
        !x.u(l+28) && a[l+100]===120,"local");
      check(y.d(c)===0x02014b50 && y.u(c+4)===45 && !y.d(c+30) && !y.d(c+34) &&
        !y.d(c+38) && y.d(c+42)===(i+j)*L,"pointer");
      for(let k=0;k<26;k++) check(a[l+4+k]===b[c+6+k],"mirror");
      const name="blobs/"+(i+j).toString(16).padStart(64,"0");
      for(let k=0;k<70;k++) check(a[l+30+k]===name.charCodeAt(k) && a[l+30+k]===b[c+46+k],"name");
      visits++;
    }
  }
  return {count:visits,classic,bytes:file.size,centralBytes:Number(v.q(40)),pairBuffers:page*(L+C)};
}
function test(crc) {
  const result=[65534,65535,65536,MAX].map(n=>scan(fixture(n,crc)));
  let rejected=0;
  function deny(reason,i,atEnd=true) {
    const f=fixture(65536,crc);
    const pos=atEnd?f.size-END+i:i;
    const read=(at,n)=>{const a=f.read(at,n);if(pos>=at && pos<at+a.length)a[pos-at]^=1;return a;};
    try{scan({size:f.size,read});}catch(e){check(e.message===reason,"wrong error");rejected++;return;}
    throw Error("not rejected");
  }
  for(const [m,i] of [["count",32],["count",24],["sentinel",84],["sentinel",86],["directory",40],["directory",64]]) deny(m,i);
  deny("local",8,false);deny("name",36,false);
  deny("pointer",65536*L+42,false);deny("mirror",65536*L+10,false);
  return {result,rejected};
}
function classicLimit(crc) {
  const f=fixture(65535,crc), end=f.size-END;
  const footer=f.read(f.size-22,22);
  new DataView(footer.buffer).setUint32(16,65535*L,true);
  return {size:end+22,read(at,length) {
    const b=f.read(at,Math.min(length,end+22-at));
    if(at+b.length>end) b.set(footer.subarray(Math.max(0,at-end),at+b.length-end),Math.max(0,end-at));
    return b;
  }};
}
async function independent(api,crc,n,legacy=false) {
  if(legacy) check(n===65535,"classic boundary");
  const f=legacy?classicLimit(crc):fixture(n,crc);
  let largestRequest=0,calls=0;
  class File extends api.Reader {
    constructor(){super();this.size=f.size;}
    async readUint8Array(at,len){calls++;largestRequest=Math.max(largestRequest,len);return f.read(at,len);}
  }
  const zr=new api.ZipReader(new File(),{useWebWorkers:false});
  let i=0;
  try {
    for await(const e of zr.getEntriesGenerator()) {
      check(e.offset===i*L && e.filename==="blobs/"+i.toString(16).padStart(64,"0") &&
            e.uncompressedSize===1 && e.compressedSize===1 && e.signature===0x8cdc1683,"external");
      i++;
    }
    check(i===n,"wrapped count");
    return {n,legacy,calls,largestRequest};
  } finally {await zr.close();}
}
module.exports={fixture,scan,test,independent};
if(require.main===module) {
  const crc=require("node:zlib").crc32,report=test(crc);
  require("node:assert/strict").deepStrictEqual(report,require("./member_count.json"));
  console.log(JSON.stringify(report,null,2));
  if(process.argv.includes("--external")) import("@zip.js/zip.js").then(async api=>{
    console.log(await independent(api,crc,65535,true));
    for(const n of [65535,65536,400000]) console.log(await independent(api,crc,n));
  }).catch(e=>{console.error(e);process.exitCode=1;});
}
