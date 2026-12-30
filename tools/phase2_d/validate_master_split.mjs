import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const ENGINE = 'SQUASH_ENGINE_MASTER_VISION.md';
const FAX = 'FAX_MASTER_VISION.md';
const ARCHIVE = 'SQUASH_ENGINE_MASTER_V90_ORIGINAL.md';
const V90_BLOB = 'd06f5a96c7dde3f322270f3f9d94c0ddfaeed15c';
const ORIGINAL_SPLIT = '9d9b39b1884f71fa70258dd859bbf2431e09201b';
const PRE_APPROVAL_SPLIT = '5c37fae04dd30472d1443fd29954bc9f9d1c0f19';
const HOLD = 'Rozdělení nabývá účinnosti po výslovném schválení vlastníkem a začlenění do `buuk`';
const EVIDENCE = 'docs/coordination/PHASE2_D_MASTER_DELTA.md';
const DECISIONS = 'tools/phase2_d/master_split_decisions.json';
const DOCS = [ENGINE, FAX, ARCHIVE, 'AGENTS.md', 'CLAUDE.md', 'CURRENT_STATE.md',
  'ROADMAP.md', 'PROJECT_CONSTITUTION_TECHNICAL_PLAN.md', 'docs/PRE_ALPHA_TEST_POLICY.md', EVIDENCE];
const REGISTRIES = [[28, 411], [29, 88], [30, 69]];
const FAX_IDS = Array.from({ length: 7 }, (_, index) => `PAQ-${135 + index}`);
const FAX_ANCHOR = '3119-minimální-fax-testovací-šablona-pro-akceptační-průchod';
const STATUS = /\[(?:ROZHODNUTO|PROZATÍMNÍ|CÍLOVÁ FUNKCE|OTEVŘENO|ODLOŽENO|POZDĚJI|DECIDED|PROVISIONAL|TARGET|OPEN|DEFERRED|LATER)\b[^\]\n]*\]/gu;
const SHA = /^[a-f0-9]{40}$/;

const lineCount = text => text.split('\n').length - Number(text.endsWith('\n'));
const fingerprint = text => createHash('sha256').update(text).digest('hex');
const same = (left, right) => left.length === right.length && left.every((item, index) => item === right[index]);

function readPaq(name, text, fail) {
  const rows = new Map();
  for (const [index, line] of text.split('\n').entries()) {
    const row = /^(\d+)\.\s+\*\*(PAQ-\d{3})\s+((?:\[[^\]\n]+\])+)\s*(?:\*\*)?\s+[–—-]\s+/.exec(line);
    if (!row) continue;
    const [, number, id, tags] = row;
    if (Number(number) !== Number(id.slice(4))) fail('paq-number', `${name}:${index + 1} ${id}`);
    if (rows.has(id)) fail('duplicate-id', `${name}:${index + 1} ${id}`);
    rows.set(id, { tags, line, number: index + 1 });
  }
  return rows;
}

function registry(text, section) {
  const lines = text.split('\n');
  const start = lines.findIndex(line => line.startsWith(`# ${section}. `));
  const end = lines.findIndex(line => line.startsWith(`# ${section + 1}. `));
  if (start < 0 || end <= start) return [];
  return lines.slice(start + 1, end).filter(line => /^\d+\. /.test(line));
}

function sectionText(text, section) {
  const lines = text.split('\n');
  const start = lines.findIndex(line => /^#{1,6} (\d+(?:\.\d+)*)\.? /.exec(line)?.[1] === section);
  if (start < 0) return '';
  const depth = lines[start].indexOf(' ');
  const end = lines.findIndex((line, index) => index > start && new RegExp(`^#{1,${depth}} `).test(line));
  return lines.slice(start, end < 0 ? undefined : end).join('\n');
}

export function inspectApprovedDecisions(engine, fax, approval) {
  const issues = [];
  const masters = { engine, fax };
  const approved = ['D1A', 'D2A', 'D3A', 'D4A'];
  const evidence = /^https:\/\/github\.com\/Jasmetk0\/squash-tour-beta\/issues\/2476#issuecomment-\d+$/;
  if (!evidence.test(approval?.source ?? '')) {
    return [{ kind: 'owner-approval-source', detail: 'Expected the owner decision in issue #2476.' }];
  }
  for (const id of approved) {
    const checks = approval.decisions?.[id];
    if (!Array.isArray(checks) || checks.length === 0) {
      issues.push({ kind: 'owner-approval', detail: id });
      continue;
    }
    for (const { master, section, requires } of checks) {
      const doc = masters[master] ?? '';
      const passage = section ? sectionText(doc, section) : doc.split('\n\n').slice(0, 3).join('\n\n');
      if (!passage.includes(id) || !passage.includes(`(${approval.source})`) ||
          !Array.isArray(requires) || !requires.length || requires.some(phrase => !passage.includes(phrase))) {
        issues.push({ kind: 'owner-approval', detail: `${id} ${master} ${section ?? 'preamble'}` });
      }
    }
  }
  return issues;
}

export function inspectSplit(v90, engine, fax, archive, decisions, originalSplit = false) {
  const issues = [];
  const fail = (kind, detail) => issues.push({ kind, detail });
  if (v90 !== archive) fail('archive', 'The v90 archive differs from the original.');
  const original = readPaq('v90', v90, fail);
  const engineRows = readPaq('Engine', engine, fail);
  const faxRows = readPaq('FAX', fax, fail);
  if (original.size !== 157 || engineRows.size !== original.size ||
      [...original.keys()].some(id => !engineRows.has(id))) {
    fail('paq-set', 'Expected the same 157 PAQ IDs in v90 and Engine.');
  }
  if (faxRows.size !== FAX_IDS.length || FAX_IDS.some(id => !faxRows.has(id))) {
    fail('fax-paq-set', 'Expected PAQ-135–141 in FAX.');
  }
  const aliases = [];
  const changedPaq = [];
  const faxAcceptance = sectionText(fax, '31.19');
  for (const [id, source] of original) {
    const target = engineRows.get(id);
    if (!target) continue;
    if (target.tags !== source.tags) fail('paq-status', id);
    if (FAX_IDS.includes(id)) {
      const moved = faxRows.get(id);
      if (!moved || moved.line !== source.line || !faxAcceptance.split('\n').includes(moved.line)) {
        fail('fax-paq-content', id);
      }
      const expectedAlias = `${id.slice(4)}. **${id} ${source.tags}** — obsahová položka FAX akceptační šablony; úplné znění a původní stav v [FAX Master §31.19]`;
      const oldAlias = `${expectedAlias}(${FAX}).`;
      const linkedAlias = `${expectedAlias}(${FAX}#${FAX_ANCHOR}).`;
      if (target.line !== linkedAlias && !(originalSplit && target.line === oldAlias)) fail('fax-paq-alias', id);
      aliases.push(id);
    } else if (target.line !== source.line) {
      const decision = decisions.paq[id];
      if (decision?.sourceLine !== source.number || !decision.variants.includes(fingerprint(target.line))) {
        fail('unmapped-paq-change', id);
      }
      changedPaq.push({ id, sourceLine: source.number, targetLine: target.number,
        disposition: decision?.disposition, evidence: decision?.evidence });
    }
  }
  for (const id of Object.keys(decisions.paq)) {
    if (!changedPaq.some(row => row.id === id) && !(originalSplit && decisions.paq[id].addedByD)) {
      fail('missing-paq-change', id);
    }
  }

  const registries = {};
  for (const [section, count] of REGISTRIES) {
    const before = registry(v90, section);
    const after = registry(engine, section);
    const ids = Array.from({ length: count }, (_, index) => String(index + 1));
    for (const [name, rows] of [['v90', before], ['Engine', after]]) {
      if (!same(rows.map(line => line.split('.', 1)[0]), ids)) fail('registry-ids', `${name} §${section}`);
    }
    for (const [index, line] of after.entries()) {
      if (before[index] && !same(line.match(STATUS) ?? [], before[index].match(STATUS) ?? [])) {
        fail('registry-status', `§${section} #${index + 1}`);
      }
    }
    registries[section] = {
      count: after.length,
      rewritten: after.flatMap((line, index) => line === before[index] ? [] : [index + 1]),
    };
  }

  for (const [name, text] of [[ENGINE, engine], [FAX, fax]]) {
    const preamble = text.split('\n\n').slice(0, 3).join('\n\n');
    if (!preamble.includes(HOLD) || !preamble.includes(`(${ARCHIVE})`)) fail('master-hold', name);
  }
  if (!engine.includes('ATP Earth ani jiné ne-FAX balíčky nejsou podřízené FAX Masteru') ||
      !fax.includes('autoritou výhradně pro FAX; jiné sportovní balíčky mu nepodléhají')) {
    fail('master-scope', 'Missing Engine or FAX scope declaration.');
  }

  const movements = decisions.scope.map(entry => {
    const [old, next, scoped] = [sectionText(v90, entry.source), sectionText(engine, entry.engine),
      sectionText(fax, entry.fax)];
    if (!old.includes(entry.sourceText) || !next.includes(entry.engineText) || !scoped.includes(entry.faxText)) {
      fail('scope-map', entry.id);
    }
    return { id: entry.id, source: entry.source, engine: entry.engine, fax: entry.fax,
      disposition: entry.disposition, evidence: entry.evidence };
  });
  const normative = text => text.split('\n').map(line => line.trim().replace(/\s+/gu, ' '))
    .filter(line => line.length >= 120 && /^\*\*\[(?:ROZHODNUTO|PROZATÍMNÍ|CÍLOVÁ FUNKCE|OTEVŘENO|ODLOŽENO)/u.test(line));
  const engineRules = new Set(normative(engine));
  const duplicateRules = [...new Set(normative(fax))].filter(line => engineRules.has(line));
  if (duplicateRules.length) fail('duplicate-normative-line', duplicateRules);
  return { issues, aliases, changedPaq, registries, movements,
    paq: { original: original.size, engine: engineRows.size, fax: faxRows.size },
    size: { original: lineCount(v90), engine: lineCount(engine), fax: lineCount(fax) }, duplicateRules };
}

function localAnchors(text) {
  const anchors = new Set();
  const used = new Map();
  for (const line of withoutFences(text)) {
    for (const explicit of line.matchAll(/\b(?:id|name)=["']([^"']+)["']/g)) anchors.add(explicit[1]);
    const heading = /^#{1,6}\s+(.+?)\s*#*\s*$/.exec(line);
    if (!heading) continue;
    const base = heading[1].toLowerCase().replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
      .replace(/[^\p{L}\p{M}\p{N}\s_-]/gu, '').replace(/\s/g, '-');
    let occurrence = used.get(base) ?? 0;
    let anchor = occurrence ? `${base}-${occurrence}` : base;
    while (anchors.has(anchor)) anchor = `${base}-${++occurrence}`;
    used.set(base, occurrence + 1);
    anchors.add(anchor);
  }
  return anchors;
}

function* withoutFences(text) {
  let fence;
  for (const line of text.split('\n')) {
    const marker = /^\s{0,3}(`{3,}|~{3,})(.*)$/.exec(line);
    if (marker && !fence) {
      fence = marker[1];
    } else if (marker && marker[1].startsWith(fence) && !marker[2].trim()) {
      fence = undefined;
    } else if (!fence) {
      yield line;
    }
  }
}

function markdownLinks(text) {
  const destinations = new Set();
  for (const line of withoutFences(text)) {
    for (const m of line.matchAll(/\]\(<?([^\s<>)]*)>?(?:\s+"[^"]*")?\)|^\s{0,3}\[[^\]]+\]:\s*<?([^\s<>]+)>?/g)) {
      destinations.add(m[1] ?? m[2]);
    }
  }
  return destinations;
}

export function inspectLinks(file, before, after, readTarget) {
  const prior = markdownLinks(before);
  const issues = [];
  const external = [];
  let checked = 0;
  for (const href of markdownLinks(after)) {
    if (prior.has(href)) continue;
    if (/^(https?:|mailto:|\/\/)/i.test(href)) {
      external.push({ file, href });
      continue;
    }
    const separator = href.indexOf('#');
    let target;
    let anchor;
    try {
      target = decodeURIComponent(separator < 0 ? href : href.slice(0, separator));
      anchor = separator < 0 ? '' : decodeURIComponent(href.slice(separator + 1));
    } catch {
      issues.push({ kind: 'bad-link-encoding', file, href });
      continue;
    }
    const resolved = target ? path.posix.normalize(path.posix.join(path.posix.dirname(file), target)) : file;
    if (path.posix.isAbsolute(target) || resolved.startsWith('../') || resolved === '..' || target.includes('\0')) {
      issues.push({ kind: 'bad-link-path', file, href });
      continue;
    }
    const content = readTarget(resolved, Boolean(anchor));
    if (content === undefined) {
      issues.push({ kind: 'missing-link-target', file, href });
      continue;
    }
    const numeric = /^L(\d+)(?:-L(\d+))?$/.exec(anchor);
    if (numeric) {
      const first = Number(numeric[1]);
      const last = Number(numeric[2] ?? numeric[1]);
      if (first < 1 || last < first || last > lineCount(content)) {
        issues.push({ kind: 'bad-line-anchor', file, href });
      }
    } else if (anchor && !localAnchors(content).has(anchor)) {
      issues.push({ kind: 'missing-heading-anchor', file, href });
    }
    checked++;
  }
  return { issues, external, checked };
}

function git(...args) {
  return execFileSync('git', args, { maxBuffer: 8 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe'] });
}

const read = (ref, file) => git('show', `${ref}:${file}`).toString('utf8');

export function validateCommits(base, split) {
  if (!SHA.test(base ?? '') || !SHA.test(split ?? '')) {
    throw new Error('Usage: node tools/phase2_d/validate_master_split.mjs <base commit SHA> <split commit SHA>');
  }
  git('merge-base', '--is-ancestor', base, split);
  const v90 = read(base, ENGINE);
  const engine = read(split, ENGINE);
  const fax = read(split, FAX);
  const archive = read(split, ARCHIVE);
  const originalSplit = split === ORIGINAL_SPLIT;
  const approvedSplit = !originalSplit && split !== PRE_APPROVAL_SPLIT;
  const decisions = JSON.parse(read(originalSplit ? PRE_APPROVAL_SPLIT : split, DECISIONS));
  const result = inspectSplit(v90, engine, fax, archive, decisions, originalSplit);
  if (approvedSplit) result.issues.push(...inspectApprovedDecisions(engine, fax, decisions.approval));
  const oldBlob = git('rev-parse', `${base}:${ENGINE}`).toString().trim();
  const archiveBlob = git('rev-parse', `${split}:${ARCHIVE}`).toString().trim();
  if (oldBlob !== V90_BLOB || archiveBlob !== V90_BLOB) {
    result.issues.push({ kind: 'archive-blob', oldBlob, archiveBlob });
  }
  const exists = (ref, file) => {
    try {
      git('cat-file', '-e', `${ref}:${file}`);
      return true;
    } catch (error) {
      if (error.status !== 1 && error.status !== 128) throw error;
      return false;
    }
  };
  const external = [];
  let linksChecked = 0;
  for (const file of DOCS) {
    if (file === EVIDENCE && originalSplit) continue;
    const before = file === FAX || file === ARCHIVE ? v90 : file === EVIDENCE ? '' : read(base, file);
    const after = read(split, file);
    const check = inspectLinks(file, before, after, (target, withAnchor) => {
      if (!exists(split, target)) return undefined;
      return withAnchor ? read(split, target) : '';
    });
    result.issues.push(...check.issues);
    external.push(...check.external);
    linksChecked += check.checked;
  }
  const entrypoints = ['AGENTS.md', 'CLAUDE.md', 'ROADMAP.md', 'PROJECT_CONSTITUTION_TECHNICAL_PLAN.md'];
  for (const file of entrypoints) {
    const after = read(split, file);
    if (file === 'CLAUDE.md' && originalSplit) continue;
    const opening = after.slice(0, 4000).replace(/\s+/gu, ' ');
    const approvalSource = decisions.approval?.source;
    const hold = approvedSplit
      ? Boolean(approvalSource) && opening.includes('approved split is integrated into `buuk`') &&
        opening.includes('Merge requires separate owner consent') &&
        opening.includes(approvalSource)
      : /approval(?: and |\/)integration|approved and integrated/iu.test(opening);
    const branch = opening.includes('buuk') || (originalSplit && file === 'ROADMAP.md');
    const namesMaster = opening.includes(ENGINE) || file === 'ROADMAP.md';
    if (!hold || !branch || !namesMaster || !opening.includes('v90')) {
      result.issues.push({ kind: 'entrypoint-authority', file });
    }
  }
  return { base, split, oldBlob, archiveBlob, ...result,
    approvedDecisions: approvedSplit ? Object.keys(decisions.approval?.decisions ?? {}) : [], linksChecked, external,
    result: 'Structural validation only. External link availability and semantic approval require review.' };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const result = validateCommits(...process.argv.slice(2));
    console.log(JSON.stringify(result, null, 2));
    process.exitCode = result.issues.length ? 1 : 0;
  } catch (error) {
    console.error(error.stderr?.toString().trim() || error.message);
    process.exitCode = 2;
  }
}
