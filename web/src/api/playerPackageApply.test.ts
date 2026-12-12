// Transport boundary tests: no live server or SQLite is claimed by this suite.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  confirmPlayerPackageApplication, getPlayerPackageApplySource,
  previewPlayerPackageApplication
} from './playerPackageApply'
import type {
  PlayerApplicationConfirm, PlayerApplicationRequest, PlayerPackageDocument
} from './playerPackageApply'

const document: PlayerPackageDocument = {
  schema_version: 1, package_id: 'synthetic/source', package_type: 'Player', source_version: 2,
  explicit_scope: ['players'], provenance: { synthetic: true }, entities: [], children: [],
  parent_source_fingerprint: null
}
const source = { package_id: document.package_id, source_version: 2, source_fingerprint: 'a'.repeat(64) }
const request: PlayerApplicationRequest = {
  source, application: {
    command_id: 'command-one', selected_entities: ['synthetic/source/player-one'],
    materialize: true, date_mappings: {}, conflict_resolutions: {}
  }
}
const confirm: PlayerApplicationConfirm = {
  ...request, expected_head_revision_id: 'saved-head', expected_draft_version: 4,
  expected_state_fingerprint: 'b'.repeat(64), expected_preview_fingerprint: 'c'.repeat(64),
  explicit_confirmation: true
}
const preview = {
  document, run_id: 'run/one', branch_id: 'branch one', saved_head_revision_id: 'saved-head',
  draft_version: 4, current_state_fingerprint: 'b'.repeat(64), preview_fingerprint: 'c'.repeat(64),
  additions: [], unchanged: [], updates: [], not_included: [], unresolved: [],
  automatically_resolvable: [], invalid: [], conflicts: [],
  player_review: { intent: {}, can_apply: true, errors: [], runtime: {} }
}
const receipt = {
  state: { run_id: 'run/one', branch_id: 'branch one' }, state_fingerprint: 'd'.repeat(64),
  draft_version: 5, already_applied: false, command_id: 'command-one'
}
const fetchMock = vi.fn()
function response(value: unknown, status = 200) {
  return { ok: status >= 200 && status < 300, status, text: async () => JSON.stringify(value) }
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => vi.unstubAllGlobals())

describe('Player Package source-reference transport', () => {
  it('loads the exact immutable version and sends only its reference to preview', async () => {
    fetchMock.mockResolvedValueOnce(response({ ...source, document }))
    await expect(getPlayerPackageApplySource('synthetic/source', 2)).resolves.toMatchObject(source)
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/admin\/player-packages\/synthetic%2Fsource\/versions\/2$/)

    fetchMock.mockResolvedValueOnce(response(preview))
    await expect(previewPlayerPackageApplication('run/one', 'branch one', request)).resolves.toMatchObject({
      preview_fingerprint: 'c'.repeat(64)
    })
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/runs\/run%2Fone\/branches\/branch%20one\/player-packages\/preview$/)
    const sent = JSON.parse(fetchMock.mock.calls[1][1].body)
    expect(sent.source).toEqual(source)
    expect(sent).not.toHaveProperty('document')
  })

  it('rejects a preview for another target before any confirmation', async () => {
    fetchMock.mockResolvedValueOnce(response({ ...preview, branch_id: 'other-branch' }))
    await expect(previewPlayerPackageApplication('run/one', 'branch one', request)).rejects.toMatchObject({
      uncertain: false, status: 200
    })
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it.each([
    [409, false], [422, false], [500, true], [503, true]
  ])('classifies confirmation HTTP %i with uncertainty %s', async (status, uncertain) => {
    fetchMock.mockResolvedValueOnce(response({ detail: 'synthetic failure' }, status))
    await expect(confirmPlayerPackageApplication('run/one', 'branch one', confirm)).rejects.toMatchObject({
      uncertain, status, message: 'synthetic failure'
    })
  })

  it('retains uncertainty after lost responses and mismatched successful receipts', async () => {
    fetchMock.mockRejectedValueOnce(new Error('response lost'))
    await expect(confirmPlayerPackageApplication('run/one', 'branch one', confirm)).rejects.toMatchObject({
      uncertain: true, status: 0
    })
    fetchMock.mockResolvedValueOnce(response({ ...receipt, command_id: 'different-command' }))
    await expect(confirmPlayerPackageApplication('run/one', 'branch one', confirm)).rejects.toMatchObject({
      uncertain: true, status: 200
    })
    fetchMock.mockResolvedValueOnce({ ok: true, status: 200, text: async () => '{truncated' })
    await expect(confirmPlayerPackageApplication('run/one', 'branch one', confirm)).rejects.toMatchObject({
      uncertain: true, status: 200
    })
  })

  it('replays the exact confirmed intent and accepts a verified already-applied receipt', async () => {
    fetchMock.mockResolvedValueOnce(response(receipt))
    fetchMock.mockResolvedValueOnce(response({ ...receipt, already_applied: true }))
    await confirmPlayerPackageApplication('run/one', 'branch one', confirm)
    await expect(confirmPlayerPackageApplication('run/one', 'branch one', confirm)).resolves.toMatchObject({
      already_applied: true, command_id: 'command-one'
    })
    expect(fetchMock.mock.calls[0][1].body).toBe(fetchMock.mock.calls[1][1].body)
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual(confirm)
  })
})
