import {useState} from 'react'

import type {TourView} from '../../api/calendarTour'
import {
  inspectSavedCommitment,
  type Position,
  type SavedCommitmentCandidate,
  type SavedCommitmentFact,
} from '../../api/gen2ManagedSavedCommitment'
import {useManagedOperation} from './managedOperation'

type Props = {view:TourView;snapshot:string;candidate:SavedCommitmentCandidate;cs:boolean}

export function ManagedSavedCommitmentEvidence(props:Props):JSX.Element {
  const {view,snapshot,candidate} = props
  const key = JSON.stringify([view.run_id,view.branch_id,view.saved_head_revision_id,view.saved,snapshot,candidate])
  return <Evidence key={key} {...props} />
}

function slot([ordinal,step]:Position):string {
  return `S${Math.floor(ordinal/52)+1} W${ordinal%52+1} · slot ${step}`
}

function Evidence({view,snapshot,candidate,cs}:Props):JSX.Element|null {
  const [fact,setFact] = useState<SavedCommitmentFact>()
  const operation = useManagedOperation()
  if (!view.saved) return null
  return <div>
    <p>{cs ? 'Uloženo při uzávěrce:' : 'Recorded at cutoff:'} {slot(candidate.warningPosition)}</p>
    <button type="button" disabled={operation.busy} onClick={() => {
      setFact(undefined)
      void operation.run(signal => inspectSavedCommitment(view,snapshot,candidate,signal),setFact)
    }}>{cs ? 'Ověřit sloty zápasů' : 'Check exact match slots'}</button>
    {operation.busy && <p role="status">{cs ? 'Ověřuji uložené sloty…' : 'Checking Saved match slots…'}</p>}
    {operation.error && <p role="alert">{cs ? 'Uložené sloty se nepodařilo ověřit. Načtěte znovu turnaj.'
      : 'Could not verify the Saved match slots. Reload the tournament.'}</p>}
    {fact && <p aria-live="polite">
      {fact.kind === 'same' ? (cs ? 'Skutečně stejný známý slot:' : 'Actual shared known slot:') + ' ' + slot(fact.position)
        : fact.kind === 'different' ? (cs ? 'Známé sloty se liší; proveditelnost přesunu není ověřena.'
          : 'Known slots differ; this does not establish travel feasibility.') + ' ' + slot(fact.source) + ' / ' + slot(fact.target)
        : (cs ? 'Alespoň jeden slot zápasu ještě není určen.' : 'At least one match slot is not yet known.')}
    </p>}
  </div>
}
