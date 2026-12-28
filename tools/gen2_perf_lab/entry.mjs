// Offline Entry/Draw controls. Inputs contain identities and counters, no career payloads.
const count = n => Number.isSafeInteger(n) && n >= 0;
const time = n => Number.isFinite(n) && n >= 0;
const hash = h => typeof h === "string" && /^[0-9a-f]{64}$/.test(h);
const head = h => Array.isArray(h) && h.length === 2 && /^rev-\d{6}$/.test(h[0]) && hash(h[1]);
const same = (x,y) => JSON.stringify(x) === JSON.stringify(y);
const timing = ["wall","cpu","preview_s","execute_s","save_s"];
const volume = ["bytes_read","blobs_read","bytes_written","blobs_written","bytes","calls"];
const modes = ["00","10","11","01"];

function check(ok, name) {
  if (!ok) throw new Error("Invalid Entry evidence: " + name);
}

function identity(w) {
  check(hash(w.input) && hash(w.portfolio) && head(w.source) && head(w.saved.head) &&
    count(w.ordinal) && count(w.players) && w.players && count(w.editions) && w.editions &&
    count(w.active_receipts) && Object.values(w.closed).every(count) &&
    [w.run,w.branch].every(x => typeof x === "string" && x.length), "input");
  const commands = new Set();
  let decisions = 0;
  const stages = w.saved.rows.map((r,i) => {
    check(hash(r.receipt) && typeof r.command === "string" && !commands.has(r.command), "receipt");
    commands.add(r.command);
    if (r.command.startsWith("native-portfolio:decide:")) {
      check(i === decisions && r.command === "native-portfolio:decide:"+w.ordinal+":"+(i+1) &&
        count(r.applications) && hash(r.ordered_apps), "decision");
      if (w.context) {
        check(r.schema === w.context.schema && count(r.changed) && r.changed <= r.applications &&
          count(r.closed_lists) && count(r.closed_rows) && r.closed_lists <= r.closed_rows &&
          (r.closed_lists > 0) === (r.closed_rows > 0) &&
          (r.schema.endsWith(".v2") || !r.closed_rows), "result shape");
      }
      decisions++;
      return "decide";
    }
    check(/^native-portfolio:draw:.+/.test(r.command) && [r.draw,r.field,r.input,r.schedule].every(hash), "Draw");
    return "draw";
  });
  check(decisions && (stages.length > decisions || (w.context && w.ordinal === 7 &&
    stages.length === 2 && w.players === 72 && w.editions === 11)), "missing stage");
  return stages;
}

function validate(w, leg, reference, profiled) {
  const stages = identity(w);
  check([leg.open_s,leg.reopen_s,leg.copy_s].every(time) && leg.samples.length === stages.length &&
    same(leg.samples.at(-1).head,w.saved.head), "incomplete window");
  let peak = 0;
  for (const [i,s] of leg.samples.entries()) {
    check(s.stage === stages[i] && head(s.head) && same(s.head,reference.samples[i].head) &&
      Number(s.head[0].slice(4)) === Number(w.source[0].slice(4))+i+1, "intermediate root");
    check(timing.every(k => time(s[k])) && s.wall > 0 &&
      s.preview_s+s.execute_s+s.save_s <= s.wall + 0.000002 &&
      count(s.peak_kib) && s.peak_kib > 0 && s.peak_kib >= peak, "timing");
    peak = s.peak_kib;
    check(s.delta && Object.values(s.delta).every(count) && s.delta.blobs_written > 0 &&
      s.delta.bytes_written > 0, "counter");
    if (profiled) {
      check(count(s.select) && count(s.sql) && s.select <= s.sql && s.profile &&
        Object.keys(s.profile).length && Object.values(s.profile).every(
          v => v.length === 3 && count(v[0]) && time(v[1]) && time(v[2])), "profile");
    } else {
      check(!["sql","select","profile","facts","prepared","fallback"].some(k => k in s), "traced timing");
    }
  }
}

function summarize(leg) {
  const result = {peak_kib:leg.samples.at(-1).peak_kib};
  for (const stage of ["decide","draw","all"]) {
    const rows = leg.samples.filter(r => stage === "all" || r.stage === stage);
    if (!rows.length) continue;
    for (const k of timing) result[stage+"."+k] = rows.reduce((v,r) => v+r[k],0);
    for (const k of volume) {
      // Sparse deltas omit unchanged counters. A wholly absent writer is ambiguous.
      const absent = ["bytes","calls"].includes(k) && !rows.some(r => k in r.delta);
      result[stage+"."+k] = absent ? null : rows.reduce((v,r) => v+(r.delta[k] ?? 0),0);
    }
  }
  return result;
}

function contrast(a,b) {
  if ([...a,...b].includes(null)) return {unavailable:true,raw_a:a,raw_b:b};
  const avg = pair => (pair[0]+pair[1])/2;
  const deltas = b.map((x,i) => x-a[i]);
  return {a:avg(a),b:avg(b),delta:avg(deltas),pct:avg(a) ? 100*avg(deltas)/avg(a) : null,
    paired_deltas:deltas, direction:deltas.every(x => x < 0) ? "lower" :
      deltas.every(x => x > 0) ? "higher" : "mixed_or_tied"};
}

function compare(rows, from, to) {
  return Object.fromEntries(Object.keys(rows[0]).map(k => {
    const values = indices => indices.map(i => rows[i][k]);
    return [k,contrast(values(from),values(to))];
  }));
}

function archive(book) {
  check(book.base === "baaec90d8ed95e818d0c330a7ddbf3d9ae55a086" &&
    book.candidate === "0afaadc580cdb680911600511470b3b31c66028e" &&
    same(book.order,["A01","B01","B02","A02"]) &&
    same(book.windows.map(w => w.ordinal),[6,22,42,62]), "expected #2345");
  const cases = book.windows.map(w => {
    const legs = book.order.map(k => w.timing[k]);
    const fax = w.ordinal === 62;
    check(w.players === (fax ? 1040 : 72) && same(identity(w),fax ?
      ["decide","draw","draw","draw","draw"] : ["decide","decide","draw"]), "workload");
    for (const l of legs) validate(w,l,legs[0],false);
    const results = compare(legs.map(summarize),[0,3],[1,2]);
    let followup = null;
    if (w.ordinal === 22) {
      const second = ["B03","A03","A04","B04"].map(k => w.followup_BAAB[k]);
      for (const l of second) validate(w,l,legs[0],false);
      followup = compare(second.map(summarize),[1,2],[0,3])["all.wall"];
    }
    const profiles = {};
    for (const key of ["Aprofile","Bprof"]) {
      const l = w.profile[key];
      validate(w,l,legs[0],true);
      const draws = l.samples.filter(s => s.stage === "draw");
      const calls = name => draws.reduce((n,s) => n + Object.entries(s.profile)
        .filter(([k]) => k.endsWith(":"+name)).reduce((a,[,v]) => a+v[0],0),0);
      profiles[key] = {draws:draws.length,history:calls("history_receipt"),
        batches:calls("to_submission_batch"),fields:calls("_build_field")};
    }
    return {ordinal:w.ordinal,applications:w.saved.rows[0].applications,
      same_ordered_list:fax ? null : w.saved.rows[0].ordered_apps === w.saved.rows[1].ordered_apps,
      results,followup,profiles};
  });
  return {scope:"historical_2345",base:book.base,candidate:book.candidate,cases};
}

function diagnostics(leg) {
  return leg.samples.map(s => {
    const {stage,prepared,fallback,facts,sql,select,profile} = s;
    check(count(prepared) && count(fallback) && facts && Object.entries(facts).every(([key,v]) =>
      ["applications","origin"].includes(key) && count(v.hits) && count(v.misses)), "reuse counters");
    check((leg.context.prepared !== "0" || prepared+fallback === 0) &&
      (leg.context.evidence !== "0" || !Object.keys(facts).length), "disabled reuse");
    return {stage,prepared,fallback,facts,sql,select,profile};
  });
}

function entry(legs) {
  if (legs.length === 1) return archive(legs[0]);
  check([8,13].includes(legs.length), "expected eight timings and optionally five diagnostics");
  const order = [...modes,...modes.slice().reverse(),...modes,"vv"];
  const reference = legs[0];
  const workers = new Set();
  let signature;
  const profiles = {};
  for (const [i,leg] of legs.entries()) {
    const {worker,context,profiled,copy_s,open_s,reopen_s,samples,...saved} = leg;
    const {prepared,evidence,...environment} = context;
    const label = order[i];
    const expected = flag => flag === "v" ? "verify" : flag;
    check(typeof worker === "string" && /^[0-9a-f]{32}$/.test(worker) && !workers.has(worker), "duplicate worker");
    workers.add(worker);
    check(profiled === (i>=8) && evidence === expected(label[0]) && prepared === expected(label[1]),
      "order or mode");
    const settings = environment.settings;
    check(environment.python && environment.system && hash(environment.binary) &&
      ["entry_portfolio_result.v1","entry_portfolio_result.v2"].includes(environment.schema) &&
      settings.SQUASH_GEN2_PROFILE === "fast" && settings.PYTHONHASHSEED === "0" &&
      settings.SQUASH_GEN2_MAX_READERS === "1" && settings.SQUASH_GEN2_ARCHIVE_READERS === "0" &&
      settings.SQUASH_GEN2_SLOT_WORKERS === "1" && settings.SQUASH_GEN2_MATCH_WORKERS === "0" &&
      !("restore" in saved || "replay" in saved), "environment");
    check(!("status" in saved || "stop_reason" in saved) &&
      settings.SQUASH_GEN2_CPP_CANONICAL === "on", "worker status or writer");
    if (leg.players === 72 && leg.editions === 11 && [6,7,10,22,42].includes(leg.ordinal)) {
      check(same(identity(leg),leg.ordinal === 7 ? ["decide","decide"] : ["decide","decide","draw"]),
        "synthetic cohort");
    }
    const current = {saved,environment};
    signature ??= current;
    check(same(signature,current), "Saved history or runtime drift");
    validate(leg,leg,reference,profiled);
    if (profiled) profiles[label] = diagnostics(leg);
  }
  const coverage = {};
  for (const [mode,rows] of Object.entries(profiles)) {
    const attempts = rows.flatMap(r => Object.values(r.facts));
    coverage[mode] = {
      fact_hits:attempts.reduce((n,r) => n+r.hits,0),
      fact_misses:attempts.reduce((n,r) => n+r.misses,0),
      accepted:rows.reduce((n,r) => n+r.prepared,0),
      fallback:rows.reduce((n,r) => n+r.fallback,0),
      full_verification:mode === "vv"
    };
  }
  const runs = legs.slice(0,8).map(summarize);
  const effect = (x,y) => compare(runs,[x,7-x],[y,7-y]);
  return {scope:"entry_reuse",identity:signature,order:order.slice(0,8),runs,profiles,coverage,
    evidence_alone:effect(0,1),prepared_alone:effect(0,3),both:effect(0,2),
    evidence_with_prepared:effect(3,2),prepared_with_evidence:effect(1,2)};
}

export {entry};
