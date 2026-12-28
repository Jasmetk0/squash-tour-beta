"use strict";
// Closed-history laboratory, synthetic inputs only. No engine, API or DB imports.
// Hash is a standard SHA-256 adapter returning 32 bytes. All payloads use LE.
function laboratory(hash) {
  const N=5258, P=1040, PAGE=4096, FAN=128, DIR=(P+1)*4;
  const ok=(v,s)=>{if(!v) throw Error(s);};
  const utf=s=>{
    ok(/^[\x00-\x7f]*$/.test(s),"ASCII lab tags only");
    return Uint8Array.from(s,c=>c.charCodeAt(0));
  }; // ASCII domain and metadata
  const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
  const digest=o=>hex(hash(utf(JSON.stringify(o))));
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  ok(hex(hash(utf("abc")))==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","SHA");
  let rejected=0;
  function deny(reason,f) {
    try {f();} catch(e) {ok(e.message===reason,"unexpected "+e.message); rejected++; return;}
    throw Error("accepted "+reason);
  }
  // 0 completed, 1 RET, 2 started DQ, 3 WO, 4 pre-start DQ, 5 ABN,
  // 6 suspended, 7 bye. An event can become public after it is saved.
  // Source words: 11 bits per player, 3 status, 1 winning side, 6 delay ticks.
  function source(first,count,branch=0) {
    const data=new Uint8Array(count*4), view=new DataView(data.buffer);
    for(let i=0;i<count;i++) {
      const t=first+i, season=Math.floor(t/N), slot=t%N;
      const a=(t*137+season*19+branch*11)%P;
      const step=1+(Math.floor(t/13)*29+season*23+branch*7)%(P-1);
      const b=(a+step)%P;
      const status=slot%97<7 ? 1+(slot%97) : 0;
      const side=(Math.floor(t/5)+branch)%2;
      const delay=t%17===0 ? 9 : 0;
      view.setUint32(i*4,a|(b<<11)|(status<<22)|(side<<25)|(delay<<26),true);
    }
    return {first,count,data,view};
  }
  function pageHash(level,num,bytes) {
    const buf=new Uint8Array(12+bytes.length);
    const v=new DataView(buf.buffer);
    v.setUint32(0,0x31000000+level,true);
    v.setUint32(4,num,true);
    v.setUint32(8,bytes.length,true);
    buf.set(bytes,12);
    return hash(buf);
  }
  function tree(payload) {
    const levels=[payload];
    let row=payload;
    while(true) {
      const n=Math.ceil(row.length/PAGE);
      const upper=new Uint8Array(32*n);
      for(let j=0;j<n;j++)
        upper.set(pageHash(levels.length-1,j,row.subarray(j*PAGE,(j+1)*PAGE)),j*32);
      if(n===1) return {levels,root:hex(upper)};
      levels.push(upper);
      row=upper;
    }
  }
  function build(src) {
    const sizes=new Uint32Array(P+1);
    let total=0;
    for(let i=0;i<src.count;i++) {
      const x=src.view.getUint32(i*4,true);
      if(((x>>>22)&7)>2) continue;
      const a=x&2047,b=(x>>>11)&2047;
      ok(a<P && b<P && a!==b,"participants");
      sizes[a]++; sizes[b]++; total+=2;
    }
    const payload=new Uint8Array(DIR+total*8);
    const view=new DataView(payload.buffer);
    let offset=0;
    for(let a=0;a<=P;a++) {
      const n=sizes[a]; sizes[a]=offset;
      view.setUint32(a*4,offset,true);offset+=n;
    }
    function emit(a,b,id,flags) {
      const start=DIR+8*sizes[a]++;
      view.setUint32(start,id,true);
      view.setUint32(start+4,b|(flags<<11),true);
    }
    for(let i=0;i<src.count;i++) {
      const x=src.view.getUint32(i*4,true), flags=x>>>22;
      if((flags&7)>2) continue;
      const a=x&2047, b=(x>>>11)&2047;
      // Convert winning side into "this player won".
      emit(a,b,src.first+i,flags^8);
      emit(b,a,src.first+i,flags);
    }
    return payload;
  }
  // Enrollment is expensive by design. Check every source against both lists
  // with independent decoding, exhaustive ordered consumption and no extras.
  function verifyAll(src,payload) {
    const v=new DataView(payload.buffer,payload.byteOffset,payload.byteLength);
    const pos=new Uint32Array(P);
    const at=p=>v.getUint32(p*4,true);
    ok(at(0)===0 && DIR+8*at(P)===payload.length,"directory");
    for(let p=0;p<P;p++) {
      ok(at(p)<=at(p+1),"directory"); pos[p]=at(p);
    }
    function consume(p,q,t,status,win,delay) {
      ok(pos[p]<at(p+1),"missing");
      const off=DIR+8*pos[p]++;
      const bits=v.getUint32(off+4,true);
      ok(v.getUint32(off,true)===t && bits%2048===q &&
         (Math.floor(bits/2048)%8)===status && !!(bits&16384)===win &&
         Math.floor(bits/32768)===delay,"projection");
    }
    for(let i=0;i<src.count;i++) {
      const x=src.view.getUint32(4*i,true);
      const status=Math.floor(x/4194304)%8;
      if(status!==0 && status!==1 && status!==2) continue;
      const a=x%2048,b=Math.floor(x/2048)%2048;
      const right=Math.floor(x/33554432)%2===1,delay=Math.floor(x/67108864);
      consume(a,b,src.first+i,status,!right,delay);
      consume(b,a,src.first+i,status,right,delay);
    }
    for(let p=0;p<P;p++) ok(pos[p]===at(p+1),"extra");
  }
  function enroll(src) {
    const payload=build(src);
    verifyAll(src,payload);
    const {levels,root}=tree(payload);
    const seal={kind:"lab.p1",world:"W",owner:"sport",policy:"stats-1",
      first:src.first,count:src.count,source:hex(hash(src.data)),bytes:payload.length,root};
    return {seal,levels};
  }
  // Trusted caller pins the ordered seal list separately, after verifyAll.
  function pin(parts,context) {
    ok(parts.length>0,"empty");
    let end=0;
    for(const {seal:s} of parts) {
      ok(s.first===end && s.count>0,"gap");
      end+=s.count;
    }
    return digest([context,parts.map(p=>p.seal)]);
  }
  function reader(part,stats) {
    const {seal,levels}=part, cache=new Map();
    const expected=[seal.bytes];
    while(expected.at(-1)>PAGE) expected.push(Math.ceil(expected.at(-1)/PAGE)*32);
    ok(expected.length===levels.length && levels.every((b,i)=>b.length===expected[i]),"extent");
    function page(level,num) {
      const key=level+"/"+num;
      if(cache.has(key)) return cache.get(key);
      const layer=levels[level];
      ok(num*PAGE<layer.length,"bounds");
      const bytes=layer.slice(num*PAGE,(num+1)*PAGE);
      const actual=hex(pageHash(level,num,bytes));
      const slot=(num%FAN)*32;
      const want=level===levels.length-1 ? seal.root :
        hex(page(level+1,Math.floor(num/FAN)).subarray(slot,slot+32));
      ok(actual===want,"page");
      cache.set(key,bytes); stats.bytes+=bytes.length; stats.pages++;
      if(level>0) stats.proof+=bytes.length;
      return bytes;
    }
    return offset=>{
      const bytes=page(0,Math.floor(offset/PAGE));
      return new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength).getUint32(offset%PAGE,true);
    };
  }
  // Only an already authorized snapshot may supply the immutable argument 'trusted'.
  // The slot ordinal here is a stand-in for an inclusive historical public cutoff.
  function lookup(parts,ctx,trusted,p,q,cutoff) {
    ok(pin(parts,ctx)===trusted,"authority");
    const valid=id=>Number.isSafeInteger(id) && id>=0 && id<P;
    ok(valid(p) && (q===null || (valid(q)&&q!==p)),"request");
    const last=parts.at(-1).seal;
    ok(Number.isSafeInteger(cutoff) && cutoff>=0 && cutoff<last.first+last.count,"cutoff");
    const rows=[], stats={pages:0,bytes:0,proof:0,candidates:0};
    for(const part of parts) {
      if(part.seal.first>cutoff) break;
      const read=reader(part,stats);
      const lo=read(4*p),hi=read(4*p+4);
      ok(lo<=hi && DIR+8*hi<=part.seal.bytes,"directory");
      for(let j=lo;j<hi;j++) {
        const pos=DIR+8*j,t=read(pos);
        if(t>cutoff) break;
        stats.candidates++;
        const x=read(pos+4),other=x&2047;
        if(t+(x>>>15)>cutoff || (q!==null && other!==q)) continue;
        rows.push([t,other,(x>>>11)&7,(x>>>14)&1]);
      }
    }
    return {rows,stats};
  }
  function scan(sources,p,q,at) {
    const rows=[];
    for(const src of sources) {
      for(let i=0;i<src.count && i+src.first<=at;i++) {
        const x=src.view.getUint32(i*4,true);
        const a=x%2048,b=Math.floor(x/2048)%2048;
        if(a!==p && b!==p) continue;
        const t=i+src.first,delay=Math.floor(x/67108864);
        const opponent=p===a?b:a;
        if(t+delay>at || (q!==null && q!==opponent)) continue;
        const code=Math.floor(x/4194304)%8;
        if([0,1,2].includes(code)) {
          const winner=Math.floor(x/33554432)%2 ? b : a;
          rows.push([t,opponent,code,Number(winner===p)]);
        }
      }
    }
    return rows;
  }
  function measure(seasons,span) {
    const parts=[], sources=[];
    for(let i=0;i<seasons;) {
      const n=width(span,seasons-i);
      const src=source(i*N,n*N);
      i+=n;
      sources.push(src); parts.push(enroll(src));
    }
    const ctx=["test",1,"A","H"+seasons,0,"viewer"];
    const trusted=pin(parts,ctx), end=seasons*N-1;
    const player=(8*137)%P, opponent=player+1;
    const full=scan(sources,player,null,end);
    const head=lookup(parts,ctx,trusted,player,null,end);
    ok(same(head.rows,full),"ordered history");
    const rival=lookup(parts,ctx,trusted,player,opponent,end);
    ok(same(rival.rows,full.filter(r=>r[1]===opponent)) && rival.rows.length>0,"h2h");
    const reverse=lookup(parts,ctx,trusted,opponent,player,end);
    ok(same(reverse.rows,rival.rows.map(([id,,status,won])=>[id,player,status,1-won])),"inverse");
    const half=Math.floor(end/2);
    const old=lookup(parts,ctx,trusted,player,null,half);
    ok(same(old.rows,scan(sources,player,null,half)),"older cutoff");
    const stats=head.stats;
    const body=parts.reduce((s,p)=>s+p.seal.bytes,0);
    const indexBytes=parts.reduce((n,p)=>p.levels.reduce((sum,row)=>sum+row.length,n),0);
    const bindingBytes=JSON.stringify([ctx,parts.map(p=>p.seal)]).length;
    const cold=distribution(parts,bindingBytes+32,player,stats.bytes+bindingBytes+32);
    const growth=writes(seasons,span,body-DIR*(parts.length-1));
    ok(growth.live===indexBytes,"physical size");
    return {cold,growth,seasons,span,parts:parts.length,events:end+1,sourceBytes:4*(end+1),
      indexBytes,proofBytes:indexBytes-body,bindingBytes,playerResults:full.length,
      pairResults:rival.rows.length,playerRead:stats,pairRead:rival.stats,halfRead:old.stats,
      coldBytes:stats.bytes+bindingBytes+32,root:trusted};
  }
  function branches() {
    // All eight status codes for one pair. More results then become
    // visible between two saves. The explicit codes exclude invented results.
    const manual=source(0,8);
    for(let i=0;i<8;i++) manual.view.setUint32(4*i,1|(2<<11)|(i<<22),true);
    const pre=enroll(manual);
    function alternative(side) {
      const src=source(8,3);
      // One public entry, another awaiting publication for a tick and a
      // reverse-order result. Same positions, different winners on the fork.
      src.view.setUint32(0,1|(2<<11)|(side<<25),true);
      src.view.setUint32(4,1|(2<<11)|(1<<26),true);
      src.view.setUint32(8,2|(1<<11),true);
      return src;
    }
    const a=alternative(0),b=alternative(1);
    const A=enroll(a),B=enroll(b);
    const heads={}, history=new Map();
    // The branch registry and published root strings are trusted. Recheck
    // mutable index contents against the pinned revision before every grant.
    function binding(id,branch,parent,target,parts) {
      return digest([id,branch,parent===null?null:history.get(parent).root,target,
        parts.map(r=>r.seal)]);
    }
    const local={file:7,epoch:0,viewer:"a",generation:1};
    function publish(id,branch,parent,parts,target=null) {
      ok(!history.has(id),"id");
      if(parent!==null) ok(history.has(parent),"parent");
      if(target!==null) {
        ok(path(parent,false).includes(target),"target");
        ok(parts===history.get(target).parts,"restore");
      }
      if(parent!==null) path(parent,false);
      const root=binding(id,branch,parent,target,parts);
      history.set(id,Object.freeze({branch,parent,target,parts,root}));
      heads[branch]=id;
    }
    function path(head,active) {
      const ids=[];
      while(head!==null) {
        const r=history.get(head);
        ok(binding(head,r.branch,r.parent,r.target,r.parts)===r.root,"seal binding");
        ids.push(head);
        head=active && r.target!==null?r.target:r.parent;
      }
      return ids;
    }
    const context=(branch,id,role,cut)=>[local.file,local.generation,local.epoch,local.viewer,
      branch,heads[branch],history.get(heads[branch]).root,id,history.get(id).root,role,cut,1,2,"asc"];
    function grant(branch,id,role,cut) {
      ok(role==="admin" || (role==="viewer" && local.viewer===branch),"permission");
      ok(path(heads[branch],role==="viewer").includes(id),"lineage");
      const ctx=context(branch,id,role,cut);
      return pin(history.get(id).parts,ctx);
    }
    function show(branch,id,role,cut,receipt) {
      ok(grant(branch,id,role,cut)===receipt,"stale");
      return lookup(history.get(id).parts,context(branch,id,role,cut),receipt,1,2,cut).rows;
    }
    const read=(branch,id,role,cut)=>show(branch,id,role,cut,grant(branch,id,role,cut));
    publish("r0","a",null,[pre]);
    const old=grant("a","r0","viewer",7);
    ok(same(read("a","r0","viewer",7),[[0,2,0,1],[1,2,1,1],[2,2,2,1]]),"sports");
    publish("r1","a","r0",[pre,A]);
    deny("stale",()=>show("a","r0","viewer",7,old));
    const saved=read("a","r1","viewer",10);
    ok(same(saved,scan([manual,a],1,2,10)) && saved.length===6,"a");
    ok(read("a","r1","viewer",9).length===4,"publication");
    const cursor=grant("a","r1","viewer",10);
    deny("stale",()=>show("a","r1","viewer",9,cursor));
    publish("fork","b","r0",[pre,B]);
    publish("nested","c","fork",[pre,B]);
    history.get("r1").parts[1]=B;
    deny("seal binding",()=>grant("a","r1","viewer",10));
    deny("seal binding",()=>grant("a","r0","admin",7));
    history.get("r1").parts[1]=A;
    const other=read("c","nested","admin",10);
    ok(same(other,scan([manual,b],1,2,10)) && other[3][3]!==saved[3][3],"fork");
    deny("permission",()=>grant("b","fork","viewer",10));
    deny("lineage",()=>grant("b","r1","admin",10));
    deny("target",()=>publish("bad","a","r1",[pre,B],"fork"));
    publish("restore","a","r1",history.get("r0").parts,"r0");
    ok(read("a","restore","viewer",7).length===3,"restored");
    deny("lineage",()=>grant("a","r1","viewer",10));
    ok(same(read("a","r1","admin",10),saved),"admin");
    publish("new","a","restore",[pre,B]);
    ok(same(read("a","new","viewer",10),other),"replacement");
    for(const key of ["file","generation","epoch"]) {
      const token=grant("a","new","viewer",10);
      local[key]++;
      deny("stale",()=>show("a","new","viewer",10,token));
    }
    const token=grant("a","new","viewer",10);
    local.viewer="b";
    deny("permission",()=>show("a","new","viewer",10,token));
    ok(same(read("b","fork","viewer",10),other),"viewer");
    const shared=history.get("r1").parts[0]===history.get("fork").parts[0];
    ok(shared,"shared prefix");
    const all=source(0,11);
    all.data.set(manual.data);all.data.set(a.data,manual.data.length);
    const reblocked=enroll(all);
    const ctx=["repacked"];
    ok(same(lookup([reblocked],ctx,pin([reblocked],ctx),1,2,10).rows,saved),"repack");
    return {sharedPrefix:shared,winningRowsBeforeRestore:saved.reduce((n,r)=>n+r[3],0),
      winningRowsAfterReplacement:other.reduce((n,r)=>n+r[3],0),visibleAfterRestore:3,
      savedResults:saved.length,active:path(heads.a,true),audit:path(heads.a,false)};
  }
  function faults() {
    const src=source(0,N), part=enroll(src), ctx=["db","head",3,"v1","viewer"];
    const expected=pin([part],ctx);
    const result=()=>lookup([part],ctx,expected,56,null,N-1);
    const normal=result().rows;
    ok(normal.length>0,"positive");
    ok(same(lookup([part],ctx,expected,56,1039,0).rows,[]),"no result");
    ok(same(enroll(src).seal,part.seal),"deterministic rebuild");
    for(const place of [0,1,2,3,4]) {
      const copy=ctx.slice(); copy[place]="changed";
      deny("authority",()=>lookup([part],copy,expected,56,null,N-1));
    }
    deny("empty",()=>pin([],ctx));
    deny("request",()=>lookup([part],ctx,expected,56,56,1));
    deny("cutoff",()=>lookup([part],ctx,expected,56,null,N));
    deny("gap",()=>pin([part,part],ctx));
    deny("authority",()=>lookup([enroll(source(0,N,1))],ctx,expected,56,null,N-1));
    const bytes=part.levels[0], view=new DataView(bytes.buffer);
    const lo=view.getUint32(4*56,true),hi=view.getUint32(4*57,true);
    for(const row of [lo,Math.floor((lo+hi)/2),hi-1]) {
      const off=DIR+row*8;
      bytes[off]^=1;
      deny("page",result);
      deny("projection",()=>verifyAll(src,bytes));
      bytes[off]^=1;
    }
    const falseEmpty=4*57;
    view.setUint32(falseEmpty,lo,true);
    deny("page",result);
    deny("missing",()=>verifyAll(src,bytes));
    view.setUint32(falseEmpty,hi,true);
    part.levels[1][0]^=1;
    deny("page",result);
    part.levels[1][0]^=1;
    part.levels[0]=bytes.subarray(0,bytes.length-1);
    deny("extent",result);
    part.levels[0]=bytes;
    // Unused data is not reverified on an unrelated read.
    bytes[bytes.length-1]^=1;
    ok(same(result().rows,normal),"unexpected full scan");
    deny("projection",()=>verifyAll(src,bytes));
    bytes[bytes.length-1]^=1;
    const dup=bytes.slice();
    dup.copyWithin(DIR+8*lo,DIR+8*(lo+1),DIR+8*(lo+2));
    deny("projection",()=>verifyAll(src,dup));
    const altered=src.data[3];
    src.data[3]^=2;
    ok(hex(hash(src.data))!==part.seal.source,"stale source");
    src.data[3]=altered;
    ok(same(result().rows,normal),"recovery");
  }
  // Page accounting for all players from actual in-memory byte boundaries.
  // Does not time 1040 lookups or reread their payloads. Validate against cold probes.
  function distribution(parts,base,probe,measured) {
    const totals=new Array(P).fill(base);
    for(const {levels} of parts) {
      const dir=new DataView(levels[0].buffer);
      for(let p=0;p<P;p++) {
        const lo=DIR+8*dir.getUint32(p*4,true), hi=DIR+8*dir.getUint32(p*4+4,true);
        const pages=new Set([Math.floor(4*p/PAGE),Math.floor((4*p+4)/PAGE)]);
        for(let i=Math.floor(lo/PAGE);i*PAGE<hi && hi>lo;i++) pages.add(i);
        let selected=pages;
        for(const bytes of levels) {
          const upper=new Set();
          for(const j of selected) {
            totals[p]+=Math.min(PAGE,bytes.length-PAGE*j);
            upper.add(Math.floor(j/FAN));
          }
          selected=upper;
        }
      }
    }
    ok(totals[probe]===measured,"page accounting");
    totals.sort((a,b)=>a-b);
    return {min:totals[0],median:totals[Math.ceil(P/2)-1],
      p95:totals[Math.ceil(P*0.95)-1],max:totals.at(-1)};
  }
  // Bytes of newly materialized ranges, excluding source data and seal lists.
  // No transient scratch. An append builds only the final affected ranges.
  function writes(seasons,span,observed) {
    const perSeason=(observed-DIR)/seasons;
    ok(Number.isInteger(perSeason),"season width");
    const size=n=>{
      let bytes=DIR+n*perSeason,total=bytes;
      while(bytes>PAGE) {
        bytes=32*Math.ceil(bytes/PAGE);
        total+=bytes;
      }
      return total;
    };
    let written=0,peak=0,live=0,prior=new Set();
    for(let i=1;i<=seasons;i++) {
      const next=new Set();
      let fresh=0;
      live=0;
      for(let start=0;start<i;) {
        const n=width(span,i-start);
        const id=start+"/"+n;
        next.add(id); live+=size(n);
        if(!prior.has(id)) fresh+=size(n);
        start+=n;
      }
      prior=next;
      peak=Math.max(peak,fresh);
      written+=fresh;
    }
    return {live,written,peak};
  }
  function width(span,left) {
    if(span==="bounded32") return Math.min(32,2**Math.floor(Math.log2(left)));
    if(span==="binary") return 2**Math.floor(Math.log2(left));
    if(span==="batches") return left>=10 ? 10 : 1;
    return Math.min(span,left);
  }
  function incremental() {
    // Exercise actual concatenation of disjoint chronological lists for each
    // player. This deliberately pays for a full source and root check on merge.
    const all=source(0,8*N);
    const slice=(first,count)=>{
      const data=all.data.subarray(4*first,4*(first+count));
      return {first,count,data,view:new DataView(data.buffer,data.byteOffset,data.length)};
    };
    function merge(left,right,receipt) {
      const first=left.seal.first;
      ok(right.seal.first===first+left.seal.count,"nonadjacent");
      ok(receipt===digest([left.seal,right.seal]),"merge receipt");
      const inputs=[left,right].map(p=>{
        const src=slice(p.seal.first,p.seal.count);
        ok(hex(hash(src.data))===p.seal.source,"merge source");
        const bytes=p.levels[0];
        ok(tree(bytes).root===p.seal.root,"merge body");
        return {bytes,dir:new DataView(bytes.buffer,bytes.byteOffset,DIR)};
      });
      const joined=new Uint8Array(left.seal.bytes+right.seal.bytes-DIR);
      const dir=new DataView(joined.buffer,0,DIR);
      let offset=DIR;
      for(let player=0;player<P;player++) {
        dir.setUint32(player*4,(offset-DIR)/8,true);
        for(const {bytes,dir:d} of inputs) {
          const start=DIR+d.getUint32(player*4,true)*8;
          const end=DIR+d.getUint32(player*4+4,true)*8;
          joined.set(bytes.subarray(start,end),offset);
          offset+=end-start;
        }
      }
      dir.setUint32(P*4,(offset-DIR)/8,true);
      ok(offset===joined.length,"merge length");
      const src=slice(first,left.seal.count+right.seal.count);
      verifyAll(src,joined);
      const {levels,root}=tree(joined);
      const seal={...left.seal,count:src.count,bytes:joined.length,source:hex(hash(src.data)),root};
      ok(same(seal,enroll(src).seal),"rebuild differs");
      return {levels,seal};
    }
    const parts=[],snapshots=[],ctx=["append"];
    let merges=0,produced=0;
    for(let i=0;i<8;i++) {
      let next=enroll(slice(i*N,N));
      while(parts.length && parts.at(-1).seal.count===next.seal.count) {
        const left=parts.pop();
        const receipt=digest([left.seal,next.seal]);
        if(!merges) {
          deny("nonadjacent",()=>merge(next,left,receipt));
          deny("merge receipt",()=>merge(left,next,"stale"));
          left.levels[0][DIR]^=1;
          deny("merge body",()=>merge(left,next,receipt));
          left.levels[0][DIR]^=1;
        }
        next=merge(left,next,receipt);
        merges++;
      }
      parts.push(next);
      produced+=next.levels.reduce((sum,page)=>sum+page.length,0);
      const head=parts.slice();
      snapshots.push({head,receipt:pin(head,ctx),cut:(i+1)*N-1});
    }
    for(const {head,receipt,cut} of snapshots) {
      const rows=lookup(head,ctx,receipt,56,null,cut).rows;
      ok(same(rows,scan([all],56,null,cut)),"historical append");
    }
    const expected=writes(8,"binary",parts[0].seal.bytes);
    ok(parts.length===1 && expected.written===produced,"merge cost");
    return {seasons:8,merges,snapshots:snapshots.length,materializedBytes:produced};
  }
  const branch=branches();
  const appended=incremental();
  faults();
  const results=[];
  for(const years of [25,100,250]) {
    const sample=[1,10,"batches","binary","bounded32",years].map(span=>measure(years,span));
    for (const r of sample)
      ok(r.playerResults===sample[0].playerResults && r.pairResults===sample[0].pairResults,"partition");
    results.push(...sample);
  }
  return {branch,appended,rejected,results};
}
module.exports=laboratory;
if(require.main===module) {
  const {createHash}=require("node:crypto");
  const report=laboratory(bytes=>createHash("sha256").update(bytes).digest());
  require("node:assert/strict").deepStrictEqual(report,require("./history.json"));
  console.log(JSON.stringify(report,null,2));
}
