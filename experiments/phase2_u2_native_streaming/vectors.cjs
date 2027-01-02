// Hand-authored UC4 dictionary and mask. One uncompressed DEFLATE block
// per member. No encoder or zlib dependency, no generated sporting data.
"use strict";
function vectors() {
  const byte = String.fromCharCode;
  const be = n => byte(n>>>24, (n>>>16)&255, (n>>>8)&255, n&255);
  const rec = s => be(s.length)+s;
  const le16 = n => byte(n&255, (n>>>8)&255);
  function member(data) {
    if (data.length >= 65536) throw Error("not a single stored block");
    let a = 1, b = 0;
    for (const c of data) {
      a = (a+c.charCodeAt(0))%65521;
      b = (b+a)%65521;
    }
    return "\x78\x01\x01"+le16(data.length)+le16(~data.length)+data+be(65536*b+a);
  }
  const hex = s => [...s].map(c => c.charCodeAt(0).toString(16).padStart(2,"0")).join("");
  if (hex(member("")) !== "7801010000ffff00000001") throw Error("empty zlib");
  const keys = ['"alpha_hash":','"v":','"beta_hash":'];
  const header = "\x03"+keys.map(k => byte(k.length)+k).join("");
  const raw = '{"alpha_hash":"A","v":-0.00,"beta_hash":"B","s":"\\u00e9"}\n'.repeat(12);
  const mask = '{\xff\x00,\xff\x01,\xff\x02,"s":"\\u00e9"}\n'.repeat(12);
  const hashes = '"A"\0"B"\0'.repeat(12);
  const values = "-0.00\0".repeat(12);
  const columns = (m=mask,h=hashes,v=values) => header+rec(m)+rec(h)+rec(v);
  const valid = columns();
  if (valid.length >= raw.length) throw Error("literal sentinel");
  const set = [];
  function add(name, payload, expected=raw, accepted=true) {
    for (const tag of ["UC4","UA1"]) {
      const prefix = tag+be(expected.length)+(tag === "UA1" ? "\x00":"");
      const frame = prefix+rec(member(payload));
      if (member(payload).length > expected.length+32) throw Error("member cap");
      set.push({name, tag, frame: hex(frame), size: expected.length,
                expected: accepted ? hex(expected): null});
    }
  }
  add("empty", "", "");
  add("literal", "\0\xffsplit\xc3\xa9", "\0\xffsplit\xc3\xa9");
  add("two-hash-channel",valid);
  add("missing-value",columns(mask,hashes,values.slice(0,-1)),raw,false);
  add("surplus-hash",columns(mask,hashes+'"C"\0'),raw,false);
  add("missing-id",columns(mask+"\xff"),raw,false);
  add("invalid-id",columns(mask.replace("\xff\x02","\xff\x03")),raw,false);
  add("extra-trailer",valid+"!",raw,false);
  return set;
}
if (require.main === module) process.stdout.write(JSON.stringify(vectors(),null,2)+"\n");
module.exports = vectors;
