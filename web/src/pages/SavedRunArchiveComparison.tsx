/** Compare only the Saved history supplied by the verified archive and target. */
import { useState } from 'react'
import { useLanguage } from '../i18n/LanguageContext'
import type {
  ArchiveBranchComparison, ArchiveComparisonBranchSide, ArchiveComparisonRevisionSide,
  SameRunArchiveComparison
} from '../api/runBranchArchiveComparison'

const texts = {
  cs: {
    title: 'Porovnání uložených větví stejného Runu',
    scope: 'Porovnáváme dostupné uložené větve a jejich revize. Shoda nehodnotí neuložené změny, průběžný stav simulace, úlohy ani ostatní data Runu.',
    partial: 'Archiv obsahuje jen vybraný rozsah. Chybějící údaje nebo zkrácená historie závislé větve neprokazují rozdíl v původním Runu.',
    archive: 'V archivu', target: 'V cílovém Runu', result: 'Výsledek porovnání',
    branches: 'Porovnání větví', branch: 'Větev', status: 'Stav',
    match: 'Shoda', different: 'Rozdíl', unknown: 'Nelze určit',
    noArchive: 'V archivu není k dispozici', noTarget: 'V cílovém Runu není',
    unnamed: 'Bez názvu', head: 'Saved HEAD', count: 'Počet revizí',
    branchStatus: 'Stav větve', forkBranch: 'Zdrojová větev', forkRevision: 'Revize odbočení', schema: 'Schéma revize',
    revisions: 'Porovnání revizí', revision: 'Revize', sequence: 'Pořadí',
    parent: 'Rodičovská revize', noParent: 'Bez rodiče', owner: 'Vlastník revize',
    kind: 'Druh', savedAt: 'Uloženo', hash: 'SHA-256 obsahu',
    previous: 'Předchozí revize', next: 'Další revize', range: 'Zobrazené revize',
    reasons: {
      available_history_matches: 'Dostupná uložená historie se shoduje.',
      saved_history_differs: 'Uložené větve nebo jejich historie se liší.',
      archive_scope_omits_branch: 'Rozsah archivu tuto větev nepokrývá.',
      archive_dependency_prefix: 'Archiv obsahuje jen potřebnou část historie závislé větve.',
      archive_only: 'Záznam je jen v archivu.',
      target_only: 'Záznam je jen v cílovém Runu.',
      revision_matches: 'Údaje a obsah této revize se shodují.',
      revision_differs: 'Údaje nebo obsah této revize se liší.',
      archive_scope_omits_revision: 'Rozsah archivu tuto revizi nepokrývá.'
    }
  },
  en: {
    title: 'Saved Branch comparison for the same Run',
    scope: 'This compares available Saved Branches and their revisions. A match does not assess unsaved edits, live simulation state, tasks or other Run data.',
    partial: 'The archive includes only a selected scope. Missing data or a dependency Branch history prefix does not prove a difference in the original Run.',
    archive: 'In archive', target: 'In target Run', result: 'Comparison result',
    branches: 'Branch comparison', branch: 'Branch', status: 'Status',
    match: 'Match', different: 'Different', unknown: 'Unknown',
    noArchive: 'Not available in the archive', noTarget: 'Not present in the target Run',
    unnamed: 'Unnamed', head: 'Saved HEAD', count: 'Revision count',
    branchStatus: 'Branch status', forkBranch: 'Source Branch', forkRevision: 'Fork revision', schema: 'Revision schema',
    revisions: 'Revision comparison', revision: 'Revision', sequence: 'Sequence',
    parent: 'Parent revision', noParent: 'No parent', owner: 'Revision owner',
    kind: 'Kind', savedAt: 'Saved at', hash: 'Content SHA-256',
    previous: 'Previous revisions', next: 'Next revisions', range: 'Showing revisions',
    reasons: {
      available_history_matches: 'Available Saved history matches.',
      saved_history_differs: 'Saved Branches or their histories differ.',
      archive_scope_omits_branch: 'The archive scope does not cover this Branch.',
      archive_dependency_prefix: 'The archive contains only the required dependency Branch history prefix.',
      archive_only: 'The record is present only in the archive.',
      target_only: 'The record is present only in the target Run.',
      revision_matches: 'This revision has matching metadata and content.',
      revision_differs: 'This revision has different metadata or content.',
      archive_scope_omits_revision: 'The archive scope does not cover this revision.'
    }
  }
}

type Copy = typeof texts.en
const PAGE_SIZE = 25

function BranchSide({value,missing,l}: {
  value: ArchiveComparisonBranchSide | null; missing: string; l: Copy
}): JSX.Element {
  if (!value) return <p>{missing}</p>
  return <dl>
    <dt>{value.display_name ?? l.unnamed}</dt>
    <dd>{l.head}: <code>{value.saved_head_revision_id}</code></dd>
    <dd>{l.count}: {value.revision_count}</dd>
    <dd>{l.branchStatus}: {value.status}</dd>
    <dd>{l.forkBranch}: {value.forked_from_branch_id ? <code>{value.forked_from_branch_id}</code> : l.noParent}</dd>
    <dd>{l.forkRevision}: {value.forked_from_saved_revision_id ? <code>{value.forked_from_saved_revision_id}</code> : l.noParent}</dd>
  </dl>
}

function RevisionSide({value,missing,l}: {
  value: ArchiveComparisonRevisionSide | null; missing: string; l: Copy
}): JSX.Element {
  if (!value) return <p>{missing}</p>
  return <dl>
    <dt>{l.sequence}</dt><dd>{value.sequence}</dd>
    <dt>{l.owner}</dt><dd><code>{value.branch_id}</code></dd>
    <dt>{l.parent}</dt><dd>{value.parent_revision_id
      ? <code>{value.parent_revision_id}</code> : l.noParent}</dd>
    <dt>{l.kind}</dt><dd>{value.kind}</dd>
    <dt>{l.schema}</dt><dd>{value.payload_schema_version}</dd>
    <dt>{l.savedAt}</dt><dd>{value.created_at ?? '—'}</dd>
    <dt>{l.hash}</dt><dd><code style={{overflowWrap:'anywhere'}}>{value.content_hash}</code></dd>
  </dl>
}

function RevisionDetails({branch,l}: {
  branch: ArchiveBranchComparison; l: Copy
}): JSX.Element {
  const [open,setOpen] = useState(false)
  const [page,setPage] = useState(0)
  const start = page * PAGE_SIZE
  const stop = Math.min(start + PAGE_SIZE, branch.revisions.length)
  return <details data-branch-id={branch.branch_id} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{l.revisions}: <code>{branch.branch_id}</code></summary>
    {open && <>
      <p className="status">{l.range}: {start + 1}–{stop} / {branch.revisions.length}</p>
      <div style={{overflowX:'auto'}}>
        <table aria-label={l.revisions + ' ' + branch.branch_id}>
          <thead><tr>
            <th scope="col">{l.revision}</th><th scope="col">{l.archive}</th>
            <th scope="col">{l.target}</th><th scope="col">{l.status}</th>
          </tr></thead>
          <tbody>{branch.revisions.slice(start,stop).map(revision => <tr
            key={revision.revision_id} data-revision-id={revision.revision_id}>
            <th scope="row"><code>{revision.revision_id}</code></th>
            <td><RevisionSide value={revision.archive} missing={l.noArchive} l={l}/></td>
            <td><RevisionSide value={revision.target} missing={l.noTarget} l={l}/></td>
            <td data-comparison-status={revision.status}>
              <strong>{l[revision.status]}</strong><p>{l.reasons[revision.reason]}</p>
            </td>
          </tr>)}</tbody>
        </table>
      </div>
      {branch.revisions.length > PAGE_SIZE && <div className="actions">
        <button type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>{l.previous}</button>
        <button type="button" disabled={stop === branch.revisions.length} onClick={() => setPage(page + 1)}>{l.next}</button>
      </div>}
    </>}
  </details>
}

export function SavedRunArchiveComparison({comparison}: {
  comparison: SameRunArchiveComparison
}): JSX.Element {
  const {language} = useLanguage()
  const l = texts[language]
  return <section aria-label={l.title}>
    <h3>{l.title}</h3>
    <p>{l.scope}</p>
    {!comparison.archive_scope_complete && <p className="status">{l.partial}</p>}
    <dl>
      <dt>Run ID</dt><dd><code>{comparison.run_id}</code></dd>
      <dt>{l.archive}</dt><dd>{comparison.archive_display_name}</dd>
      <dt>{l.target}</dt><dd>{comparison.target_display_name ?? l.unnamed}</dd>
      <dt>{l.result}</dt><dd>{l[comparison.status]}</dd>
    </dl>
    <div style={{overflowX:'auto'}}>
      <table aria-label={l.branches}>
        <thead><tr>
          <th scope="col">{l.branch}</th><th scope="col">{l.archive}</th>
          <th scope="col">{l.target}</th><th scope="col">{l.status}</th>
        </tr></thead>
        <tbody>{comparison.branches.map(branch => <tr
          key={branch.branch_id} data-branch-id={branch.branch_id}>
          <th scope="row"><code>{branch.branch_id}</code></th>
          <td><BranchSide value={branch.archive} missing={l.noArchive} l={l}/></td>
          <td><BranchSide value={branch.target} missing={l.noTarget} l={l}/></td>
          <td data-comparison-status={branch.status}>
            <strong>{l[branch.status]}</strong><p>{l.reasons[branch.reason]}</p>
          </td>
        </tr>)}</tbody>
      </table>
    </div>
    {comparison.branches.map(branch => <RevisionDetails
      key={branch.branch_id} branch={branch} l={l}/>)}
  </section>
}
