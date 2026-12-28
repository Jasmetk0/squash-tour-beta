"use strict";
// Optional independent directory verification with zip.js. Test-only region
// list retains packet references, unlike the bounded streaming verifier.
async function verifyDirectory(z,f,api) {
  const regions=[];
  let cur=0;
  for(const block of z.packets(f)) {
    regions.push([cur,block]);cur+=block.length;
  }
  let reads=0,bytes=0;
  class File extends api.Reader {
    constructor(){super(); this.size=cur;}
    async readUint8Array(at,n) {
      if(!Number.isSafeInteger(at)||at<0||!Number.isSafeInteger(n)||n<0||n>1048576)throw Error("unexpected range");
      const end=Math.min(at+n,cur),out=new Uint8Array(end-at);
      reads++;bytes+=out.length;
      for(const [offset,b] of regions) {
        if(offset>=end) break;
        if(offset+b.length<=at)continue;
        out.set(b.subarray(Math.max(at-offset,0),Math.min(b.length,end-offset)),Math.max(0,offset-at));
      }
      return out;
    }
  }
  const reader=new api.ZipReader(new File(),{useWebWorkers:false});
  try {
    const entries=await reader.getEntries();
    if(entries.length!==f.members.length) throw Error("count");
    for(const [i,e] of entries.entries()) {
      const m=f.members[i];
      if(e.filename!=="segments/"+String(i).padStart(6,"0")+".bin" ||
        e.offset!==Number(m.offset)||e.compressionMethod!==0||
        e.compressedSize!==m.body.length*m.repeats||e.uncompressedSize!==e.compressedSize ||
        e.signature!==z.reader(m.local).d(14))throw Error("entry "+i+" "+JSON.stringify(e).slice(0,600));
    }
    return {checked:entries.length,reads,bytes,offset:entries.at(-1).offset};
  }finally{await reader.close();}
}
module.exports=verifyDirectory;
if(require.main===module) {
  const z=require("./zip64.cjs");
  const sha=x=>require("node:crypto").createHash("sha256").update(x).digest("hex");
  const f=z.fixture(sha,require("node:zlib").crc32);
  import("@zip.js/zip.js").then(async api=>{
    const report=await verifyDirectory(z,f,api);
    console.log(JSON.stringify(report));
  }).catch(e=>{console.error(e);process.exitCode=1;});
}
