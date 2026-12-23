import {useEffect, useState} from 'react'

import {readClosedEdition, readDeferredSeasons, type EditionEvidence} from '../../api/gen2ClosedSeasons'
import type {ManagedTour} from '../../api/gen2ManagedTour'

/** A finished tournament of the current season stays on the page when it is the selected one. */
export function useSelectedClosedEdition(current:ManagedTour|undefined, editionId:string): EditionEvidence|undefined {
  const [loaded, setLoaded] = useState<{current:ManagedTour; editionId:string; evidence:EditionEvidence}>()
  useEffect(() => {
    const season = current?.view.state?.week.season_index
    if (!current || !readDeferredSeasons(current.view).some(row =>
      row.season_index === season && row.editions.some(edition => edition.edition_id === editionId))) return
    const controller = new AbortController()
    readClosedEdition(current, editionId, controller.signal).then(
      evidence => { if (!controller.signal.aborted) setLoaded({current, editionId, evidence}) },
      () => undefined, // The list of finished tournaments opens it again and shows the reason.
    )
    return () => controller.abort()
  }, [current, editionId])
  return loaded?.current === current && loaded?.editionId === editionId ? loaded.evidence : undefined
}
