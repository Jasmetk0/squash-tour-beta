/** Separate-copy controls remain independent of original-identity cold restore eligibility. */
import {useState} from 'react'
import {Link} from 'react-router-dom'
import {useLanguage} from '../i18n/LanguageContext'
import type {ArchiveCopyIdentity, ArchiveCopyPreview} from '../api/runArchiveCopyContract'
import {useSavedRunArchiveCopy, type ArchiveCopyProps} from './SavedRunArchiveCopyState'

const texts = {
  en: {
    title: 'Import as copy', name: 'Copy name', propose: 'Leave the name empty for the first available proposal.',
    scope: 'Copy supports reviewed full Saved Run archives with metadata history, or one saved standalone match between two manually supplied players. Ordinary Branches sharing the empty initial Save and later Viewer Saves are supported. Other sporting formats and checkpoints remain unsupported.',
    preserved: 'The reviewed source history is preserved with new identities and a verifiable source record. One new Saved revision records the copy name and creation on the Viewer Branch. The source file and the original Run stay unchanged.',
    limits: 'Unexported Working Drafts and live Tasks are not copied. This operation does not restore over an existing Run.',
    prepare: 'Preview copy', preparing: 'Checking copy…', ready: 'The separate copy is ready for explicit confirmation.',
    blocked: 'The proposed copy has target conflicts. Review another name or resolve the listed identities.',
    verifiedScope: 'Verified copy scope', metadataScope: 'Run metadata and Saved Branch history.',
    matchScope: 'One saved standalone match between two manual players on one unforked Branch, with the initial Save and match Save. Its original engine input, result and replay logs are preserved.',
    matchHistoryScope: 'One saved standalone match between two manual players, ordinary Branches sharing the empty initial Save, and later Viewer Saves. Its original engine input, result and replay logs are preserved. Native forks and tournament history remain unsupported.',
    source: 'Source Run', target: 'New Run', branches: 'Copied Branches', revisions: 'Copied source revisions',
    boundary: 'New copy revision', selected: 'Selected copied Branch', viewer: 'Copied Viewer Branch',
    head: 'Selected copied Saved HEAD', time: 'Copy creation time', digest: 'Derived archive SHA-256',
    sourceDigest: 'Source archive SHA-256', audit: 'Copy audit event', conflicts: 'Copy target conflicts',
    operator: 'Copy operator name', reason: 'Copy reason',
    consent: 'I confirm creating this Run as a separate copy.',
    confirm: 'Import as copy', confirming: 'Creating copy…', retry: 'Retry the same copy',
    retryHint: 'The copy outcome could not be verified. Keep this review open and retry the same command with the same file, name and audit details.',
    refresh: 'Review the copy again and give fresh consent before another attempt.',
    success: 'The separate Run copy was created.', open: 'Open copied Run',
    mappings: 'Copy identity mapping', kind: 'Type', original: 'Original identity', copied: 'New identity',
    previous: 'Previous identities', next: 'Next identities', page: 'Page'
  },
  cs: {
    title: 'Importovat jako kopii', name: 'Název kopie', propose: 'Prázdný název nechá server navrhnout první volnou variantu.',
    scope: 'Kopie podporuje ověřené úplné archivy Saved Runu s historií metadat nebo s jedním uloženým samostatným zápasem dvou ručně zadaných hráčů. Podporované jsou také běžné větve sdílející prázdný počáteční Save a pozdější Save výběru Vieweru. Jiné sportovní formáty a checkpointy zůstávají nepodporované.',
    preserved: 'Ověřená zdrojová historie se zachová s novými identitami a ověřitelným záznamem původu. Jedna nová uložená revize zaznamená název a vytvoření kopie na větvi Vieweru. Zdrojový soubor i původní Run zůstanou beze změny.',
    limits: 'Nevyexportované Working Drafty a běžící úlohy se nekopírují. Tato operace neobnovuje obsah přes existující Run.',
    prepare: 'Zkontrolovat kopii', preparing: 'Ověřuji kopii…', ready: 'Samostatná kopie je připravena k výslovnému potvrzení.',
    blocked: 'Navržená kopie má konflikty v cíli. Ověř jiný název nebo vyřeš uvedené identity.',
    verifiedScope: 'Ověřený rozsah kopie', metadataScope: 'Metadata Runu a historie uložených větví.',
    matchScope: 'Jeden uložený samostatný zápas dvou ručně zadaných hráčů v jedné nerozvětvené větvi s počátečním Save a Save zápasu. Zachová původní vstup enginu, výsledek a záznamy replay.',
    matchHistoryScope: 'Jeden uložený samostatný zápas dvou ručně zadaných hráčů, běžné větve sdílející prázdný počáteční Save a pozdější Save výběru Vieweru. Zachová původní vstup enginu, výsledek a záznamy replay. Nativní forky a turnajová historie zůstávají nepodporované.',
    source: 'Zdrojový Run', target: 'Nový Run', branches: 'Kopírované větve', revisions: 'Kopírované zdrojové revize',
    boundary: 'Nová revize vytvoření kopie', selected: 'Vybraná větev kopie', viewer: 'Větev Vieweru kopie',
    head: 'Vybraný Saved HEAD kopie', time: 'Čas vytvoření kopie', digest: 'SHA-256 odvozeného archivu',
    sourceDigest: 'SHA-256 zdrojového archivu', audit: 'Událost auditu kopie', conflicts: 'Konflikty navržené kopie',
    operator: 'Jméno operátora kopie', reason: 'Důvod vytvoření kopie',
    consent: 'Potvrzuji vytvoření tohoto Runu jako samostatné kopie.',
    confirm: 'Importovat jako kopii', confirming: 'Vytvářím kopii…', retry: 'Ověřit výsledek opakováním kopie',
    retryHint: 'Výsledek vytvoření kopie se nepodařilo ověřit. Nech náhled otevřený a opakuj stejný příkaz se stejným souborem, názvem a údaji auditu.',
    refresh: 'Před dalším pokusem znovu ověř kopii a uděl výslovný souhlas.',
    success: 'Samostatná kopie Runu byla vytvořena.', open: 'Otevřít kopii Runu',
    mappings: 'Mapování identit kopie', kind: 'Typ', original: 'Původní identita', copied: 'Nová identita',
    previous: 'Předchozí identity', next: 'Další identity', page: 'Strana'
  }
}
type Labels = typeof texts.en

type IdentityPageProps = {page: number; pages: number; onPage: (page: number) => void; l: Labels}

function CopyIdentityPagination({page,pages,onPage,l}: IdentityPageProps): JSX.Element | null {
  return pages > 1 ? <div className="actions">
    <button type="button" disabled={page === 0} onClick={() => onPage(page - 1)}>{l.previous}</button>
    <span>{l.page} {page + 1}/{pages}</span>
    <button type="button" disabled={page + 1 === pages} onClick={() => onPage(page + 1)}>{l.next}</button>
  </div> : null
}

function CopyTargetConflicts({conflicts,l}: {
  conflicts: ArchiveCopyPreview['target_conflicts']; l: Labels
}): JSX.Element | null {
  return conflicts.length > 0 ? <ul aria-label={l.conflicts}>
    {conflicts.slice(0,50).map((entry,index) => <li key={index}>
      {entry.code} · {entry.identity} {entry.area ? ' · ' + entry.area : ''}
    </li>)}
  </ul> : null
}

function CopyIdentityTable({identities,l}: {identities: ArchiveCopyIdentity[]; l: Labels}): JSX.Element {
  const [open,setOpen] = useState(false)
  const [page,setPage] = useState(0)
  const pages = Math.ceil(identities.length / 25)
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{l.mappings} ({identities.length})</summary>
    {open && <>
      <table aria-label={l.mappings}>
        <thead><tr><th>{l.kind}</th><th>{l.original}</th><th>{l.copied}</th></tr></thead>
        <tbody>{identities.slice(page * 25,(page + 1) * 25).map(entry => <tr key={entry.kind + ':' + entry.source_id}>
          <td>{entry.kind}</td><td><code>{entry.source_id}</code></td><td><code>{entry.target_id}</code></td>
        </tr>)}</tbody>
      </table>
      <CopyIdentityPagination page={page} pages={pages} onPage={setPage} l={l}/>
    </>}
  </details>
}

function CopyReview({review,l}: {review: ArchiveCopyPreview; l: Labels}): JSX.Element {
  const c = review.candidate
  const adapter = review.copy_adapter ?? 'metadata_only_archive_copy.v1'
  const scope = {
    'metadata_only_archive_copy.v1': l.metadataScope,
    'standalone_match_archive_copy.v1': l.matchScope,
    'standalone_match_archive_copy.v2': l.matchHistoryScope
  }
  return <>
    <p role={review.can_copy ? 'status' : 'alert'}>{review.can_copy ? l.ready : l.blocked}</p>
    <dl>
      <dt>{l.verifiedScope}</dt><dd data-copy-adapter={adapter}>
        {scope[adapter]}</dd>
      <dt>{l.source}</dt><dd>{review.source.display_name} · <code>{review.source.run_id}</code></dd>
      <dt>{l.target}</dt><dd>{c.display_name} · <code>{c.run_id}</code></dd>
      <dt>{l.branches}</dt><dd>{c.branch_count}</dd>
      <dt>{l.revisions}</dt><dd>{c.revision_count - 1}</dd>
      <dt>{l.selected}</dt><dd><code>{c.selected_branch_id}</code></dd>
      <dt>{l.viewer}</dt><dd><code>{c.viewer_branch_id}</code></dd>
      <dt>{l.head}</dt><dd><code>{c.saved_head_revision_id}</code></dd>
      <dt>{l.boundary}</dt><dd><code>{c.boundary_revision_id}</code></dd>
      <dt>{l.audit}</dt><dd><code>{c.boundary_audit_id}</code></dd>
      <dt>{l.time}</dt><dd>{review.created_at}</dd>
      <dt>{l.sourceDigest}</dt><dd><code style={{overflowWrap:'anywhere'}}>{review.source.archive_digest}</code></dd>
      <dt>{l.digest}</dt><dd><code style={{overflowWrap:'anywhere'}}>{c.archive_digest}</code></dd>
    </dl>
    <p>{l.preserved}</p>
    <CopyTargetConflicts conflicts={review.target_conflicts} l={l}/>
    <CopyIdentityTable key={review.preview_fingerprint} identities={review.plan.identities} l={l}/>
  </>
}

type CopyStateProps = {state: ReturnType<typeof useSavedRunArchiveCopy>; l: Labels}
type CopyLockedProps = CopyStateProps & {locked: boolean}
type CopySubmitProps = CopyStateProps & {disabled: ArchiveCopyProps['disabled']}

function CopyPreparation({state,l,locked}: CopyLockedProps): JSX.Element {
  return <>
    <label>{l.name}{' '}<input value={state.name} maxLength={256} disabled={locked}
      onChange={event => state.changeName(event.target.value)} /></label>
    <p className="status">{l.propose}</p>
    <button type="button" disabled={locked || state.busy !== null} onClick={() => void state.prepare()}>
      {state.busy === 'preview' ? l.preparing : l.prepare}
    </button>
  </>
}

function CopyConfirmationFields({state,l,locked}: CopyLockedProps): JSX.Element {
  return <fieldset disabled={locked || state.busy !== null}>
    <legend>{l.title}</legend>
    <label>{l.operator}{' '}<input value={state.operator} required maxLength={160}
      onChange={event => state.changeAudit('operator',event.target.value)}/></label>
    <label>{l.reason}{' '}<textarea value={state.reason} required maxLength={1000}
      onChange={event => state.changeAudit('reason',event.target.value)}/></label>
    <label><input type="checkbox" checked={state.consent}
      onChange={event => state.changeConsent(event.target.checked)}/> {l.consent}</label>
  </fieldset>
}

function CopyConfirmationButton({state,l,disabled}: CopySubmitProps): JSX.Element {
  return <button type="submit" disabled={disabled || state.busy !== null ||
    !state.consent || !state.operator.trim() || !state.reason.trim()}>
    {state.busy === 'confirm' ? l.confirming : state.pending ? l.retry : l.confirm}
  </button>
}

function CopyConfirmation({state,l,locked,disabled}: CopyLockedProps & CopySubmitProps): JSX.Element | null {
  if (!state.review?.can_copy || state.receipt) return null
  return <form onSubmit={event => {
    event.preventDefault()
    void state.confirm()
  }}>
    <CopyConfirmationFields state={state} l={l} locked={locked}/>
    {state.pending && state.busy === null && <p className="status">{l.retryHint}</p>}
    <CopyConfirmationButton state={state} l={l} disabled={disabled}/>
  </form>
}

export function SavedRunArchiveCopyImport(props: ArchiveCopyProps): JSX.Element {
  const {language} = useLanguage()
  const l = texts[language]
  const state = useSavedRunArchiveCopy(props,l.refresh)
  const locked = props.disabled || state.pending !== null || state.receipt !== null
  return <section className="run-home-status-block" aria-label={l.title}>
    <h3>{l.title}</h3>
    <p>{l.scope}</p>
    <p>{l.limits}</p>
    <CopyPreparation state={state} l={l} locked={locked}/>
    {state.error && <p role="alert" className="error">{state.error}</p>}
    {state.review && <CopyReview review={state.review} l={l}/>}
    {state.receipt && <p role="status">{l.success}{' '}
      <Link to={'/admin/runs/' + encodeURIComponent(state.receipt.run_id)}>{l.open}</Link>
    </p>}
    <CopyConfirmation state={state} l={l} locked={locked} disabled={props.disabled}/>
  </section>
}
