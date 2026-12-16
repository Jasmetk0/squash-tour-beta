import { useInfiniteQuery } from '@tanstack/react-query'
import { listSavedRevisionHistory } from '../api/client'
import type { SavedRevisionHistoryEntry } from '../api/types'
import { formatApiError } from '../utils/apiErrors'

type Props = {
  runId: string
  branchId: string
  savedHead: string
  selection: SavedRevisionHistoryEntry | undefined
  onChange: (selection: SavedRevisionHistoryEntry | undefined) => void
  cs: boolean
}

export function SavedPlayerAttributeRevisionPicker({
  runId, branchId, savedHead, selection, onChange, cs,
}: Props): JSX.Element {
  const history = useInfiniteQuery({
    queryKey: ['saved-player-attribute-revision-history', runId, branchId, savedHead],
    initialPageParam: undefined as number | undefined,
    queryFn: async ({ pageParam }) => {
      const page = await listSavedRevisionHistory(runId, branchId, { limit: 20, beforeSequence: pageParam })
      if (page.run_id !== runId || page.branch_id !== branchId) {
        throw new Error(cs ? 'Historie revizí patří jiné větvi.' : 'The revision history belongs to another Branch.')
      }
      return page
    },
    getNextPageParam: (page) => page.next_before_sequence ?? undefined,
    retry: false,
  })
  const revisions = new Map<string, SavedRevisionHistoryEntry>(
    history.data?.pages.flatMap(page => page.saved_revisions).map(entry => [entry.revision_id, entry]),
  )
  // The chosen revision stays pinned while a refreshed page loads or the HEAD changes.
  if (selection) revisions.set(selection.revision_id, selection)
  const choices = [...revisions.values()]
    .filter(entry => entry.revision_id !== savedHead || entry.revision_id === selection?.revision_id)
    .sort((left, right) => right.sequence - left.sequence)
  return <>
    <label>
      {cs ? 'Uložená revize' : 'Saved Revision'}{' '}
      <select value={selection?.revision_id ?? ''} onChange={(event) => onChange(revisions.get(event.target.value))}>
        <option value="">{cs ? 'Aktuální uložená revize' : 'Current Saved HEAD'}</option>
        {choices.map(entry => <option key={entry.revision_id} value={entry.revision_id}>
          {cs ? 'Revize' : 'Revision'} {entry.sequence}
        </option>)}
      </select>
    </label>
    {history.isPending && <p role="status">{cs ? 'Načítám revize…' : 'Loading revisions…'}</p>}
    {history.isError && <p role="alert">{formatApiError(history.error)}</p>}
    {history.hasNextPage && <button type="button" disabled={history.isFetching}
      onClick={() => { void history.fetchNextPage() }}>
      {cs ? 'Načíst starší revize' : 'Load older revisions'}
    </button>}
  </>
}
