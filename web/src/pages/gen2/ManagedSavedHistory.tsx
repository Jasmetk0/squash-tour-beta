import {useState} from 'react'

import type {TourView} from '../../api/calendarTour'
import {
  inspectManagedSavedHistory, inspectManagedSavedRevision, type ManagedSavedPage, type ManagedSavedRow,
} from '../../api/gen2ManagedTour'
import {SectionCard} from '../../components/RunScopedUi'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'

/** Parent remounts this independent, read-only panel when the verified Saved HEAD changes. */
export function ManagedSavedHistory({view, locked}: {view: TourView; locked: boolean}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [history, setHistory] = useState<ManagedSavedPage>()
  const [selected, setSelected] = useState<{row: ManagedSavedRow; season: number; week: number}>()

  function load(older = false) {
    if (older && !history?.next_before_revision_id) return
    const cursor = older ? history?.next_before_revision_id ?? undefined : undefined
    void operation.run(async signal => {
      const page = await inspectManagedSavedHistory(view, cursor, signal)
      if (!older || !history) return page
      if (page.total_count !== history.total_count
        || history.saved_revisions[0].parent_revision_id !== page.saved_revisions[page.saved_revisions.length - 1].revision_id) {
        throw new Error('Saved history changed between pages')
      }
      return {...page, saved_revisions:[...page.saved_revisions, ...history.saved_revisions]}
    }, page => {
      setHistory(page); setSelected(undefined)
    }, () => {setHistory(undefined); setSelected(undefined)})
  }

  return <SectionCard title={cs ? 'Historie uložených revizí' : 'Saved revision history'}>
    <p>{cs ? 'Jen ověřená historie této větve. Pracovní změny zde nejsou.' : 'Verified lineage for this Branch only. Draft changes are not shown here.'}</p>
    <button type="button" disabled={locked || operation.busy} onClick={() => load()}>
      {cs ? 'Načíst uložené revize' : 'Load Saved revisions'}
    </button>
    {operation.error && <p role="alert">{operation.error}</p>}
    {history && <>
      <p>{history.saved_revisions.length} / {history.total_count}</p>
      <ol>{history.saved_revisions.map(row => <li key={row.revision_id}>
        <button type="button" disabled={locked || operation.busy} onClick={() => {
          void operation.run(signal => inspectManagedSavedRevision(view, row, signal),
            result => setSelected({row, season:result.season_index + 1, week:result.week}), () => setSelected(undefined))
        }}>{row.revision_id}</button>
        {' '}{row.is_branch_head ? 'Saved HEAD' : row.is_shared_revision
          ? (cs ? 'Sdílený předek' : 'Shared ancestor') : (cs ? 'Starší revize' : 'Earlier revision')}
      </li>)}</ol>
      {history.next_before_revision_id && <button type="button" disabled={locked || operation.busy} onClick={() => load(true)}>
        {cs ? 'Načíst starší revize' : 'Load earlier revisions'}
      </button>}
      {selected && <p role="status">{selected.row.revision_id} · S{selected.season} · W{selected.week} · {selected.row.kind}</p>}
    </>}
  </SectionCard>
}
