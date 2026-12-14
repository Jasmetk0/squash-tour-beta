import {readFileSync} from 'node:fs'

// Input: the two *raw, complete* GitHub job logs in chronological order.
// Preserve strict failure. The JSON is diagnostic evidence, never a new baseline.
function archiveDelta(archive, trial, known) {
  const invariant = (ok, detail) => { if (!ok) throw Error(detail) }
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
  const changes = (a, b) => Object.keys(a).filter(key => !same(a[key], b[key]))
  const values = (log, tag) => log.split(/\r?\n/).flatMap(line => {
    const message = line.replace(/^\d{4}-\d\d-\d\dT[^ ]+Z /, '')
    return message.startsWith(tag + ' ') ? [JSON.parse(message.slice(tag.length + 1))] : []
  })
  const single = (log, tag) => {
    const found = values(log, tag)
    invariant(found.length === 1, tag)
    return found[0]
  }
  const original = single(archive, 'W2_VERIFIED')
  const control = single(trial, 'V5_FIXED_W2')
  invariant(original.input === control.input && original.migration.root === control.migration.root, 'migration')
  const ids = new Set(archive.match(/gen2-saved-[a-f0-9]{32}/g))
  const recorded = new Set(JSON.stringify(known).match(/gen2-saved-[a-f0-9]{32}/g))
  invariant(ids.size === 66 && recorded.size === ids.size && [...ids].every(id => recorded.has(id)), 'archive IDs')
  invariant(archive.includes('adoptions?expected_revision_id=' + known.w2_first + ' HTTP/1.1" 200'), '004 source')
  invariant(original.play.draw_004 === known.w2_draw && original.replay.head === known.w3_head, 'archive opening')
  invariant(same([control.w2_ids[0], control.w2_ids[1], control.w2_ids[4]],
                 [known.w2_first, known.w2_draw, known.w3_head]), 'control opening')

  const samples = [archive, trial].map(log => values(log, 'V5_WEEK').filter(r => r.week <= 13))
  invariant(samples[0].length === 14 && samples[1].length === 23, 'missing observation')
  const alternate = samples[1].pop()
  const one = single(trial, 'V5_ONE_ID')
  invariant(alternate.week === 3 && alternate.new_state.players === one.after_players[1], 'single ID')
  const indexed = samples.map(rows => {
    const index = {}
    for (const {elapsed, rss_kib, ...row} of rows) {
      invariant(!index[row.week] || same(index[row.week], row), 'within-lane W' + row.week)
      index[row.week] = row
    }
    return index
  })
  const strict = row => ({
    matches: row.matches, rallies: row.rallies, validated: row.entry.validated,
    players: row.new_state.players, opportunities: row.opportunity_hash,
  })
  const expected = single(trial, 'ARCHIVE_CROSS_INPUT_DIFF')
  invariant(expected.length === 11 && single(trial, 'V5_PAIRED').through === 13, 'incomplete pair')
  const weeks = expected.map((reported, i) => {
    const week = i + 3
    const [a, b] = indexed.map(index => index[week])
    invariant(same(a.revision_ids, known.weeks[week]) && same(a.revision_ids, b.revision_ids), 'Save IDs')
    invariant(a.new_state.head === b.new_state.head && a.new_state.head === a.revision_ids.at(-1), 'head')
    const fields = changes(strict(a), strict(b))
    invariant(same(fields, reported.changed) && reported.week === week, 'strict field mismatch')
    return {
      week, match_count: a.matches, rallies: [a.rallies, b.rallies], strict_fields: fields,
      additional_fingerprint_deltas: {
        slot_hash: a.slot_hash !== b.slot_hash, entry: a.entry.entry !== b.entry.entry,
        results: changes(a.results, b.results), new_state: changes(a.new_state, b.new_state).filter(k => k !== 'players'),
      },
      head: a.new_state.head, roots: [a.new_state.root, b.new_state.root],
      players: [a.new_state.players, b.new_state.players],
    }
  })
  return {
    type: 'gen2.v5.archive-delta.v1',
    source_order: [
      {run: known.run, job: 151261231114, sha: known.sha},
      {run: 49181250025, job: 151294422772, sha: '91a0d79e3863424b7a30bc9ca1b4381595c98148'},
    ],
    input: original.input, migration_root: original.migration.root,
    first_opening_delta: changes(original.play, control.play),
    known_w2_ids: 3, unknown_archive_w2_ids: ['play-003', 'confirm-003'],
    matched_later_ids: Object.values(known.weeks).flat().length, seen_distinct_archive_ids: ids.size,
    total_rallies: indexed.map(index => Object.values(index).reduce((sum, r) => sum + r.rallies, 0)),
    strict_comparison: weeks.some(r => r.strict_fields.length) ? 'FAILED' : 'MATCHED',
    weeks,
  }
}

const args = process.argv.slice(2)
if (args.length !== 2) throw Error('Expected raw job logs 151261231114 and 151294422772')
const read = path => readFileSync(path, 'utf8')
const result = archiveDelta(read(args[0]), read(args[1]), JSON.parse(read('tools/gen2_fax_reviewed_ids.json')))
console.log(JSON.stringify(result, null, 2))
if (result.strict_comparison === 'FAILED') process.exitCode = 1
