import {useId, useState} from 'react'

export const draftOperations = ['schedule','announce','entries','draw','simulate'] as const
export type DraftOperation = typeof draftOperations[number]
export const draftClassifications = ['invalid','required_parameter','unresolved_dependency','optional_unknown'] as const
type DraftClassification = typeof draftClassifications[number]

export type DraftFinding = {
  code: string; field: string; classification: DraftClassification; severity: 'critical' | 'information';
  reason: string; repair: string; blocks: DraftOperation[]
}
type DraftAttention = {
  id: string; name: string; saved: boolean; editable: boolean; findings: DraftFinding[]
}

const labels = {
  schedule:['Naplánovat','Schedule'], announce:['Oznámit','Announce'], entries:['Přihlášky','Entries'],
  draw:['Los','Draw'], simulate:['Odehrát','Simulate'],
} satisfies Record<DraftOperation, readonly [string,string]>
const priorities = {invalid:0, required_parameter:1, unresolved_dependency:2, optional_unknown:3}
const kind = {
  invalid:['Chyba','Invalid'], required_parameter:['Povinný parametr','Required input'],
  unresolved_dependency:['Nevyřešená závislost','Unresolved dependency'],
  optional_unknown:['Nepovinná neznámá hodnota','Optional unknown value'],
} satisfies Record<DraftClassification, readonly [string,string]>

export function DraftFindingDetails({finding:f, cs}: {finding: DraftFinding; cs: boolean}) {
  const language = cs ? 0 : 1
  return <>
    <strong>{kind[f.classification][language]} · {f.field}</strong>
    <p>{f.reason}</p>
    <p>{cs ? 'Jak opravit' : 'How to fix'}: {f.repair}</p>
    <p>{cs ? 'Blokuje v tomto konceptu' : 'Blocks in this draft'}: {f.blocks.map(item => labels[item][language]).join(', ')
      || (cs ? 'nic' : 'none')}</p>
  </>
}

/** A read-only view over the exact Draft book, not a notification/event store. */
export function ManagedDraftAttention({drafts, cs, locked, repair}: {
  drafts: DraftAttention[]; cs: boolean; locked: boolean
  repair: (draft: DraftAttention, field: string) => (() => void) | undefined
}): JSX.Element {
  const id = useId()
  const [scope,setScope] = useState<DraftOperation | 'all'>('all')
  const rows = drafts.map(draft => ({draft, visible:draft.findings.filter(
    finding => scope === 'all' || finding.blocks.includes(scope))
    .sort((a,b) => priorities[a.classification] - priorities[b.classification])}))
    .filter(row => row.visible.length)
    .sort((a,b) => priorities[a.visible[0].classification] - priorities[b.visible[0].classification])
  const blocked = new Set(rows.filter(row => row.visible.some(f => f.blocks.length)).map(row => row.draft.id))
  const language = cs ? 0 : 1
  return <section aria-labelledby={id}>
    <h4 id={id}>{cs ? 'Co vyžaduje pozornost' : 'Edition Draft attention'}</h4>
    <p>{cs ? 'Jen interní koncepty této větve. Upozornění neblokují jiné turnaje ani nesouvisející práci.'
      : 'Internal drafts in this Branch only. Findings do not block other editions or unrelated work.'}</p>
    <label>{cs ? 'Dotčená operace' : 'Affected operation'}
      <select value={scope} onChange={event => {
        const name = event.target.value
        setScope(draftOperations.find(operation => operation === name) ?? 'all')
      }}>
        <option value="all">{cs ? 'Všechny poznámky' : 'All findings'}</option>
        {draftOperations.map(operation => <option value={operation} key={operation}>{labels[operation][language]}</option>)}
      </select>
    </label>
    <p role="status">{cs ? 'Koncepty s překážkou' : 'Drafts with blockers'}: {blocked.size}.</p>
    {rows.length ? rows.map(({draft,visible}) => <section key={draft.id} aria-label={draft.name}>
      <h5>{draft.name} · {draft.saved ? 'Saved' : 'Working Draft'}</h5>
      <ul>{visible.map(finding => {
        const action = draft.editable ? repair(draft,finding.field) : undefined
        return <li key={finding.code}>
          <span className={finding.severity === 'critical' ? 'admin-section__badge admin-section__badge--danger' : 'admin-section__badge'}>
            {finding.severity === 'critical' ? (cs ? 'Překážka operace' : 'Operation blocked')
              : (cs ? 'Informace' : 'Information')}
          </span>{' '}
          <DraftFindingDetails finding={finding} cs={cs} />
          {action && <button type="button" disabled={locked} onClick={action}>
            {finding.classification === 'optional_unknown' ? (cs ? 'Doplnit' : 'Fill in') : (cs ? 'Opravit' : 'Repair')}
            {' '}{finding.field} · {draft.name}
          </button>}
        </li>
      })}</ul>
    </section>) : <p>{cs ? 'Žádné nálezy pro vybranou operaci.' : 'No findings for this operation.'}</p>}
  </section>
}
