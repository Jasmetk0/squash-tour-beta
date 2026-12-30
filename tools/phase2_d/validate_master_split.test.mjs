import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { inspectApprovedDecisions, inspectLinks, inspectSplit } from './validate_master_split.mjs';

const BASE = 'a67574fa6f28b89820ff3126b68d9f07d05cae7f';
const SPLIT = '9d9b39b1884f71fa70258dd859bbf2431e09201b';
const PRE_APPROVAL = '5c37fae04dd30472d1443fd29954bc9f9d1c0f19';
const enginePath = 'SQUASH_ENGINE_MASTER_VISION.md';
const fromGit = (ref, file) => execFileSync('git', ['show', `${ref}:${file}`], {
  encoding: 'utf8',
  maxBuffer: 8 * 1024 * 1024,
});
const original = fromGit(BASE, enginePath);
const engine = fromGit(SPLIT, enginePath);
const fax = fromGit(SPLIT, 'FAX_MASTER_VISION.md');
const archive = fromGit(SPLIT, 'SQUASH_ENGINE_MASTER_V90_ORIGINAL.md');
const decisions = JSON.parse(fromGit(PRE_APPROVAL, 'tools/phase2_d/master_split_decisions.json'));

for (const [kind, changedEngine, changedFax, changedArchive = archive] of [
  ['archive', engine, fax, archive + '\n'],
  ['paq-set', engine.replace(/^5\. \*\*PAQ-005[^\n]*\n/m, ''), fax],
  ['duplicate-id', engine + '\n' + engine.match(/^1\. \*\*PAQ-001.*$/m)[0], fax],
  ['paq-status', engine.replace(/(1\. \*\*PAQ-001 )\[RESOLVED[^\]]+\]/, '$1[OPEN]'), fax],
  ['fax-paq-alias', engine.replace(/(135\. \*\*PAQ-135[^\n]*)\(FAX_MASTER_VISION\.md\)/, '$1(other.md)'), fax],
  ['fax-paq-content', engine, fax.replace('každá země použitá hráčem', 'každá později přidaná země')],
  ['unmapped-paq-change', engine.replace(/^(127\. \*\*PAQ-127.*)$/m, '$1 Added claim.'), fax],
  ['registry-ids', engine.replace(/(^# 30\. [\s\S]*?\n)69\. /m, (_, prefix) => `${prefix}70. `), fax],
  ['registry-status', engine.replace(/(^# 29\. [\s\S]*?\n1\. )/m, '$1[DECIDED] '), fax],
  ['master-hold', engine.replace('schválení vlastníkem a začlenění', 'schválení vlastníkem nebo začlenění'), fax],
  ['master-scope', engine.replace('nejsou podřízené FAX Masteru', 'jsou podřízené FAX Masteru'), fax],
  ['scope-map', engine, fax.replace('výchozím Official Runu tři minuty', 'výchozím Official Runu pět minut')],
  ['duplicate-normative-line', engine, fax + engine.match(/^\*\*\[ROZHODNUTO\].{140,}$/m)[0] + '\n'],
]) {
  test(`rejects ${kind}`, () => {
    assert.ok(changedEngine !== engine || changedFax !== fax || changedArchive !== archive);
    const report = inspectSplit(original, changedEngine, changedFax, changedArchive, decisions, true);
    assert.ok(report.issues.some(entry => entry.kind === kind), JSON.stringify(report.issues));
  });
}

test('checks new relative links and headings, including encoded and duplicate slugs', () => {
  const targets = new Map([
    ['rules.md', '# Héllo World\n# Héllo World\n### 11.5 Přestávky\n'],
    ['docs/split.md', '# Local\n'],
  ]);
  const links = inspectLinks('docs/split.md', '[existing](absent.md)', [
    '[local](#local)', '[relative](../rules.md#héllo-world-1)',
    '[encoded](../rules.md#115-p%C5%99est%C3%A1vky)', '[line](../rules.md#L1-L3)',
    '[existing](absent.md)', '[external](https://example.com/decision)',
    '```md', '[example](absent-fixture.md)', '```',
  ].join('\n'), target => targets.get(target));
  assert.deepEqual(links.issues, []);
  assert.equal(links.checked, 4);
  assert.deepEqual(links.external, [{ file: 'docs/split.md', href: 'https://example.com/decision' }]);
});

test('rejects broken local targets and anchors', () => {
  const links = inspectLinks('docs/split.md', '', [
    '[missing](absent.md)', '[bad line](../rules.md#L2)',
    '[bad heading](../rules.md#absent)', '[escape](../../rules.md)', '[encoding](%FF)',
  ].join('\n'), target => target === 'rules.md' ? '# Rule\n' : undefined);
  assert.deepEqual(links.issues.map(entry => entry.kind), [
    'missing-link-target', 'bad-line-anchor', 'missing-heading-anchor', 'bad-link-path', 'bad-link-encoding',
  ]);
});

const approval = JSON.parse(readFileSync(new URL('./master_split_decisions.json', import.meta.url), 'utf8')).approval;
const approvedEngine = readFileSync(new URL(`../../${enginePath}`, import.meta.url), 'utf8');
const approvedFax = readFileSync(new URL('../../FAX_MASTER_VISION.md', import.meta.url), 'utf8');

test('records all four owner decisions in the appropriate Master sections', () => {
  assert.deepEqual(inspectApprovedDecisions(approvedEngine, approvedFax, approval), []);
});

for (const [id, before, after] of [
  ['D1A', 'Zachová Run, čas a kontext.', 'Přepne automaticky na jiný Run.'],
  ['D2A', 'schválené verzované policy konkrétního balíčku', 'pravidel FAX'],
  ['D3A', '76 edic World Tour za sezonu (75 + Finals)', '80 edic World Tour za sezonu'],
  ['D3A', 'vyřešením práv pro zamýšlené použití a dostupností kompletního balíčku', 'syntetickým průchodem'],
  ['D4A', 'Sloučení vyžaduje samostatný souhlas vlastníka.', 'Sloučení je schválené.'],
]) {
  test(`rejects a contradiction to ${id}: ${after}`, () => {
    const changed = approvedEngine.replace(before, after);
    assert.notEqual(changed, approvedEngine);
    const issues = inspectApprovedDecisions(changed, approvedFax, approval);
    assert.ok(issues.some(issue => issue.kind === 'owner-approval' && issue.detail.startsWith(id)));
  });
}

test('rejects a missing approval source', () => {
  assert.equal(inspectApprovedDecisions(approvedEngine, approvedFax, undefined)[0].kind, 'owner-approval-source');
});

const cli = fileURLToPath(new URL('./validate_master_split.mjs', import.meta.url));

test('CLI validates the exact original split via Git', () => {
  const run = spawnSync(process.execPath, [cli, BASE, SPLIT], { encoding: 'utf8' });
  assert.equal(run.status, 0, run.stderr || run.stdout);
  const report = JSON.parse(run.stdout);
  assert.deepEqual(report.paq, { original: 157, engine: 157, fax: 7 });
  assert.deepEqual(Object.values(report.registries).map(registry => registry.count), [411, 88, 69]);
  assert.equal(report.archiveBlob, report.oldBlob);
});

test('CLI rejects a moving ref and an unrelated comparison', () => {
  for (const revisions of [['HEAD', SPLIT], [SPLIT, BASE]]) {
    const run = spawnSync(process.execPath, [cli, ...revisions], { encoding: 'utf8' });
    assert.equal(run.status, 2, run.stdout);
  }
});
