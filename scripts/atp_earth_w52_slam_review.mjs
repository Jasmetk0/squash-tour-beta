// The Python checker copies this adapter next to the reviewed, byte-pinned
// module. Input and output use private pipes, never a public report file.
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { buildSlamSourceComponents } from './slam_source_components.mjs'

const { context, sources } = JSON.parse(readFileSync(0, 'utf8'))
const sha = text => createHash('sha256').update(text, 'utf8').digest('hex')

// Packet encoding used by sport_template_review at 178ea2b41.
function canonical(value) {
  if (typeof value === 'string' || Number.isSafeInteger(value)) return JSON.stringify(value)
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']'
  if (value && typeof value === 'object') {
    return '{' + Object.keys(value).sort()
      .map(k => JSON.stringify(k) + ':' + canonical(value[k])).join(',') + '}'
  }
  throw new Error('Invalid value in partial research report')
}

// The original module authenticates every normalized source against its
// own SHA-256 before decoding it. Only those exact fixed bytes are parsed.
const report = buildSlamSourceComponents(context, name => sources[name],
  sha, value => sha(canonical(value)), canonical, JSON.parse)
process.stdout.write(canonical(report))
