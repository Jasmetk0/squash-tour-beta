import {useEffect, useMemo, useState} from 'react'

import {readClosedEdition, readDeferredSeasons, type EditionEvidence} from '../../api/gen2ClosedSeasons'
import type {ManagedTour} from '../../api/gen2ManagedTour'

/** A finished tournament of the current season stays on the page when it is the selected one. */
export function useSelectedClosedEdition(current:ManagedTour|undefined, editionId:string): EditionEvidence|undefined {
  // A → B → A must revalidate A, including when B never finishes.
  const selection = useMemo(() => ({current,editionId}),[current,editionId])
  const [loaded, setLoaded] = useState<{selection:typeof selection; evidence:EditionEvidence}>()
  useEffect(() => {
    const {current,editionId} = selection
    const season = current?.view.state?.week.season_index
    if (!current || !readDeferredSeasons(current.view).some(row =>
      row.season_index === season && row.editions.some(edition => edition.edition_id === editionId))) return
    const controller = new AbortController()
    readClosedEdition(current, editionId, controller.signal).then(
      evidence => { if (!controller.signal.aborted) setLoaded({selection,evidence}) },
      () => undefined, // The list of finished tournaments opens it again and shows the reason.
    )
    return () => controller.abort()
  }, [selection])
  return loaded?.selection === selection ? loaded.evidence : undefined
}
