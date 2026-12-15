// Join independently recorded metadata, job logs and archive readbacks.
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { isDeepStrictEqual as same } from 'node:util'

function requireThat(value, field) {
  if (!value) throw new Error('Invalid evidence for ' + field)
}

function one(list, predicate, field) {
  const found = list.filter(predicate)
  requireThat(found.length === 1, field)
  return found[0]
}

function bytes(file) {
  return readFileSync(new URL(file, import.meta.url))
}

function recorded(file, expected) {
  const data = bytes(file)
  requireThat(createHash('sha256').update(data).digest('hex') === expected, file)
  return JSON.parse(file.endsWith('.gz') ? gunzipSync(data) : data)
}

const independent = recorded('independent.json', 'ad13d4188e861bf4e9162eff2495b046f925785e43020ca14ee6dccf672912bd')
const zipResults = recorded('../calendar/artifacts.json.gz', '00b5e90ffb0fc22cba49bd1aad17138d30bb693c1f025364d42bf0a0201c1894')
const fast = recorded('fast-replay.json.gz', '5328a8f3c56bdbe6708591d3bef5277150b3bc30c04adf6d16c5e22ff23cd72a')

for (const filename of ['calendar.json', 'checks.jsonl', 'cost.jsonl', 'hybrid.json', 'native.json', 'locks.json']) {
  const data = bytes(filename)
  const blob = createHash('sha1').update('blob ' + data.length + '\0').update(data).digest('hex')
  requireThat(blob === independent.evidence_blobs[filename], filename)
}

function compareJobs(source, group) {
  const jobs = new Map(source.checks.filter(row => row.app === 'github-actions').map(row => [row.id, row]))
  const expected = [...group.observations.map(r => r.run), ...group.skipped_runs.map(row => row[0])]
  requireThat(same([...expected].sort(), source.workflows.map(row => row.id).sort()), group.pr)
  for (const [run, path, event] of group.skipped_runs) {
    const row = one(source.workflows, x => x.id === run, run)
    requireThat(row.path === path && row.event === event && row.status === 'skipped', run)
  }
  for (const row of group.observations) {
    const state = one(source.workflows, x => x.id === row.run, row.run)
    for (const key of ['event', 'attempt', 'created', 'updated', 'status']) {
      requireThat(state[key] === row[key], key)
    }
    for (const [id, name, status, , , start, end] of row.jobs) {
      const job = jobs.get(id)
      requireThat(job && job.run === String(row.run) && job.name === name, id)
      requireThat(job.result === status && job.started === start && job.completed === end, id)
      jobs.delete(id)
    }
  }
  for (const job of jobs.values()) {
    requireThat(job.result === 'skipped' && group.skipped_runs.some(x => String(x[0]) === job.run), job.id)
  }
}

function compareFast(group) {
  const proof = group.fast
  const logged = one(independent.fast.runs, r => r.pr === group.pr, group.pr)
  requireThat(logged.checkout === proof.checkout[0] && logged.workflow_run === proof.run, group.pr)
  requireThat(logged.primary_job === proof.primary_job && logged.elapsed_s === proof.workflow_s, proof.run)
  if (group.pr === 2192) {
    requireThat(proof.parents[0] === '3a14d21fc6f19050176232073e4a7d1b07eeba3b', 'Original base')
    requireThat(proof.checkout[0] === '46ae97fa42324e0ea22ebc911b11b4aa1397a0a9', 'Original checkout')
  }
  const web = { 2222: [2, 284], 2227: [6, 97], 2228: [1, 8], 2237: [3, 25] }[group.pr]
  if (web) {
    const [files, cases] = web
    requireThat(proof.shards === 0 && same(proof.frontend, [
      'Test Files  14 passed (14)', 'Tests  254 passed (254)',
      'Test Files  ' + files + ' passed (' + files + ')', 'Tests  ' + cases + ' passed (' + cases + ')'
    ]), 'Frontend ' + group.pr)
    return
  }
  const run = one(fast.runs, row => row.pr === group.pr, group.pr)
  requireThat(run.run === proof.run && run.pin === proof.pin && run.checkout === logged.checkout, proof.run)
  const summary = 'Critical coverage: ' + logged.distinct + ' distinct nodes, 0 overlaps, '
    + "{'passed': " + logged.passed + ", 'skipped': 5}"
  requireThat(same(proof.coverage, [summary]) && run.nodes.length === logged.distinct, group.pr)
  requireThat(run.outcomes_sha256 === logged.node_outcome_sha256, 'Published outcome checksum')
}

function verifyReplay() {
  const baseline = one(fast.runs, row => row.pr === 2192, 'reference roster')
  requireThat(baseline.nodes.length === 5159 && fast.catalog.length === 5811, 'Node catalog')
  requireThat(same(fast.skipped, independent.fast.skip_observations.nodes), 'Skip nodes')
  for (const run of fast.runs) {
    const ids = new Set(run.nodes)
    const partition = run.shards.flatMap(shard => shard.cases.map(record => run.nodes[record[0]]))
    requireThat(ids.size === run.nodes.length && baseline.nodes.every(i => ids.has(i)), run.run)
    requireThat(partition.length === ids.size && same(new Set(partition), ids), run.run)
    const nested = run.shards.flatMap(s => s.subtests)
    requireThat(nested.length === 17, 'Subtest observations')
    const skips = run.shards.flatMap(s => s.skips.map(r => r[0]))
    requireThat(same(skips.sort(), [0, 1, 2, 3, 4]), 'Skip roster')
  }
}

verifyReplay()

function checkGate(gate, open) {
  requireThat(gate.release_approved === false && gate.owner_decision_required === true, 'Approval')
  requireThat(gate.evidence_status === 'incomplete' && gate.external_release_clearance === 'not_assessed', 'Clearance')
  requireThat(new Set(gate.outstanding_required_checks).size === open, 'Gate omissions')
}

function checkImport(diag, raw) {
  requireThat(diag.acceptance === 'failed' && diag.status === 'completed', 'Import diagnostic')
  requireThat(raw.acceptance_status === 'failed' && raw.diagnostic_status === 'completed', 'Import readback')
  requireThat(raw.release_approved === false, 'Diagnostic approval')
  requireThat(same(diag.inputs.source_weeks, [10, 58]) && diag.inputs.target_calendar.weeks_per_year === 52, 'Clock')
  for (const [key, failed] of [['full_unresolved', true], ['exclude_week58', false]]) {
    const obs = diag.observations[key]
    requireThat(obs.case_id === key && obs.release_approved === false, key)
    requireThat(obs.preview_status === 200 && obs.confirm_status === 200 && obs.save_status === 201, key)
    requireThat(obs.original_saved_rows_unchanged === true && obs.source_input_unchanged === true, key)
    requireThat(obs.reopen_performed === true && obs.canon_violation_reproduced === failed, key)
    const events = failed ? { 'probe-w10': 10, 'probe-w58': 58 } : { 'probe-w10': 10 }
    requireThat(same(obs.saved.events, events), key)
    requireThat(same(obs.saved.outside_target, failed ? ['probe-w58'] : []), key)
  }
}

function compareReopen(reopen, probe, count) {
  requireThat(reopen?.length === 2 && probe.processes.length === 2, 'Cold processes')
  requireThat(probe.status === 'passed' && probe.release_approved === false, 'Restart')
  requireThat(probe.database_before_sha256 === probe.database_after_sha256, 'Database immutability')
  requireThat(reopen[0].pid !== reopen[1].pid && reopen[0].snapshot === reopen[1].snapshot, 'Reopen pair')
  for (const [i, record] of reopen.entries()) {
    const raw = probe.processes[i]
    requireThat(record.index === i && raw.index === i && raw.pid === record.pid, 'Reopen PID')
    requireThat(record.wait === true && raw.wait_succeeded === true && raw.verified_world_files === 58, 'Shutdown')
    requireThat(record.snapshot === raw.snapshot_sha256 && record.world_manifest === raw.world_manifest_sha256, 'Snapshot')
    const roles = raw.captures.map(row => row.role).sort()
    requireThat(same(roles, record.http_roles) && new Set(roles).size === count, 'Capture roles')
    requireThat(raw.captures.every(r => r.status === 200 && r.error === null), 'HTTP observations')
  }
}

function compareAcceptance(prs, number, run, path, totals, rows) {
  const head = one(prs, group => group.pr === number, number)
  const actual = one(head.observations, row => row.run === run, run)
  requireThat(actual.workflow === path && totals.id === run && actual.status === totals.status, run)
  requireThat(actual.elapsed === totals.elapsed && actual.jobs.length === totals.job_count, run)
  requireThat(actual.job_s === totals.jobs_s && actual.wait_s === totals.wait_s, run)
  requireThat(rows.length === actual.jobs.length, run)
  for (const job of rows) {
    const entry = one(actual.jobs, j => j[0] === (job.id ?? job.job), job.name)
    requireThat(entry[1] === job.name && entry[2] === 'success' && job.checkout === head.pin, job.name)
    requireThat(Date.parse(entry[6]) - Date.parse(entry[5]) === 1000 * job.job_s, job.name)
    requireThat(Date.parse(entry[5]) - Date.parse(entry[4]) === 1000 * (job.queue_s ?? job.wait_s), job.name)
  }
}

function compareCalendar(calendar) {
  const { windows, gate } = calendar
  checkGate(gate.gate, 17)
  checkGate(windows.gate, 21)
  requireThat(gate.matched_both_reports === true && gate.exit_scope === 'same_sha_evidence_collection_not_release_approval', 'Scope')
  requireThat(same(gate.counts, { passed: 14, pending: 9, blocked: 7, failed: 1, running: 0 }), 'Release rows')
  requireThat(same(windows.status_counts, { passed: 10, pending: 16, blocked: 5, failed: 0, running: 0 }), 'Windows rows')
  requireThat(calendar.browser.does_not_prove_all_80_browser_weeks === true && calendar.browser.final_observed_week === 6, 'Browser')
  requireThat(calendar.components.length === 31 && new Set(calendar.components.map(r => r.row)).size === 7, 'Components')
  for (const job of calendar.jobs) {
    const record = one(zipResults, a => a.job_id === job.id, job.id)
    const artifact = job.artifact
    requireThat(record.name === artifact.name && record.id === artifact.id, job.id)
    requireThat(record.digest === artifact.api_digest && record.size_in_bytes === artifact.archive_bytes, job.id)
    requireThat((record.byte_check === 'matched') === artifact.bytes_verified, job.id)
    if (job.id === calendar.import_gap.job) checkImport(calendar.import_gap, record.proof)
  }
  for (const row of calendar.components) {
    const raw = one(zipResults, a => a.job_id === row.job, row.job)
    requireThat(raw.name === 'calendar-' + row.id + '-' + calendar.sha && row.status === 'passed', row.job)
    if (row.id === 'w80-browser') continue
    const proof = raw.proof
    requireThat(proof.component_id === row.id && proof.tested_sha === calendar.sha, row.job)
    requireThat(proof.status === row.status && proof.report_sha256 === row.component_sha256, row.job)
    requireThat(proof.release_approved === false, 'Component approval')
    if (row.id === 'w80-worker') compareReopen(row.reopen, proof.probe, 15)
    if (row.id === 'extension-final-w80') compareReopen(row.reopen, proof.probe, 17)
  }
  requireThat(calendar.components.filter(row => row.reopen).length === 2, 'Worker and extension')
}

export function linkEvidence(receipts) {
  const { prs, pins, native, hybrid, calendar } = receipts
  for (const group of prs) {
    const source = one(pins, row => row.number === group.pr, group.pr)
    compareJobs(source, group)
    compareFast(group)
  }
  compareAcceptance(prs, 2239, calendar.run_id, calendar.workflow, calendar.summary, calendar.jobs)
  compareAcceptance(prs, 2238, native.run, '.github/workflows/prealpha-native-full-simulation.yml', native.summary, native.jobs)
  requireThat(native.join.other_head === calendar.sha && native.join.other_run === calendar.run_id, 'Overlapping runs')
  for (const row of native.join.observations) {
    const actual = one(native.jobs, j => j.job === row.native_job, row.node)
    const other = one(calendar.jobs, j => j.id === row.calendar_job, row.node)
    requireThat(row.reusable === false && actual.job_s === row.native_job_s && other.job_s === row.calendar_job_s, 'No credit')
  }
  const browsers = one(prs, group => group.pr === 2240, 'Browser head')
  for (const entry of hybrid.rows) {
    const run = one(browsers.observations, row => row.run === entry.run_id, entry.run_id)
    requireThat(run.event === 'workflow_dispatch' && run.jobs.some(j => j[0] === entry.job_id), entry.run_id)
  }
  compareCalendar(calendar)
}
