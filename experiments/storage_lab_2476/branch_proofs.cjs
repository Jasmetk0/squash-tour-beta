"use strict";
// A trusted full audit may issue a detached fingerprint of the publication
// ledger. This is a local, synthetic experiment, never a public import API.
const horizon=require("./horizon.cjs");
const driver=require("./sqljs_driver.cjs");
const json=JSON.stringify, parse=JSON.parse, same=(a,b)=>json(a)===json(b);
const check=(v,s)=>{if(!v) throw Error(s);};
const keys=m=>Array.from(m.keys()).sort();
function transfer(SQL,sha,observe) {
  const create=SQL?driver(SQL):horizon.nodeDriver();
  return horizon(create,sha,({scenario,clock,hash,seal,rev,head,auditBatches,play,open})=>{
    const report=[];
    let refusals=0;
    function deny(msg,fn) {
      try {fn();} catch(e) {check(e.message===msg,msg+" got "+e.message); refusals++; return;}
      throw Error("accepted "+msg);
    }
    function run({db,c,pin,genesis,commands}) {
      // Snapshot covers the whole audit and all four exports.
      db.run("BEGIN");
      try {
        check(seal(db)===pin && db.all("SELECT draft FROM meta")[0][0]===0,"source");
        auditBatches(db,genesis,commands);
        const ledger=db.all("SELECT request,result FROM receipts JOIN audit USING(cmd) ORDER BY seq")
          .map(([request,result])=>{
            const {id,action}=parse(request), {epoch,changes}=parse(result);
            return [id,action,epoch,changes];
          });
        const epochRows=db.all("SELECT root,body FROM epochs").map(([r,v])=>[r,parse(v)])
          .sort((a,b)=>a[1].order-b[1].order);
        const meta={contract:"lab-06",sporting:"R",clock:c,genesis,epochRows,ledger};
        const trusted=hash("audited-publication",meta);
        const fullCount=db.all("SELECT count(*) FROM rev")[0][0];
        const fullSize=db.all("SELECT sum(length(body)) FROM rev")[0][0];
        const selectedView=branch=>({branch,root:head(db,branch),viewer:branch,mode:"fixed-spine"});
        for(const [branch] of db.all("SELECT branch FROM heads ORDER BY branch")) {
          const intent=selectedView(branch);
          const spine=[],safety=[];
          for(let k=intent.root;k!==null;) {
            const r=rev(db,k);
            spine.unshift([k,r]);
            const backup=db.all("SELECT cmd,oldRoot,target,sport FROM safety WHERE cmd=?",r.cmd);
            if(backup.length) safety.unshift(backup[0]);
            k=r.parent;
          }
          const frame={intent,meta,spine,safety};
          const pkg=parse(json(frame));
          const independent={trusted,intent:parse(json(intent))};
          const strict=missing(pkg);
          check(strict.length===3 && !strict.includes(branch),"dependency list");
          deny("missing "+strict.join(","),()=>verify(pkg,independent,false));
          const result=verify(pkg,independent,true);
          if(observe) observe(parse(json(pkg)));
          const before=refusals;
          const bad=(reason,edit)=>{
            const x=parse(json(frame));
            edit(x);
            // Transport checksum is intentionally recomputed by the producer.
            const wire=json(x);
            const checksum=sha(wire);
            deny(reason,()=>{check(sha(wire)===checksum,"transport");verify(parse(wire),independent,true);});
          };
          deny("external trust",()=>verify(pkg,{intent},true));
          deny("external trust",()=>verify(pkg,{intent,trusted:pin},true));
          bad("intent",x=>x.intent.root=x.spine.at(-2)[0]);
          bad("intent",x=>x.intent.viewer="absent");
          bad("intent",x=>x.intent.mode="full-replay");
          bad("contract",x=>x.extras=[]);
          bad("external trust",x=>x.meta.sporting="other");
          bad("external trust",x=>x.meta.clock.O=1);
          bad("external trust",x=>x.meta.epochRows[1][1].source=null);
          bad("external trust",x=>x.meta.epochRows.splice(2,1));
          bad("external trust",x=>x.meta.ledger.reverse());
          bad("external trust",x=>x.meta.ledger.find(r=>r[1][0]==="extend")[3].pop());
          bad("external trust",x=>x.meta.ledger.find(r=>r[1][3]==="D")[1][1]="A");
          bad("pair",x=>x.spine[0].push({extra:true}));
          bad("pair",x=>x.spine[0].pop());
          bad("spine",x=>x.spine.shift());
          bad("spine",x=>x.spine.push(x.spine.at(-1)));
          bad("revision",x=>x.spine.at(-1)[1].sport.tick++);
          bad("revision",x=>x.spine.at(-1)[1].owner="foreign");
          bad("revision",x=>x.spine.at(-1)[1].epoch=x.meta.epochRows[0][0]);
          bad("safety",x=>x.safety.length?x.safety.pop():x.safety.push([]));
          if(branch==="D") {
            check(result.nested && !spine.some(([,r])=>r.branch==="C"),"nested example");
            // Exercise the semantic checks even with a recomputed external pin.
            for(const [expected,mutate] of [
              ["reachability",x=>x.meta.ledger.find(r=>r[1][3]==="D")[1][1]="B"],
              ["batch membership",x=>x.meta.ledger.find(r=>r[1][0]==="extend")[3].pop()],
              ["previous root",x=>x.meta.ledger.find(r=>r[1][0]==="extend")[3][1][1]=genesis],
              ["epoch chain",x=>x.meta.epochRows.splice(2,1)]
            ]) {
              const x=parse(json(frame));mutate(x);
              deny(expected,()=>verify(x,{intent,trusted:hash("audited-publication",x.meta)},true));
            }
          }
          check(same(pkg,frame),"mutated");
          report.push({branch,missing:strict,spine:spine.length,excluded:fullCount-spine.length,
            backup:safety.length,fullBodies:fullSize,selectedBodies:spine.reduce((n,x)=>n+json(x[1]).length,0),
            ledgerBytes:json(meta).length,envelopeBytes:json(pkg).length,negative:refusals-before,
            publicationPin:trusted,head:intent.root});
        }
      } finally {db.run("ROLLBACK");}
    }
    // A witness for an extension is required even if it predates the fork.
    function missing({meta,spine}) {
      const have=new Set(spine.map(([r])=>r)), gaps=new Set();
      for(const [,a,,changes] of meta.ledger) if(a[0]==="extend")
        for(const [b,before,after] of changes)
          if(!have.has(before) || !have.has(after)) gaps.add(b);
      return [...gaps].sort();
    }
    // No access to source DB, inventory or original inputs from this point.
    function verify(frame,authority,allowDetached) {
      check(same(Object.keys(frame),["intent","meta","spine","safety"]),"contract");
      const {intent,meta,spine,safety}=frame;
      check(same(intent,authority.intent) && intent.viewer===intent.branch &&
        intent.mode==="fixed-spine","intent");
      check(Array.isArray(spine) && spine.every(pair=>Array.isArray(pair) && pair.length===2),"pair");
      const gaps=missing(frame);
      if(gaps.length && !allowDetached) throw Error("missing "+gaps.join(","));
      check(authority.trusted===hash("audited-publication",meta),"external trust");
      const {clock:c,genesis,ledger,epochRows}=meta;
      check(meta.contract==="lab-06" && meta.sporting==="R","contract");
      const origin=hash("creation","R",c,2,"rng-frozen");
      const epochs=[];
      for(const [id,e] of epochRows) {
        const previous=epochs.at(-1);
        check(e.order===epochs.length && id===hash("epoch",e) &&
          e.origin===origin && e.prev===(previous?.id??null) &&
          (previous?e.start===previous.count*c.W && e.count>previous.count:
                    e.count===2 && e.start===0 && e.source===null),"epoch chain");
        epochs.push({id,...e});
      }
      const live=new Map([["A",genesis]]);
      const links=new Map([[genesis,{parent:null,branch:"A",epoch:0}]]);
      const ids=new Set();
      let n=0,nested=false;
      for(const [id,action,epoch,edges] of ledger) {
        const [kind,b,target,child]=action;
        check(!ids.has(id) && ["fork","restore","extend","play","open"].includes(kind),"action");
        ids.add(id);
        const names=kind==="extend"?keys(live):[kind==="fork"?child:b];
        check(same(names,edges.map(e=>e[0])),"batch membership");
        if(kind==="extend") {
          const prior=epochs[n], current=epochs[++n];
          check(current && current.cmd===id && current.count===b &&
            current.source===(target==="inherit"?prior.source:target),"publication");
        }
        check(epoch===epochs[n].id,"effective epoch");
        if(kind==="fork" || kind==="restore") {
          let cur=live.get(b);
          while(cur && cur!==target) cur=links.get(cur).parent;
          check(cur && cur===target && (kind!=="fork" || !live.has(child)),"reachability");
          if(child===intent.branch && b!==links.get(target).branch) nested=true;
        }
        for(const [branch,before,after] of edges) {
          check(before===(live.get(branch)??null) && !links.has(after),"previous root");
          links.set(after,{parent:kind==="fork"?target:before,branch,epoch:n,id,action});
          live.set(branch,after);
        }
      }
      check(n+1===epochs.length && live.get(intent.branch)===intent.root,"head");
      const expected=[];
      for(let root=intent.root;root!==null;root=links.get(root).parent) expected.unshift(root);
      check(same(expected,spine.map(([r])=>r)),"spine");
      const seen=new Map(), required=[];
      for(const [root,r] of spine) {
        const l=links.get(root);
        check(hash("rev",r)===root && r.parent===l.parent && r.branch===l.branch &&
              r.epoch===epochs[l.epoch].id,"revision");
        seen.set(root,r);
        if(root===genesis) {
          check(r.cmd==="origin" && r.seq===0 && r.owner==="sport-A","origin");
          continue;
        }
        const [kind,,arg]=l.action;
        const p=seen.get(l.parent), copy=kind==="restore"||kind==="fork";
        check(p && r.cmd===l.id && r.owner===p.owner && r.seq===(kind==="fork"?1:p.seq+1) &&
          r.target===(copy?arg:null),"owner");
        const start=links.get(copy?arg:l.parent).epoch;
        check(same(r.path,epochs.slice(start+1,l.epoch+1).map(e=>e.id)),"bridge");
        let s=p.sport;
        if(copy) {
          s=seen.get(arg).sport;
          if(kind==="restore") required.push([r.cmd,l.parent,arg,hash("safety",p.sport)]);
        } else if(kind==="play") s=play(c,s,epochs.slice(0,l.epoch+1),r.cmd);
        else if(kind==="open") {
          let at=l.parent;
          while(seen.get(at).cmd!==s.marker.cmd) {
            const node=seen.get(at);at=node.target||node.parent;
          }
          check(arg[0]===at,"closure root");
          s=open(c,s,arg,epochs[l.epoch]);
        }
        check(same(s,r.sport),"sport");
      }
      check(same(required,safety),"safety");
      return {nested};
    }
    const source=scenario(clock(61,37),false,run);
    return {source:source.fingerprint,report,refusals};
  });
}
module.exports=transfer;
if(require.main===module) {
  const sha=s=>require("node:crypto").createHash("sha256").update(s).digest("hex");
  const result=transfer(null,sha);
  require("node:assert/strict").deepStrictEqual(result,require("./branch_proofs.json"));
  console.log(JSON.stringify(result,null,2));
}
