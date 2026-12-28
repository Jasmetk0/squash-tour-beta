"use strict";
// Two independent SQLite handles. Shared database in the private sql.js VFS.
// Timings are controlled at SQL boundaries, with no scheduler or user data.
const horizon=require("./horizon.cjs");
const driver=require("./sqljs_driver.cjs");
function races(SQL,sha,native) {
  const check=(v,m)=>{if(!v) throw Error(m);};
  function rejects(fn,expected) {
    try {fn();} catch(e) {check(expected.test(e.message),String(e));return;}
    throw Error("missing rejection "+expected);
  }
  const lock=/database is locked/;
  let number=0;
  function pair() {
    const file="race-"+(++number)+".sqlite";
    const connect=()=>{
      const db=native?native():driver(SQL)();
      db.run("ATTACH '"+file+"' AS shared");
      db.run("PRAGMA busy_timeout=0");
      check(db.all("PRAGMA shared.journal_mode")[0][0]==="delete","rollback journal");
      return {...db,run(sql,...args){
        // Put all application tables in the shared file. main is empty and private.
        db.run(sql.replace(/^CREATE TABLE /,"CREATE TABLE shared."),...args);
      }};
    };
    return connect;
  }
  const cases=[];
  for(const kind of ["extend","fork","restore","play","draft","identical","held-reader","disconnect"]) {
    const connect=pair();
    horizon(connect,sha,({init,clock,head,save,preview,seal})=>{
      const c=clock(61,37);
      let a=init(c);
      const genesis=head(a,"A");
      save(a,c,preview(a,"fork-B",["fork","A",genesis,"B"]),seal(a));
      save(a,c,preview(a,"finish",["play","A"]),seal(a));
      let b=connect();
      const prior=seal(a);
      check(seal(b)===prior && b.all("SELECT count(*) FROM shared.sqlite_master WHERE type='table'")[0][0]===7,"not shared");
      const oldEpoch=b.all("SELECT epoch FROM meta")[0][0];
      const q=preview(a,"E1",["extend",3,"inherit"]);
      const rivals={extend:["extend",5,"inherit"],fork:["fork","A",genesis,"C"],
                    restore:["restore","A",genesis],play:["play","B"]};
      const other=rivals[kind]?preview(b,"other",rivals[kind]):q;
      let hits=0,committing=false,closed=false;
      const wrapped={...a,run(sql,...args) {
        if(closed) throw Error("handle closed");
        if(sql==="COMMIT") committing=true;
        a.run(sql,...args);
        if(!sql.startsWith("UPDATE heads") || ++hits!==1) return;
        check(head(a,"A")!==head(b,"A") && head(a,"B")===head(b,"B"),"injection point");
        if(kind==="held-reader") b.run("BEGIN");
        check(seal(b)===prior,"dirty read");
        if(kind==="disconnect") {
          closed=true; a.close();
          throw Error("closed without commit");
        }
        if(kind==="held-reader") return;
        if(kind==="draft") rejects(()=>b.run("UPDATE meta SET draft=1"),lock);
        else rejects(()=>save(b,c,other,prior),lock);
      }};
      if(kind==="held-reader" || kind==="disconnect") {
        rejects(()=>save(wrapped,c,q,prior),kind==="held-reader"?lock:/closed without commit/);
        check((kind==="held-reader")===committing,"wrong boundary");
        if(kind==="held-reader") b.run("ROLLBACK");
        if(kind==="held-reader") a.close();
        b.close();
        a=connect(); b=connect();
        check(seal(a)===prior && seal(b)===prior,"partial publication");
        check(save(b,c,q,prior).cuts===8,"fresh retry");
      } else {
        const first=save(wrapped,c,q,prior);
        const after=seal(b);
        check(first.cuts===8 && after===seal(a) && after!==prior,"visibility");
        if(kind==="identical") {
          const second=save(b,c,q,after);
          check(second.cuts===0 && JSON.stringify(second.result)===JSON.stringify(first.result),"retry");
        } else if(kind==="draft") {
          b.run("UPDATE meta SET draft=1 WHERE epoch=?",oldEpoch);
          check(b.all("SELECT changes()")[0][0]===0,"stale draft");
        } else rejects(()=>save(b,c,other,after),/^stale$/);
        check(seal(b)===after,"unexpected second write");
      }
      check(seal(a)===seal(b) && a.all("SELECT count(*) FROM receipts WHERE cmd='E1'")[0][0]===1 &&
            b.all("PRAGMA shared.integrity_check")[0][0]==="ok","outcome");
      cases.push([kind,seal(b)]);
      a.close();
      b.close();
    });
  }
  check(new Set(cases.map(x=>x[1])).size===1,"schedules disagree");
  return {journal:"delete",schedules:cases.map(x=>x[0]),finalDigest:cases[0][1]};
}
module.exports=races;

if(require.main===module) {
  const {mkdtempSync,rmSync}=require("node:fs");
  const {join}=require("node:path");
  const {tmpdir}=require("node:os");
  const {DatabaseSync}=require("node:sqlite");
  const sha=s=>require("node:crypto").createHash("sha256").update(s).digest("hex");
  const dir=mkdtempSync(join(tmpdir(),"squash-locks-"));
  function native() {
    const db=new DatabaseSync(":memory:");
    return {
      all(sql,...params){return db.prepare(sql).all(...params).map(row=>Object.values(row));},
      run(sql,...params){
        const match=/^ATTACH '(race-[0-9]+\.sqlite)' AS shared$/.exec(sql);
        if(match) db.prepare("ATTACH ? AS shared").run(join(dir,match[1]));
        else db.prepare(sql).run(...params);
      },
      close(){db.close();}
    };
  }
  try {
    const result=races(null,sha,native);
    require("node:assert/strict").deepStrictEqual(result,require("./contention.json"));
    console.log(JSON.stringify(result,null,2));
  } finally {rmSync(dir,{recursive:true});}
}
