"use strict";
// Disposable SQL experiment. No engine imports, user paths or production schemas.
// Driver: all(sql,...args) => tuples, run(sql,...args), reopen(), close().
function experiment(create, sha256, visit) {
  const json=JSON.stringify, parse=JSON.parse, same=(x,y)=>json(x)===json(y);
  const check=(v,why)=>{ if(!v) throw Error(why); };
  const hash=(tag,...values)=>sha256(json([tag,...values]));
  check(sha256("abc")==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","SHA");
  let expectedExceptions=0;
  function deny(reason,f) {
    try { f(); } catch(e) { check(e.message===reason,"expected "+reason+" got "+e.message); expectedExceptions++; return; }
    throw Error("accepted "+reason);
  }
  function limit({W,O,Y,version},old,n) {
    check(version==="run_calendar.v1" && [W,O,Y,n,old].every(Number.isSafeInteger) &&
      W>0 && O>0 && O<=W && Y>=0 && old>0 && n>old && n<=2147483647 &&
      Y+n-1<=2147483647 && BigInt(n)*BigInt(W)<=9007199254740991n,"range");
    return {start:W*old,finalCalendarYear:Y+n-1+Number(O>1)};
  }
  const clock=(W,O,Y=2000)=>({W,O,Y,version:"run_calendar.v1"});
  const edge=limit(clock(61,37,2147483646),1,2);
  for(const n of [true,2,1,-1,3.5,"3",2147483648,2147481650])
    deny("range",()=>limit(clock(61,37),2,n));
  deny("range",()=>limit(clock(4503599627370496,1),1,2));
  deny("range",()=>limit({...clock(52,1),version:"legacy"},1,2));
  const tables=["meta","heads","epochs","rev","safety","receipts","audit"];
  const rows=db=>tables.map(t=>[t,db.all("SELECT * FROM "+t+" ORDER BY 1")]);
  const seal=db=>hash("external-lab-anchor",rows(db));
  const one=(db,q,...args)=>{ const a=db.all(q,...args); check(a.length===1,"missing"); return a[0]; };
  function init(c) {
    const db=create();
    for(const ddl of [
      "meta(id INTEGER PRIMARY KEY, format INTEGER, epoch TEXT, viewer TEXT, jobs TEXT, instance TEXT, draft INTEGER, lease INTEGER)",
      "heads(branch TEXT PRIMARY KEY, root TEXT, writable INTEGER)",
      "epochs(root TEXT PRIMARY KEY, body TEXT)",
      "rev(root TEXT PRIMARY KEY, body TEXT)",
      "safety(cmd TEXT PRIMARY KEY, oldRoot TEXT, target TEXT, sport TEXT)",
      "receipts(cmd TEXT PRIMARY KEY, request TEXT, result TEXT)",
      "audit(seq INTEGER PRIMARY KEY, cmd TEXT UNIQUE, proof TEXT)"
    ]) db.run("CREATE TABLE "+ddl);
    const origin=hash("creation","R",c,2,"rng-frozen");
    const epoch={order:0,prev:null,origin,count:2,start:0,source:null,cmd:"origin"};
    const e=hash("epoch",epoch);
    const sport={tick:0,closes:0,development:0,recovery:0,opening:1,marker:null,trace:hash("start",origin)};
    const r={branch:"A",owner:"sport-A",seq:0,parent:null,target:null,epoch:e,path:[],cmd:"origin",sport};
    const root=hash("rev",r);
    db.run("INSERT INTO meta VALUES (1,1,?,'A',?,'local-1',0,0)",e,json([["paused",c.W*2-1],["terminal",1]]));
    db.run("INSERT INTO epochs VALUES (?,?)",e,json(epoch));
    db.run("INSERT INTO rev VALUES (?,?)",root,json(r));
    db.run("INSERT INTO heads VALUES ('A',?,1)",root);
    return db;
  }
  const head=(db,b)=>one(db,"SELECT root FROM heads WHERE branch=?",b)[0];
  function read(db,t,id) {
    const obj=parse(one(db,"SELECT body FROM "+t+" WHERE root=?",id)[0]);
    check(hash(t==="rev"?"rev":"epoch",obj)===id,"content");
    return obj;
  }
  const rev=(db,id)=>read(db,"rev",id);
  function chain(db,c,id) {
    const list=[];
    while(id!==null) {
      const row=read(db,"epochs",id);
      list.push({id,...row});
      id=row.prev;
    }
    list.reverse();
    const origin=hash("creation","R",c,2,"rng-frozen");
    for (const [i,e] of list.entries()) {
      check(e.order===i && e.origin===origin,"epoch order");
      if (!i) check(e.count===2 && e.start===0 && e.source===null,"epoch zero");
      else check(limit(c,list[i-1].count,e.count).start===e.start,"epoch boundary");
    }
    return list;
  }
  function inventory(db) {
    return {meta:one(db,"SELECT format,epoch,viewer,jobs,instance,draft,lease FROM meta WHERE id=1"),
            heads:db.all("SELECT branch,root,writable FROM heads ORDER BY branch")};
  }
  function preview(db,id,action) {
    return {id,actor:"run-admin",instance:"local-1",confirmed:true,action,
            review:hash("preview",inventory(db),action)};
  }
  function closure(db,b) {
    let root=head(db,b), r=rev(db,root);
    check(r.sport.marker!==null,"not completed");
    while(r.sport.marker!==null && r.sport.marker.cmd!==r.cmd) {
      root=r.target || r.parent;
      r=rev(db,root);
    }
    check(r.sport.marker && r.sport.marker.version===1,"marker");
    return [root,hash("marker",r.sport.marker)];
  }
  // Toy sports reducer. One phase counter per season, no rankings or RNG generated.
  function play(c,s,epochs,id) {
    check(s.marker===null && s.tick%c.W===0,"start week");
    const end=c.W*epochs.at(-1).count;
    let trace=s.trace;
    for(let t=s.tick;t<end;t++) {
      const source=epochs.findLast(e=>e.start<=t).source;
      const year=c.Y+Math.floor((t+c.O-1)/c.W), w=1+(t+c.O-1)%c.W;
      trace=hash("tick",trace,t,year,w,source);
    }
    const n=(end-s.tick)/c.W;
    return {tick:end-1,closes:s.closes+n,development:s.development+n,
            recovery:s.recovery+n-1,opening:s.opening+n-1,
            marker:{version:1,cmd:id,done:["close","development"],trace},trace};
  }
  function open(c,s,proof,last) {
    check(s.marker?.version===1 && same(s.marker.done,["close","development"]) &&
      s.marker.trace===s.trace && proof[1]===hash("marker",s.marker) &&
      s.closes===s.development && s.recovery===s.closes-1 && s.opening===s.closes &&
      s.closes*c.W===s.tick+1,"marker");
    check(s.tick+1<last.count*c.W,"horizon");
    return {...s,tick:s.tick+1,recovery:s.recovery+1,opening:s.opening+1,marker:null};
  }
  // pinned is a separately trusted logical image digest, a test oracle only.
  function save(db,c,req,pinned,{fail=0,admin=true,lose=false}={}) {
    const {id,action,actor,instance,confirmed}=req;
    check(admin && actor==="run-admin" && confirmed===true,"permission");
    let cuts=0,result;
    const write=(sql,...params)=>{
      db.run(sql,...params);
      check(one(db,"SELECT changes()")[0]===1,"cas");
      check(++cuts!==fail,"fault");
    };
    db.run("BEGIN IMMEDIATE");
    try {
      const inv=inventory(db);
      const [format,last,viewer,,local,draft,lease]=inv.meta;
      check(instance===local && local==="local-1","instance");
      check(seal(db)===pinned,"anchor");
      const prior=db.all("SELECT request,result FROM receipts WHERE cmd=?",id);
      if (prior.length) {
        check(prior[0][0]===json(req),"id conflict");
        db.run("ROLLBACK");
        return {result:parse(prior[0][1]),cuts:0};
      }
      check(!draft && !lease && inv.heads.every(x=>x[2]===1),"busy");
      check(req.review===preview(db,id,action).review,"stale");
      const epochs=chain(db,c,last), old=epochs.at(-1);
      check(format===(old.order?2:1) && inv.heads.some(h=>h[0]===viewer),"format");
      for(const [b,r] of inv.heads) {
        const node=rev(db,r);
        check(node.branch===b && node.epoch===last,"inventory");
      }
      const [kind,b,arg,extra]=action;
      let next=last;
      const changes=[];
      function add(name,before,parent,target,sport,path=[]) {
        const p=rev(db,parent);
        const row={branch:name,owner:p.owner,seq:before===null?1:p.seq+1,
                   parent,target,epoch:next,path,cmd:id,sport};
        const root=hash("rev",row);
        write("INSERT INTO rev VALUES (?,?)",root,json(row));
        changes.push([name,before,root]);
      }
      if(kind==="extend") {
        const {start}=limit(c,old.count,b);
        check(arg==="inherit" || arg==="source-"+start,"source");
        const e={order:old.order+1,prev:last,origin:old.origin,count:b,start,
                 source:arg==="inherit"?old.source:arg,cmd:id};
        next=hash("epoch",e);
        write("INSERT INTO epochs VALUES (?,?)",next,json(e));
        for(const [name,r] of inv.heads) add(name,r,r,null,rev(db,r).sport,[next]);
      } else {
        const current=head(db,b), r=rev(db,current);
        if(kind==="play") add(b,current,current,null,play(c,r.sport,epochs,id));
        else if(kind==="open") {
          check(same(arg,closure(db,b)),"proof");
          add(b,current,current,null,open(c,r.sport,arg,old));
        } else {
          check(kind==="fork" || kind==="restore","kind");
          let cursor=current;
          while(cursor!==null && cursor!==arg) cursor=rev(db,cursor).parent;
          check(cursor!==null,"unreachable");
          const target=rev(db,arg), index=epochs.findIndex(e=>e.id===target.epoch);
          check(index>=0 && target.owner===r.owner,"path");
          const path=epochs.slice(index+1).map(e=>e.id);
          if(kind==="fork") {
            check(!inv.heads.some(h=>h[0]===extra),"exists");
            add(extra,null,arg,arg,target.sport,path);
          } else {
            write("INSERT INTO safety VALUES (?,?,?,?)",id,current,arg,hash("safety",r.sport));
            add(b,current,current,arg,target.sport,path);
          }
        }
      }
      for(const [name,before,root] of changes) {
        if(before===null) write("INSERT INTO heads VALUES (?,?,1)",name,root);
        else write("UPDATE heads SET root=? WHERE branch=? AND root=? AND writable=1",root,name,before);
      }
      if(kind==="extend") write("UPDATE meta SET format=2,epoch=? WHERE id=1 AND epoch=? AND format=?",next,last,format);
      result={id,epoch:next,changes,viewer};
      write("INSERT INTO receipts VALUES (?,?,?)",id,json(req),json(result));
      write("INSERT INTO audit(cmd,proof) VALUES (?,?)",id,hash("publication",req,result));
      const after=inventory(db);
      check(after.meta[1]===next && same(after.meta.slice(2),inv.meta.slice(2)) &&
        after.heads.length===inv.heads.length+Number(kind==="fork") &&
        after.heads.every(([,root])=>rev(db,root).epoch===next) &&
        changes.every(([name,,root])=>head(db,name)===root),"incomplete");
      db.run("COMMIT");
    } catch (cause) {
      // SQLITE_FULL may have already rolled back. Preserve the primary error.
      // The experiment always reopens after a physical SQLite error.
      try { db.run("ROLLBACK"); } catch (rollback) { cause.rollback=String(rollback); }
      throw cause;
    }
    check(!lose,"lost acknowledgement");
    return {result,cuts};
  }
  // Reconstruct the historical branch sets independently of save() and of
  // the current inventory. Only the trusted origin and inputs are supplied.
  function auditBatches(db,genesis,commands) {
    const records=db.all("SELECT a.seq,a.cmd,a.proof,r.request,r.result FROM audit a JOIN receipts r ON a.cmd=r.cmd ORDER BY a.seq");
    const revisions=new Map(db.all("SELECT root,body FROM rev").map(([key,raw])=>{
      const r=parse(raw);
      check(hash("rev",r)===key,"revision digest");
      return [key,r];
    }));
    const live=new Map([["A",genesis]]), seen=new Set([genesis]);
    let epoch=revisions.get(genesis).epoch, batches=0, edges=0;
    check(records.length===commands.length && records.length===one(db,"SELECT count(*) FROM receipts")[0],"batch count");
    for(const [i,[num,id,proof,request,result]] of records.entries()) {
      const q=commands[i], receipt=parse(result);
      check(num===i+1 && request===json(q) && q.id===id && id===receipt.id &&
            hash("publication",q,receipt)===proof,"receipt");
      const [kind,b,target,child]=q.action;
      const names=kind==="extend"?[...live.keys()].sort():[kind==="fork"?child:b];
      check(same(names,receipt.changes.map(x=>x[0])),"batch members");
      if(kind==="extend") {
        const e=read(db,"epochs",receipt.epoch);
        check(e.cmd===id && e.prev===epoch && e.count===b,"epoch receipt");
        epoch=receipt.epoch;
        batches++;
        edges+=names.length;
      }
      check(epoch===receipt.epoch,"epoch drift");
      for(const [name,before,after] of receipt.changes) {
        const node=revisions.get(after);
        check((live.get(name)??null)===before && !seen.has(after) && node &&
              node.cmd===id && node.branch===name && node.epoch===epoch,"edge");
        if(kind==="extend") check(node.parent===before && same(node.sport,revisions.get(before).sport),"sport changed");
        if(kind==="restore" || kind==="fork") {
          let cur=live.get(b);
          while(cur && cur!==target) cur=revisions.get(cur).parent;
          check(cur===target && node.target===target && node.parent===(kind==="fork"?target:before) &&
                same(node.sport,revisions.get(target).sport),"target");
          let e=epoch;
          for(const hop of [...node.path].reverse()) {
            check(hop===e,"bridge");
            e=read(db,"epochs",e).prev;
          }
          check(e===revisions.get(target).epoch,"bridge");
        }
        seen.add(after);
        live.set(name,after);
      }
    }
    check(seen.size===revisions.size && one(db,"SELECT epoch FROM meta")[0]===epoch &&
          same([...live].sort(([x],[y])=>x<y?-1:x>y?1:0),db.all("SELECT branch,root FROM heads ORDER BY branch")),"final heads");
    return {batches,edges};
  }
  function scenario(c,full,inspect) {
    let db=init(c),pin=seal(db),serial=0;
    const genesis=head(db,"A"),initial=inventory(db),commands=[];
    const plan=(...action)=>preview(db,"cmd-"+(serial+1),action);
    const send=(q,opts)=>{
      const result=save(db,c,q,pin,opts);
      pin=seal(db);
      serial++;
      commands.push(q);
      return result;
    };
    const get=b=>rev(db,head(db,b));
    const reopen=()=>{
      db=db.reopen();
      check(one(db,"PRAGMA integrity_check")[0]==="ok" && seal(db)===pin,"reopen");
    };
    const failSweep=(q,n)=>{
      if(!full) return 0;
      for(let i=1;i<=n;i++) {
        deny("fault",()=>save(db,c,q,pin,{fail:i}));
        reopen();
      }
      return n;
    };
    const against=(sql,reason,fn)=>{
      db.run("BEGIN");
      try { db.run(sql); deny(reason,fn); } finally { db.run("ROLLBACK"); }
      check(seal(db)===pin,"mutation leaked");
    };
    const stale=preview(db,"stale",["extend",3,"inherit"]);
    send(plan("fork","A",genesis,"B"));
    deny("stale",()=>save(db,c,stale,pin));
    send(plan("play","A"));
    const completed=head(db,"A"), sport=get("A").sport, proof=closure(db,"A");
    deny("horizon",()=>save(db,c,plan("open","A",proof),pin));
    const first=plan("extend",3,"source-"+2*c.W);
    if(full) {
      for(const sql of ["UPDATE meta SET draft=1","UPDATE meta SET lease=1",
                        "UPDATE heads SET writable=0 WHERE branch='B'",
                        "UPDATE meta SET viewer='B'","UPDATE meta SET instance='local-2'"]) {
        db.run("BEGIN");
        db.run(sql);
        const reason=sql.includes("viewer")?"stale":sql.includes("instance")?"instance":"busy";
        const altered=inventory(db);
        db.run("ROLLBACK");
        const tmp=init(c);
        try {
          for(const q of commands) save(tmp,c,q,seal(tmp));
          tmp.run(sql);
          check(same(altered,inventory(tmp)),"fixture");
          const before=seal(tmp);
          deny(reason,()=>save(tmp,c,first,before));
          check(seal(tmp)===before,"stale write");
        } finally { tmp.close(); }
      }
      deny("permission",()=>save(db,c,{...first,confirmed:false},pin));
      deny("source",()=>save(db,c,plan("extend",3,"source-0"),pin));
    }
    if(full) {
      // Trigger a zero-row CAS on the second pointer after publishing the first.
      db.run("CREATE TEMP TRIGGER skip_pointer BEFORE UPDATE ON heads WHEN OLD.branch='B' BEGIN SELECT RAISE(IGNORE); END");
      deny("cas",()=>save(db,c,first,pin));
      check(seal(db)===pin,"partial CAS");
      reopen();
      // Force SQLite itself to run out of legal database pages late in Save.
      const pages=one(db,"PRAGMA page_count")[0];
      check(one(db,"PRAGMA max_page_count="+pages)[0]===pages,"page cap");
      db.run("CREATE TEMP TRIGGER pressure AFTER INSERT ON receipts BEGIN INSERT INTO safety VALUES ('pressure','x','y',zeroblob(1048576)); END");
      let fullError;
      try { save(db,c,first,pin); } catch (e) {fullError=e;}
      check(fullError && (/database or disk is full/i.test(fullError.message) ||
            fullError.errcode===13),"expected SQLITE_FULL, got "+String(fullError));
      check(seal(db)===pin,"partial after SQLITE_FULL");
      reopen();
    }
    let faults=failSweep(first,8);
    // Simulate transport loss after successful COMMIT. Reconstruct the
    // expected post-image from the known pre-image and original input log.
    deny("lost acknowledgement",()=>save(db,c,first,pin,{lose:true}));
    const expected=init(c);
    let receipt;
    try {
      for(const q of [...commands,first]) receipt=save(expected,c,q,seal(expected));
      pin=seal(expected);
    } finally { expected.close(); }
    reopen();
    commands.push(first); serial++;
    const retry=save(db,c,first,pin);
    check(retry.cuts===0 && same(retry.result,receipt.result) && receipt.cuts===8,"retry");
    deny("permission",()=>save(db,c,first,pin,{admin:false}));
    deny("id conflict",()=>save(db,c,{...first,action:["extend",5,"inherit"]},pin));
    if(full) {
      db.run("UPDATE meta SET draft=1");
      const withDraft=seal(db);
      check(same(save(db,c,first,withDraft).result,receipt.result),"retry while busy");
      deny("busy",()=>save(db,c,plan("extend",5,"inherit"),withDraft));
      check(seal(db)===withDraft,"draft changed");
      db.run("UPDATE meta SET draft=0");
      check(seal(db)===pin,"draft reset");
    }
    send(plan("extend",5,"inherit"));
    check(same(get("A").sport,sport) && get("B").sport.tick===0,"extension moved a branch");
    check(read(db,"epochs",rev(db,completed).epoch).count===2,"historical scope");
    send(plan("fork","A",completed,"C"));
    const child=head(db,"C");
    check(child!==completed && get("C").parent===completed && get("C").target===completed &&
          get("C").path.length===2 && get("C").seq===1,"fork");
    send(plan("fork","C",completed,"D"));
    deny("unreachable",()=>save(db,c,plan("restore","B",child),pin));
    deny("proof",()=>save(db,c,plan("open","C",[genesis,proof[1]]),pin));
    deny("marker",()=>open(c,{...sport,marker:{...sport.marker,done:["close"]}},proof,{count:5}));
    const op=plan("open","C",proof);
    faults+=failSweep(op,4);
    const opened=send(op);
    check(opened.cuts===4 && get("C").sport.tick===c.W*2 && get("C").sport.opening===3,"opening");
    deny("not completed",()=>save(db,c,plan("open","C",proof),pin));
    send(plan("open","D",proof));
    check(same(get("C").sport,get("D").sport),"nested branch");
    const previous=head(db,"C"),restore=plan("restore","C",completed);
    faults+=failSweep(restore,5);
    check(send(restore).cuts===5,"restore cuts");
    const restored=head(db,"C");
    check(get("C").parent===previous && get("C").target===completed &&
          same(get("C").sport,sport) && get("C").path.length===2 &&
          same(one(db,"SELECT oldRoot,target,sport FROM safety WHERE cmd=?",restore.id),
               [previous,completed,hash("safety",rev(db,previous).sport)]),"restore");
    check(save(db,c,op,pin).cuts===0 && head(db,"C")===restored,"late retry");
    send(plan("open","C",proof));
    check(same(get("C").sport,rev(db,previous).sport),"reopened timeline");
    send(plan("open","A",proof));
    send(plan("play","A"));
    const report=[];
    for(const n of [50,100,250]) {
      const ext=plan("extend",n,n===100?"inherit":"source-"+(get("A").sport.tick+1));
      if(n===50) faults+=failSweep(ext,12);
      const old=get("A"), result=send(ext);
      check(result.cuts===12 && same(old.sport,get("A").sport),"4-way save");
      send(plan("open","A",closure(db,"A")));
      send(plan("play","A"));
      const a=get("A").sport;
      check(a.tick===n*c.W-1 && a.closes===n && a.development===n &&
            a.opening===n && a.recovery===n-1,"phase count");
      report.push({n,ordinal:a.tick,trace:a.trace});
    }
    reopen();
    const meta=inventory(db).meta;
    check(same(meta.slice(2),initial.meta.slice(2)) && meta[0]===2,"job or viewer");
    const epochs=chain(db,c,meta[1]);
    check(same(epochs.map(e=>e.count),[2,3,5,50,100,250]),"chain");
    // Independent continuous clock oracle. No epoch lookup or stored sport input.
    let year=c.Y,week=c.O,trace=hash("start",hash("creation","R",c,2,"rng-frozen"));
    for(let i=0;i<250*c.W;i++) {
      const k=i>=100*c.W?100:i>=5*c.W?5:i>=2*c.W?2:0;
      const source=k?"source-"+k*c.W:null;
      trace=hash("tick",trace,i,year,week,source);
      if(++week>c.W) { week=1; year++; }
      if(report.some(x=>x.ordinal===i)) check(report.find(x=>x.ordinal===i).trace===trace,"clock");
    }
    check(trace===get("A").sport.trace && year===c.Y+250 && week===c.O,"continuous control");
    check(save(db,c,first,pin).cuts===0 && seal(db)===pin,"late extension retry");
    check(get("B").sport.tick===0,"B moved");
    send(plan("play","B"));
    const {marker:ma,...a}=get("A").sport, {marker:mb,...b}=get("B").sport;
    check(same(a,b) && ma.cmd!==mb.cmd && ma.trace===mb.trace &&
          same(ma.done,mb.done),"delayed branch");
    reopen();
    const publication=auditBatches(db,genesis,commands);
    check(publication.batches===5 && publication.edges===16,"publication count");
    if(full) {
      // Fault fixture: even a locally consistent receipt cannot silently omit B.
      const bad=parse(one(db,"SELECT result FROM receipts WHERE cmd=?",first.id)[0]);
      bad.changes.pop();
      db.run("BEGIN");
      try {
        db.run("UPDATE receipts SET result=? WHERE cmd=?",json(bad),first.id);
        db.run("UPDATE audit SET proof=? WHERE cmd=?",hash("publication",first,bad),first.id);
        deny("batch members",()=>auditBatches(db,genesis,commands));
      } finally {db.run("ROLLBACK");}
    }
    const verify=()=>check(seal(db)===pin,"anchor");
    if(full) {
      for(const sql of ["DELETE FROM safety","DELETE FROM receipts WHERE cmd='cmd-3'",
          "DELETE FROM audit WHERE seq=3","UPDATE heads SET root=(SELECT root FROM heads WHERE branch='C') WHERE branch='B'",
          "UPDATE meta SET format=1","UPDATE epochs SET body='{}'","UPDATE rev SET body='{}'"])
        against(sql,"anchor",verify);
      against("UPDATE epochs SET body='{}'","content",()=>chain(db,c,meta[1]));
      against("UPDATE rev SET body='{}'","content",()=>get("A"));
    }
    // A fresh database uses the trusted input log, never the saved pointers.
    const rebuilt=init(c);
    try {
      for(const command of commands) save(rebuilt,c,command,seal(rebuilt));
      check(same(rows(db),rows(rebuilt)) && seal(rebuilt)===pin,"root replay");
    } finally {rebuilt.close();}
    if(inspect) inspect({db,c,pin,genesis,commands});
    const counts=rows(db).map(([name,rs])=>[name,rs.length]);
    const fingerprint=pin;
    db.close();
    return {calendar:c,report,publication,counts,commandCount:commands.length,faults,fingerprint};
  }
  // Scale fixture seeds metadata siblings directly. Only the extension goes
  // through the real lab writer. Payload excludes SQLite page overhead.
  function scale(n) {
    const c=clock(61,37);
    let db=init(c);
    const parent=head(db,"A"), p=rev(db,parent);
    db.run("BEGIN IMMEDIATE");
    for(let i=1;i<n;i++) {
      const branch="b"+String(i).padStart(3,"0");
      const node={...p,branch,seq:1,parent,target:parent,cmd:"seed-"+branch};
      const root=hash("rev",node);
      db.run("INSERT INTO rev VALUES (?,?)",root,json(node));
      db.run("INSERT INTO heads VALUES (?,?,1)",branch,root);
    }
    db.run("COMMIT");
    const sizes=()=>tables.map(t=>one(db,"SELECT count(*) FROM "+t)[0]);
    const old=sizes(), q=preview(db,"extend-all",["extend",250,"inherit"]);
    const {result,cuts}=save(db,c,q,seal(db));
    check(cuts===2*n+4 && result.changes.length===n,"writes");
    const post=seal(db);
    db=db.reopen();
    check(seal(db)===post && same(sizes().map((x,i)=>x-old[i]),[0,0,1,n,0,1,1]),"scale reopen");
    const receiptBytes=one(db,"SELECT length(result) FROM receipts")[0];
    const revisionBytes=one(db,"SELECT sum(length(body)) FROM rev WHERE root IN (SELECT root FROM heads)")[0];
    check(result.changes.every(([name,before,after])=>head(db,name)===after &&
      same(rev(db,before).sport,rev(db,after).sport)),"moved");
    db.close();
    return {branches:n,writes:cuts,receiptBytes,revisionBytes};
  }
  if(visit) return visit({init,clock,head,save,preview,seal,scenario,auditBatches,hash,read,rev,chain,open,play});
  const scaleResults=[1,4,16,64,256].map(scale);
  const scenarios=[scenario(clock(61,37),true),scenario(clock(52,1),false),scenario(clock(3,2),false)];
  return {edge,scenarios,scaleResults,expectedExceptions,sqliteFullCases:1};
}
module.exports=experiment;
module.exports.nodeDriver=nodeDriver;

// Native reproduction, Node 22.13+ with node:sqlite. No path arguments.
function nodeDriver() {
  const {DatabaseSync}=require("node:sqlite");
  const {mkdtempSync,rmSync}=require("node:fs");
  const {tmpdir}=require("node:os");
  const {join}=require("node:path");
  return ()=>{
    const tmp=mkdtempSync(join(tmpdir(),"squash-epoch-lab-"));
    const path=join(tmp,"ephemeral.sqlite");
    function connect() {
      const db=new DatabaseSync(path);
      return {
        all(sql,...params) {return db.prepare(sql).all(...params).map(row=>Object.values(row));},
        run(sql,...params) {db.prepare(sql).run(...params);},
        reopen() {db.close(); return connect();},
        close() {db.close(); rmSync(tmp,{recursive:true});}
      };
    }
    return connect();
  };
}

if(require.main===module) {
  const {createHash}=require("node:crypto");
  const result=experiment(nodeDriver(),s=>createHash("sha256").update(s).digest("hex"));
  require("node:assert/strict").deepStrictEqual(result,require("./horizon.json"));
  console.log(JSON.stringify(result,null,2));
}
