"use strict";
// Offline lab for trusted test inputs only. All offsets are bytes.
// Never open a career or use this as a parser for imported archives.
const check = (v, why) => { if (!v) throw new Error(why); };
const json = JSON.stringify;
const encode = s => {
  const b = unescape(encodeURIComponent(s));
  const result = new Uint8Array(b.length);
  for (let i=0; i<b.length; i++) result[i]=b.charCodeAt(i);
  return result;
};
function decode(bytes) {
  const chunks = [];
  for (let i=0; i<bytes.length; i+=8192)
    chunks.push(String.fromCharCode(...bytes.subarray(i,i+8192)));
  return decodeURIComponent(escape(chunks.join("")));
}
function join(parts) {
  const result = new Uint8Array(parts.reduce((n,p)=>n+p.length,0));
  let i=0;
  for (const p of parts) { result.set(p,i); i+=p.length; }
  return result;
}
const equal = (a,b) => a.length===b.length && a.every((v,i)=>v===b[i]);
function reject(why, fn) {
  try { fn(); }
  catch(e) { if(e.message===why) return; throw e; }
  throw Error("not rejected: "+why);
}

function experiment(pako, hash, legacy) {
  const zip = b => pako.deflate(b,{level:6});
  check(hash(encode("abc"))==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","SHA-256");
  const frame = raw => {
    const body = zip(raw);
    return {body,meta:[raw.length,body.length,hash(raw),hash(body)]};
  };
  function inflate(body, [n,m,id,packed]) {
    check(body.length===m && hash(body)===packed,"packed mismatch");
    const plain=pako.inflate(body);
    check(plain.length===n && hash(plain)===id,"raw mismatch");
    return plain;
  }
  function oldFixture() {
    check(hash(legacy)==="095c431339fa2ffc020a2fb4c630fb861ff0a5d610344d41ce0cff0148cd1594","fixture changed");
    const s=decode(legacy);
    const raw=encode(s.slice(s.indexOf("{",s.indexOf('\n  "result": ')),s.lastIndexOf("\n  }")+4));
    // Byte offsets pinned to the exact version above. No JSON numeric rewrites.
    const cuts=[0,623,28183,28205,29756,29777,36000,36004];
    const pieces=cuts.slice(1).map((stop,i)=>raw.slice(cuts[i],stop));
    const values=JSON.parse(decode(raw));
    const keys=["rally_log","timeline_log","stamina_log"];
    for(const [i,key] of keys.entries())
      check(json(JSON.parse(decode(pieces[2*i+1])))===json(values[key]),"wrong slice");
    const logs=[pieces[1],pieces[3],pieces[5]];
    const hot=join([pieces[0],pieces[2],pieces[4],pieces[6]]);
    const parts=[hot,...logs].map(frame);
    const [h,r,t,b]=parts.map(f=>inflate(f.body,f.meta));
    const restored=join([h.slice(0,623),r,h.slice(623,645),t,h.slice(645,666),b,h.slice(666)]);
    check(equal(raw,restored),"legacy bytes");
    reject("packed mismatch",()=>inflate(parts[1].body,parts[2].meta));
    return {resultSHA256:hash(raw),resultBytes:raw.length,wholeZlib:zip(raw).length,
      rawRanges:[hot,...logs].map(p=>p.length),zlibRanges:parts.map(p=>p.body.length),
      hotAndJoinedLogsZlib:parts[0].body.length+zip(join(logs)).length};
  }

  const prefix=encode('{"accepted":[');
  const suffix=encode('],"authorities":["sample"],"schema_version":"synthetic.lab"}');
  const comma=encode(",");
  function row(i) {
    // Deterministic varied payloads. No sporting simulation or match rules.
    const rounds = i===43 ? 200 : 32+((i*37)%43);
    const events=Array.from({length:rounds},(_,j)=>{
      const tag=hash(encode("lab/"+i+"/"+j));
      return {id:j,stamp:tag,server:j%2,clock:17*j+(i%7),state:[1000-j-i,910-j,864-i],
        info:{sample:tag.slice(0,15),profile:"synthetic",reason:"not a simulated result"}};
    });
    const trace=events.map(e=>({id:e.id,stamp:hash(encode(e.stamp)),from:e.clock,to:e.clock+9}));
    const stamina=events.map(e=>({id:e.id,remaining:e.state,context:e.info.sample}));
    return encode(json({match_id:"m"+i,players:[2*i,2*i+1],status:"fixture",
      note:'č • "},\\"accepted\\":[" 🏸',rally_log:events,timeline_log:trace,stamina_log:stamina}));
  }
  const rows=Array.from({length:80},(_,i)=>row(i));
  function logical(records) {
    return join([prefix,...records.flatMap((r,i)=>i?[comma,r]:[r]),suffix]);
  }
  const original=logical(rows), eventId=hash(original);
  const baseline=frame(original);
  check(equal(inflate(baseline.body,baseline.meta),original),"baseline");
  function project(raw) {
    const record=JSON.parse(decode(raw));
    return [record.match_id,record.players,record.status,record.rally_log.length,hash(raw)];
  }
  const sourceProjection=rows.map(project);
  function pack(width,cap) {
    const blocks=[], index=[];
    let group=[], size=0;
    function flush() {
      if(!group.length) return;
      blocks.push(frame(join(group)));
      group=[]; size=0;
    }
    for (const raw of rows) {
      if(group.length>=width || size+raw.length>cap) flush();
      index.push([...project(raw),blocks.length,size,raw.length]);
      group.push(raw);
      size+=raw.length;
    }
    flush();
    const meta={kind:"lab-slot-1",eventId,prefix:decode(prefix),suffix:decode(suffix),
      index,blocks:blocks.map(b=>b.meta)};
    const directory=zip(encode(json(meta)));
    const bytes=join([directory,...blocks.map(f=>f.body)]);
    // The following fixed-size descriptor must be outside the untrusted ranges.
    // 32 digest bytes plus one 32-bit directory length for this bounded slot.
    return {bytes,pin:{id:hash(directory),length:directory.length}};
  }
  function open({bytes,pin}) {
    const directory=bytes.subarray(0,pin.length);
    check(directory.length===pin.length && hash(directory)===pin.id,"directory mismatch");
    const meta=JSON.parse(decode(pako.inflate(directory)));
    check(meta.kind==="lab-slot-1" && meta.eventId===eventId,"wrong event");
    let offset=pin.length;
    const offsets=meta.blocks.map(([,m])=>{const start=offset; offset+=m;return start;});
    check(offset===bytes.length,"extent");
    const byId=new Map(meta.index.map(entry=>[entry[0],entry]));
    check(byId.size===meta.index.length,"duplicate");
    let current=0, nextByte=0;
    for(const entry of meta.index) {
      const k=entry[5],start=entry[6],n=entry[7];
      if (nextByte===meta.blocks[current][0]) {current++;nextByte=0;}
      check(current<meta.blocks.length && k===current && start===nextByte &&
        Number.isSafeInteger(n) && n>0 && n<=meta.blocks[k][0]-start,"range");
      nextByte+=n;
    }
    check(current===meta.blocks.length-1 && nextByte===meta.blocks[current][0],"incomplete");
    function query(ids) {
      const byBlock=new Map(), result=new Map();
      for(const id of ids) {
        const entry=byId.get(id);
        check(entry,"unknown match");
        const block=entry[5];
        if(!byBlock.has(block)) byBlock.set(block,[]);
        byBlock.get(block).push(entry);
      }
      let packed=0,expanded=0,largest=0;
      for(const [k,entries] of byBlock) {
        const pos=offsets[k], spec=meta.blocks[k];
        const raw=inflate(bytes.subarray(pos,pos+spec[1]),spec);
        packed+=spec[1]; expanded+=raw.length; largest=Math.max(largest,raw.length);
        for (const entry of entries) {
          const [, , , , , ,start,n]=entry;
          const part=raw.slice(start,start+n);
          check(part.length===n && json(project(part))===json(entry.slice(0,5)),"detached");
          result.set(entry[0],part);
        }
      }
      return {records:ids.map(id=>result.get(id)),cost:[byBlock.size,packed,expanded,largest]};
    }
    function rebuild() {
      const records=query(meta.index.map(e=>e[0])).records;
      const raw=join([encode(meta.prefix),...records.flatMap((r,i)=>i?[comma,r]:[r]),encode(meta.suffix)]);
      check(hash(raw)===meta.eventId && equal(raw,original),"round trip");
    }
    return {query,rebuild,meta};
  }
  function exercise(width,cap) {
    const blob=pack(width,cap);
    const rt=open(blob);
    check(json(rt.meta.index.map(e=>e.slice(0,5)))===json(sourceProjection),"projection");
    rt.rebuild();
    const sample=ids=>{
      const q=rt.query(ids.map(i=>"m"+i));
      check(q.records.every((record,i)=>equal(record,rows[ids[i]])),"lookup");
      return q.cost;
    };
    const tests={
      single:sample([39]),outlier:sample([43]),
      scattered:sample(Array.from({length:10},(_,i)=>i*8+7)),
      adjacent:sample(Array.from({length:10},(_,i)=>i+32)),
      repeated:sample([39,39,39]),
      all:sample(rows.map((_,i)=>i))
    };
    reject("unknown match",()=>rt.query(["foreign"]));
    function flip(i) {
      const bytes=blob.bytes.slice();
      bytes[i]^=1;
      return {...blob,bytes};
    }
    reject("directory mismatch",()=>open(flip(0)));
    reject("extent",()=>open({...blob,bytes:blob.bytes.slice(0,-1)}));
    const broken=open(flip(blob.bytes.length-1));
    if(rt.meta.blocks.length>1) broken.query(["m0"]);
    reject("packed mismatch",()=>broken.query(["m79"]));
    // Test a writer bug with an otherwise valid directory digest.
    const changed=JSON.parse(json(rt.meta));
    changed.index[0][3]++;
    const dir=zip(encode(json(changed)));
    const detached=open({pin:{id:hash(dir),length:dir.length},
      bytes:join([dir,blob.bytes.subarray(blob.pin.length)])});
    reject("detached",()=>detached.query(["m0"]));
    changed.index[0][6]++;
    const shifted=zip(encode(json(changed)));
    reject("range",()=>open({pin:{id:hash(shifted),length:shifted.length},
      bytes:join([shifted,blob.bytes.subarray(blob.pin.length)])}));
    // Equal weight per record. These are counts derived from the verified layout,
    // with an initially empty directory cache for each individual request.
    const metadataRaw=encode(json(rt.meta)).length;
    function stats(pos,base) {
      const costs=rt.meta.index.map(e=>rt.meta.blocks[e[5]][pos]+base).sort((a,b)=>a-b);
      return {mean:Math.round(costs.reduce((sum,n)=>sum+n,0)/costs.length),
        p95:costs[Math.ceil(costs.length*0.95)-1],max:costs.at(-1)};
    }
    const coldDetail={packed:stats(1,blob.pin.length+36),expanded:stats(0,metadataRaw)};
    return {width,cap:Number.isFinite(cap)?cap:null,blocks:rt.meta.blocks.length,
      stored:blob.bytes.length+36,directory:blob.pin.length+36,
      metadataRaw,coldDetail,tests};
  }
  return {legacy:oldFixture(),synthetic:{eventId,logicalBytes:original.length,
    baselinePacked:baseline.body.length,variants:[
      ...[1,2,4,8,16,80].map(n=>exercise(n,Infinity)),exercise(80,64*1024)
    ]}};
}

module.exports=experiment;

if (require.main===module) {
  const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
  const source=fs.readFileSync(path.resolve(__dirname,"../../tests/fixtures/matches/legacy_engine_v8.json"));
  const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
  // Use the exact pako 2.1.0 bundle outside the repo. No production dependency.
  const codec=process.argv[2] ? require(path.resolve(process.argv[2])) : require("pako");
  const report=experiment(codec,sha,new Uint8Array(source));
  const result=json(report);
  const expected=JSON.parse(fs.readFileSync(path.join(__dirname,"packing.json"),"utf8"));
  check(result===json(expected),"unexpected lab result");
  console.log(JSON.stringify(report,null,2));
}
