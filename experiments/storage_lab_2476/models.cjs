"use strict";
// Standalone design checks. No engine modules, credentials, database or network.

function slots() {
  // Synthetic ASCII, so code units equal UTF-8 bytes. No production serializer.
  const check = (v,reason) => {if (!v) throw Error(reason);};
  const json = JSON.stringify;
  const records = Array.from({length:80}, (_,i) => ({
    id:"m"+i, players:[i%8,(i%8)+8], state:["WO","RET","DQ","ABN"][i] || "played",
    rallies:Array.from({length:i===0 ? 0 : i<4 ? i : 40+i%37}, (_,j) =>
      ({tick:j, point:(i+j)%2, stamina:[100-j,98-j], time:j*15, marker:"trace-"+i+"-"+j}))
  }));
  function summary(r) {
    return {id:r.id,players:r.players,state:r.state,rallyCount:r.rallies.length,
      elapsed:r.rallies.at(-1)?.time ?? 0};
  }
  const whole = json({accepted:records,authorities:["draw"]});
  const rows = records.map(summary);
  const bytes = json(rows).length;
  const out=[];
  for (const width of [1,4,8,16,80]) {
    const data = [], loc = new Map(), index = new Map();
    for (let i=0;i<records.length;i+=width) {
      const group = records.slice(i,i+width);
      group.forEach((r,j)=>{
        check(!loc.has(r.id),"duplicate");
        loc.set(r.id,[data.length,j]);
        for (const p of r.players) {
          if (!index.has(p)) index.set(p,[]);
          index.get(p).push(r.id);
        }
      });
      data.push(json(group));
    }
    const trusted = data.slice(); // exact strings replace content addresses
    let reads = 0, decoded = 0;
    function load(ids) {
      const seen = new Map();
      return ids.map(id=>{
        const [n,j] = loc.get(id);
        if (!seen.has(n)) {
          check(data[n]===trusted[n],"bad block");
          reads++; decoded+=data[n].length;
          seen.set(n,JSON.parse(data[n]));
        }
        const item = seen.get(n)[j];
        check(item.id===id && json(summary(item))===json(rows[Number(id.slice(1))]),"detached");
        return item;
      });
    }
    const player = index.get(7);
    check(json(player)===json(rows.filter(r=>r.players.includes(7)).map(r=>r.id)),"history");
    check(reads===0,"eager");
    load(["m39"]);
    const singleBytes = decoded;
    reads=decoded=0;
    load(player);
    out.push({width,singleBytes,historyBlocks:reads,historyBytes:decoded});
    const restored = load(rows.map(r=>r.id));
    check(json({accepted:restored,authorities:["draw"]})===whole,"round trip");
    function reject(fn,why) {
      try {fn();} catch (e) {check(e.message===why,"wrong exception"); return;}
      throw Error("not rejected");
    }
    const original = loc.get("m1");
    loc.set("m1",loc.get("m2"));
    reject(()=>load(["m1"]),"detached");
    loc.set("m1",original);
    rows[1].rallyCount++;
    reject(()=>load(["m1"]),"detached");
    rows[1].rallyCount--;
    data[0] += " ";
    reject(()=>load(["m0"]),"bad block");
  }
  return {wholeBytes:whole.length,scalarRowsBytes:bytes,playerMatches:10,out};
}

function seals() {
  // Interned exact strings stand in for digest operations. No cryptographic claim.
  const ids = new Map(), db = new Map();
  function assert(ok, message) { if (!ok) throw Error(message); }
  function put(value) {
    const raw = JSON.stringify(value);
    if (!ids.has(raw)) ids.set(raw, ids.size + 1);
    const id = ids.get(raw);
    db.set(id, raw);
    return id;
  }
  let reads = 0, rejected = 0;
  function get(id) {
    reads++;
    const raw = db.get(id);
    assert(raw !== undefined && ids.get(raw) === id, "bad body");
    return JSON.parse(raw);
  }
  function reject(fn, why) {
    try { fn(); } catch (e) { assert(e.message === why, "wrong error"); rejected++; return; }
    throw Error("accepted " + why);
  }
  // Persistent binary tree. Extend the root only on powers of two.
  function append(node, width, pos, leaf) {
    if (width === 1) return leaf;
    const half = width / 2, child = pos >= half ? 1 : 0;
    const pair = node ? get(node) : [0,0];
    pair[child] = append(pair[child], half, pos % half, leaf);
    return put(pair);
  }
  function find(root, width, pos) {
    assert(Number.isSafeInteger(pos) && pos >= 0 && pos < width, "bad position");
    while (width > 1) {
      width /= 2;
      root = get(root)[pos >= width ? 1 : 0];
      pos %= width;
    }
    return get(root);
  }
  const context = ["file-instance-7", "sport-3", "pointer-A", "owner-A", "verifier-1", "epoch-0"];
  // Trusted receipt lives outside the simulated database.
  let trusted, width = 1, tree = 0, prev = 0, firstBody, oldHead;
  function open(head, ctx, slot) {
    assert(trusted && trusted.head === head && JSON.stringify(ctx) === trusted.ctx, "untrusted");
    const {count, index, span, checkpoint} = get(head);
    assert(slot < count, "out of scope");
    const latest = get(checkpoint);
    assert(latest.season === count - 1, "wrong checkpoint");
    const seal = find(index, span, slot);
    assert(seal.season === slot, "wrong position");
    return seal;
  }
  function detail(leaf) {
    const body = get(leaf.cold);
    assert(body.id === leaf.id && body.points.length === leaf.points, "wrong match");
    return body;
  }
  function audit(head) {
    const {count, index, span, checkpoint} = get(head);
    assert(Number.isSafeInteger(count) && count>0 && span===2**Math.ceil(Math.log2(count)), "bad span");
    let parent = 0;
    for (let i = 0; i < count; i++) {
      const row = find(index, span, i);
      assert(row.previous === parent && row.season === i, "bad history");
      detail(row);
      parent = ids.get(JSON.stringify(row));
    }
    const last = get(checkpoint);
    assert(last.closed === parent && last.season === count - 1, "detached checkpoint");
  }
  const samples = [];
  for (let i = 0; i < 250; i++) {
    const id = "m" + i;
    const cold = put({id,points:[i, i+1, i+2]});
    if (i === 0) firstBody = cold;
    const leaf = put({previous:prev, season:i, id, points:3, cold});
    if (width === i) { tree = put([tree, 0]); width *= 2; }
    tree = append(tree, width, i, leaf);
    prev = leaf;
    if (![1,10,25,50,100,250].includes(i+1)) continue;
    const head = put({count:i+1,index:tree,span:width,checkpoint:put({season:i,closed:leaf})});
    // Enrollment models successful independent validation.
    audit(head);
    const bad = put({...get(head), checkpoint:put({season:i,closed:0})});
    reject(()=>audit(bad), "detached checkpoint");
    trusted = {head,ctx:JSON.stringify(context)};
    reads = 0;
    const first = open(head, context, 0);
    const pageReads = reads;
    assert(pageReads === 3 + Math.ceil(Math.log2(i+1)), "unexpected IO");
    assert(detail(first).id === "m0" && reads === pageReads + 1, "not lazy");
    samples.push({seasons:i+1, trustedOpenAndFirstSummary:pageReads, extraDetail:1});
    for (let j = 0; j <= i; j++) assert(open(head,context,j).id === "m"+j,"index");
    if (oldHead) reject(() => open(oldHead,context,0), "untrusted");
    oldHead = head;
  }
  for (let k = 0; k < context.length; k++) {
    const changed = context.slice(); changed[k] += "-new";
    reject(() => open(oldHead,changed,0), "untrusted");
  }
  reject(() => open(oldHead,context,250), "out of scope");
  const original = db.get(firstBody);
  db.delete(firstBody);
  const deferred = open(oldHead, context, 0);
  reject(() => detail(deferred), "bad body");
  reject(() => audit(oldHead), "bad body");
  db.set(firstBody,original);
  db.set(tree,db.get(firstBody));
  reject(() => open(oldHead,context,0), "bad body");
  return {samples,rejected};
}

function epochs() {
  const eq = JSON.stringify;
  const ok = value => { if (!value) throw Error("invariant"); };
  let refused = 0;
  function reject(fn) {
    try { fn(); } catch (e) {
      if (e.message !== "invariant") throw e;
      refused++;
      return;
    }
    throw Error("accepted");
  }
  const cases = [];
  for (const [W,O] of [[61,37],[52,1],[3,2]]) {
    const run = () => ({
      calendar: [W,O,2000], viewer:"B", target:2*W-1, draft:false,
      epochs:[[0,2,"base"]], heads:{A:0,B:1}, receipts:{},
      rev:[{p:-1,e:0,t:2*W-1,close:"done",opens:0},
           {p:-1,e:0,t:1,close:null,opens:0}]
    });
    const preview = d => eq([d.calendar,d.viewer,d.epochs,d.heads]);
    function save(d, cmd, fail=0) {
      const [id,kind,a,b,c] = cmd;
      if (Object.hasOwn(d.receipts,id)) {
        ok(d.receipts[id] === eq(cmd));
        return d;
      }
      ok(!d.draft);
      const n = {...d,heads:{...d.heads},rev:d.rev.slice(),
                 receipts:{...d.receipts,[id]:eq(cmd)}};
      const write = (branch,p,src,extra={}) => {
        n.heads[branch] = n.rev.length;
        n.rev.push({...d.rev[src],p,e:n.epochs.length-1,...extra});
        ok(n.rev.length-d.rev.length !== fail);
      };
      const count = d.epochs.at(-1)[1];
      if (kind === "extend") {
        ok(c === preview(d) && Number.isSafeInteger(a*W) && Number.isSafeInteger(a) && a>count);
        n.epochs = [...d.epochs,[count*W,a,b]];
        for (const k of Object.keys(d.heads).sort()) write(k,d.heads[k],d.heads[k]);
      } else {
        const p = d.heads[a], r = d.rev[p];
        ok(!!r);
        if (kind === "continue") {
          ok(r.close==="done" && r.t+1<count*W && r.t%W===W-1);
          write(a,p,p,{t:r.t+1,close:null,opens:r.opens+1});
        } else {
          let i=p;
          while (i>=0 && i!==b) i=d.rev[i].p;
          ok(i>=0);
          if (kind==="fork") {
            ok(!Object.hasOwn(d.heads,c));
            write(c,i,i);
          } else {
            ok(kind==="restore");
            write(a,p,i,{target:i});
          }
        }
      }
      return n;
    }
    let d=run();
    const log=[];
    const send=(...args)=>{
      const cmd=[log.length,...args];
      d=save(d,cmd);
      log.push(cmd);
      return cmd;
    };
    const plan=[0,"extend",3,"g1",preview(d)], prior=eq(d);
    for(const f of [1,2]) reject(()=>save(d,plan,f));
    ok(eq(d)===prior);
    reject(()=>save({...d,draft:true},plan));
    reject(()=>save({...d,viewer:"A"},plan));
    reject(()=>save(d,[0,"continue","A"]));
    reject(()=>save(save(d,[1,"fork","B",1,"X"]),plan));
    send(...plan.slice(1));
    for (const count of [5,50,100,250]) send("extend",count,"g"+count,preview(d));
    ok(d.rev[d.heads.A].close==="done" && d.rev[d.heads.B].t===1);
    send("fork","A",0,"C");
    send("fork","C",0,"D");
    send("restore","B",1);
    reject(()=>save(d,[90,"restore","B",0]));
    reject(()=>save(d,[91,"extend",249,null,preview(d)]));
    reject(()=>save(d,[0,"extend",4,"g1",plan[4]]));
    const again=send("continue","D");
    d=JSON.parse(eq(d));
    ok(save(d,plan)===d && save(d,again)===d);
    reject(()=>save(d,[92,"continue","D"]));
    ok(d.viewer==="B" && d.target===2*W-1 && d.rev[0].e===0);
    ok(Object.values(d.heads).every(p=>d.rev[p].e===5));
    const last=d.rev[d.heads.D];
    ok(last.t===2*W && last.opens===1);
    const source=t=>d.epochs.findLast(e=>e[0]<=t)[2];
    let ticks=0, year=2000, week=O;
    for(const [start,count,tag] of d.epochs) {
      ok(start===ticks);
      for(let t=start;t<count*W;t++) {
        ok(source(t)===tag);
        ok((year-2000)*W+week-O===t);
        if (++week>W) { week=1; year++; }
        ticks++;
      }
    }
    ok(year===2250 && week===O);
    const replay=log.reduce((x,cmd)=>save(x,cmd),run());
    ok(eq(replay)===eq(d));
    d.epochs[1][0]++;
    ok(eq(replay)!==eq(d));
    cases.push({W,O,ticks,commands:log.length,revisions:replay.rev.length});
  }
  return {cases,refused};
}

function portable() {
  // Virtual byte counts and comparison tokens only. No ZIP, I/O or hashing.
  const M = 1n << 20n, G = 1024n*M, total = 5n*G + 17n, floor = G;
  const fixed = 6n*G + 2n*G + 256n*M; // staging, existing-run backup, journal
  const must = (ok, why) => { if (!ok) throw Error(why); };
  let free = total + fixed + floor, file = 0n, ack = 0n, writes = 0, rejected = [];
  function reject(code, fn) {
    const before = [free,file,ack,writes].join();
    try { fn(); } catch (e) {
      must(e.message === code && before === [free,file,ack,writes].join(), code + " invariant");
      rejected.push(code); return;
    }
    throw Error("accepted " + code);
  }
  function put(start, n, {id="A", valid=true, crash=false}={}) {
    must(id === "A", "session");
    must(start === ack && file === ack, "offset");
    must(start < total && n === (total-start < M ? total-start : M), "size");
    must(valid, "part");
    must(free >= floor + fixed + total-ack, "budget");
    file += n; free -= n; writes++;
    if (!crash) ack = file; // model durable receipt only after durable bytes
  }
  function recover(prefix) {
    must(file >= ack && prefix, "prefix");
    free += file-ack; file = ack; // disposable staging only
  }
  function finish(ok) {
    must(ack === total && file === total, "incomplete");
    must(ok, "digest");
    must(free >= floor + fixed, "staging");
  }
  reject("incomplete",()=>finish(true));
  reject("session",()=>put(0n,M,{id:"B"}));
  reject("offset",()=>put(M,M));
  reject("size",()=>put(0n,M+1n));
  reject("part",()=>put(0n,M,{valid:false}));
  free--; reject("budget",()=>put(0n,M)); free++;
  while (ack < 4n*G+M) put(ack,M);
  const resumedAt = ack;
  put(ack,M,{crash:true});
  reject("prefix",()=>recover(false));
  recover(true);
  must(file === resumedAt, "rollback");
  reject("offset",()=>put(ack-M,M));
  while (total-ack >= M) put(ack,M);
  reject("size",()=>put(ack,M));
  put(ack,17n);
  reject("digest",()=>finish(false));
  free--; reject("staging",()=>finish(true)); free++;
  finish(true);
  must(free === floor + fixed && writes === 5122, "accounting");
  return {bytes:String(file),resumedAt:String(resumedAt),chunkLimit:String(M),writes,rejected};
}

function coverage() {
  // Revision ids stand for authenticated (sporting Run, revision id, root) triples.
  // seq resets at forks. Restore can move sporting time backwards.
  const rev = {
    r:{p:null,seq:1,s:0}, a:{p:"r",seq:2,s:1}, b:{p:"a",seq:3,s:2},
    c:{p:"b",seq:4,s:3}, f:{p:"c",seq:1,s:3}, g:{p:"f",seq:2,s:4},
    h:{p:"g",seq:3,s:1,restore:"a"}, i:{p:"h",seq:4,s:2}
  };
  const requireThat = (ok,why)=>{ if(!ok) throw Error(why); };
  let refused=0;
  function reject(code,fn) {
    try {fn();} catch(e) {requireThat(e.message===code,"unexpected");refused++;return;}
    throw Error("not rejected");
  }
  function select(head,depth,pins,epochPeers) {
    const chain = new Set(), restore = new Set(), witness = new Set(["origin","rng"]);
    requireThat(Number.isSafeInteger(depth) && depth>=0,"depth");
    for(let id=head;id!==null;id=rev[id].p) {
      requireThat(Object.hasOwn(rev,id) && !chain.has(id),"lineage");
      chain.add(id);
      // Follow the active sporting timeline across Restore edges below.
      witness.add("header:"+id);
      witness.add("command:"+id);
    }
    for (const id of chain) {
      const row = rev[id];
      if (!row.restore) continue;
      let p=row.p;
      while(p!==null && p!==row.restore) p=rev[p].p;
      requireThat(p!==null,"target");
      witness.add("state:"+p);
    }
    for(const id of pins) {
      requireThat(chain.has(id),"pin");
      restore.add(id);
    }
    restore.add(head);
    for(let id=head;id!==null;) {
      const row = rev[id];
      if(row.s>rev[head].s-depth && row.s<=rev[head].s) restore.add(id);
      id=row.restore ?? row.p;
    }
    // A conservative modeled verifier always requires the source frame, child
    // request and a separate epoch publication witness across selected branches.
    requireThat(epochPeers.includes("other"),"epoch");
    for(const id of ["frame:a","admission:b","epoch:other","logs","world"]) witness.add(id);
    for(const id of restore) witness.add("state:"+id);
    return {restore:[...restore].sort(),witness:[...witness].sort()};
  }
  function check(wanted,have) {
    const set=new Set(have);
    requireThat(have.length===set.size && set.size===wanted.length &&
      wanted.every(x=>set.has(x)),"coverage");
  }
  const compact = select("i",0,[],["other"]);
  const recent = select("i",2,["f"],["other"]);
  requireThat(compact.restore.join()==="i","compact");
  requireThat(recent.restore.join()==="a,f,h,i","timeline");
  requireThat(rev.c.seq===rev.i.seq && !recent.restore.includes("c"),"seq collision");
  check(recent.witness,recent.witness.slice().reverse());
  for(const id of recent.witness) reject("coverage",()=>check(recent.witness,recent.witness.filter(k=>k!==id)));
  reject("coverage",()=>check(recent.witness,recent.witness.concat("extra")));
  reject("coverage",()=>check(recent.witness,recent.witness.concat("rng")));
  reject("epoch",()=>select("i",1,[],[]));
  reject("pin",()=>select("a",1,["i"],["other"]));
  reject("depth",()=>select("i",-1,[],["other"]));
  rev.h.restore="i";
  reject("target",()=>select("i",0,[],["other"]));
  return {compact:compact.restore,recent:recent.restore,required:recent.witness.length,refused};
}

function capacity() {
  // Published AGGREGATE rows. See README for the two jobs with identical roots.
  // season, main DB bytes, blob table bytes, all table bytes, blobs, revisions, matches, active
  const rows = [
    [0,97832960,99586048,100024320,3016,68,0,1033],
    [1,851755008,849850368,854708224,6478,635,5258,1022],
    [2,1638023168,1628753920,1638014976,9941,1202,10516,1016],
    [3,2429059072,2415349760,2429050880,13404,1769,15774,1008],
    [4,3217285120,3201998848,3220217856,16866,2336,21032,1002],
    [5,4011352064,3991547904,4014280704,20329,2903,26290,993],
    [6,4808265728,4784095232,4811243520,23793,3470,31548,984],
    [7,5603209216,5574443008,5606125568,27254,4037,36806,974],
    [8,6394994688,6361821184,6397886464,30717,4604,42064,969],
    [9,7190241280,7152590848,7193128960,34181,5171,47322,964],
    [10,7984570368,7942447104,7987458048,37644,5738,52580,958],
    [11,8769089536,8722481152,8771932160,41107,6305,57838,922],
    [12,9551863808,9497866240,9551855616,44571,6872,63096,885],
    [13,10324688896,10266214400,10324680704,48032,7439,68354,860],
    [14,11094958080,11032117248,11094949888,51495,8006,73612,832],
    [15,11860828160,11793518592,11860819968,54959,8573,78870,754],
    [16,12623085568,12551323648,12623077376,58422,9140,84128,729],
    [17,13386088448,13309861888,13386080256,61883,9707,89386,692],
    [18,14145990656,14065303552,14145982464,65347,10274,94644,659]
  ];
  // Minimum ASCII overhead for the two v1 manifest records, before commas,
  // other members or longer actual packed sizes. Excludes ZIP directory.
  const hash = "0".repeat(64);
  const perBlob = JSON.stringify({path:"blobs/"+hash,size:1,sha256:hash}).length +
    JSON.stringify({digest:hash,codec:"xz",packed_size:1,packed_sha256:hash}).length;
  const last = rows.at(-1);
  const increments = rows.slice(1).map((row,i)=>row[1]-rows[i][1]);
  const average = (last[1]-rows[0][1])/last[0];
  const gib = bytes=>Number((bytes/2**30).toFixed(3));
  return {
    v1ManifestLowerBound: {
      bytesPerBlob:perBlob, at400kMiB:400000*perBlob/2**20,
      maxBlobsBeforeOtherFields:Math.floor(2**26/perBlob)
    },
    mainDBGiB: rows.map(row=>gib(row[1])),
    blobTableFractionAt18:Number((last[2]/last[3]).toFixed(6)),
    meanGrowthMiB:Number((average/2**20).toFixed(3)),
    scenarios:[25,50,100,250].map(seasons=>({
      seasons,
      lowMeanHighGiB:[Math.min(...increments), average, Math.max(...increments)]
        .map(delta=>gib(last[1]+(seasons-last[0])*delta))
    }))
  };
}

function run() {
  return {capacity: capacity(), slots: slots(), seals: seals(), epochs: epochs(), portable: portable(), coverage: coverage()};
}

console.log(JSON.stringify(run(), null, 2));
