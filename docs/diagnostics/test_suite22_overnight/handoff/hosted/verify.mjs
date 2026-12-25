// Offline consistency check of recorded GitHub observations. No network or credentials.
import { linkEvidence } from './crosscheck.mjs'
import { readFileSync } from 'node:fs'

function read(name) {
  return readFileSync(new URL(name, import.meta.url), 'utf8').trim()
}

function load() {
  const part = name => JSON.parse(read(name + '.json'))
  const rows = name => read(name + '.jsonl').split('\n').map(line => JSON.parse(line))
  return {
    ...part('scope'),
    pins: rows('checks'),
    prs: rows('cost'),
    hybrid: part('hybrid'),
    native: part('native'),
    calendar: part('calendar'),
    locks: part('locks')
  }
}

function verify(receipts) {
  function check(condition, message) {
    if (!condition) throw new Error(message)
  }
  function seconds(a, b) {
    const elapsed = (Date.parse(b) - Date.parse(a)) / 1000
    check(Number.isSafeInteger(elapsed) && elapsed >= 0, 'Invalid clock')
    return elapsed
  }
  function sum(entries, key) {
    return entries.reduce((s, row) => s + row[key], 0)
  }
  function unique(values, n, description) {
    check(values.length === n && new Set(values).size === n, description)
  }

  const { base, prs, native, hybrid, calendar, locks } = receipts
  check(base === '642e209574408af660c8c44713e6e6133812aad9', 'Unexpected integration pin')
  unique(prs.map(group => group.pr), 20, 'Expected one reference and 19 candidate heads')
  const checks = new Map(receipts.pins.map(r => [r.number, r]))
  check(checks.size === 28 && receipts.snapshot.items.length === checks.size, 'Check roster')
  check(receipts.snapshot.buuk === base && receipts.snapshot.buuk_end === base, 'Moving base')
  for (const x of receipts.snapshot.items) {
    const source = checks.get(x.number)
    check(source.pin === x.pin && x.total === source.checks.length, x.number)
    for (const [status, count] of Object.entries(x.counts)) {
      check(source.checks.filter(row => row.result === status).length === count, x.number)
    }
    check(source.checks.every(c => c.completed), x.number)
    check(source.workflows.length === x.workflow_count, x.number)
  }
  const runs = []
  const jobs = []
  for (const candidate of prs) {
    const source = checks.get(candidate.pr)
    check(source.pin === candidate.pin && source.merge_ref === candidate.fast.observed_merge_ref, candidate.pr)
    const details = new Map(source.workflows.map(row => [row.id, row]))
    check(details.size === candidate.observations.length + candidate.skipped_runs.length, 'Dispatch roster')
    for (const [id] of candidate.skipped_runs) check(details.get(id).status === 'skipped', id)
    for (const r of candidate.observations) {
      check(details.get(r.run).status === r.status && details.get(r.run).path === r.workflow, r.run)
      check(r.attempt === 1 && ['success', 'failure'].includes(r.status), r.run)
      check(r.elapsed === seconds(r.created, r.updated), r.run)
      let active = 0
      let waiting = 0
      for (const [id, , state, , created, started, completed] of r.jobs) {
        jobs.push(id)
        if (state === 'skipped') continue
        check(['success', 'failure'].includes(state), id)
        active += seconds(started, completed)
        waiting += seconds(created, started)
      }
      check(active === r.job_s && waiting === r.wait_s, r.run)
      runs.push(r.run)
    }
    const fast = candidate.observations.find(row => row.workflow === '.github/workflows/ci.yml')
    const proof = candidate.fast
    check(fast && fast.run === proof.run && fast.status === 'success', candidate.pr)
    check(fast.job_s === proof.jobs_s && fast.elapsed === proof.workflow_s, fast.run)
    check(proof.pin === candidate.pin && proof.parents[1] === candidate.pin, fast.run)
    check(proof.checkout.length === 1 && proof.checkout[0].length === 40, fast.run)
    if (candidate.pr === 2192) {
      check(proof.observed_merge_ref === base, 'Merged baseline')
      check(proof.tree === '53382478a6d29c74a7f6ad8339449f47194ab633', 'Reference tree')
    } else {
      check(proof.observed_merge_ref === proof.checkout[0] && proof.parents[0] === base, fast.run)
    }
    const primary = fast.jobs.find(x => x[0] === proof.primary_job)
    check(primary[2] === 'success' && primary[1] === proof.primary_name, fast.run)
    check(seconds(primary[5], primary[6]) === proof.primary_s, primary[0])
    if (proof.shards > 0) {
      const row = proof.coverage[0]
      const totals = row.match(/(\d+) distinct nodes, 0 overlaps/)
      const passed = row.match(/'passed': (\d+)/)
      const skipped = row.match(/'skipped': (\d+)/)
      check(totals && passed && skipped && +skipped[1] === 5, fast.run)
      check(+totals[1] === +passed[1] + +skipped[1], fast.run)
      check(proof.shards === 13 && proof.artifacts.length === 15, fast.run)
      const names = new Set(proof.artifacts.map(x => x[1]))
      for (const stem of ['critical-results', 'pytest-collection',
        ...Array.from({ length: 13 }, (_, index) => 'pytest-shard-' + index)]) {
        check(names.has(stem + '-attempt-1'), fast.run)
      }
      check(proof.artifacts.every(x => /^sha256:[0-9a-f]{64}$/.test(x[2])), fast.run)
    } else {
      check(proof.frontend.length === 4 && proof.frontend.every(x => x.includes('passed')), fast.run)
    }
  }
  unique(runs, runs.length, 'Duplicate run')
  unique(jobs, jobs.length, 'Duplicate job')
  const original = prs.find(row => row.pr === 2192)
  const baseRuns = original.observations.filter(r => r.event === 'pull_request')
  check(baseRuns.length === 23 && baseRuns.every(row => row.status === 'success'), 'Baseline scope')
  check(sum(baseRuns, 'job_s') === 43699 && sum(baseRuns, 'wait_s') === 8803, 'Baseline cost')
  check(baseRuns.flatMap(r => r.jobs).filter(j => j[2] === 'success').length === 90, 'Baseline jobs')
  const candidates = prs.filter(r => r.pr !== 2192)
  const current = candidates.flatMap(r => r.observations)
  const backend = candidates.filter(r => r.fast.shards > 0).map(r => r.fast)
  const browser = hybrid.rows
  unique(browser.map(r => r.workflow), 8, 'Hybrid roster')
  check(browser.filter(r => r.selector?.runBrowser === true).length === 6, 'Impact selectors')
  for (const row of browser) {
    check(row.checkout === row.head_sha && row.head_sha === prs.find(g => g.pr === 2240).pin, row.run_id)
    check(row.skipped === 0 && row.browser_result === 'success', row.run_id)
    check(row.options.includes('--chromium') && row.browser_s > 0, row.run_id)
    check(row.artifact.api_digest === 'sha256:' + row.artifact.upload_log_sha256, row.run_id)
    check(current.find(r => r.run === row.run_id).job_s === row.job_s, row.run_id)
  }
  check(sum(browser, 'job_s') === 2459 && sum(browser, 'browser_s') === 2129, 'Browser totals')
  check(calendar.sha === checks.get(2239).pin && native.pin === checks.get(2238).pin, 'Acceptance pins')
  const gate = calendar.gate
  check(gate.completion === 'completed' && gate.layer_status === 'failed', 'Do not promote a diagnostic')
  check(gate.gate.release_approved === false && gate.counts.failed === 1, 'Release status')
  check(calendar.import_gap.observations.full_unresolved.canon_violation_reproduced, 'Unresolved week')
  check(!calendar.import_gap.observations.exclude_week58.canon_violation_reproduced, 'Control')
  check(calendar.windows.w30_status === 'passed' && calendar.windows.layer_status === 'blocked', 'Windows')
  unique(calendar.jobs.map(row => row.id), 35, 'Calendar jobs')
  for (const job of calendar.jobs) {
    check(job.checkout === calendar.sha && job.artifact.api_digest === 'sha256:' + job.artifact.job_sha256, job.id)
  }
  check(calendar.jobs.filter(job => job.artifact.bytes_verified).length === 32, 'ZIP byte scope')
  const nodes = calendar.components.flatMap(row => row.executed_nodes || [])
  unique(nodes, 140, 'Calendar execution')
  check(sum(calendar.jobs, 'job_s') === 6475, 'Calendar total')
  check(sum(native.jobs, 'job_s') === 4222 && native.pin !== calendar.sha, 'Native total')
  const overlap = native.join.observations
  unique(overlap.map(row => row.node), 7, 'Overlap witnesses')
  for (const row of overlap) {
    const local = native.jobs.find(item => item.job === row.native_job)
    const other = calendar.components.find(item => item.job === row.calendar_job)
    check(local.node === row.node && other.executed_nodes.includes(row.node) && row.reusable === false, row.node)
  }
  check(sum(overlap, 'native_job_s') === 2958, 'No savings credited')
  check(locks.workflows_scanned === 60 && locks.workflows.length === 26, 'Lock inventory')
  const gaps = locks.workflows.flatMap(w => w.locks).filter(l => l.selection === 'no_lock_only_trigger')
  check(gaps.length === 24, 'Initial lock edges')
  linkEvidence(receipts)
  const split = {}
  for (const event of new Set(current.map(x => x.event))) {
    const scope = current.filter(row => row.event === event)
    split[event] = { runs: scope.length, job_s: sum(scope, 'job_s'), wait_s: sum(scope, 'wait_s') }
  }
  return { split, currentBackendFast: backend.length,
    below20: backend.filter(row => row.workflow_s < 1200).length,
    backendFast_s: sum(backend, 'jobs_s'), workflowCount: runs.length, jobRecords: jobs.length }
}

function challenge(receipts) {
  function one(all, pr) {
    return all.prs.find(row => row.pr === pr)
  }
  const probes = [
    a => { a.snapshot.buuk_end = 'stale' },
    a => { a.snapshot.items[0].counts.failure = 0 },
    a => { a.prs.pop() },
    a => { one(a, 2225).fast.parents[1] = 'wrong' },
    a => { one(a, 2225).fast.parents[0] = 'earlier' },
    a => { one(a, 2217).fast.checkout[0] = '0'.repeat(40) },
    a => { one(a, 2231).fast.artifacts.pop() },
    a => { one(a, 2223).fast.artifacts[0][1] = one(a, 2223).fast.artifacts[1][1] },
    a => { one(a, 2216).fast.coverage[0] = one(a, 2216).fast.coverage[0].replace('0 overlaps', '1 overlap') },
    a => { one(a, 2238).fast.coverage[0] = one(a, 2238).fast.coverage[0].replace("'skipped': 5", "'skipped': 4") },
    a => { one(a, 2237).fast.frontend.pop() },
    a => { one(a, 2192).observations[0].job_s += 1 },
    a => { one(a, 2221).observations[0].wait_s += 1 },
    a => { a.calendar.gate.layer_status = 'passed' },
    a => { a.calendar.gate.gate.release_approved = true },
    a => { a.calendar.import_gap.observations.exclude_week58.canon_violation_reproduced = true },
    a => { a.calendar.jobs[0].artifact.job_sha256 = 'different' },
    a => { a.native.join.observations[0].reusable = true },
    a => { a.native.pin = a.calendar.sha },
    a => { a.hybrid.rows[0].browser_result = 'skipped' },
    a => { a.hybrid.rows[0].options = [] },
    a => { a.locks.workflows.pop() },
    a => { one(a, 2192).fast.checkout[0] = '0'.repeat(40) },
    a => { one(a, 2192).fast.parents[0] = '0'.repeat(40) },
    a => { one(a, 2222).fast.frontend = Array(4).fill('0 passed') },
    a => { one(a, 2228).fast.frontend[3] = 'Tests  8 passed (9)' },
    a => { one(a, 2231).observations[0].event = 'schedule' },
    a => { one(a, 2216).observations[0].attempt = 2 },
    a => { one(a, 2231).skipped_runs[0][1] = 'other.yml' },
    a => { one(a, 2236).observations[0].jobs[0][0] = 123 },
    a => { one(a, 2238).fast.primary_s += 1 },
    a => { a.pins.find(r => r.number === 2238).checks.find(c => c.app === 'github-actions').run = '1' },
    a => { a.calendar.gate.counts.passed = 31 },
    a => { a.calendar.gate.gate.outstanding_required_checks.pop() },
    a => { a.calendar.gate.gate.owner_decision_required = false },
    a => { a.calendar.gate.gate.external_release_clearance = 'approved' },
    a => { a.calendar.windows.gate.release_approved = true },
    a => { a.calendar.import_gap.acceptance = 'passed' },
    a => { a.calendar.import_gap.status = 'pending' },
    a => { a.calendar.import_gap.observations.exclude_week58.release_approved = true },
    a => { a.calendar.import_gap.observations.full_unresolved.release_approved = true },
    a => { delete a.calendar.import_gap.observations.full_unresolved.saved.events['probe-w58'] },
    a => { a.calendar.import_gap.observations.exclude_week58.saved.events['probe-w58'] = 58 },
    a => { a.calendar.import_gap.observations.full_unresolved.save_status = 409 },
    a => { a.calendar.browser.final_observed_week = 80 },
    a => { a.calendar.run_id = a.native.run },
    a => { a.calendar.jobs[2].artifact.id += 1 },
    a => { a.calendar.components.find(c => c.reopen).reopen.pop() },
    a => { a.calendar.components.filter(c => c.reopen).forEach(c => { delete c.reopen }) },
    a => { const p = a.calendar.components.find(c => c.reopen).reopen
      p[0].pid = p[1].pid },
    a => { a.calendar.components.find(c => c.reopen).reopen[0].http_roles.pop() },
    a => { delete a.native.join.observations[0].reusable },
    a => { a.native.run = a.calendar.run_id },
    a => { a.hybrid.rows[0].job_id = a.hybrid.rows[1].job_id }
  ]
  for (const [index, edit] of probes.entries()) {
    const changed = JSON.parse(JSON.stringify(receipts))
    edit(changed)
    let detected = false
    try {
      verify(changed)
    } catch (error) {
      if (error.constructor !== Error) throw error
      detected = true
    }
    if (!detected) throw new Error('Review probe ' + index + ' did not fail')
  }
  verify(receipts)
  return probes.length
}

const evidence = load()
const observed = verify(evidence)
if (JSON.stringify(observed) !== JSON.stringify(evidence.summary)) {
  throw new Error('Stored summary differs')
}
console.log(JSON.stringify({ observed, negative_controls: challenge(evidence) }, null, 2))
