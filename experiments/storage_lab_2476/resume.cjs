"use strict";
// Private single-writer staging for ONE pre-bound stream. No file handoff,
// public requests, SQL paths, catalog writes or archive installation.
const {fixture,packets,reframe,verify}=require("./zip64.cjs");
function resume(create,sha,crc) {
  const block=65536, json=JSON.stringify;
  const check=(v,m)=>{if(!v) throw Error(m);};
  let failures=0;
  function deny(reason,fn) {
    try {fn();} catch(e){check(e.message===reason,"expected "+reason+" got "+e.message); failures++;return;}
    throw Error("accepted "+reason);
  }
  function* stream(f) {
    let buf=new Uint8Array(block), n=0;
    for(const src of packets(f)) {
      for(let pos=0;pos<src.length;) {
        const take=Math.min(block-n,src.length-pos);
        buf.set(src.subarray(pos,pos+take),n);
        pos+=take; n+=take;
        if(n===block){yield buf; buf=new Uint8Array(block);n=0;}
      }
    }
    if(n) yield buf.slice(0,n);
  }
  // Resource model in bytes for ONE volume. free already reflects prior writes.
  function space(free,remaining,stage,backup,reserved,floor) {
    const values=[free,remaining,stage,backup,reserved,floor];
    check(values.every(v=>typeof v==="bigint" && v>=0n),"budget");
    check(free>=remaining+stage+backup+reserved+floor,"capacity");
  }
  function range(at,size,total) {
    check(typeof at==="bigint" && at>=0n && typeof total==="bigint" &&
          total<=9223372036854775807n && at<total &&
          Number.isSafeInteger(size) && size>0 && size===Number(total-at>BigInt(block)?BigInt(block):total-at),"range");
    return at+BigInt(size);
  }
  const GiB=1n<<30n;
  space(15n*GiB,4n*GiB,6n*GiB,3n*GiB,GiB,GiB);
  deny("capacity",()=>space(15n*GiB-1n,4n*GiB,6n*GiB,3n*GiB,GiB,GiB));
  deny("budget",()=>space(15n*GiB,-1n,0n,0n,0n,0n));
  for(const n of [4n*GiB-1n,4n*GiB,4n*GiB+1n,9007199254740993n])
    check(range(n,17,n+17n)===n+17n,"wide range");
  deny("range",()=>range(0n,block,1n<<63n));
  const f=fixture(sha,crc,true), ref=sha.create();
  for(const b of stream(f)) ref.update(b);
  const grant={id:"test-1",owner:"operator",target:"copy-9",version:2,instance:"file-1",
    expires:400,total:String(f.total),digest:ref.hex()};
  const binding=sha(json(grant)), initial=sha("prefix:"+binding);
  let db=create();
  db.run("CREATE TABLE state(k INTEGER PRIMARY KEY, binding TEXT, next TEXT, proof TEXT, ready INTEGER)");
  db.run("CREATE TABLE parts(pos TEXT PRIMARY KEY, body BLOB, digest TEXT)");
  db.run("INSERT INTO state VALUES(1,?,'0',?,0)",binding,initial);
  function tx(task) {
    db.run("BEGIN IMMEDIATE");
    try {const r=task();db.run("COMMIT");return r;}
    catch(e){try{db.run("ROLLBACK");}catch{} throw e;}
  }
  let now=1;
  function status(auth=grant) {
    const [bound,next,proof,ready]=db.all("SELECT binding,next,proof,ready FROM state WHERE k=1")[0];
    check(binding===bound && sha(json(auth))===bound,"session");
    check(now<grant.expires,"expired");
    check(/^(0|[1-9][0-9]{0,18})$/.test(next) && BigInt(next)<=f.total,"cursor");
    return {next:BigInt(next),proof,ready};
  }
  const link=(proof,pos,digest)=>sha(json(["ack",binding,proof,String(pos),digest]));
  function put(pos,bytes,digest,fail="") {
    const prev=status();
    check(!prev.ready && pos===prev.next,"sequence");
    const next=range(pos,bytes.length,f.total);
    check(sha(bytes)===digest,"chunk");
    // Separate durable part and acknowledgement simulate a restart in between.
    tx(()=>{
      const now=status();
      check(!now.ready && now.next===pos && now.proof===prev.proof,"changed");
      db.run("INSERT INTO parts VALUES(?,?,?)",String(pos),bytes,digest);
    });
    check(fail!=="tail","unacknowledged");
    tx(()=>{
      const saved=db.all("SELECT body,digest FROM parts WHERE pos=? AND typeof(body)='blob' AND length(body) BETWEEN 1 AND 65536 AND typeof(digest)='text' AND length(digest)=64",String(pos))[0];
      check(saved && saved[1]===digest && sha(saved[0])===digest,"part");
      if(fail==="expire") now=grant.expires;
      const live=status();
      check(!live.ready && live.next===pos && live.proof===prev.proof,"changed");
      db.run("UPDATE state SET next=?,proof=? WHERE k=1 AND binding=? AND next=? AND proof=? AND ready=0",
        String(next),link(prev.proof,pos,digest),binding,String(pos),prev.proof);
      check(db.all("SELECT changes()")[0][0]===1,"cas");
    });
    check(fail!=="lost","ack lost");
    return next;
  }
  function inspect(finish=false) {
    return tx(()=>{
      const {next,proof,ready}=status();
      let p=0n,h=initial,n=0;
      const all=sha.create();
      while(p<next) {
        const row=db.all("SELECT body,digest FROM parts WHERE pos=? AND typeof(body)='blob' AND length(body) BETWEEN 1 AND 65536 AND typeof(digest)='text' AND length(digest)=64",String(p))[0];
        check(row && sha(row[0])===row[1],"damaged");
        h=link(h,p,row[1]);
        all.update(row[0]);
        p=range(p,row[0].length,f.total);
        n++;
      }
      check(p===next && proof===h,"prefix");
      const extra=db.all("SELECT count(*) FROM parts")[0][0]-n;
      if(extra) {
        check(!finish && !ready && extra===1 && next<f.total,"unexpected tail");
        db.run("DELETE FROM parts WHERE pos=?",String(next));
        check(db.all("SELECT changes()")[0][0]===1,"unexpected tail");
      }
      const digest=all.hex();
      status();
      if(finish || ready) {
        check(p===f.total,"incomplete");
        check(digest===grant.digest,"whole");
        if(!ready) db.run("UPDATE state SET ready=1 WHERE k=1");
      }
      return {offset:String(next),n,extra,digest};
    });
  }
  function restart(){db=db.reopen();return inspect();}
  try {
    for(const key of Object.keys(grant)) deny("session",()=>status({...grant,[key]:"changed"}));
    now=grant.expires;
    deny("expired",()=>inspect());
    now=1;
    deny("incomplete",()=>inspect(true));
    let p=0n,i=0;
    for(const b of stream(f)) {
      const digest=sha(b);
      if(!i) {
        deny("sequence",()=>put(1n,b,digest));
        deny("chunk",()=>put(p,b,"bad"));
        deny("range",()=>put(p,b.slice(1),digest));
      }
      if(i===1) {
        deny("expired",()=>put(p,b,digest,"expire"));
        deny("expired",()=>put(p,b,digest));
        deny("expired",()=>inspect(true));
        // Rewind the lab clock only to inspect the failed ACK, never a
        // permitted action on a real expired session.
        now=1;
        check(status().next===p && restart().extra===1,"expired acknowledgement");
      }
      if(i===2) {
        deny("unacknowledged",()=>put(p,b,digest,"tail"));
        const saved=restart();
        check(saved.extra===1 && saved.offset===String(p),"recover tail");
      }
      if(i===4) {
        deny("ack lost",()=>put(p,b,digest,"lost"));
        const recovered=restart();
        deny("sequence",()=>put(p,b,digest));
        p+=BigInt(b.length);
        check(recovered.offset===String(p),"ack");
      } else p=put(p,b,digest);
      if(i===0) {
        db.run("UPDATE parts SET body=zeroblob(65537) WHERE pos='0'");
        deny("damaged",restart);
        const changed=b.slice(); changed[0]^=1;
        db.run("UPDATE parts SET body=? WHERE pos='0'",changed);
        deny("damaged",restart);
        db.run("UPDATE parts SET digest=? WHERE pos='0'",sha(changed));
        deny("prefix",restart);
        // Restore only the disposable fault fixture.
        db.run("UPDATE parts SET body=?,digest=? WHERE pos='0'",b,digest);
        check(restart().offset===String(p),"repair fixture");
      }
      i++;
    }
    // Even an internally consistent altered prefix must fail at final SHA.
    const finalPos=(BigInt(i)-1n)*BigInt(block);
    const [last,old]=db.all("SELECT body,digest FROM parts WHERE pos=? AND typeof(body)='blob' AND length(body) BETWEEN 1 AND 65536 AND typeof(digest)='text' AND length(digest)=64",String(finalPos))[0];
    const altered=last.slice();altered[0]^=1;
    const good=status().proof;
    db.run("UPDATE parts SET body=?,digest=? WHERE pos=?",altered,sha(altered),String(finalPos));
    let proof=initial;
    for(let n=0;n<i;n++){
      const pos=BigInt(n)*BigInt(block);
      proof=link(proof,pos,db.all("SELECT digest FROM parts WHERE pos=?",String(pos))[0][0]);
    }
    db.run("UPDATE state SET proof=?",proof);
    deny("whole",()=>inspect(true));
    check(!status().ready,"premature release");
    db.run("UPDATE parts SET body=?,digest=? WHERE pos=?",last,old,String(finalPos));
    db.run("UPDATE state SET proof=?",good);
    const final=inspect(true);
    check(json(restart())===json(final) && status().ready===1,"recheck");
    deny("sequence",()=>put(p,last,old));
    function* staged() {
      for(let pos=0n;pos<f.total;pos+=BigInt(block)) {
        const row=db.all("SELECT body FROM parts WHERE pos=? AND typeof(body)='blob' AND length(body) BETWEEN 1 AND 65536",String(pos))[0];
        check(row,"part");
        yield row[0];
      }
    }
    const reviewed=tx(()=>{
      check(status().ready===1,"not ready");
      const sha256=sha.create();
      const zip=verify(f,reframe(f,staged()),sha,crc,b=>sha256.update(b));
      check(sha256.hex()===grant.digest,"changed before review");
      return zip.members;
    });
    function* extra(){yield* staged();yield Uint8Array.of(1);}
    function* short(){yield staged().next().value;}
    deny("extra bytes",()=>verify(f,reframe(f,extra()),sha,crc));
    deny("fragment",()=>verify(f,reframe(f,short()),sha,crc));
    return {block,final,failures,reviewed};
  } finally {db.close();}
}
module.exports=resume;

if(require.main===module) {
  const {createHash}=require("node:crypto"),crc=require("node:zlib").crc32;
  const sha=x=>createHash("sha256").update(x).digest("hex");
  sha.create=()=>{const h=createHash("sha256");return {update:b=>h.update(b),hex:()=>h.digest("hex")};};
  const result=resume(require("./horizon.cjs").nodeDriver(),sha,crc);
  require("node:assert/strict").deepStrictEqual(result,require("./resume.json"));
  console.log(JSON.stringify(result,null,2));
}
