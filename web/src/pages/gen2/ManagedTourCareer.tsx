import { useEffect, useState } from 'react'
import {Link} from 'react-router-dom'

import {newCommandId} from '../../admin/branchSimulation'
import type {TourAction, TourCommand, TourPreview, TourResult, TourRoundSlot, TourView} from '../../api/calendarTour'
import {
  atpSeasonId, isW52Season, importedProfileFor, IMPORTED_NATIVE_PROFILE_ID, isFaxReference, managedBranchPage, type PortableArchivesCapability, type TourProfile,
} from '../../api/gen2Managed'
import {inspectManagedDraftPromotionStatus} from '../../api/gen2ManagedDraftPromotion'
import {isATPTemplateSlot} from '../../api/gen2ATPFinals'
import {offerWindow,openingSite} from '../../api/gen2ATPLuckyLosers'
import {ManagedATPLuckyLosers} from './ManagedATPLuckyLosers'
import {
  executeManagedFork, previewManagedFork, proposeManagedBranchName,
  type ManagedBranchDirectory, type ManagedForkReview, type VerifiedBranch,
} from '../../api/gen2ManagedFork'
import {
  executeManagedTour, inspectManagedTour, inspectManagedTourOpening, previewManagedRestore, previewManagedTour, restoreManagedTour, saveManagedTour,
  type AutoEntryStage, type ManagedRestoreReview, type ManagedSavedRow, type ManagedSavedSelection, type ManagedTour, type ManagedTourOpening, type PortfolioStage,
} from '../../api/gen2ManagedTour'
import {readDeferredSeasons, type EditionEvidence} from '../../api/gen2ClosedSeasons'
import {validateWithdrawalReview, withdrawalStage, type WithdrawalReason, type WithdrawalReview} from '../../api/gen2ManagedWithdrawal'
import {SectionCard} from '../../components/RunScopedUi'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'
import {useSelectedClosedEdition} from './useSelectedClosedEdition'
import {ManagedPastEntries} from './ManagedPastEntries'
import {ManagedPortableExport} from './ManagedPortableExport'
import {managedViewerEntryPage} from './managedViewerRoute'
import {ManagedSavedHistory} from './ManagedSavedHistory'
import {ManagedClosedSeasons} from './ManagedClosedSeasons'
import {ManagedPlayedMatches} from './ManagedPlayedMatches'
import {ManagedEditionDrafts} from './ManagedEditionDrafts'
import {editionName, GroupTieDecisions, groupTies, ManagedGroupTie, ManagedGroupTieReview, type GroupTie} from './ManagedGroupTie'
import {ManagedPreDrawWithdrawal, ManagedPreDrawWithdrawalReview} from './ManagedPreDrawWithdrawal'

type ManagedAction = Extract<TourAction, 'transition' | 'season-transition' | 'create-edition' | 'next-slot' | 'confirm-result' | 'resolve-live-entry'>
const actionLabels: Record<ManagedAction, readonly [string, string]> = {
  transition: ['Posunout týden', 'Advance week'],
  'season-transition': ['Převést sezónu', 'Transition season'],
  'create-edition': ['Převzít přihlášky a los', 'Adopt ranked field and draw'],
  'next-slot': ['Odehrát slot', 'Play slot'],
  'resolve-live-entry': ['Zpracovat automatické přihlášky', 'Process automatic Entry'],
  'confirm-result': ['Potvrdit výsledek turnaje', 'Confirm tournament result'],
}

const stageLabels: Record<AutoEntryStage, readonly [string, string]> = {
  announce:['Naplánovat turnaj před oznámením','Schedule the reviewed Edition'],
  main:['Zpracovat hlavní přihlášky','Process Main applications'],
  qualification:['Zpracovat kvalifikační přihlášky','Process Qualification applications'],
  draw:['Sestavit los z ověřených přihlášek','Draw from verified applications'],
}

const portfolioLabels: Record<PortfolioStage, readonly [string, string]> = {
  schedule:['Naplánovat ověřené turnaje','Schedule reviewed portfolio Editions'],
  decide:['Vyhodnotit společné přihlášky','Process portfolio applications'],
  draw:['Sestavit ověřený los','Draw the portfolio Edition'],
  'adopt-draw':['Převzít předstartovní los','Adopt the pre-start Draw'],
  'finals-admission':['Určit účastníky Finals','Admit the Finals field'],
  'finals-draw':['Rozlosovat skupiny Finals','Draw the Finals groups'],
}

/** Without a manual choice the page follows the career: first a result to confirm, then the tournament being played. */
function followedEdition(view: TourView | undefined, members: NonNullable<TourProfile['entryPortfolio']>) {
  const waiting = view?.state?.editions.find(item => item.tournament_fingerprint && !item.result_confirmed
    && members.some(row => row.edition_id === item.edition.edition_id))?.edition.edition_id
  const playing = view?.next_slot?.matches[0]?.edition_id
  return members.find(row => row.edition_id === waiting) ?? members.find(row => row.edition_id === playing) ?? members[0]
}

const MANY_ENTRY_LISTS = 8

function resultPoints(result: TourResult): number { return result.main_points + result.qualification_points }

function roundLabel(position: TourRoundSlot): string {
  if (typeof position === 'number') return String(position)
  return `S${position.week.season_index + 1} W${position.week.week} #${position.slot}`
}

function TourInspection({view, profile, finished, cs, names}: {
  view: TourView; profile: TourProfile; finished?: EditionEvidence; cs: boolean; names: Map<string, string>
}): JSX.Element | null {
  const {state} = view
  if (!state) return null
  const who = (playerId: string) => names.get(playerId) ?? playerId
  const edition = state.editions.find(item => item.edition.edition_id === profile.edition_id)
  const evidence = view.edition_evidence[profile.edition_id] ?? finished
  const schedule = edition?.canonical_binding?.schedule
  const atSlot = (slot: number) => (pos: TourRoundSlot) => typeof pos === 'number' ? pos === slot
    : pos.slot === slot && pos.week.season_index === state.week.season_index && pos.week.week === state.week.week
  const phase = (slot: number) => schedule?.qualification.some(atSlot(slot)) ? (cs ? 'Kvalifikace' : 'Qualification')
    : schedule?.main.some(atSlot(slot)) ? (cs ? 'Hlavní los' : 'Main draw') : (cs ? 'Fáze není dostupná' : 'Stage unavailable')
  const ranking = state.rankings[state.rankings.length - 1]
  return <>
    {edition && <SectionCard title={edition.edition.name}>
      <p>{cs ? 'Přihlášky' : 'Applications'}: {edition.submissions.length}. {edition.result_confirmed
        ? (cs ? 'Výsledek potvrzen.' : 'Result confirmed.') : (cs ? 'Výsledek dosud nepotvrzen.' : 'Result not yet confirmed.')}</p>
      {schedule && !profile.campaign && <p>{cs ? 'Kvalifikační sloty' : 'Qualification slots'}: {schedule.qualification.map(roundLabel).join(', ')}.
        {' '}{cs ? 'Sloty hlavního losu' : 'Main draw slots'}: {schedule.main.map(roundLabel).join(', ')}.</p>}
      {edition.canonical_binding && <p>{cs ? 'Přihlášení do kvalifikace' : 'Qualification entrants'}:{' '}
        {edition.canonical_binding.draw_input.qualification_player_ids.map(who).join(', ')}</p>}
      {edition.draw?.main?.slots && <ol aria-label={cs ? 'Hlavní los' : 'Main draw'}>
        {edition.draw.main.slots.map(slot => <li key={slot.slot_index}>{slot.player_id
          ? who(slot.player_id) : slot.placeholder_id ?? (cs ? 'Neobsazené místo' : 'Unfilled slot')}</li>)}
      </ol>}
    </SectionCard>}
    {view.next_slot && <SectionCard title={`${cs ? 'Nejbližší slot' : 'Next slot'} ${view.next_slot.number}${profile.campaign || profile.entryPortfolio ? '' : ' · ' + phase(view.next_slot.number)}`}>
      {Boolean(view.next_slot.conflicts?.length) && <ul aria-label={cs ? 'Konflikty slotu' : 'Slot conflicts'}>
        {view.next_slot.conflicts?.map(conflict => <li key={conflict.player_id}>
          {who(conflict.player_id)}: {conflict.match_ids.join(', ')}
        </li>)}
      </ul>}
      {Boolean(view.next_slot.blockers?.length) && <ul aria-label={cs ? 'Překážky tohoto slotu' : 'This slot is blocked by'}>
        {view.next_slot.blockers?.map(reason => <li key={reason}>{reason}</li>)}
      </ul>}
      <ul>{view.next_slot.matches.map(match => <li key={match.match_id}>
        {(profile.campaign || profile.entryPortfolio) && ((profile.entryPortfolio
          ?? profile.campaign?.flatMap(window => window.editions))?.find(edition => edition.edition_id === match.edition_id)?.label
          ?? match.edition_id) + ': '}
        {match.player_a_id ? who(match.player_a_id) : '—'} : {match.player_b_id ? who(match.player_b_id) : '—'}
      </li>)}</ul>
    </SectionCard>}
    {!evidence && readDeferredSeasons(view).some(season => season.editions.some(row => row.edition_id === profile.edition_id))
      && <p role="note">{cs ? 'Vybraný turnaj je dokončený. Jeho zápasy otevřete níže v části Dokončené turnaje.'
        : 'The selected tournament is finished. Open its matches below under Finished tournaments.'}</p>}
    {evidence && !view.groups?.[profile.edition_id] && <GroupTieDecisions decisions={evidence.group_tie_decisions}
      edition={profile.label} names={names} cs={cs}/>}
    {evidence?.matches.length > 0 && <SectionCard title={cs ? 'Odehrané zápasy' : 'Played matches'}>
      <ManagedPlayedMatches title={edition?.edition.name ?? profile.edition_id}
        matches={evidence.matches} who={who} cs={cs}/>
    </SectionCard>}
    {evidence?.results.length > 0 && <SectionCard title={cs ? 'Body za turnaj' : 'Tournament points'}>
      <ul>{evidence.results.map(result => <li key={result.player_id}>
        {who(result.player_id)}: {resultPoints(result)} ({cs ? 'kvalifikace' : 'qualifying'} {result.qualification_points},
        {' '}{cs ? 'hlavní los' : 'main'} {result.main_points})
      </li>)}</ul>
    </SectionCard>}
    {ranking && <SectionCard title={view.saved ? (cs ? 'Uložený žebříček' : 'Saved ranking') : (cs ? 'Žebříček v pracovní verzi' : 'Working Draft ranking')}>
      <p>S{ranking.week.season_index + 1} · W{ranking.week.week} · Best {ranking.policy.best_n}</p>
      <table>
        <thead><tr><th scope="col">#</th><th scope="col">{cs ? 'Hráč' : 'Player'}</th><th scope="col">{cs ? 'Body' : 'Points'}</th></tr></thead>
        <tbody>{ranking.rows.map(row => <tr key={row.player_id}>
          <td>{row.rank}</td><td>{who(row.player_id)}</td><td>{row.points}</td>
        </tr>)}</tbody>
      </table>
    </SectionCard>}
    <SectionCard title={cs ? 'Uložené dokončené sezóny' : 'Saved completed seasons'}>
      {view.saved_completed_seasons.length ? <ul>{view.saved_completed_seasons.map(season => <li key={season}>S{season + 1}</li>)}</ul>
        : <p>{cs ? 'Žádná dokončená sezóna není uložená.' : 'No completed seasons are saved.'}</p>}
    </SectionCard>
  </>
}

export function ManagedTourCareer({run, branch, profile: catalogueProfile, w52Profile, chronologicalProfile, portable, openingStatus, directory, onBranchesChanged}: {
  run: string; branch: string; profile: TourProfile; openingStatus?: boolean; directory?: ManagedBranchDirectory
  w52Profile?: TourProfile
  chronologicalProfile?: TourProfile
  portable?: {primaryBranchId:string; capability:PortableArchivesCapability}
  onBranchesChanged?: (directory: ManagedBranchDirectory) => void
}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [current, setCurrent] = useState<ManagedTour>()
  const [opening, setOpening] = useState<ManagedTourOpening>()
  const [review, setReview] = useState<TourPreview>()
  const [withdrawalReview, setWithdrawalReview] = useState<WithdrawalReview>()
  const [restoreReview, setRestoreReview] = useState<ManagedRestoreReview>()
  const [notice, setNotice] = useState<string>()
  const [fork, setFork] = useState<{source:ManagedSavedRow; selected:ManagedSavedSelection; name:string}>()
  const [forkReview, setForkReview] = useState<ManagedForkReview>()
  const [forkCreated, setForkCreated] = useState<VerifiedBranch>()
  const [offersOpen, setOffersOpen] = useState(false)
  const [pickedEdition, setPickedEdition] = useState<string>()
  const [pickedPlayers, setPickedPlayers] = useState<string[]>([])
  const view = current?.view
  const state = view?.state
  const imported = catalogueProfile.id === IMPORTED_NATIVE_PROFILE_ID
  const provenance = imported || isW52Season(catalogueProfile.id) ? current?.importedW52 : undefined
  const binding = typeof provenance === 'object' ? provenance.status : provenance
  const requiredId = typeof provenance === 'object' ? provenance.profileId : atpSeasonId
  const reviewed = typeof provenance === 'object' ? chronologicalProfile : w52Profile
  const unreviewed = binding === 'unreviewed_generation'
  const fallback = unreviewed ? importedProfileFor(IMPORTED_NATIVE_PROFILE_ID) : undefined
  const template = imported && binding === 'ready' ? current?.templateProfile : undefined
  const profile = template ?? (fallback?.kind === 'tour' ? fallback
    : imported && binding === 'ready' && !current?.templateProfile && reviewed?.id === requiredId ? reviewed : catalogueProfile)
  const unresolved = binding === 'saved_ancestry_required' || (binding === 'ready' && !template && profile.id !== requiredId)
  const requireHistory = isW52Season(profile.id) || Boolean(binding)
  const forkOpen = Boolean(fork)
  const duplicateForkName = Boolean(fork && directory?.branches.some(row => row.display_name === fork.name.trim()))
  const mayReviewFork = Boolean(directory && fork && fork.name.trim() && !duplicateForkName)
  function refresh() {
    setOffersOpen(false)
    void operation.run(async signal => {
      if (openingStatus && !current) {
        try {
          const status = await inspectManagedTourOpening(run, branch, signal)
          if (!signal.aborted) setOpening(status)
        } catch { /* Optional display; the full response remains authoritative. */ }
      }
      return inspectManagedTour(run, branch, signal)
    }, next => {
      setOpening(undefined); setCurrent(next); setReview(undefined); setRestoreReview(undefined); setNotice(undefined); setFork(undefined); setForkReview(undefined); setPickedPlayers([])
    }, () => {setOpening(undefined); setCurrent(undefined); setReview(undefined); setRestoreReview(undefined); setNotice(undefined); setFork(undefined); setForkReview(undefined); setPickedPlayers([])})
  }
  useEffect(refresh, [run, branch, catalogueProfile.id, openingStatus])

  const windows = profile.campaign ?? []
  const campaignMembers = windows.flatMap(window => window.editions)
  const member = campaignMembers.find(item => item.edition_id === pickedEdition) ?? campaignMembers[0]
  const window = windows.find(row => row.editions.some(item => item.edition_id === member?.edition_id))
  const portfolioMembers = profile.entryPortfolio ?? []
  const portfolioIds = new Set(portfolioMembers.map(edition => edition.edition_id))
  const portfolioMember = portfolioMembers.find(edition => edition.edition_id === (offersOpen ? openingSite : pickedEdition))
    ?? followedEdition(view, portfolioMembers)
  const target = member ? {...profile,...member,label:profile.label} : portfolioMember
    ? {...profile,edition_id:portfolioMember.edition_id} : profile
  const finished = useSelectedClosedEdition(current, target.edition_id)
  const otherReview = operation.busy || Boolean(review) || Boolean(restoreReview) || forkOpen
  const operationLocked = otherReview || offersOpen
  const edition = state?.editions.find(item => item.edition.edition_id === target.edition_id)
  const active = new Set(view?.players.filter(player => player.status === 'active').map(player => player.player_id))
  const names = new Map(view?.players.map(player => [player.player_id, player.name]))
  const reserved = new Set(state?.editions.filter(item => item.edition.edition_id !== target.edition_id
    && window?.editions.some(other => other.edition_id === item.edition.edition_id))
        .flatMap(item => [
      ...(item.canonical_binding?.draw_input.direct_main_player_ids ?? []),
      ...(item.canonical_binding?.draw_input.qualification_player_ids ?? []),
    ]))
  const candidates = (state && state.rankings[state.rankings.length - 1])?.rows
    .filter(row => active.has(row.player_id) && !reserved.has(row.player_id)).map(row => row.player_id) ?? []
  const entrants = member ? pickedPlayers.filter(id => candidates.includes(id)) : candidates.slice(0, target.entry_count)
  const editionSeen = Boolean(edition || view?.edition_evidence[target.edition_id]
    || (view && readDeferredSeasons(view).some(season => season.editions.some(row => row.edition_id === target.edition_id))))
  const promotion = inspectManagedDraftPromotionStatus(view)
  const atPairReview = state?.week.week === window?.review_week && state?.week.season_index === window?.season_index
  const admissionAllowed = member ? atPairReview && !editionSeen
    : promotion?.edition_id === target.edition_id ? promotion.state === 'ready_for_entry' : !editionSeen
  const mayAdopt = Boolean(!profile.auto_entry && target.entry_count > 0 && view?.saved && admissionAllowed && entrants.length === target.entry_count
    && new Set(entrants).size === entrants.length)
  // A joint slot may already list the first adopted court while the second
  // Draw or its Entry decisions still await confirmation and Save.
  const awaitingEntry = template ? !view?.saved || current?.pendingPortfolioEntry
    : current?.pendingPortfolioEntry?.data.stage.startsWith('finals-')
  const mayPlay = Boolean(view?.next_slot?.remaining && !awaitingEntry && !view.next_slot.blockers?.length && !view.next_slot.conflicts?.length
    && (!template || isATPTemplateSlot(view,current?.templateFinals ?? []))
    && view.next_slot.matches.every(match => portfolioMember ? portfolioIds.has(match.edition_id) : member
      ? campaignMembers.some(candidate => candidate.edition_id === match.edition_id)
      : match.edition_id === target.edition_id))
  const finishedUnconfirmed = Boolean(edition?.tournament_fingerprint && !edition.result_confirmed)
  // The domain requires both the played checkpoint and the Tour authority
  // to be Saved before independent result confirmation.
  const mayConfirm = Boolean(view?.saved && finishedUnconfirmed)
  const mayAdvance = Boolean(view?.saved && state && !(template && awaitingEntry) && state.week.week < state.week.calendar.weeks_per_year
    && !view.transition_blockers.length && !view.next_slot?.remaining)
  const atSeasonEnd = Boolean(state && state.week.week === state.week.calendar.weeks_per_year)
  const mayChangeSeason = Boolean(view?.saved && state && atSeasonEnd && !(template && awaitingEntry)
    && state.week.season_index + 1 < state.week.calendar.season_count
    && !view.season_transition_blockers.length && !view.next_slot?.remaining)
  const pendingEntry = profile.auto_entry && current?.pendingAutoEntry?.edition_id === target.edition_id
    ? current.pendingAutoEntry : undefined
  const withdrawalOptions = pendingEntry?.stage === 'draw'
    && current?.withdrawalOptions?.editionId === target.edition_id ? current.withdrawalOptions : undefined
  const automaticResult = profile.auto_entry && current?.autoEntryOutcome?.edition_id === target.edition_id
    ? current.autoEntryOutcome : undefined
  const portfolio = current?.pendingPortfolioEntry
  const pendingPortfolio = portfolioMember && portfolio && (portfolio.data.stage !== 'adopt-draw' || template)
    && (portfolio.data.edition_id === null
    || portfolioIds.has(portfolio.data.edition_id)) ? portfolio : undefined
  const mayResolveEntry = Boolean(view?.saved && (pendingEntry || pendingPortfolio))
  const portfolioRead = current?.portfolioRead
  const visiblePortfolio = portfolioRead?.editions.filter(row => portfolioIds.has(row.edition_id)) ?? []
  const entryCounts = visiblePortfolio.map(row => <p key={row.edition_id}>{portfolioMembers.find(edition => edition.edition_id === row.edition_id)?.label}
    {' · '}{cs ? 'Přihlášky do hlavního losu' : 'Main applications'}: {row.main}.
    {' '}{cs ? 'Do kvalifikace' : 'Qualification applications'}: {row.qualification}.
    {row.outcome === 'insufficient_applications' && (' ' + (cs ? 'Příliš málo přihlášek; bez losu.'
      : 'Too few applications; no draw.'))}
  </p>)
  const pendingPortfolioName = portfolioMembers.find(edition => edition.edition_id === pendingPortfolio?.data.edition_id)?.label
  const actionAvailable: Record<ManagedAction, boolean> = {'resolve-live-entry': mayResolveEntry, transition: mayAdvance, 'season-transition': mayChangeSeason,
    'create-edition': mayAdopt, 'next-slot': mayPlay, 'confirm-result': mayConfirm}

  function prepare(action: ManagedAction) {
    if (!current || !view || review || restoreReview || forkOpen || !view.checkpoint_fingerprint || !actionAvailable[action]) return
    const automatic = action === 'resolve-live-entry' ? pendingEntry : undefined
    const portfolioAction = action === 'resolve-live-entry' ? pendingPortfolio : undefined
    if (action === 'resolve-live-entry' && !automatic && !portfolioAction) return
    const command: TourCommand = {
      action, command_id:(automatic ?? portfolioAction)?.command_id ?? newCommandId(), seed:231, operator_label:'Admin',
      audit_reason:isFaxReference(profile) ? 'Explicitly reviewed managed FAX reference Tour operation'
        : 'Explicitly reviewed managed synthetic Gen II Tour operation',
      expected_saved_head:view.saved_head_revision_id, expected_checkpoint_fingerprint:view.checkpoint_fingerprint,
      expected_tour_fingerprint:view.tour_fingerprint, edition_id:action === 'confirm-result' ? target.edition_id : null,
      data:action === 'create-edition' ? {
        schema_version:target.adoption_schema, edition_id:target.edition_id, player_ids:entrants,
      } : portfolioAction ? portfolioAction.data : automatic ? {
        schema_version:target.adoption_schema, edition_id:automatic.edition_id, stage:automatic.stage,
      } : {},
    }
    void operation.run(signal => previewManagedTour(current, command, signal), setReview)
  }

  function prepareWithdrawal(ids: string[], reason: WithdrawalReason) {
    if (!current || !view?.saved || !view.checkpoint_fingerprint || operationLocked || !withdrawalOptions) return
    const command: TourCommand = {
      action:'resolve-live-entry', command_id:withdrawalOptions.commandId, seed:231, operator_label:'Admin',
      audit_reason:'Explicitly reviewed staged withdrawal before the native Draw',
      expected_saved_head:view.saved_head_revision_id, expected_checkpoint_fingerprint:view.checkpoint_fingerprint,
      expected_tour_fingerprint:view.tour_fingerprint, edition_id:null,
      data:{schema_version:target.adoption_schema,edition_id:withdrawalOptions.editionId,stage:withdrawalStage,
        withdrawals:ids.map(player_id => ({player_id,reason_category:reason}))},
    }
    void operation.run(async signal => {
      const proposed = await previewManagedTour(current,command,signal)
      return {proposed,withdrawal:validateWithdrawalReview(proposed,withdrawalOptions,ids,reason)}
    }, ({proposed,withdrawal}) => {setReview(proposed); setWithdrawalReview(withdrawal)})
  }

  function prepareGroupTie({editionId, tie}: GroupTie, order: string[], reason: string) {
    if (!current || !view?.saved || !view.checkpoint_fingerprint || operationLocked || unresolved) return
    const command: TourCommand = {
      action:'resolve-group-tie', command_id:newCommandId(), seed:231, operator_label:'Admin', audit_reason:reason,
      expected_saved_head:view.saved_head_revision_id, expected_checkpoint_fingerprint:view.checkpoint_fingerprint,
      expected_tour_fingerprint:view.tour_fingerprint, edition_id:editionId,
      data:{case:tie, ordered_player_ids:order},
    }
    void operation.run(signal => previewManagedTour(current, command, signal), setReview)
  }

  function confirm() {
    if (!current || !review || restoreReview || forkOpen
      || (review.command.data.stage === withdrawalStage && !withdrawalReview)) return
    void operation.run(signal => executeManagedTour(current, review, signal), next => {
      setCurrent(next); setReview(undefined); setWithdrawalReview(undefined); setPickedPlayers([])
      if (review.command.action === 'confirm-result' && portfolioMember) setPickedEdition(undefined)
      setNotice(cs ? 'Příkaz proveden v pracovní verzi.' : 'Command executed in the Working Draft.')
    }, () => {
      setCurrent(undefined); setReview(undefined)
      setNotice(cs ? 'Před opakováním načtěte skutečný stav.' : 'Reload actual state before any retry.')
    })
  }
  function save() {
    if (!current || !view || view.saved || review || restoreReview || forkOpen) return
    void operation.run(signal => saveManagedTour(current, signal), next => {
      setCurrent(next); setNotice(cs ? 'Turnajová kariéra uložena.' : 'Tournament career saved.')
    }, () => {
      setCurrent(undefined)
      setNotice(cs ? 'Před dalším uložením načtěte skutečný stav.' : 'Reload actual state before saving again.')
    })
  }

  function prepareRestore(source: ManagedSavedRow, selected: ManagedSavedSelection) {
    if (!current || !view?.saved || review || restoreReview || forkOpen) return
    void operation.run(signal => previewManagedRestore(current, source, selected, signal), next => {
      setRestoreReview(next); setNotice(undefined)
    })
  }
  function confirmRestore() {
    if (!current || !restoreReview || review || forkOpen) return
    void operation.run(signal => restoreManagedTour(current, restoreReview, signal), next => {
      setCurrent(next); setRestoreReview(undefined); setPickedPlayers([])
      setNotice(cs ? 'Obnova vytvořila novou uloženou revizi. Předchozí historie zůstala zachována.'
        : 'Restore created a new Saved revision. The previous history is preserved.')
    }, () => {
      setCurrent(undefined); setRestoreReview(undefined)
      setNotice(cs ? 'Před dalším pokusem načtěte skutečný stav.' : 'Reload actual state before any retry.')
    })
  }

  function prepareFork(source: ManagedSavedRow, selected: ManagedSavedSelection) {
    if (!current || !view?.saved || !directory || review || restoreReview || forkOpen) return
    setFork({source,selected,name:proposeManagedBranchName(directory)})
    setForkCreated(undefined)
    setNotice(undefined)
    operation.clearError()
  }

  function reviewFork() {
    if (!current || !directory || !fork || !mayReviewFork || forkReview || review || restoreReview) return
    void operation.run(signal => previewManagedFork(current,fork.source,fork.selected,directory,
      fork.name.trim(),newCommandId(),signal),setForkReview)
  }

  function confirmFork() {
    if (!current || !directory || !forkReview || review || restoreReview) return
    void operation.run(signal => executeManagedFork(current,forkReview,directory.primary_branch_id,signal), confirmed => {
      setCurrent(confirmed.source)
      onBranchesChanged?.(confirmed.directory)
      setForkCreated(confirmed.created); setFork(undefined); setForkReview(undefined)
      setNotice(cs ? 'Nová větev je uložená. Zdrojová větev se nezměnila.'
        : 'The new Branch was saved. The source Branch did not change.')
    }, () => {
      setCurrent(undefined); setFork(undefined); setForkReview(undefined)
      setNotice(cs ? 'Výsledek vytvoření není potvrzen. Než příkaz zopakujete, načtěte seznam větví i aktuální stav.'
        : 'Fork is unconfirmed. Reload the Branch list and actual state before starting another Fork.')
    })
  }

  const lang = cs ? 0 : 1
  const label = (action: ManagedAction) => action !== 'resolve-live-entry' ? actionLabels[action][lang]
    : pendingPortfolio ? portfolioLabels[pendingPortfolio.data.stage][lang]
      + (pendingPortfolioName ? ': ' + pendingPortfolioName : pendingPortfolio.data.stage === 'decide'
        ? ' · ' + pendingPortfolio.data.ordinal : '')
      : pendingEntry ? stageLabels[pendingEntry.stage][lang] : actionLabels[action][lang]
  return <>
    {portable && binding !== 'saved_ancestry_required' && <ManagedPortableExport
      runId={run} currentBranchId={branch} primaryBranchId={portable.primaryBranchId}
      branches={directory?.branches ?? []} isManual={false} cs={cs}
      capability={requireHistory || (imported && !current)
        ? {...portable.capability, compact_snapshot:false} : portable.capability} />}
    <p>{profile.label} · Run <code>{run}</code> · Branch <code>{branch}</code></p>
    {template && <p role="note">{cs
      ? 'Syntetický test šablon ATP. Historická pravidla ani edice se tím neschvalují.'
      : 'Synthetic ATP template test. This grants no historical rule or edition approval.'}</p>}
    {binding && <p><Link to={managedViewerEntryPage(run)}>
      {cs ? 'Otevřít uloženou kariéru ve Vieweru' : 'Open Saved career in Viewer'}
    </Link></p>}
    {binding === 'saved_ancestry_required' ? <p role="alert">{cs
      ? 'Tento kompaktní snapshot nemá původní historii pro rozpis W52. K pokračování použijte úplný nebo vlastní archiv původní kariéry.'
      : 'This Compact snapshot lacks the Saved history required to schedule W52. Continue from a Full or Custom archive of the original career.'}</p>
      : unreviewed ? <p role="alert">{cs
        ? 'Výchozí soubor hráčů se liší od ověřeného profilu ATP W52. K dispozici jsou běžné nástroje importované kariéry.'
        : 'The initial player pool differs from the reviewed ATP W52 profile. Standard imported career controls are available.'}</p>
      : unresolved ? <p role="alert">{cs
        ? 'Profil ATP W52 se nepodařilo ověřit. Před pokračováním stránku znovu načtěte.'
        : 'The ATP W52 profile could not be verified. Reload the page before continuing.'}</p>
      : requireHistory && portable && <p role="note">{cs
        ? 'Rozpis ATP W52 vyžaduje původní historii. Přeneste jej úplným nebo vlastním archivem.'
        : 'ATP W52 scheduling requires the original Saved history. Transfer it in a Full or Custom archive.'}</p>}
    <button type="button" disabled={operation.busy || offersOpen} onClick={refresh}>{cs ? 'Načíst stav turnaje' : 'Reload tournament state'}</button>
    {operation.busy && <p role="status">{cs ? 'Probíhá požadavek…' : 'Request in progress…'}</p>}
    {!view && opening && <SectionCard title={`S${opening.seasonIndex + 1} · W${opening.week}`}>
      <p>{cs ? 'Uložená revize' : 'Saved revision'} <code>{opening.savedRevisionId}</code>
        {opening.pendingDraftEntries > 0 && (cs
          ? ` · Rozpracované příkazy: ${opening.pendingDraftEntries}`
          : ` · Working Draft entries: ${opening.pendingDraftEntries}`)}</p>
      <p role="status">{cs ? 'Ověřuji historii a dostupné akce…' : 'Verifying history and available actions…'}</p>
    </SectionCard>}
    {operation.error && <p role="alert">{operation.error}</p>}
    {notice && <p role="status">{notice}</p>}
    {current?.draftRecovery?.status === 'verified_working_draft' && <p role="status">{cs
      ? 'Po restartu se obnovila pracovní verze. Než ji uložíte, zkontrolujte její stav.'
      : 'The Working Draft was recovered on restart. Review its state before saving.'}</p>}
    {current?.draftRecovery?.status === 'journal_requires_review' && <p role="alert">{cs
      ? 'Pracovní verzi při restartu nešlo ověřit. Pokračování nejdřív prověřte.'
      : 'The Working Draft could not be verified on restart. Investigate before continuing.'}</p>}
    {forkCreated && <p><Link to={managedBranchPage(run,forkCreated.branch_id)}>
      {cs ? 'Otevřít novou větev' : 'Open newly created Branch'}
    </Link></p>}
    {view && state && <>
      <SectionCard title={`S${state.week.season_index + 1} · W${state.week.week} · ${view.saved ? 'Saved' : 'Working Draft'}`}>
        <p>{cs ? 'Uložená revize' : 'Saved revision'} <code>{view.saved_head_revision_id}</code></p>
        {member && <fieldset disabled={operationLocked}>
          <legend>{cs ? 'Ověřené turnaje v kampani' : 'Reviewed campaign Editions'}</legend>
          <label>{cs ? 'Vybraný turnaj' : 'Selected Edition'}
            <select value={target.edition_id} onChange={event => {
              setPickedEdition(event.target.value); setPickedPlayers([])
            }}>
              {windows.map(window => <optgroup key={window.editions[0].edition_id}
                label={`S${window.season_index + 1} W${window.review_week} · ${window.template}`}>
                {window.editions.map(edition => <option value={edition.edition_id} key={edition.edition_id}>
                  {edition.label} · Q W{edition.qualification_week} · Main W{edition.main_week}
                </option>)}
              </optgroup>)}
            </select>
          </label>
          {atPairReview && view.saved && !editionSeen && <>
            <p>{cs ? 'Ručně vyberte hráče z uloženého žebříčku. Již přihlášení do druhého turnaje se nenabízejí.'
              : 'Select players manually from the Saved ranking. Players already booked by the paired Edition are excluded.'}</p>
            <p role="status">{entrants.length} / {target.entry_count}</p>
            <ul>{candidates.map(id => <li key={id}><label>
              <input type="checkbox" checked={entrants.includes(id)} disabled={!entrants.includes(id) && entrants.length >= target.entry_count}
                onChange={event => setPickedPlayers(event.target.checked ? [...entrants,id] : entrants.filter(item => item !== id))} />
              {names.get(id) ?? id}
            </label></li>)}</ul>
          </>}
        </fieldset>}
        {portfolioMember && <fieldset disabled={operationLocked}>
          <legend>{cs ? 'Ověřené automatické turnaje' : 'Reviewed automatic Editions'}</legend>
          <label>{cs ? 'Vybraný turnaj' : 'Selected Edition'}
            <select value={target.edition_id} onChange={event => setPickedEdition(event.target.value)}>
              {portfolioMembers.map(edition => <option value={edition.edition_id} key={edition.edition_id}>
                {edition.label}
              </option>)}
            </select>
          </label>
          {visiblePortfolio.length <= MANY_ENTRY_LISTS ? entryCounts : <details>
            <summary>{cs ? 'Přihlášky na aktuální a příští turnaje' : 'Entries of current and coming tournaments'} ({visiblePortfolio.length})</summary>
            {entryCounts}
          </details>}
        </fieldset>}
        {portfolioMember && portfolioRead?.past !== undefined && <ManagedPastEntries key={view.saved_head_revision_id}
          view={view} count={portfolioRead.past} locked={operationLocked}/>}
        {template && current && offerWindow(current) && <ManagedATPLuckyLosers key={current.snapshot}
          current={current} cs={cs} names={names} locked={otherReview} operation={operation} setOpen={setOffersOpen}
          onDraft={draft=>{
            setOffersOpen(false); setCurrent(draft); setPickedEdition(openingSite)
            setNotice(cs?'Místa Lucky Losers jsou v pracovní verzi.':'Lucky Loser places are in the Working Draft.')
          }}
          onUncertain={()=>{
            setOffersOpen(false); setCurrent(undefined)
            setNotice(cs?'Před opakováním načtěte skutečný stav.':'Reload actual state before any retry.')
          }}/>}
        {template && current?.templateReplacements?.length ? <details open>
          <summary>{view.saved ? cs?'Uložené změny losu':'Saved draw replacements'
            : cs?'Změny losu v pracovní verzi':'Draft draw replacements'} · Lucky Losers</summary>
          <p>{cs?'Náhradník nastupuje na původní pozici bez nasazení.':'The replacement takes the original position without a seed.'}</p>
          <table>
            <caption>{cs?'Změny v hlavní soutěži':'Main draw changes'}</caption>
            <thead><tr>
              <th scope="col">{cs?'Turnaj':'Edition'}</th><th scope="col">{cs?'Pozice':'Position'}</th>
              <th scope="col">{cs?'Odhlášený hráč':'Withdrawn player'}</th>
              <th scope="col">Lucky Loser</th><th scope="col">{cs?'Sekce kvalifikace':'Q section'}</th>
            </tr></thead>
            <tbody>{current.templateReplacements.map(row=><tr key={row.editionId+'-'+row.slot}>
              <td>{portfolioMembers.find(e=>e.edition_id===row.editionId)?.label ?? row.editionId}</td>
              <th scope="row">{row.slot}</th>
              <td>{names.get(row.withdrawn) ?? row.withdrawn}
                {row.qualifier && ' · '+row.qualifier}
                {row.previousSeed && (cs?' · původní nasazení ':' · original seed ')+row.previousSeed}</td>
              <td>{row.label} · {names.get(row.replacement) ?? row.replacement}</td>
              <td>{row.section}</td>
            </tr>)}</tbody>
          </table>
        </details>:null}
        {template && current?.templateFinals?.map(field=><details key={field.editionId}
          open={!field.drawn || target.edition_id===field.editionId}>
          <summary>{cs?'Uložená nominace Finals':'Saved Finals field'} · S{field.season+1} W{field.week}</summary>
          <table>
            <caption>{cs?'Nasazení a způsob postupu při uzávěrce':'Seeding and qualification at the cutoff'}</caption>
            <thead><tr>
              <th scope="col">{cs?'Nasazení':'Seed'}</th><th scope="col">{cs?'Hráč':'Player'}</th>
              <th scope="col">{cs?'Pořadí Race':'Race rank'}</th><th scope="col">{cs?'Body Race':'Race points'}</th>
              <th scope="col">{cs?'Postup':'Qualification'}</th>
            </tr></thead>
            <tbody>{field.seats.map(s=><tr key={s.playerId}>
              <td>{s.seed}</td><th scope="row">{names.get(s.playerId) ?? s.playerId}</th>
              <td>{s.rank}</td><td>{s.points}</td>
              <td>{s.direct ? <>{cs?'Vítěz turnaje':'Event winner'} · {portfolioMembers.find(
                item=>item.edition_id===s.direct)?.label ?? s.direct}</> : 'Race'}</td>
            </tr>)}</tbody>
          </table>
          {field.passedOver.length>0 && <p>
            {cs?'Kvůli ukončení kariéry vynecháni při uzávěrce':'Retired players passed over at the cutoff'}
            {' · '}{field.passedOver.map(p=>'#'+p.rank+' '+(names.get(p.playerId) ?? p.playerId)).join(', ')}
          </p>}
        </details>)}
        {mayAdopt && <p>{cs ? 'Hráči z uloženého žebříčku' : 'Players from the Saved ranking'}: {entrants.map(id => names.get(id) ?? id).join(', ')}</p>}
        {view.transition_blockers.length > 0 && <details>
          <summary>{cs ? 'Co brání posunu týdne' : 'Week advance blockers'}</summary>
          <ul>{view.transition_blockers.map(reason => {
            const prefix = 'configured_pair_saved_approval_required:'
            const affected = profile.campaign && reason.startsWith(prefix)
              ? reason.slice(prefix.length).split(',').map(id => campaignMembers.find(member => member.edition_id === id)?.label ?? id)
              : null
            return <li key={reason}>{affected ? (cs ? 'Nejprve uložte přihlášky a los: ' : 'Save these Edition approvals first: ')
              + affected.join(', ') : reason}</li>
          })}</ul>
        </details>}
        {finishedUnconfirmed && !view.saved && <p role="status">{cs
          ? 'Před potvrzením výsledku uložte odehrané zápasy.'
          : 'Save the played matches before confirming the result.'}</p>}
        {atSeasonEnd && view.season_transition_blockers.length > 0 && <details>
          <summary>{cs ? 'Co brání přechodu sezóny' : 'Season transition blockers'}</summary>
          <ul>{view.season_transition_blockers.map(reason => <li key={reason}>{reason}</li>)}</ul>
        </details>}
        {profile.auto_entry && <p>{cs
          ? 'Přihlášky rozhoduje engine; Admin kontroluje akci, hráče nevybírá.'
          : 'The engine decides applications; Admin reviews the action without selecting players.'}</p>}
        {withdrawalOptions && <ManagedPreDrawWithdrawal key={view.saved_head_revision_id}
          options={withdrawalOptions} names={names} cs={cs} locked={operationLocked} onReview={prepareWithdrawal}/>}
        {groupTies(view).map(item => <ManagedGroupTie key={view.saved_head_revision_id + item.editionId + item.tie.group_index}
          item={item} names={names} cs={cs} locked={operationLocked || unresolved} saved={view.saved} onReview={prepareGroupTie}/>)}
        {Object.entries(view.groups ?? {}).map(([id, progress]) => <GroupTieDecisions key={id} edition={editionName(view, id)}
          decisions={progress.standings?.admin_tie_resolutions} names={names} cs={cs}/>)}
        {automaticResult?.outcome === 'insufficient_applications' && <p role="status">{cs
          ? 'Přihlásilo se příliš málo způsobilých hráčů. Los nevznikl; engine žádné přihlášky nedoplnil.'
          : 'Too few eligible players applied. No draw was made and the engine did not add applicants.'}</p>}
        {(Object.keys(actionLabels) as ManagedAction[])
          .filter(action => (action !== 'season-transition' || atSeasonEnd)
            && (action !== 'resolve-live-entry' || Boolean(profile.auto_entry))
            && (action !== 'create-edition' || (!profile.auto_entry && target.entry_count > 0)))
          .map(action => <button key={action} type="button"
          disabled={operationLocked || unresolved || !actionAvailable[action]} onClick={() => prepare(action)}>
          {cs ? 'Zkontrolovat' : 'Review'}: {label(action)}
        </button>)}
        <button type="button" disabled={view.saved || operationLocked || unresolved} onClick={save}>
          {cs ? 'Uložit turnajovou kariéru' : 'Save tournament career'}
        </button>
      </SectionCard>
      {review && <SectionCard title={cs ? 'Kontrola turnajového příkazu' : 'Tournament command review'}>
        {review.command.data.stage === withdrawalStage && withdrawalReview
          ? <ManagedPreDrawWithdrawalReview review={withdrawalReview} names={names} cs={cs}/>
          : review.command.action === 'resolve-group-tie' ? <ManagedGroupTieReview review={review} names={names} cs={cs}/>
          : <p>{label(review.command.action as ManagedAction)}</p>}
        {review.impact.target_week && <p>S{review.impact.target_week.season_index + 1} · W{review.impact.target_week.week}</p>}
        {review.impact.slot && <p>Slot {review.impact.slot} · {review.impact.selected_match_ids?.length ?? 0} {cs ? 'zápasů' : 'matches'}</p>}
        {review.command.action === 'create-edition' && <ul>{entrants.map(id => <li key={id}>{names.get(id) ?? id}</li>)}</ul>}
        <button type="button" disabled={operation.busy} onClick={confirm}>{cs ? 'Provést turnajový příkaz' : 'Execute tournament command'}</button>{' '}
        <button type="button" disabled={operation.busy} onClick={() => {setReview(undefined);setWithdrawalReview(undefined)}}>{cs ? 'Zrušit kontrolu příkazu' : 'Cancel command review'}</button>
      </SectionCard>}
      {!!current?.commitmentAttention?.length && <SectionCard title={cs ? 'Uložená upozornění k přihláškám' : 'Saved Entry warnings'}>
        <p>{cs ? 'Možná kolize není zákaz startu. Systém nevybral přednostní turnaj ani neudělil postih.'
          : 'A potential conflict does not block entry. No tournament was prioritized and no sanction was applied.'}</p>
        <ul>{current.commitmentAttention.map(item => <li key={JSON.stringify([item.editions,item.player_id,item.timing])}>
          {names.get(item.player_id) ?? item.player_id} · {item.editions.map(id =>
            portfolioMembers.find(edition => edition.edition_id === id)?.label ?? id).join(' / ')} · {item.reason === 'travel_unresolved'
            ? (cs ? 'přesun neověřen' : 'travel feasibility unverified')
            : (cs ? 'možný časový překryv' : 'potential scheduling overlap')} · {item.timing === 'main_close'
            ? (cs ? 'hlavní uzávěrka' : 'Main cutoff') : (cs ? 'konečné potvrzení účasti' : 'Final Commitment')}
        </li>)}</ul>
      </SectionCard>}
      <TourInspection view={view} profile={target} finished={finished} cs={cs} names={names} />
      <ManagedClosedSeasons key={current.snapshot} current={current} names={names} cs={cs} />
      {restoreReview && <SectionCard title={cs ? 'Kontrola obnovy' : 'Restore review'}>
        <p>{cs ? 'Větev' : 'Branch'} <code>{branch}</code></p>
        <p>{cs ? 'Současná uložená revize' : 'Current Saved revision'} <code>{restoreReview.proof.expected_head_revision_id}</code>
          {' · '}S{state.week.season_index + 1} · W{state.week.week}</p>
        <p>{cs ? 'Cílová uložená revize' : 'Target Saved revision'} <code>{restoreReview.target.revision_id}</code>
          {' · '}S{restoreReview.target.season_index + 1} · W{restoreReview.target.week}</p>
        <p>{cs ? 'Potvrzení změní aktuální stav této větve. Vznikne nová uložená revize a dosavadní uložený stav zůstane dostupný v historii.'
          : 'Confirmation changes this Branch’s current state. It creates a new Saved revision and keeps the previous Saved state available in history.'}</p>
        <button type="button" className="button-danger" disabled={operation.busy} onClick={confirmRestore}>
          {cs ? 'Potvrdit obnovu této větve' : 'Confirm Restore of this Branch'}</button>{' '}
        <button type="button" disabled={operation.busy} onClick={() => setRestoreReview(undefined)}>
          {cs ? 'Zrušit obnovu' : 'Cancel Restore'}</button>
      </SectionCard>}
      {current && !unresolved && <ManagedEditionDrafts tour={current} locked={operationLocked} onPosition={setCurrent} />}
      {fork && <SectionCard title={cs ? 'Nová větev z uložené revize' : 'Fork from a Saved revision'}>
        <p>{cs ? 'Zdrojová větev' : 'Source Branch'} <code>{branch}</code></p>
        <p>{cs ? 'Vybraná uložená revize' : 'Selected Saved revision'} <code>{fork.selected.row.revision_id}</code>
          {' · '}S{fork.selected.season_index + 1} · W{fork.selected.week}</p>
        <p>{cs ? 'Nová větev vznikne v tomto Runu. Zdrojová větev ani Viewer se nezmění.'
          : 'The new Branch stays in this Run. The source Branch and Viewer stay unchanged.'}</p>
        {forkReview ? <>
          <p>{cs ? 'Nová větev' : 'New Branch'}: {forkReview.command.display_name}</p>
          <button type="button" disabled={operation.busy} onClick={confirmFork}>
            {cs ? 'Potvrdit vytvoření větve' : 'Confirm Fork'}</button>{' '}
        </> : <form onSubmit={event => {event.preventDefault(); reviewFork()}}>
          <label>{cs ? 'Název nové větve' : 'New Branch name'}
            <input maxLength={256} required value={fork.name} disabled={operation.busy}
              onChange={event => {setFork({...fork,name:event.target.value}); operation.clearError()}} />
          </label>
          {duplicateForkName && <p>{cs ? 'Větev s tímto názvem už existuje.' : 'A Branch with this name already exists.'}</p>}
          <button type="submit" disabled={operation.busy || !mayReviewFork}>{cs ? 'Zkontrolovat novou větev' : 'Review Fork'}</button>
        </form>}
        <button type="button" disabled={operation.busy} onClick={() => {setFork(undefined); setForkReview(undefined); operation.clearError()}}>
          {cs ? 'Zrušit vytvoření větve' : 'Cancel Fork'}</button>
      </SectionCard>}
      <ManagedSavedHistory key={view.saved_head_revision_id} view={view}
        locked={operationLocked} onReviewRestore={unresolved ? undefined : prepareRestore}
        onPrepareFork={directory && !unresolved ? prepareFork : undefined} />
    </>}
  </>
}
