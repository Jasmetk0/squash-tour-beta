"use strict";
// Reversible byte measurement on approved ASCII lab fixtures ONLY.
// Do not use this experiment as a general parser or a production codec.
const check=(v,m)=>{if(!v) throw Error(m);};
const same=(a,b)=>a.length===b.length && a.every((v,i)=>v===b[i]);
const bytes=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
const limit=65536;
function encode(s) {
  check(s.length<=limit && /^[ -~]+$/.test(s),"profile");
  const seen=new Map(),output=[];
  let i=0;
  for(const item of s.matchAll(/"[a-f0-9]{64}"/g)) {
    const key=item[0].slice(1,-1);
    while(i<item.index) output.push(s.charCodeAt(i++));
    const ix=seen.get(key)??seen.size;
    output.push(0,ix&255,ix>>>8);
    if(!seen.has(key)) {
      seen.set(key,ix);
      for(let j=0;j<64;j+=2) output.push(parseInt(key.slice(j,j+2),16));
    }
    i+=66;
  }
  while(i<s.length) output.push(s.charCodeAt(i++));
  return Uint8Array.from(output);
}
function decode(b) {
  check(b.length<=limit,"input");
  let s="";
  const seen=[];
  for(let i=0;i<b.length;) {
    if(b[i]!==0) s+=String.fromCharCode(b[i++]);
    else {
      check(i+3<=b.length,"token");
      const ix=b[i+1]+256*b[i+2];
      i+=3;
      check(ix<=seen.length,"index");
      if(ix===seen.length) {
        check(i+32<=b.length,"digest");
        seen.push(Array.from(b.subarray(i,i+32),x=>x.toString(16).padStart(2,"0")).join(""));
        i+=32;
      }
      s+='"'+seen[ix]+'"';
    }
    check(s.length<=limit,"output");
  }
  check(same(encode(s),b),"canonical");
  return s;
}
function measure(frames,deflate,inflate,sha) {
  function zip(b) {
    const packed=deflate(b);
    check(same(inflate(packed,b.length),b),"DEFLATE round trip");
    return packed.length;
  }
  function profile(obj) {
    const s=JSON.stringify(obj), raw=bytes(s), binary=encode(s);
    check(decode(binary)===s && sha(s)===sha(bytes(decode(binary))),"round trip");
    return {raw:raw.length,deflate:zip(raw),dictionary:binary.length,combined:zip(binary)};
  }
  let rejected=0;
  function deny(reason,b) {
    try{decode(b);}catch(e){check(e.message===reason,"reason "+e.message);rejected++;return;}
    throw Error("accepted "+reason);
  }
  deny("token",Uint8Array.of(0));
  deny("index",Uint8Array.of(0,1,0));
  deny("digest",new Uint8Array(34));
  deny("input",new Uint8Array(limit+1));
  deny("canonical",new Uint8Array([...new Uint8Array(35),0,1,0,...new Uint8Array(32)]));
  deny("output",new Uint8Array(35+3*1000));
  const results=frames.map(frame=>{
    const {meta,...rest}=frame;
    const evidence=profile(meta),all=profile(frame),residual=profile(rest);
    return {branch:frame.intent.branch,evidence,all,other:residual,split:evidence.deflate+residual.deflate};
  });
  return {results,rejected};
}
module.exports=measure;
if(require.main===module) {
  const sha=x=>require("node:crypto").createHash("sha256").update(x).digest("hex");
  const zip=require("node:zlib"),samples=[];
  const base=require("./branch_proofs.cjs")(null,sha,x=>samples.push(x));
  require("node:assert/strict").deepStrictEqual(base,require("./branch_proofs.json"));
  const result=measure(samples,b=>zip.deflateRawSync(b,{level:6}),
                       (b,n)=>zip.inflateRawSync(b,{maxOutputLength:n}),sha);
  // Different DEFLATE implementations may produce different sizes.
  console.log(JSON.stringify(result,null,2));
}
