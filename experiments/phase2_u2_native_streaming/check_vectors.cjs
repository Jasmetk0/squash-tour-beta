// Independent check limited to the hand-authored stored-block vectors.
// No native execution, generic deflate support or engine dependence.
function checkVectors(cases) {
  function check(ok) { if (!ok) throw Error("invalid vector"); }
  function consume(s) {
    let pos = 0;
    function take(n) {
      check(n >= 0 && n <= s.length-pos);
      const start = pos;
      pos += n;
      return s.slice(start,pos);
    }
    const u8 = () => take(1).charCodeAt(0);
    const u32 = () => u8()*16777216 + u8()*65536 + u8()*256 + u8();
    return {take, u8, u32, record:()=>take(u32()), end:()=>pos === s.length};
  }
  function block(frame) {
    const s = consume(frame);
    const tag = s.take(3);
    check(tag === "UC4" || (tag === "UA1" && frame.charCodeAt(7) === 0));
    const n = s.u32();
    if (tag === "UA1") s.u8();
    const z = consume(s.record());
    check(s.end() && z.u8() === 120 && z.u8() === 1 && z.u8() === 1);
    const count = z.u8()+z.u8()*256;
    check(count <= n && count+z.u8()+z.u8()*256 === 65535);
    const data = z.take(count);
    let sum = 1, total = 0;
    for (let i=0; i<data.length; i++) {
      sum += data.charCodeAt(i);
      total += sum;
    }
    check(z.u32() === (total%65521)*65536+sum%65521 && z.end());
    return {n,data};
  }
  function reconstruct({n,data}) {
    if (n === data.length) return data;
    const r = consume(data);
    const keys = Array.from({length:r.u8()},()=>r.take(r.u8()));
    const mask = consume(r.record());
    const channels = new Map();
    const cols = keys.map(k => {
      const field = k.endsWith('_hash":') ? "" : k;
      if (!channels.has(field)) channels.set(field,consume(r.record()));
      return channels.get(field);
    });
    check(r.end());
    let out = "";
    while (!mask.end()) {
      const c = mask.take(1);
      if (c !== "\xff") out += c;
      else {
        const index = mask.u8();
        check(index < keys.length);
        out += keys[index];
        const start = out.length;
        for (;;) {
          const value = cols[index].take(1);
          if (value === "\0") break;
          out += value;
        }
        check(out.length-start >= 1 && out.length-start <= 194);
      }
      check(out.length <= n);
    }
    check(out.length === n && cols.every(c => c.end()));
    return out;
  }
  const bytes = s => (s.match(/../g)||[]).map(h=>String.fromCharCode(parseInt(h,16))).join("");
  let rejected = 0;
  for (const test of cases) {
    const payload = block(bytes(test.frame));
    check(payload.n === test.size);
    let value;
    try { value = reconstruct(payload); }
    catch (error) {
      check(error.message === "invalid vector" && test.expected === null);
      rejected++;
      continue;
    }
    check(test.expected !== null && value === bytes(test.expected));
  }
  check(rejected === 10 && cases.length === 16);
  return {accepted: cases.length-rejected, rejected};
}
if (require.main === module) console.log(JSON.stringify(checkVectors(require("./evidence/vectors.json"))));
module.exports = checkVectors;
