// Supplementary specification check only. No native build, compression or engine.
'use strict';

function check(value) {
  if (!value) throw Error('lexical model mismatch');
}

function manual(s) {
  const matches = [];
  for (let pos = 0; pos < s.length;) {
    const start = s.indexOf('"', pos);
    if (start < 0) break;
    pos = start + 1;
    let i = pos;
    while (i < s.length && i - pos < 63 && /[a-zA-Z0-9_]/.test(s[i])) i++;
    if (i === pos || i + 2 >= s.length || s[i] !== '"' || s[i + 1] !== ':') continue;
    i += 2;
    const value = i;
    if (s[i] === '"') {
      i++;
      while (i < s.length && i - value <= 192 && /[a-zA-Z0-9._:/-]/.test(s[i])) i++;
      if (s[i] !== '"') continue;
      i++;
    } else {
      while (i < s.length && i - value < 128 && /[a-z0-9.+-]/.test(s[i])) i++;
      if (i === value) continue;
    }
    if (i >= s.length || !',}]'.includes(s[i])) continue;
    matches.push([start, s.slice(start, value), s.slice(value, i)]);
    pos = i;
  }
  return matches;
}

function model() {
  const stats = {blocks: 0, hits: 0, layouts: 0, eligible: 0, differentSubsets: 0, ff: 0};
  const pattern = /("[a-zA-Z0-9_]{1,63}":)("[a-zA-Z0-9._:/-]{0,192}"|[a-z0-9.+-]{1,128})(?=[,}\]])/g;
  function verify(s) {
    stats.blocks++;
    if (s.includes('\xff')) {
      stats.ff++;
      return;
    }
    const matches = manual(s);
    const expected = [...s.matchAll(pattern)].map(m => [m.index, m[1], m[2]]);
    check(JSON.stringify(matches) === JSON.stringify(expected));
    stats.hits += matches.length;
    const fields = new Map();
    for (const [, k, v] of matches) {
      if (!fields.has(k)) fields.set(k, {count: 0, bytes: 0});
      const f = fields.get(k);
      f.count++;
      f.bytes += v.length + 1;
    }
    const full = [...fields.keys()].filter(k => fields.get(k).count > 1)
      .sort((a, b) => fields.get(b).count - fields.get(a).count).slice(0, 255);
    const saved = k => fields.get(k).count * (k.length - 3);
    const pruned = full.filter(k => saved(k) > k.length + 5);
    if (pruned.length !== full.length) stats.differentSubsets++;
    for (const keys of [full, pruned]) {
      if (!keys.length) continue;
      const group = k => k.endsWith('_hash":') ? '' : k;
      const selected = new Set(keys);
      const streams = new Map(keys.map(k => [group(k), '']));
      let predictedMask = s.length, predictedTotal = s.length + 5 + streams.size * 4;
      for (const k of keys) {
        predictedMask -= fields.get(k).bytes + saved(k);
        predictedTotal += 1 + k.length - saved(k);
      }
      let mask = '', last = 0;
      for (const [pos, k, v] of expected) {
        if (!selected.has(k)) continue;
        mask += s.slice(last, pos) + '\xff\x00';
        last = pos + k.length + v.length;
        streams.set(group(k), streams.get(group(k)) + v + '\0');
      }
      mask += s.slice(last);
      const total = 1 + keys.reduce((n, k) => n + 1 + k.length, 0)
        + 4 + mask.length + [...streams.values()].reduce((n, c) => n + 4 + c.length, 0);
      check(predictedMask === mask.length && predictedTotal === total);
      stats.layouts++;
      if (total < s.length) stats.eligible++;
    }
  }
  verify('');
  for (let i = 0; i < 256; ++i) {
    const c = String.fromCharCode(i);
    for (const template of ['"a?":1,', '"k":"?",', '"l":?1,', '"m":2?']) {
      verify(template.replace('?', c).repeat(20));
    }
  }
  for (const n of [0, 1, 62, 63, 64]) {
    for (const m of [0, 1, 127, 128, 129, 191, 192, 193]) {
      for (const delimiter of [',', '}', ']', ' ', '']) {
        const k = '"' + 'x'.repeat(n) + '":';
        const v = 'y'.repeat(m);
        verify((k + v + delimiter + k + '"' + v + '"' + delimiter).repeat(4));
      }
    }
  }
  const record = '{"w":0,"w":1,' + '"first_hash":"AA","second_hash":-0.00e+1,'.repeat(48)
    + '"p":"\\u0078"}';
  for (let i = 0; i <= record.length; i++) verify(record.slice(0, i));
  const distinct = Array.from({length: 300}, (_, i) => '"k' + (300 - i) + '":1,').join('');
  verify(distinct.repeat(5));
  verify(distinct.repeat(2) + record);
  return stats;
}
console.log(JSON.stringify(model()));
