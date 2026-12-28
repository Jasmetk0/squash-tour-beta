"use strict";
// Controlled interruption test. No path or command is supplied by the user.
// The native runner launches itself in a separate process per boundary.
const horizon=require("./horizon.cjs");
const driver=require("./sqljs_driver.cjs");
const check=(v,m)=>{if(!v) throw Error(m);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);

function seed(api,clock) {
  const {init,head,preview,save,seal}=api;
  const db=init(clock);
  try {
    save(db,clock,preview(db,"fork-B",["fork","A",head(db,"A"),"B"]),seal(db));
    save(db,clock,preview(db,"finish",["play","A"]),seal(db));
    return {before:seal(db),req:preview(db,"E1",["extend",3,"inherit"])};
  } finally {db.close();}
}

function interrupt(api,c,db,fixture,cut,stop) {
  let index=0;
  let closed=false;
  const wrapped={...db,run(sql,...params) {
    if(closed) throw Error("handle closed");
    db.run(sql,...params);
    if(/^(INSERT|UPDATE) /.test(sql)) index++;
    else if(sql==="COMMIT") {
      check(index===8,"wrong statement count");
      index++;
    } else return;
    if(index===cut) {
      closed=true;
      stop();
      throw Error("stop returned");
    }
  }};
  api.save(wrapped,c,fixture.req,fixture.before);
  throw Error("missed interruption");
}
function checkRecovery(api,c,connect,fixture,cut,expected) {
  const db=connect();
  try {
    const found=db.all("SELECT request,result FROM receipts WHERE cmd='E1'");
    const after=cut===9;
    check(db.all("PRAGMA integrity_check")[0][0]==="ok","integrity");
    check(found.length===Number(after) && api.seal(db)===(after?expected:fixture.before),"partial image");
    if(after) check(same(JSON.parse(found[0][0]),fixture.req),"foreign receipt");
    const retry=api.save(db,c,fixture.req,after?expected:fixture.before);
    check(retry.cuts===(after?0:8) && api.seal(db)===expected,"retry");
    if(after) check(same(JSON.parse(found[0][1]),retry.result),"wrong result");
  } finally {db.close();}
  const final=connect();
  try {check(api.seal(final)===expected,"final reopen");} finally {final.close();}
}

// Test the same SQL boundaries with a controlled close, without claiming
// process death, native durability or WAL support in the JS virtual filesystem.
function simulated(SQL,sha) {
  const expected=require("./contention.json").finalDigest;
  const verified=[];
  for(let cut=1;cut<=9;cut++) {
    function connect() {
      const db=driver(SQL)();
      db.run("ATTACH 'close-"+cut+".sqlite' AS shared");
      return {...db,run(sql,...params){db.run(sql.replace(/^CREATE TABLE /,"CREATE TABLE shared."),...params);}};
    }
    horizon(connect,sha,api=>{
      const c=api.clock(61,37);
      const fixture=seed(api,c), writer=connect();
      try {
        interrupt(api,c,writer,fixture,cut,()=>{writer.close();throw Error("controlled close");});
      } catch(e) {check(e.message==="controlled close",String(e));}
      checkRecovery(api,c,connect,fixture,cut,expected);
      verified.push(cut);
    });
  }
  return {method:"connection-close",cuts:verified,finalDigest:expected};
}
module.exports=simulated;

function native(path,journal) {
  const {DatabaseSync}=require("node:sqlite");
  return ()=>{
    const db=new DatabaseSync(path);
    check(journal==="wal" || journal==="delete","mode");
    check(db.prepare("PRAGMA journal_mode="+journal).get().journal_mode===journal,"journal");
    db.exec("PRAGMA synchronous=FULL");
    return {
      all(sql,...params){return db.prepare(sql).all(...params).map(row=>Object.values(row));},
      run(sql,...params){db.prepare(sql).run(...params);},
      close(){db.close();}
    };
  };
}
function sha256(s) {
  return require("node:crypto").createHash("sha256").update(s).digest("hex");
}
// The child runs only from a generated -e script with its own private location.
module.exports.child=function(path,mode,fixture,cut) {
  const connect=native(path,mode);
  horizon(connect,sha256,api=>{
    interrupt(api,api.clock(61,37),connect(),fixture,cut,()=>{
      // Send a synchronous boundary marker. A signal alone could also be
      // external process loss before the requested SQL statement.
      require("node:fs").writeSync(1,"cut="+cut+"\n");
      process.kill(process.pid,"SIGKILL");
    });
  });
};
if(require.main===module) {
  check(process.platform!=="win32","POSIX signal test only");
  const {mkdtempSync,rmSync}=require("node:fs");
  const {join}=require("node:path");
  const {tmpdir}=require("node:os");
  const {spawnSync}=require("node:child_process");
  const expected=require("./contention.json").finalDigest;
  const dir=mkdtempSync(join(tmpdir(),"squash-restart-"));
  const verified=[];
  try {
    for(const mode of ["delete","wal"]) for(let cut=1;cut<=9;cut++) {
      const path=join(dir,mode+"-"+cut+".sqlite"), connect=native(path,mode);
      horizon(connect,sha256,api=>{
        const c=api.clock(61,37), fixture=seed(api,c);
        const line="require("+JSON.stringify(__filename)+").child(..."+JSON.stringify([path,mode,fixture,cut])+")";
        const r=spawnSync(process.execPath,["--input-type=commonjs","-e",line],{timeout:30000,encoding:"utf8"});
        check(!r.error && r.signal==="SIGKILL" && r.stdout==="cut="+cut+"\n",
              "unexpected boundary or child failure: "+(r.error || r.stderr || r.stdout));
        checkRecovery(api,c,connect,fixture,cut,expected);
        verified.push([mode,cut]);
      });
    }
  } finally {rmSync(dir,{recursive:true});}
  console.log(JSON.stringify({method:"SIGKILL",verified,finalDigest:expected},null,2));
}
