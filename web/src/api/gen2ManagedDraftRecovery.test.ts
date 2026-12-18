import {describe, expect, it} from 'vitest'

import {readManagedDraftRecovery} from './gen2ManagedTour'

describe('Managed Admin draft recovery notice', () => {
  const view = {saved:false, saved_head_revision_id:'exact-head'}
  const recovered = {schema_version:'gen2_admin_draft_recovery.v1', status:'verified_working_draft',
    entries:1, saved_head_revision_id:'exact-head', reason:'not part of the read model'}

  it('only admits the supported redacted notice for the current Saved identity', () => {
    expect(readManagedDraftRecovery(undefined, view)).toBeUndefined()
    expect(readManagedDraftRecovery(recovered, view)).toEqual({status:'verified_working_draft', entries:1})
    expect(() => readManagedDraftRecovery(recovered,{...view,saved_head_revision_id:'different'})).toThrow()
    expect(() => readManagedDraftRecovery(recovered,{...view,saved:true})).toThrow()
    expect(() => readManagedDraftRecovery({...recovered,status:'unknown'},view)).toThrow()
    expect(readManagedDraftRecovery({...recovered,status:'journal_requires_review'},{...view,saved:true}))
      .toEqual({status:'journal_requires_review', entries:1})
  })
})
