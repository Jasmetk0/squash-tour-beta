"use strict";
// Physical ZIP64 fixture. No engine paths, extraction or user inputs.
const K=256*1024, SIZE=64*1024*1024, MAX=0xffffffff;
const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
const view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength);
const assert=(ok,why)=>{if(!ok) throw Error(why);};
function pack(...pairs) {
  const b=new Uint8Array(pairs.reduce((n,x)=>n+(Array.isArray(x)?x[0]:x.length),0)),v=view(b);
  let p=0;
  for(const x of pairs) {
    if(!Array.isArray(x)){b.set(x,p);p+=x.length;continue;}
    const [n,k]=x;
    assert(BigInt(k)>=0 && BigInt(k)<(1n<<BigInt(8*n)),"packing range");
    if(n===8) v.setBigUint64(p,BigInt(k),true);
    else if(n===4) v.setUint32(p,k,true);
    else v.setUint16(p,k,true);
    p+=n;
  }
  return b;
}
const w=x=>[2,x],d=x=>[4,x],q=x=>[8,x];
function headers(index,size,crc,offset) {
  const name=ascii("segments/"+String(index).padStart(6,"0")+".bin");
  const shared=[w(45),w(0),w(0),w(0),w(33),d(crc>>>0),d(size),d(size),w(name.length)];
  const wide=offset>0x7fffffffn;
  const local=pack(d(0x04034b50),...shared,w(0),name);
  const central=pack(d(0x02014b50),w(45),...shared,w(wide?12:0),w(0),w(0),w(0),d(0),
    d(wide?MAX:Number(offset)),name,...(wide?[w(1),w(8),q(offset)]:[]));
  return {local,central};
}
function tail(count,offset,length) {
  return pack(d(0x06064b50),q(44),w(45),w(45),d(0),d(0),q(count),q(count),q(length),q(offset),
    d(0x07064b50),d(0),q(offset+BigInt(length)),d(1),
    d(0x06054b50),w(0),w(0),w(Math.min(count,65535)),w(Math.min(count,65535)),
    d(length),d(MAX),w(0));
}
function fixture(sha,crc,small=false) {
  const tiles=[17,93].map(seed=>{
    const b=new Uint8Array(K);
    for(let i=0;i<K;i++) b[i]=(i*seed+(i>>>7)+(i>>>14)*3)&255;
    return b;
  });
  const tileCount=small?1:SIZE/K;
  const checks=tiles.map(b=>{
    let c=0;
    for(let j=0;j<tileCount;j++) c=crc(b,c);
    return c>>>0;
  });
  const last=ascii("last member of storage lab 2476\n");
  const count=small?3:65, members=[];
  let offset=0n;
  for(let i=0;i<count;i++) {
    const end=i===count-1, body=end?last:tiles[i%2], repeats=end?1:tileCount;
    const size=body.length*repeats;
    const {local,central}=headers(i,size,end?crc(last,0):checks[i%2],offset);
    members.push({body,repeats,local,central,offset});
    offset+=BigInt(local.length+size);
  }
  const bytes=members.reduce((n,m)=>n+m.central.length,0);
  const footer=tail(count,offset,bytes);
  const total=offset+BigInt(bytes+footer.length);
  const manifest={count,tiles:tiles.map(b=>sha(b)),last:sha(last),tileCount,total:String(total)};
  return {members,footer,offset,total,manifest};
}
function* packets(f) {
  for(const m of f.members) {
    yield m.local;
    for(let j=0;j<m.repeats;j++) yield m.body;
  }
  for(const m of f.members) yield m.central;
  yield f.footer;
}
function equal(a,b) {
  if(a.length!==b.length) return false;
  if((a.byteOffset|b.byteOffset|a.length)%4===0) {
    const x=new Uint32Array(a.buffer,a.byteOffset,a.length/4),y=new Uint32Array(b.buffer,b.byteOffset,b.length/4);
    for(let j=0;j<x.length;j++) if(x[j]!==y[j]) return false;
  } else for(let j=0;j<a.length;j++) if(a[j]!==b[j]) return false;
  return true;
}
function reader(b) {
  const v=view(b);
  return {u:i=>v.getUint16(i,true),d:i=>v.getUint32(i,true),q:i=>v.getBigUint64(i,true)};
}
// This lab's only accepted dialect is its fixed ASCII, STORED, no descriptor
// profile. No general ZIP compatibility or filesystem extraction is implied.
function verify(f,source,sha,crc,tap=()=>{}) {
  const {count,tiles,last,tileCount,total}=f.manifest;
  assert(count>1 && count<=4096 && Number.isSafeInteger(count),"count");
  assert(Number.isSafeInteger(tileCount) && tileCount>=1 && tileCount<=256,"size");
  const cache=[null,null],meta=[],buf=new Uint8Array(K);
  let consumed=0n,chunks=0,bodyBytes=0n,wide=0;
  const read=()=>{
    const item=source.next();
    assert(!item.done && item.value.length>0 && item.value.length<=K,"packet");
    buf.set(item.value);
    const b=buf.subarray(0,item.value.length);
    tap(b);
    chunks++;
    consumed+=BigInt(b.length);
    return b;
  };
  for(let i=0;i<count;i++) {
    const pos=consumed, h=read(), name=ascii("segments/"+String(i).padStart(6,"0")+".bin");
    assert(h.length===30+name.length,"header size");
    const r=reader(h);
    assert(r.d(0)===0x04034b50 && r.u(4)===45 && r.u(6)===0 && r.u(8)===0 &&
           r.u(10)===0 && r.u(12)===33 && r.u(28)===0,"local flags");
    assert(r.u(26)===name.length && equal(h.subarray(30),name),"name");
    const size=r.d(18),expected=r.d(14),end=i===count-1;
    assert(size===r.d(22) && size>0 && size<=(end?K:SIZE) && (end||size===tileCount*K),"member size");
    meta.push({pos,name,fields:h.slice(4,28)});
    let c=0;
    for(let k=0;k<(end?1:tileCount);k++) {
      const b=read();
      assert(b.length===(end?size:K),"length");
      c=crc(b,c);
      bodyBytes+=BigInt(b.length);
      // Exact full comparison against one of two previously SHA-checked
      // payloads. This optimization is specific to the repeating fixture.
      if(end) assert(sha(b)===last,"tail digest");
      else if(cache[i%2]) assert(equal(cache[i%2],b),"tile");
      else {
        assert(sha(b)===tiles[i%2],"tile digest");
        cache[i%2]=b.slice();
      }
    }
    assert((c>>>0)===expected,"crc");
  }
  const cd=consumed;
  for(const {pos,name,fields} of meta) {
    const b=read(),z=reader(b);
    assert(b.length===46+name.length+(pos>0x7fffffffn?12:0),"central size");
    assert(z.d(0)===0x02014b50 && z.u(4)===45 && equal(b.subarray(6,30),fields) &&
      z.u(32)===0 && z.u(34)===0 && z.u(36)===0 && z.d(38)===0 &&
      equal(b.subarray(46,46+name.length),name),"central");
    if(pos>0x7fffffffn) {
      const e=46+name.length;
      assert(z.d(42)===MAX && z.u(30)===12 && z.u(e)===1 && z.u(e+2)===8 && z.q(e+4)===pos,"offset64");
      wide++;
    } else assert(z.u(30)===0 && BigInt(z.d(42))===pos,"offset32");
  }
  const cdEnd=consumed,b=read(),r=reader(b);
  assert(b.length===98 && r.d(0)===0x06064b50 && r.q(4)===44n &&
    r.u(12)===45 && r.u(14)===45 && !r.d(16) && !r.d(20) &&
    r.q(24)===BigInt(count) && r.q(32)===BigInt(count) && r.q(40)===cdEnd-cd &&
    r.q(48)===cd && r.d(56)===0x07064b50 && !r.d(60) && r.q(64)===cdEnd &&
    r.d(72)===1 && r.d(76)===0x06054b50 && !r.d(80) &&
    r.u(84)===count && r.u(86)===count && BigInt(r.d(88))===cdEnd-cd &&
    r.d(92)===MAX && !r.u(96),"footer");
  assert(source.next().done && consumed===BigInt(total),"trailing");
  return {bytes:String(consumed),bodyBytes:String(bodyBytes),chunks,members:count,
    lastOffset:String(meta.at(-1).pos),directoryOffset:String(cd),directoryBytes:Number(cdEnd-cd),
    wide,maxPacket:K,receiveAndCache:K*3,manifest:sha(JSON.stringify(f.manifest))};
}
module.exports={fixture,verify,packets,headers,tail,reader};
// Restore record boundaries from an arbitrary fragmented byte stream.
// The lengths come from the trusted lab layout, never an unchecked ZIP field.
function* reframe(f,fragments) {
  const src=fragments[Symbol.iterator](), out=new Uint8Array(K);
  let b=new Uint8Array(0),p=0;
  for(const record of packets(f)) {
    const n=record.length;
    assert(n>0 && n<=K,"record");
    let received=0;
    while(received<n) {
      if(p===b.length) {
        const part=src.next();
        assert(!part.done && part.value instanceof Uint8Array &&
          part.value.length && part.value.length<=K,"fragment");
        b=part.value;p=0;
      }
      const k=Math.min(n-received,b.length-p);
      out.set(b.subarray(p,p+k),received);
      p+=k;received+=k;
    }
    yield out.subarray(0,n);
  }
  assert(p===b.length && src.next().done,"extra bytes");
}
module.exports.reframe=reframe;
