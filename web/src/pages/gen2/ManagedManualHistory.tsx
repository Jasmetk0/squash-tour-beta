import {useState} from 'react'
import {Link} from 'react-router-dom'

import {newCommandId} from '../../admin/branchSimulation'
import {inspectManagedManual,managedBranchPage,type ManualView} from '../../api/gen2Managed'
import {proposeManagedBranchName,type ManagedBranchDirectory, type VerifiedBranch} from '../../api/gen2ManagedFork'
import {
  confirmManualFork,confirmManualRestore,inspectManualHistory,reviewManualFork,reviewManualRestore,
  type ManualForkReview,type ManualRestoreReview,type ManualSavedRow,
} from '../../api/gen2ManualHistory'
import {SectionCard} from '../../components/RunScopedUi'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'

export function ManagedManualHistory({view,locked,directory,onDirectory,onRestored}: {
  view: ManualView; locked: boolean; directory?: ManagedBranchDirectory;
  onDirectory?: (next: ManagedBranchDirectory) => void; onRestored: (next: ManualView) => void;
}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [rows,setRows] = useState<ManualSavedRow[]>()
  const [selected,setSelected] = useState<ManualSavedRow>()
  const [forkName,setForkName] = useState<string>()
  const [fork,setFork] = useState<ManualForkReview>()
  const [restore,setRestore] = useState<ManualRestoreReview>()
  const [created,setCreated] = useState<VerifiedBranch>()
  const [reload,setReload] = useState(false)
  const pending = locked || operation.busy || reload
  const editing = pending || view.draft_version > 0
  function select(row?: ManualSavedRow) {
    setSelected(row); setForkName(undefined); setFork(undefined); setRestore(undefined); operation.clearError()
  }
  return <SectionCard title={cs ? 'Historie ruční kariéry' : 'Manual career history'}>
    <button type="button" disabled={pending} onClick={() =>
      void operation.run(signal => inspectManualHistory(view,signal), next => {setRows(next); select()})}>
      {cs ? 'Načíst ruční uložené revize' : 'Load manual Saved revisions'}
    </button>
    {operation.error && <p role="alert">{operation.error}</p>}
    {reload && <p role="status">{cs ? 'Před další změnou znovu načtěte skutečný stav a seznam větví.'
      : 'Reload the actual career and Branch list before making another change.'}</p>}
    {created && <p role="status">
      <Link to={managedBranchPage(view.run_id,created.branch_id)}>{cs ? 'Otevřít novou ruční větev' : 'Open the new manual Branch'}</Link>
    </p>}
    {rows && <ol>{rows.map(row => <li key={row.revision_id}>
      <button type="button" disabled={pending} onClick={() => select(row)}>{row.revision_id}</button>
      {row.is_branch_head ? ' · Saved HEAD' : row.is_shared_revision ? (cs ? ' · Sdílený předek' : ' · Shared ancestor') : ''}
    </li>)}</ol>}
    {selected && <>
      <p role="status">{cs ? 'Vybraná uložená revize' : 'Selected Saved revision'}: <code>{selected.revision_id}</code></p>
      {directory && <button type="button" disabled={editing || Boolean(restore)} onClick={() =>
        setForkName(proposeManagedBranchName(directory))}>
        {cs ? 'Připravit ruční větev' : 'Prepare a manual Fork'}</button>}
      {forkName !== undefined && directory && <form onSubmit={event => {
        event.preventDefault()
        if (!forkName.trim() || directory.branches.some(b => b.display_name === forkName.trim()) || editing) return
        void operation.run(signal => reviewManualFork(view,selected,forkName.trim(),newCommandId(),signal),setFork)
      }}>
        <label>{cs ? 'Název nové větve' : 'New manual Branch name'}
          <input required maxLength={120} value={forkName} disabled={editing || Boolean(fork)} onChange={event => setForkName(event.target.value)} />
        </label>
        <button type="submit" disabled={editing || Boolean(fork)}>{cs ? 'Zkontrolovat ruční větev' : 'Review manual Fork'}</button>
      </form>}
      {fork && directory && <>
        <p>{cs ? 'Nová větev začíná na vybrané revizi. Zdrojová větev se nemění.'
          : 'The new Branch starts at the selected revision. The source Branch does not change.'}</p>
        <button type="button" disabled={editing} onClick={() => void operation.run(
          signal => confirmManualFork(view,fork,directory.primary_branch_id,signal),
          result => {setCreated(result.created); onDirectory?.(result.directory); select()},
          () => {setFork(undefined); setReload(true)},
        )}>{cs ? 'Potvrdit ruční větev' : 'Confirm manual Fork'}</button>
      </>}
      {!selected.is_branch_head && !fork && <button type="button" disabled={editing || Boolean(restore)} onClick={() =>
        void operation.run(signal => reviewManualRestore(view,selected,newCommandId(),signal),setRestore)}>
        {cs ? 'Zkontrolovat ruční obnovu' : 'Review manual Restore'}</button>}
      {restore && <>
        <p>{cs ? 'Obnova vytvoří novou uloženou revizi. Dosavadní historii ponechá.'
          : 'Restore creates a new Saved revision and preserves the previous history.'}</p>
        <button type="button" disabled={editing} onClick={() => void operation.run(async signal => {
          const receipt = await confirmManualRestore(view,restore,signal)
          const next = await inspectManagedManual(view.run_id,view.branch_id,signal)
          if (next.draft_version || next.saved_head_revision_id !== receipt.revision || next.saved_head_root !== receipt.root) {
            throw new Error('Reload: Manual Restore is not at the expected Saved state')
          }
          const history = await inspectManualHistory(next,signal)
          if (!history.some(r => r.revision_id === restore.target.revision_id && r.root === restore.target.root)
            || history[history.length-2]?.revision_id !== view.saved_head_revision_id || history[history.length-2]?.root !== view.saved_head_root) {
            throw new Error('Reload: Original manual history was not verified after Restore')
          }
          return next
        },onRestored,() => {setRestore(undefined); setReload(true)})}>
          {cs ? 'Potvrdit ruční obnovu' : 'Confirm manual Restore'}</button>
      </>}
      <button type="button" disabled={pending} onClick={() => select()}>{cs ? 'Zrušit výběr revize' : 'Clear selected revision'}</button>
    </>}
  </SectionCard>
}
