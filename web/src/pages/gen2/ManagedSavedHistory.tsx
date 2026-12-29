import {useState} from 'react'

import type {TourView} from '../../api/calendarTour'
import {
  inspectManagedSavedHistory, inspectManagedSavedRevision,
  type ManagedSavedPage, type ManagedSavedRow, type ManagedSavedSelection,
} from '../../api/gen2ManagedTour'
import {SectionCard} from '../../components/RunScopedUi'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'
import {ManagedSavedSport} from './ManagedSavedSport'

/** History and selection stay read-only; the parent owns separately confirmed Restore. */
export function ManagedSavedHistory({view, locked, onReviewRestore, onPrepareFork}: {
  view: TourView; locked: boolean; onReviewRestore: (source: ManagedSavedRow, selected: ManagedSavedSelection) => void;
  onPrepareFork?: (source: ManagedSavedRow, selected: ManagedSavedSelection) => void;
}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [history, setHistory] = useState<ManagedSavedPage>()
  const [selected, setSelected] = useState<ManagedSavedSelection>()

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

  const head = history && history.saved_revisions[history.saved_revisions.length - 1]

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
            result => setSelected({row, ...result}), () => setSelected(undefined))
        }}>{row.revision_id}</button>
        {' '}{row.is_branch_head ? 'Saved HEAD' : row.is_shared_revision
          ? (cs ? 'Sdílený předek' : 'Shared ancestor') : (cs ? 'Starší revize' : 'Earlier revision')}
      </li>)}</ol>
      {history.next_before_revision_id && <button type="button" disabled={locked || operation.busy} onClick={() => load(true)}>
        {cs ? 'Načíst starší revize' : 'Load earlier revisions'}
      </button>}
      {selected && <>
        <p role="status">{selected.row.revision_id} · S{selected.season_index + 1} · W{selected.week} · {selected.row.kind}</p>
        <ManagedSavedSport key={selected.row.revision_id} view={view}
          row={{...selected.row, season_index:selected.season_index, week:selected.week}}
          locked={locked || operation.busy}/>
        {onPrepareFork && head?.is_branch_head && <button type="button" disabled={locked || operation.busy || !view.saved}
          onClick={() => onPrepareFork(head,selected)}>{cs ? 'Připravit novou větev odsud' : 'Prepare a Fork from this revision'}</button>}
        {!selected.row.is_branch_head && head?.is_branch_head && <>
          {!view.saved && <p>{cs ? 'Před obnovou uložte pracovní změny.' : 'Save your Working Draft before Restore.'}</p>}
          <button type="button" disabled={locked || operation.busy || !view.saved}
            onClick={() => onReviewRestore(head, selected)}>{cs ? 'Zkontrolovat obnovu' : 'Review Restore'}</button>
        </>}
      </>}
    </>}
  </SectionCard>
}
