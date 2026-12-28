"use strict";
const z=require("./zip64.cjs");
function tests(sha,crc) {
  const f=z.fixture(sha,crc,true);
  const parts=[...z.packets(f)],small=z.verify(f,parts.values(),sha,crc);
  const whole=sha.create();
  for(const p of parts) whole.update(p);
  const digest=whole.hex();
  let refused=0;
  function deny(why,edit) {
    const list=parts.map(b=>b.slice()),manifest={...f.manifest};
    edit(list,manifest);
    try {z.verify({manifest},list.values(),sha,crc);}
    catch(e){if(e.message!==why) throw Error(why+" got "+e.message);refused++;return;}
    throw Error("accepted "+why);
  }
  const flip=(i,j)=>a=>{a[i][j]^=1;};
  for(const where of [6,8,28]) deny("local flags",flip(0,where));
  deny("name",flip(0,30));
  deny("name",a=>a[2]=a[0]);
  deny("member size",flip(0,18));
  deny("tile digest",flip(1,0));
  deny("crc",flip(0,14));
  deny("tail digest",flip(5,0));
  for(const where of [8,10,16,20,24,34,38,46]) deny("central",flip(6,where));
  deny("offset32",flip(7,42));
  for(const where of [4,16,24,32,40,48,56,64,76,88,92,96]) deny("footer",flip(9,where));
  deny("packet",a=>a.pop());
  deny("trailing",a=>a.push(a[0]));
  deny("central size",a=>a[7]=a[7].slice(0,-1));
  deny("length",a=>a[1]=a[1].slice(1));
  deny("count",(_,m)=>m.count=65535);
  deny("size",(_,m)=>m.tileCount=257);
  deny("packet",a=>a[0]=new Uint8Array(262145));
  const offsets=[2147483647n,2147483648n,4294967295n,4294967296n,4294967297n,9007199254740993n];
  for(const n of offsets) {
    const h=z.headers(7,32,123,n).central, r=z.reader(h),wide=n>2147483647n;
    const pos=wide?r.q(h.length-8):BigInt(r.d(42));
    if(pos!==n || r.u(30)!==(wide?12:0) || (wide && r.d(42)!==0xffffffff))
      throw Error("offset");
    const end=z.reader(z.tail(65,n,2048));
    if(end.q(48)!==n || end.q(64)!==n+2048n) throw Error("locator");
  }
  return {small,digest,refused,offsets:offsets.map(String)};
}
module.exports=tests;
if(require.main===module) {
  const {createHash}=require("node:crypto"), crc=require("node:zlib").crc32;
  const sha=x=>createHash("sha256").update(x).digest("hex");
  sha.create=()=>{const h=createHash("sha256");return {update:b=>h.update(b),hex:()=>h.digest("hex")};};
  const result=tests(sha,crc);
  const assert=require("node:assert/strict");
  assert.deepStrictEqual(result,require("./zip64_small.json"));
  console.log(JSON.stringify(result,null,2));
  if(process.argv.includes("--full")) {
    const f=z.fixture(sha,crc),hash=sha.create();
    const large=z.verify(f,z.packets(f),sha,crc,b=>hash.update(b));
    assert.deepStrictEqual(large,require("./zip64_large.json"));
    console.log(JSON.stringify({large,fullArchiveSHA256:hash.hex(),peakRSSKiB:process.resourceUsage().maxRSS},null,2));
  }
}
