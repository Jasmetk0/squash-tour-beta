"use strict";
function sqlJsDriver(SQL) {
  function connect(bytes) {
    const db=new SQL.Database(bytes);
    return {
      run(sql,...params) { db.run(sql,params); },
      all(sql,...params) {
        const s=db.prepare(sql), rows=[];
        try {
          s.bind(params);
          while(s.step()) rows.push(s.get());
          return rows;
        } finally { s.free(); }
      },
      reopen(){const image=db.export(); db.close(); return connect(image);},
      close(){db.close();}
    };
  }
  return ()=>connect();
}
module.exports=sqlJsDriver;
