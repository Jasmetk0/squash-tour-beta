import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { getHistoricalSavedPlayerSportingProfile, getSavedPlayerSportingProfile } from '../api/client'
import type { SavedRevisionHistoryEntry } from '../api/types'
import { validSavedPlayerSportingProfile, type SavedPlayerSportingProfile } from '../api/savedPlayerSportingProfile'
import { formatApiError } from '../utils/apiErrors'
import { SavedPlayerAttributeRevisionPicker } from './SavedPlayerAttributeRevisionPicker'
import { ManualPlayerAttributeEditor } from './ManualPlayerAttributeEditor'

const groupNames = {
  Technical: 'Technika', Move: 'Pohyb', Tactics: 'Taktika',
  Mental: 'Mentální', Physical: 'Fyzické', Creativity: 'Kreativita',
}

function SavedSportingValues({ sporting, cs }: {
  sporting: NonNullable<SavedPlayerSportingProfile['sporting']>
  cs: boolean
}): JSX.Element {
  return <>
    <dl className="metadata-list">
      <dt>OVR</dt><dd>{sporting.ovr}</dd>
      <dt>{cs ? 'Potenciál (OVR)' : 'Potential OVR'}</dt><dd>{sporting.potential_ovr}</dd>
      <dt>{cs ? 'Forma' : 'Form'}</dt><dd>{sporting.current_form}</dd>
      <dt>{cs ? 'Rozehranost' : 'Sharpness'}</dt><dd>{sporting.match_sharpness}</dd>
      <dt>{cs ? 'Dlouhodobá únava' : 'Long-term fatigue'}</dt><dd>{sporting.long_term_fatigue}</dd>
    </dl>
    {sporting.groups.map(group => <section key={group.name}>
      <h4>{cs ? groupNames[group.name] : group.name}</h4>
      <div className="table-responsive"><table>
        <thead><tr><th>{cs ? 'Atribut' : 'Attribute'}</th><th>{cs ? 'Hodnota (0–200)' : 'Value (0–200)'}</th></tr></thead>
        <tbody>{group.attributes.map(([name, value]) => <tr key={name}>
          <th scope="row">{name}</th><td>{value}</td>
        </tr>)}</tbody>
      </table></div>
    </section>)}
  </>
}

type Props = {
  runId: string
  branchId: string
  savedHead: string
  playerId: string
  cs: boolean
  canOpenEditor?: boolean
}

function SportingProfile({ profile, scope }: { profile: SavedPlayerSportingProfile; scope: Props }): JSX.Element {
  const { cs } = scope
  if (!validSavedPlayerSportingProfile(profile, scope)) {
    return <p role="alert">{cs
      ? 'Atributy neodpovídají vybranému hráči nebo uložené revizi.'
      : 'The attribute data does not match the selected player or Saved Revision.'}</p>
  }
  if (profile.sporting === null) {
    return <p role="status">{cs
      ? 'Tato revize zatím neobsahuje uložený sportovní stav hráče.'
      : 'This revision has no saved sporting state for the player yet.'}</p>
  }
  return <SavedSportingValues sporting={profile.sporting} cs={cs} />
}

async function readHistoricalSporting(
  scope: Props, entry: SavedRevisionHistoryEntry,
): Promise<SavedPlayerSportingProfile> {
  const data = await getHistoricalSavedPlayerSportingProfile(
    scope.runId, scope.branchId, entry.revision_id, scope.playerId,
  )
  if (!data || data.revision_branch_id !== entry.revision_branch_id) {
    throw new Error(scope.cs
      ? 'Atributy neodpovídají původní větvi uložené revize.'
      : 'The attributes do not match the Saved Revision owner.')
  }
  return data
}

function SportingRead({ props, entry }: { props: Props; entry?: SavedRevisionHistoryEntry }): JSX.Element {
  const { runId, branchId, savedHead, playerId, cs } = props
  const revisionId = entry?.revision_id ?? savedHead
  const read = useQuery({
    queryKey: ['saved-player-sporting-profile', runId, branchId, revisionId, playerId, entry?.revision_branch_id],
    queryFn: () => entry
      ? readHistoricalSporting(props, entry)
      : getSavedPlayerSportingProfile(runId, branchId, savedHead, playerId),
    retry: false,
  })
  let content
  if (read.isFetching || read.isPending) {
    content = <p role="status">{cs ? 'Načítám uložené atributy…' : 'Loading saved attributes…'}</p>
  } else if (read.isError) {
    content = <p role="alert">{formatApiError(read.error)}</p>
  } else {
    content = <SportingProfile profile={read.data} scope={{ ...props, savedHead: revisionId }} />
  }

  return <>
    {content}
    <button type="button" disabled={read.isFetching} onClick={() => { void read.refetch() }}>
      {cs ? 'Obnovit atributy' : 'Refresh attributes'}
    </button>
  </>
}

function AttributesForPlayer(props: Props): JSX.Element {
  const { cs } = props
  const [showHistory, setShowHistory] = useState(false)
  const [entry, setEntry] = useState<SavedRevisionHistoryEntry>()
  return <section role="tabpanel" aria-label={cs ? 'Atributy' : 'Attributes'}>
    <h3>{cs ? 'Sportovní atributy' : 'Sporting attributes'}</h3>
    {showHistory
      ? <SavedPlayerAttributeRevisionPicker {...props} selection={entry} onChange={setEntry} />
      : <button type="button" onClick={() => setShowHistory(true)}>
          {cs ? 'Vybrat uloženou revizi' : 'Choose Saved Revision'}
        </button>}
    {props.canOpenEditor && !entry &&
      <ManualPlayerAttributeEditor key={props.savedHead} {...props} />}
    <SportingRead props={props} entry={entry} />
  </section>
}

export function SavedPlayerAttributesPanel(props: Props): JSX.Element {
  return <AttributesForPlayer key={JSON.stringify([props.runId, props.branchId, props.playerId])} {...props} />
}
