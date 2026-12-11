import {nativeGroupConfiguration,crossingPreset,pointStages} from './nativeGroupConfiguration'
import {tourDrawSlots} from '../api/calendarTour'
import {useEffect,useRef,useState} from 'react'
import {Link} from 'react-router-dom'
import {useQuery,useQueryClient} from '@tanstack/react-query'
import {SeasonArchivePanel} from '../components/SeasonArchivePanel'
import {inspectCalendarTour,inspectCalendarTourPlayer,previewCalendarTour,previewATPNextGenEdition,executeCalendarTour,saveCalendarTour,replayCalendarContinuation,inspectCalendarTourSeason,inspectCalendarTourRecords,inspectNativeTourProspectIntake,previewCalendarTourNativeBirthSporting} from '../api/client'
import {confirmedSavedTourView,validateTourView,validateTourPreview,validateTourSeasonComparison,validateTourCareerRecords,validateNativeProspectIntake,validateNativeSportingBirthPreflight,type NativeSportingBirthPreflight,type NativeProspectIntakePreflight,type TourCareerRecords,type TourSeasonComparison,type TourView,type TourPreview,type TourCommand,type TourAction,type TourContribution,type TourPlayer} from '../api/calendarTour'
import {newCommandId} from '../admin/branchSimulation'
import {tourWeekOffset,scheduleTourEdition} from '../api/nativeTourCalendar'
import {useLanguage} from '../i18n/LanguageContext'
import {NativeTransitionReadinessPanel} from './NativeTransitionReadinessPanel'
import {ATPSourcedEditionSelector} from './ATPSourcedEditionSelector'
import {getRunCalendarPopulation,previewATPSourcedEdition} from '../api/client'
import {validateCalendarPopulation} from '../api/calendarPopulation'
import {NativeFullSimulationPanel} from '../components/FullSimulationTasksNative'
import {NativeTourOperatorQueue} from '../components/NativeTourOperatorQueue'
import {formatApiError} from '../utils/apiErrors'
import type {RunBranchListResponse} from '../api/types'
import type {TourResult} from '../api/calendarTour'

const atpNextGenEditionId='atp_2025_next_gen_atp_finals'
const actionLabels={approve:['Zkontrolovat schválení','Review approval'],draw:['Zkontrolovat los','Review draw'],play:['Zkontrolovat odehrání','Review play'],'confirm-result':['Zkontrolovat výsledky','Review results']}
const stageLabels:Record<string,string>={champion:'Vítěz',finalist:'Finalista',semifinal:'Semifinále',quarterfinal:'Čtvrtfinále'}
const canonicalStageLabels:Record<string,[string,string]>={
  qualification_winner:['Vítěz kvalifikace','Qualification winner'],
  qualification_final:['Finále kvalifikace','Qualification final'],
  qualification_semifinal:['Semifinále kvalifikace','Qualification semifinal'],
  qualification_round:['Kolo kvalifikace','Qualification round'],
  round_of_16:['Osmifinále','Round of 16'],
  round_of_32:['Kolo 32 hráčů','Round of 32'],
  round_of_64:['Kolo 64 hráčů','Round of 64'],
  round_of_128:['Kolo 128 hráčů','Round of 128'],
}
function tourStageLabel(stage:string,cs:boolean){
  return canonicalStageLabels[stage]?.[cs?0:1]??(cs?stageLabels[stage]??stage:stage)
}
function tourPointLabel({qualification_points,main_points}:Pick<TourResult,'qualification_points'|'main_points'>,cs:boolean){
  const total=qualification_points+main_points
  if(!qualification_points)return String(total)
  return cs
    ?`${total} (kvalifikace ${qualification_points} + hlavní los ${main_points})`
    :`${total} (qualification ${qualification_points} + main draw ${main_points})`
}
const withdrawalReasonLabels:Record<string,[string,string]>={injury:['Zranění','Injury'],illness:['Nemoc','Illness'],personal:['Osobní důvod','Personal'],travel:['Cesta nebo víza','Travel or visa'],no_show:['Nedostavení se','No show'],ineligible:['Nezpůsobilost','Ineligible'],other:['Jiné','Other']}
const pointStatus:Record<string,string>={counted:'Započteno',awaiting_activation:'Čeká na aktivaci',closing_only:'Pouze závěrečná uzávěrka',expired:'Expirováno',excluded_best_n:'Mimo Best N'}
const blockerLabels:Record<string,[string,string]>={season_transition_required:['Je nutný Season Transition.','Season Transition is required.'],season_transition_requires_last_week:['Season Transition lze provést až po posledním týdnu.','Season Transition requires the last week.'],season_transition_horizon_exhausted:['Další sezóna je mimo horizont Runu; nejprve prodlužte horizont.','The next season is beyond the Run horizon; extend it first.'],saved_health_baseline_missing:['Chybí uložený Health stav.','Saved Health state is missing.'],health_healing_or_permanent_effect_authority_unsupported:['Léčení či trvalé následky vyžadují dosud nepodporovanou autoritu.','Healing or permanent effects require an unsupported authority.'],intake_source_requires_native_calendar_materialization:['Prospect intake vyžaduje nativní kalendářovou materializaci.','Prospect intake requires native calendar materialization.'],disciplinary_source_requires_native_activation_authority:['Disciplinární zdroj vyžaduje nativní aktivaci.','Disciplinary source requires native activation.'],sporting_owner_drift:['Sportovní stav se změnil mimo Tour.','Sporting state changed outside Tour.']}

export function CalendarTourPanel({runId,branchId,head}:{runId:string;branchId:string;head:string}) {
  const cs=useLanguage().language==='cs',client=useQueryClient()
  const scope=JSON.stringify([runId,branchId,head]),current=useRef(scope),epoch=useRef(0)
  const inputs=useRef(0)
  if(current.current!==scope){current.current=scope;epoch.current++}
  const [loadedView,setLoadedView]=useState<{scope:string;value:TourView}|null>(null),[error,setError]=useState<string|null>(null)
  const savedHandoff=useRef<{scope:string;value:TourView}|null>(null)
  const view=loadedView?.scope===scope?loadedView.value:null
  const setView=(value:TourView|null)=>setLoadedView(value?{scope,value}:null)
  const [busy,setBusy]=useState(false),[review,setReview]=useState<TourPreview|null>(null)
  const [consent,setConsent]=useState(false),[saveConsent,setSaveConsent]=useState(false)
  const [reason,setReason]=useState(''),[seed,setSeed]=useState('231')
  const [best14Scope,setBest14Scope]=useState<string|null>(null)
  const [name,setName]=useState(''),[editionId,setEditionId]=useState(''),[size,setSize]=useState(8)
  const [season,setSeason]=useState(''),[week,setWeek]=useState(''),[slot,setSlot]=useState('1')
  const [format,setFormat]=useState<'knockout'|'groups'|'groups_knockout'>('knockout')
  const [groupCount,setGroupCount]=useState(2),[groupSize,setGroupSize]=useState(4),[advancing,setAdvancing]=useState(2)
  const [groupBestOf,setGroupBestOf]=useState(3),[knockoutBestOf,setKnockoutBestOf]=useState(5),[winPoints,setWinPoints]=useState('0')
  const [crossings,setCrossings]=useState(crossingPreset(2)),[tieOrder,setTieOrder]=useState('')
  const [withdrawPlayer,setWithdrawPlayer]=useState(''),[withdrawReason,setWithdrawReason]=useState(''),[withdrawNote,setWithdrawNote]=useState('')
  const [points,setPoints]=useState<Record<string,string>>({champion:'100',finalist:'60',semifinal:'30',quarterfinal:'15'})
  const [selected,setSelected]=useState<string[]>([]),[contributions,setContributions]=useState<TourContribution[]|null>(null)
  const [selectedSlotMatch,setSelectedSlotMatch]=useState('')
  const [notice,setNotice]=useState<string|null>(null)
  const [player,setPlayer]=useState(''),[playerDetail,setPlayerDetail]=useState<TourPlayer|null>(null)
  const detailRequest=useRef(0),seasonReadRequest=useRef(0),careerReadRequest=useRef(0),intakeReadRequest=useRef(0)
  const [intakeReport,setIntakeReport]=useState<NativeProspectIntakePreflight|null>(null)
  const [birthSportingReport,setBirthSportingReport]=useState<NativeSportingBirthPreflight|null>(null)
  const [historySeason,setHistorySeason]=useState(''),[comparisonSeason,setComparisonSeason]=useState('')
  const [seasonReport,setSeasonReport]=useState<TourSeasonComparison|null>(null)
  const [recordAsOf,setRecordAsOf]=useState(''),[recordStart,setRecordStart]=useState('0'),[recordCountry,setRecordCountry]=useState('')
  const [careerRecords,setCareerRecords]=useState<TourCareerRecords|null>(null)
  const sourceCalendar=view?.run_calendar
  const atpCalendar=sourceCalendar?.schema_version==='run_calendar.v1'
    && sourceCalendar.weeks_per_year===52 && sourceCalendar.season_start_year_week===1
    && (sourceCalendar.start_year===1990 || sourceCalendar.start_year===1991)
    ? {...sourceCalendar,schema_version:'run_calendar.v1' as const}:null
  const verifyATPPopulation=Boolean(atpCalendar && view?.can_initialize && !view.state
    && view.saved_head_revision_id===head)
  const atpPopulation=useQuery({
    queryKey:['calendar-initial-world',runId,branchId,head],
    enabled:verifyATPPopulation,retry:false,
    queryFn:async()=>{
      if(!atpCalendar)return null
      const population=await getRunCalendarPopulation(runId,branchId)
      return population===null?null:validateCalendarPopulation(population,runId,branchId,atpCalendar)
    },
  })
  const canChooseBest14=verifyATPPopulation && atpPopulation.isSuccess
    && atpPopulation.data?.state.world_package_id==='atp_earth'
  const useBest14=canChooseBest14 && best14Scope===scope
  const invalidate=()=>{inputs.current++;setReview(null);setConsent(false);setSaveConsent(false);setPlayerDetail(null);detailRequest.current++;setSeasonReport(null);seasonReadRequest.current++;setCareerRecords(null);careerReadRequest.current++;setIntakeReport(null);setBirthSportingReport(null);intakeReadRequest.current++}
  const read=async(signal?:AbortSignal)=>validateTourView(await inspectCalendarTour(runId,branchId,signal),runId,branchId)
  useEffect(()=>{
    const stamp=epoch.current
    const handoff=savedHandoff.current?.scope===scope?savedHandoff.current.value:null
    savedHandoff.current=null
    const controller=new AbortController()
    let active=true
    const valid=()=>active&&epoch.current===stamp
    setBest14Scope(null);setView(null);setError(null);setReview(null);setSelectedSlotMatch('');setConsent(false);setSaveConsent(false);setSelected([]);setContributions(null);setNotice(null);setPlayer('');setPlayerDetail(null);detailRequest.current++;setSeasonReport(null);seasonReadRequest.current++;setCareerRecords(null);careerReadRequest.current++;setIntakeReport(null);setBirthSportingReport(null);intakeReadRequest.current++;setBusy(true)
    // StrictMode cleans up its discarded mount before this microtask. Do not
    // start an expensive server read that its AbortController cannot stop once
    // the synchronous backend has begun. Real dispatched reads still abort and
    // keep the scope/epoch fence when this Run/Branch/HEAD changes.
    void Promise.resolve().then(()=>valid()?(handoff??read(controller.signal)):null).then(v=>{if(v&&valid()){
      setView(v)
      const clock=v.state?{...v.state.week,calendar:v.run_calendar??v.state.week.calendar}:null
      const first=clock?tourWeekOffset(clock,2):null
      setSeason(first?String(first.season_index+1):'')
      setWeek(first?String(first.week):'')
      setHistorySeason(v.saved_completed_seasons.length?String(v.saved_completed_seasons[v.saved_completed_seasons.length-1]):'')
      setComparisonSeason('')
      setRecordAsOf(v.saved_completed_seasons.length?String(v.saved_completed_seasons[v.saved_completed_seasons.length-1]):'')
      setRecordStart('0');setRecordCountry('')
    }})
      .catch(e=>{if(valid())setError(formatApiError(e))})
      .finally(()=>{if(valid())setBusy(false)})
    return()=>{active=false;controller.abort()}
  },[scope])
  const perform=async(action:TourAction|'atp-next-gen'|'atp-source'|'commit'|'save'|'refresh',id:string|null=null)=>{
    if(!view)return
    const stamp=epoch.current
    const inputStamp=inputs.current
    const valid=()=>epoch.current===stamp&&current.current===scope&&inputs.current===inputStamp
    setBusy(true);setError(null);setNotice(null)
    try {
      if(action==='save'){
        if(!saveConsent||!view.tour_fingerprint)return
        const saved=await saveCalendarTour(runId,branchId,view.draft_version,view.tour_fingerprint)
        if(!valid())return
        if(saved.schema_version!=='calendar_tour_save_receipt.v1'||saved.run_id!==runId||saved.branch_id!==branchId||saved.saved_revision.run_id!==runId||saved.saved_revision.branch_id!==branchId||!/^[0-9a-f]{64}$/.test(saved.saved_revision.content_hash))throw Error('Tour Save source scope is invalid')
        const savedView=confirmedSavedTourView(view,saved)
        invalidate()
        const key=['admin-run-branches',runId]
        const branches=client.getQueryData<RunBranchListResponse>(key)
        if(branches?.run_branches.some(b=>b.branch_id===branchId&&b.run_id===runId)){
          // The confirmed Save already supplies the new authoritative HEAD.
          // Updating the shared selection starts ONE full read in the effect,
          // instead of loading the same large history before and after HEAD.
          setView(null)
          savedHandoff.current=savedView?{scope:JSON.stringify([runId,branchId,saved.saved_revision.revision_id]),value:savedView}:null
          client.setQueryData<RunBranchListResponse>(key,{...branches,run_branches:branches.run_branches.map(b=>b.branch_id===branchId?{...b,saved_head_revision_id:saved.saved_revision.revision_id}:b)})
          void client.invalidateQueries();return
        }
        const next=await read();if(epoch.current===stamp)setView(next)
        return
      }
      if(action==='commit'){
        if(!review||!consent||(review.command.action==='initialize'&&review.command.data.best_n===14&&!useBest14))return
        const outcome=await executeCalendarTour(runId,branchId,review.command,review.preview_fingerprint,true)
        if(!valid())return
        let next:TourView
        if(outcome&&typeof outcome==='object'&&('inspection' in outcome||('schema_version' in outcome&&outcome.schema_version==='calendar_tour_execution_inspection.v1'))){
          if(!('schema_version' in outcome)||outcome.schema_version!=='calendar_tour_execution_inspection.v1'||!('inspection' in outcome))throw Error('Tour execution inspection is invalid')
          if(!('result' in outcome)||!outcome.result||typeof outcome.result!=='object'||!('command_id' in outcome.result)||outcome.result.command_id!==review.command.command_id||!('action' in outcome.result)||outcome.result.action!==review.command.action)throw Error('Tour execution result does not match the confirmed command')
          next=validateTourView(outcome.inspection as TourView,runId,branchId)
          if(next.saved_head_revision_id!==review.command.expected_saved_head)throw Error('Tour execution Saved source changed; refresh Tour')
        }else{
          // Older servers return only the original command result.
          next=await read()
        }
        if(!valid())return
        invalidate();setSelectedSlotMatch('');setView(next);setNotice(cs?'Změna je v Working Draft. Proveďte ruční Save.':'Change is in Working Draft. Save manually.');return
      }
      if(action==='refresh'){
        const next=await read();if(!valid())return
        invalidate();setView(next);return
      }
      if(!view.checkpoint_fingerprint||!reason.trim()||!Number.isSafeInteger(Number(seed)))return
      const commandId=newCommandId()
      if(action==='atp-next-gen'||action==='atp-source'){
        if(!view.tour_fingerprint)return
        const input={
          command_id:commandId,expected_saved_head:view.saved_head_revision_id,
          expected_checkpoint_fingerprint:view.checkpoint_fingerprint,expected_tour_fingerprint:view.tour_fingerprint,
          seed:Number(seed),start_slot:Number(slot),operator_label:'Admin',audit_reason:reason.trim(),
        }
        const result=action==='atp-next-gen'?await previewATPNextGenEdition(runId,branchId,input):
          await previewATPSourcedEdition(runId,branchId,id??'',input)
        if(!valid())return
        const proposed=result.command
        if(proposed?.action!=='create-edition'||proposed.command_id!==input.command_id||
          proposed.expected_saved_head!==input.expected_saved_head||
          proposed.expected_checkpoint_fingerprint!==input.expected_checkpoint_fingerprint||
          proposed.expected_tour_fingerprint!==input.expected_tour_fingerprint||
          proposed.seed!==input.seed||proposed.data?.start_slot!==input.start_slot||
          proposed.data.edition_id!==(action==='atp-next-gen'?atpNextGenEditionId:id)||
          (action==='atp-next-gen'&&proposed.data.ranked!==false))
          throw Error(cs?'Náhled ATP neodpovídá zvolenému Runu a vstupům.':'ATP preview differs from the selected Run and inputs.')
        setReview(validateTourPreview(result,proposed,runId,branchId));setConsent(false)
        return
      }
      let data:Record<string,unknown>={}
      if(action==='initialize'&&useBest14) data={best_n:14}
      else if(action==='create-edition'){
        if(!view.state)return
        const current={...view.state.week,calendar:view.run_calendar??view.state.week.calendar}
        const schedule=scheduleTourEdition(current,Number(season)-1,Number(week))
        if(!schedule)throw Error(cs?'Turnaj musí být platně naplánován alespoň dva týdny dopředu v rámci Runu.':'Edition must be scheduled at least two weeks ahead, inside the Run horizon.')
        const stages=format==='groups'?[]:format==='groups_knockout'?pointStages(groupCount*advancing):pointStages(size)
        const table=Object.fromEntries(stages.map(k=>[k,Number(points[k])]))
        const groupConfiguration=format==='knockout'?null:await nativeGroupConfiguration(runId,branchId,commandId,schedule.week.season_index,
          {format,count:groupCount,size:groupSize,advancing,groupBestOf,knockoutBestOf,winPoints:Number(winPoints),crossings})
        data={schema_version:groupConfiguration?'calendar_tournament_edition.v3':'calendar_tournament_edition.v2',simulation_seed:Number(seed),edition_id:editionId,name,week:schedule.week,announcement_week:schedule.announcement_week,start_slot:Number(slot),main_entrant_count:groupConfiguration?groupCount*groupSize:size,ranked:true,point_table:table,validity_weeks:current.calendar.weeks_per_year,...(groupConfiguration?{group_configuration:groupConfiguration}:{})}
      } else if(action==='submit') data={player_ids:selected}
      else if(action==='resolve-group-tie'&&id) data={case:view.groups?.[id]?.tie_case,ordered_player_ids:tieOrder.split(',').map(s=>s.trim())}
      else if(action==='withdraw-group'&&id) data={player_id:withdrawPlayer,reason_category:withdrawReason,note:withdrawNote}
      else if(action==='next-match'&&id) data={match_id:id}
      const command:TourCommand={action,command_id:commandId,edition_id:action==='next-match'?null:id,expected_saved_head:view.saved_head_revision_id,expected_checkpoint_fingerprint:view.checkpoint_fingerprint,expected_tour_fingerprint:view.tour_fingerprint,seed:Number(seed),operator_label:'Admin',audit_reason:reason.trim(),data}
      const checked=validateTourPreview(await previewCalendarTour(runId,branchId,command),command,runId,branchId)
      if(!valid())return
      setReview(checked);setConsent(false)
    }catch(e){if(valid()){if(action!=='commit')invalidate();setError(formatApiError(e))}}
    finally{if(epoch.current===stamp&&current.current===scope)setBusy(false)}
  }
  const loadSeasonReport=async()=>{
    if(!view||!view.saved_completed_seasons.includes(Number(historySeason)))return
    const stamp=epoch.current,headAtRequest=view.saved_head_revision_id
    const requestId=++seasonReadRequest.current
    const compared=comparisonSeason===''?null:Number(comparisonSeason)
    setBusy(true);setError(null);setSeasonReport(null)
    try{
      const answer=validateTourSeasonComparison(
        await inspectCalendarTourSeason(runId,branchId,Number(historySeason),compared),
        runId,branchId,headAtRequest,Number(historySeason),compared,
      )
      if(epoch.current!==stamp||current.current!==scope||seasonReadRequest.current!==requestId)return
      setSeasonReport(answer)
    }catch(e){
      if(epoch.current===stamp&&current.current===scope&&seasonReadRequest.current===requestId)setError(formatApiError(e))
    }finally{
      // Input edits revoke the result, but do not start another operation.
      // The completed read must still release busy within its original scope.
      if(epoch.current===stamp&&current.current===scope)setBusy(false)
    }
  }
  const loadCareerRecords=async()=>{
    if(!view||!view.saved_completed_seasons.includes(Number(recordAsOf))
      ||!view.saved_completed_seasons.includes(Number(recordStart))
      ||Number(recordStart)>Number(recordAsOf)
      ||(recordCountry!==''&&!/^[A-Z]{3}$/.test(recordCountry)))return
    const stamp=epoch.current,headAtRequest=view.saved_head_revision_id
    const requestId=++careerReadRequest.current
    const filtered=recordCountry===''?null:recordCountry
    setBusy(true);setError(null);setCareerRecords(null)
    try{
      const answer=validateTourCareerRecords(
        await inspectCalendarTourRecords(runId,branchId,Number(recordAsOf),Number(recordStart),filtered),
        runId,branchId,headAtRequest,Number(recordAsOf),Number(recordStart),filtered,
      )
      if(epoch.current!==stamp||current.current!==scope||careerReadRequest.current!==requestId)return
      setCareerRecords(answer)
    }catch(e){
      if(epoch.current===stamp&&current.current===scope&&careerReadRequest.current===requestId)setError(formatApiError(e))
    }finally{
      if(epoch.current===stamp&&current.current===scope)setBusy(false)
    }
  }
  const loadNativeIntake=async()=>{
    if(!view||!view.checkpoint_fingerprint)return
    const stamp=epoch.current,headAtRequest=view.saved_head_revision_id,checkpoint=view.checkpoint_fingerprint
    const requestId=++intakeReadRequest.current
    setBusy(true);setError(null);setIntakeReport(null);setBirthSportingReport(null)
    try{
      const checked=validateNativeProspectIntake(await inspectNativeTourProspectIntake(runId,branchId),runId,branchId,headAtRequest,checkpoint)
      if(epoch.current!==stamp||current.current!==scope||intakeReadRequest.current!==requestId)return
      setIntakeReport(checked)
    }catch(e){if(epoch.current===stamp&&current.current===scope&&intakeReadRequest.current===requestId)setError(formatApiError(e))}
    finally{if(epoch.current===stamp&&current.current===scope)setBusy(false)}
  }
  const loadNativeBirthSporting=async()=>{
    if(!view?.saved||!view.state||!view.tour_fingerprint||!view.checkpoint_fingerprint
      ||!intakeReport||intakeReport.due_count<1||intakeReport.problems.length>0
      ||intakeReport.saved_head_revision_id!==view.saved_head_revision_id
      ||intakeReport.checkpoint_fingerprint!==view.checkpoint_fingerprint
      ||!/^-?\d+$/.test(seed)||!Number.isSafeInteger(Number(seed)))return
    const stamp=epoch.current,inputsAtRequest=inputs.current
    const requestId=++intakeReadRequest.current
    const request={
      expected_saved_head:view.saved_head_revision_id,
      expected_checkpoint_fingerprint:view.checkpoint_fingerprint,
      expected_tour_fingerprint:view.tour_fingerprint,
      seed:Number(seed),
    }
    setBusy(true);setError(null);setBirthSportingReport(null)
    try {
      const result=validateNativeSportingBirthPreflight(
        await previewCalendarTourNativeBirthSporting(runId,branchId,request),
        runId,branchId,request,view.state.week,view.run_calendar??view.state.week.calendar,
      )
      if(epoch.current!==stamp||current.current!==scope||inputs.current!==inputsAtRequest
        ||intakeReadRequest.current!==requestId)return
      setBirthSportingReport(result)
    }catch(e){
      if(epoch.current===stamp&&current.current===scope&&inputs.current===inputsAtRequest
        &&intakeReadRequest.current===requestId)setError(formatApiError(e))
    }finally{
      if(epoch.current===stamp&&current.current===scope)setBusy(false)
    }
  }
  const names=new Map(view?.players.map(p=>[p.player_id,p.name])??[])
  const ready=Boolean(view&&!busy&&reason.trim()&&/^-?\d+$/.test(seed)&&Number.isSafeInteger(Number(seed))&&(view.saved||view.state)&&view.sporting_saved!==false)
  const nativePopulation=Boolean(view?.state&&'schema_version' in view.state&&['calendar_tour_authority.v3','calendar_tour_authority.v4','calendar_tour_authority.v5','native_fork_tour.v1'].includes(String(view.state.schema_version)))
  const nativeOnly=Boolean(view?.state&&'schema_version' in view.state&&view.state.schema_version==='calendar_tour_authority.v3'&&view.post_birth_competition_supported!==true)
  const latest=view?.state?.rankings[view.state.rankings.length-1]
  const clock=view?.state?{...view.state.week,calendar:view.run_calendar??view.state.week.calendar}:null
  const plannedEdition=clock?scheduleTourEdition(clock,Number(season)-1,Number(week)):null
  const nextGenWeek=clock?.calendar.weeks_per_year===52
    ? tourWeekOffset({...clock,season_index:0,week:1},
        (2025-clock.calendar.start_year)*52+51-clock.calendar.season_start_year_week)
    : null
  const canPlanNextGen=clock&&nextGenWeek&&
    scheduleTourEdition(clock,nextGenWeek.season_index,nextGenWeek.week)
  return <section className="panel" aria-label="Configured native Tour" data-active-head={head} data-saved-head={view?.saved_head_revision_id}>
    <h2>{cs?'Tour · Edition a oficiální týden':'Tour · Editions and Official week'}</h2>
    <p>{cs?'Přihlášky, schválení a los lze připravit v jednom Working Draft. Před zápasy, potvrzením výsledků a Week Transition proveďte ruční Save.':'Applications, approval and draw can share one Working Draft. Save manually before matches, result confirmation and Week Transition.'}</p>
    {error&&<p role="alert" className="error">{error}</p>}{notice&&<p role="status">{notice}</p>}
    {!view&&<p>{cs?'Načítání autorit…':'Loading authorities…'}</p>}
    {view&&<>
      <p>{cs?'Stav':'State'}: {view.saved?'Saved':'Working Draft'} · {view.state&&`${cs?'Týden':'Week'} ${view.state.week.week}/${view.state.week.calendar.weeks_per_year}`}</p>
      {view.state&&<NativeTourOperatorQueue view={view} runId={runId} branchId={branchId}/>}
      {view.state&&!nativePopulation&&<section aria-label="Next-week prospect intake preflight">
        <h3>{cs?'Prospect intake – další týden':'Prospect intake – next week'}</h3>
        <p>{cs?'Kontrola ověřeného Saved zdroje; žádná aktivace hráčů.':'Verified Saved source only; no player activation.'}</p>
        <button disabled={busy} onClick={()=>void loadNativeIntake()}>{cs?'Prověřit patnáctileté prospecty':'Check next-week prospects'}</button>
        {intakeReport&&<div aria-label="Verified next-week prospect intake">
          <p>{cs?'Cílový týden':'Target week'}: S{intakeReport.target_week.season_index+1}/W{intakeReport.target_week.week} · {cs?'Připravení':'Ready'}: {intakeReport.due_count} · {cs?'Nesrovnalosti':'Problems'}: {intakeReport.problems.length}</p>
          {intakeReport.due.map(player=><p key={player.player_id}>{player.display_name} · {player.country_code} · <code>{player.player_id}</code></p>)}
          {intakeReport.problems.map(issue=><p key={issue.prospect_id+issue.code}>{issue.prospect_id}: {issue.code}</p>)}
          <p>{cs?'Tato kontrola komponenty hráče neaktivuje. Aktuální možnosti najdete ve Skutečné připravenosti přechodu; provedení vyžaduje běžnou kontrolu Week/Season Transition a potvrzení.':'This component check does not activate players. See Actual transition readiness; execution requires the ordinary Week/Season Transition review and confirmation.'}</p>
          {intakeReport.due_count>0&&intakeReport.problems.length===0&&<>
            <p>{cs?'Sportovní náhled používá seed simulace uvedený níže a ověřená data ze Saved. Nic neukládá.':'Sporting review uses the simulation seed below and verified Saved data. It never writes.'}</p>
            <button disabled={busy||!view.saved||!view.tour_fingerprint||!view.checkpoint_fingerprint
              ||!/^[-]?\d+$/.test(seed)||!Number.isSafeInteger(Number(seed))}
              onClick={()=>void loadNativeBirthSporting()}>{cs?'Prověřit sportovní vývoj narozených hráčů':'Review newborn sporting development'}</button>
          </>}
          {birthSportingReport&&<section aria-label="Verified read-only native sporting review">
            <h4>{cs?'Ověřený sportovní přechod (pouze náhled)':'Verified sporting transition (review only)'}</h4>
            <p>{cs?'Seed':'Seed'}: {birthSportingReport.sporting_week_projection.seed} · {cs?'Hráči':'Players'}: {birthSportingReport.sporting_week_projection.old_population_count} → {birthSportingReport.sporting_week_projection.new_population_count} · {cs?'Aktivní v minulém týdnu':'Played last week'}: {birthSportingReport.sporting_week_projection.played_player_count}</p>
            <p>{cs?'Výsledná sportovní populace':'Resulting sporting population'}: <code>{birthSportingReport.sporting_week_projection.target_players_fingerprint.slice(0,16)}</code></p>
            <p>{cs?'Spojený podpis Health + lifecycle + sporting':'Combined Health + lifecycle + sporting proof'}: <code>{birthSportingReport.sporting_week_projection.signed_admission_week_fingerprint.slice(0,16)}</code></p>
            <p>{cs?'Bez zápisu. Aktivace vyžaduje běžnou kontrolu Week/Season Transition a potvrzení.':'No write. Activation requires the ordinary Week/Season Transition review and confirmation.'}</p>
          </section>}
        </div>}
      </section>}
      <label>{cs?'Důvod operace':'Operation reason'}<input aria-label="Tour operation reason" value={reason} onChange={e=>{setReason(e.target.value);invalidate()}}/></label>
      <label>{cs?'Seed simulace':'Simulation seed'}<input aria-label="Tour seed" value={seed} onChange={e=>{setSeed(e.target.value);invalidate()}}/></label>
      <button disabled={busy} onClick={()=>void perform('refresh')}>{cs?'Obnovit stav':'Refresh state'}</button>
      {!view.state&&<>
        <p>{cs?'Nejprve připravte a uložte populaci, zdraví, úvodní knockout a sportovní týden 2.':'First prepare and Save population, Health, opening knockout and sporting Week 2.'}</p>
        {canChooseBest14&&<label>
          <input type="checkbox" checked={useBest14} disabled={busy}
            onChange={event=>{setBest14Scope(event.target.checked?scope:null);invalidate()}}/>
          {cs?'Použít Best 14 při zahájení ATP Earth Tour':'Use Best 14 to initialize ATP Earth Tour'}
        </label>}
        <button disabled={busy||!view.can_initialize||!reason.trim()} onClick={()=>void perform('initialize')}>{cs?'Zkontrolovat zahájení Tour':'Review Tour initialization'}</button>
      </>}
      {view.state&&<>
        {nativeOnly&&<p role="status">{cs?'Nativní příjem hráčů: zatím pouze přirozené Week/Season Transition. Nové turnajové operace ještě nejsou podporovány.':'Native intake: natural Week/Season Transitions only for now. New competition operations are not supported yet.'}</p>}
        <details><summary>{cs?'Nová Tournament Edition':'New Tournament Edition'}</summary>
          <label>ID<input aria-label="Tour Edition ID" value={editionId} onChange={e=>{setEditionId(e.target.value);invalidate()}}/></label>
          <label>{cs?'Název':'Name'}<input aria-label="Tour Edition name" value={name} onChange={e=>{setName(e.target.value);invalidate()}}/></label>
          <label>{cs?'Sezóna (pořadové číslo)':'Season number'}<input aria-label="Tour Edition season" type="number" min="1" max={clock?.calendar.season_count} value={season} onChange={e=>{setSeason(e.target.value);invalidate()}}/></label>
          <label>{cs?'Týden v sezóně':'Week in season'}<input aria-label="Tour Edition week" type="number" min="1" max={clock?.calendar.weeks_per_year} value={week} onChange={e=>{setWeek(e.target.value);invalidate()}}/></label>
          {plannedEdition?<p>{cs?'Oznámení v':'Announcement at'} S{plannedEdition.announcement_week.season_index+1}/W{plannedEdition.announcement_week.week} · {cs?'Turnaj':'Edition'} S{plannedEdition.week.season_index+1}/W{plannedEdition.week.week}</p>:<p role="status">{cs?'Vyberte termín alespoň dva týdny dopředu a uvnitř horizontu Runu.':'Choose a date at least two weeks ahead within the Run horizon.'}</p>}
          <label>{cs?'První globální slot':'First global slot'}<input aria-label="Tour Edition slot" type="number" value={slot} onChange={e=>{setSlot(e.target.value);invalidate()}}/></label>
          <label>{cs?'Formát':'Format'}<select aria-label="Tour Edition format" value={format} onChange={e=>{setFormat(e.target.value as typeof format);invalidate()}}><option value="knockout">{cs?'Pavouk':'Knockout'}</option><option value="groups">{cs?'Skupiny':'Groups'}</option><option value="groups_knockout">{cs?'Skupiny + pavouk':'Groups + knockout'}</option></select></label>
          {format==='knockout'?<label>{cs?'Účastníci':'Participants'}<select aria-label="Tour Edition size" value={size} onChange={e=>{setSize(Number(e.target.value));invalidate()}}><option>8</option><option>4</option></select></label>:<>
            <p role="status">{cs?'Neobvyklý turnajový formát: zkontrolujte kapacitu, rozpis a křížení před potvrzením.':'Unusual tournament format: review capacity, schedule and crossings before confirmation.'}</p>
            <label>{cs?'Počet skupin':'Group count'}<input aria-label="Group count" type="number" min="1" max="64" value={groupCount} onChange={e=>{setGroupCount(Number(e.target.value));setCrossings(crossingPreset(Number(e.target.value)));invalidate()}}/></label>
            <label>{cs?'Hráčů ve skupině':'Players per group'}<input aria-label="Group size" type="number" min="2" max="128" value={groupSize} onChange={e=>{setGroupSize(Number(e.target.value));invalidate()}}/></label>
            <label>{cs?'Formát skupin':'Group match format'}<select aria-label="Group best of" value={groupBestOf} onChange={e=>{setGroupBestOf(Number(e.target.value));invalidate()}}><option value="3">BO3</option><option value="5">BO5</option></select></label>
            <label>{cs?'Rankingové body za odehranou skupinovou výhru':'Ranking points per played group win'}<input aria-label="Group ranking win points" type="number" min="0" value={winPoints} onChange={e=>{setWinPoints(e.target.value);invalidate()}}/></label>
            <p>{cs?'Skupinové tabulkové body se do Official Ranking nepřičítají.':'Group table points are separate from Official Ranking rewards.'}</p>
            {format==='groups_knockout'?<>
              <label>{cs?'Postupujících ze skupiny':'Advancers per group'}<input aria-label="Group advancers" type="number" min="1" value={advancing} onChange={e=>{setAdvancing(Number(e.target.value));invalidate()}}/></label>
              <label>{cs?'Potvrzené křížení':'Confirmed crossings'}<input aria-label="Group crossings" value={crossings} onChange={e=>{setCrossings(e.target.value);invalidate()}}/></label>
              <label>{cs?'Formát pavouku':'Knockout match format'}<select aria-label="Knockout best of" value={knockoutBestOf} onChange={e=>{setKnockoutBestOf(Number(e.target.value));invalidate()}}><option value="3">BO3</option><option value="5">BO5</option></select></label>
            </>:<p>{cs?'Více samostatných skupin má vítěze skupin; neurčuje jediného šampiona Edition.':'Multiple independent groups have group winners; they do not determine one Edition champion.'}</p>}
          </>}
          {(format==='groups'?[]:pointStages(format==='knockout'?size:groupCount*advancing)).map(stage=><label key={stage}>{cs?stageLabels[stage]??stage:stage}<input aria-label={`Tour points ${stage}`} type="number" value={points[stage]??''} onChange={e=>{setPoints({...points,[stage]:e.target.value});invalidate()}}/></label>)}
          <p>{cs?'Platnost bodů':'Point validity'}: {view.state.week.calendar.weeks_per_year} {cs?'týdnů od prvního oficiálního rankingu':'weeks from first Official ranking'}</p>
          <button disabled={nativeOnly||!ready||!plannedEdition||!editionId.trim()||!name.trim()} onClick={()=>void perform('create-edition')}>{cs?'Zkontrolovat novou Edition':'Review new Edition'}</button>
          {clock?.calendar.weeks_per_year===52&&<ATPSourcedEditionSelector
            runId={runId} branchId={branchId} head={view.saved_head_revision_id} clock={clock}
            existing={view.state.editions.map(item=>item.edition.edition_id)}
            disabled={nativeOnly||!ready||!view.tour_fingerprint||!Number.isSafeInteger(Number(slot))||Number(slot)<1}
            onSelect={id=>void perform('atp-source',id)}/>}
          {canPlanNextGen&&
            !view.state.editions.some(item=>item.edition.edition_id===atpNextGenEditionId)&&<div>
            <p>{cs?'Next Gen 2025 použije termín z uloženého ATP balíčku a zvolený první slot. Osm hráčů vybereš při přihlášení.':'Next Gen 2025 uses the date from the Saved ATP Package and the selected first slot. Choose the eight players during entry.'}</p>
            <button disabled={nativeOnly||!ready||!view.tour_fingerprint||!Number.isSafeInteger(Number(slot))||Number(slot)<1}
              onClick={()=>void perform('atp-next-gen')}>{cs?'Zkontrolovat import ATP Next Gen 2025':'Review ATP Next Gen 2025 import'}</button>
          </div>}
        </details>
        {view.next_slot&&<section aria-label="Global Simulation Slot">
          <h3>{cs?'Nejbližší Simulation Slot':'Next Simulation Slot'} {view.next_slot.number}</h3>
          <p>{cs?'Dokončeno':'Completed'}: {view.next_slot.completed} · {cs?'Zbývá':'Remaining'}: {view.next_slot.remaining}</p>
          {view.next_slot.blockers?.map(blocker=><p role="alert" key={blocker}>{cs?'Nejprve výslovně vyřešte shodu ve skupině. Tento slot čeká na její výsledek.':'Explicitly resolve the group tie first. This slot is waiting for its result.'} · {blocker}</p>)}
          {view.next_slot.conflicts?.map(c=><p role="alert" key={c.player_id}>{cs?'Kolize hráče ve stejném slotu':'Player conflict in the same slot'}: {names.get(c.player_id)??c.player_id} · {c.match_ids.join(' / ')}</p>)}
          <table><thead><tr><th>Edition</th><th>{cs?'Zápas':'Match'}</th><th>{cs?'Stav':'State'}</th></tr></thead><tbody>{view.next_slot.matches.map(m=><tr key={m.match_id}><td>{m.edition_id}</td><td>{names.get(m.player_a_id??'')??m.player_a_id} / {names.get(m.player_b_id??'')??m.player_b_id}</td><td>{m.completion==='walkover'?(m.completed?'W/O':(cs?'Čeká W/O':'Pending W/O')):m.completed?(cs?'Dokončeno':'Completed'):(cs?'Čeká':'Pending')}</td></tr>)}</tbody></table>
          <button disabled={busy||!reason.trim()||Boolean(view.next_slot.conflicts?.length)||Boolean(view.next_slot.blockers?.length)} onClick={()=>void perform('next-slot')}>{cs?'Zkontrolovat Next Slot':'Review Next Slot'}</button>
          <button disabled={busy||!reason.trim()||Boolean(view.next_slot.blockers?.length)} onClick={()=>void perform('next-match',selectedSlotMatch||null)}>{cs?'Zkontrolovat Next Match':'Review Next Match'}</button>
          <label>{cs?'Zápas tohoto slotu':'Match in this slot'}<select aria-label="Global slot match" value={selectedSlotMatch} onChange={e=>{setSelectedSlotMatch(e.target.value);invalidate()}}><option value="">{cs?'První zbývající zápas':'First remaining match'}</option>{view.next_slot.matches.filter(m=>!m.completed).map(m=><option key={m.match_id} value={m.match_id}>{m.edition_id}: {names.get(m.player_a_id??'')??m.player_a_id} / {names.get(m.player_b_id??'')??m.player_b_id}</option>)}</select></label>
          <p>{cs?'Všechny zápasy slotu používají stejný zmrazený vstup. Rozpracovaný slot lze ručně uložit a obnovit po restartu.':'Every match uses the same frozen slot input. Manually Save a partial slot to resume after restart.'}</p>
        </section>}
        {view.state.editions.map((a,sourceIndex)=>{
          const id=a.edition.edition_id,active=a.edition.week.week===view.state!.week.week&&a.edition.week.season_index===view.state!.week.season_index
          const canonical=a.edition.schema_version==='calendar_tournament_edition.v4'
          const next: keyof typeof actionLabels=canonical?(a.tournament_fingerprint?'confirm-result':'play'):!a.field?'approve':!a.draw?'draw':!a.tournament_fingerprint?'play':'confirm-result'
          const finalMatchId=canonical?view.edition_evidence[id]?.matches.reduce((last,m)=>m.slot>last.slot?m:last,{slot:-1,match_id:''}).match_id:`${id}:final`
          return <section key={id} id={'native-tour-edition-'+sourceIndex} aria-label={`Edition ${id}`}>
            <h3>{a.edition.name} · S{a.edition.week.season_index+1}/W{a.edition.week.week}</h3>
            {['calendar_tournament_edition.v2','calendar_tournament_edition.v3','calendar_tournament_edition.v4'].includes(a.edition.schema_version??'')&&<p>{cs?'Uložený seed turnaje':'Stored tournament seed'}: {a.edition.simulation_seed}</p>}
            <p>{!canonical&&<>{cs?'Přihlášky':'Applications'}: {a.submissions.length} · {cs?'Schválení':'Approved'}: {a.field?.direct_main_player_ids.length??0} · </>}{a.result_confirmed?(cs?'Výsledky potvrzeny':'Results confirmed'):a.tournament_fingerprint?(cs?'Odehráno':'Played'):a.draw?(cs?'Vylosováno':'Drawn'):(cs?'Příprava':'Preparation')}</p>
            <p>{cs?'Bodová tabulka':'Point table'}: {Object.entries(a.edition.point_table).map(([k,v])=>`${tourStageLabel(k,cs)} ${v}`).join(' · ')}</p>
            {canonical&&<p>{cs?'Neměnný uložený los':'Immutable Saved draw'} · {a.edition.ranked===true
              ?(cs?'Kvalifikace a hlavní los s body do žebříčku':'Ranked qualification and Main')
              :a.edition.ranked===false
                ?(cs?'Kvalifikace a hlavní los bez bodů do žebříčku':'Unranked qualification and Main')
                :(cs?'Kvalifikace a hlavní los':'Qualification and Main')} · {cs?'Hráčů v kvalifikaci':'Qualification players'}: {a.canonical_binding?.draw_input.qualification_player_ids.length}</p>}
            {!canonical&&!a.field&&active&&<><select multiple aria-label={`Tour applicants ${id}`} value={selected} onChange={e=>{setSelected(Array.from(e.target.selectedOptions,o=>o.value));invalidate()}}>{view.players.filter(p=>p.status!=='retired'&&!a.submissions.some(s=>s.player_id===p.player_id)).map(p=><option key={p.player_id} value={p.player_id}>{p.name}</option>)}</select>
              <button disabled={nativeOnly||!ready||!selected.length} onClick={()=>void perform('submit',id)}>{cs?'Zkontrolovat přihlášky':'Review applications'}</button></>}
            {a.field&&<p>{cs?'Schválený field':'Approved field'}: {a.field.direct_main_player_ids.map(p=>names.get(p)??p).join(', ')}</p>}
            {a.draw&&<ol>{tourDrawSlots(a.draw).map(s=><li key={s.player_id??`slot:${s.slot_index}`}>{s.player_id?(names.get(s.player_id)??s.player_id):('placeholder_id' in s?s.placeholder_id:null)??(cs?'Volný los':'BYE')}</li>)}</ol>}
            {view.groups?.[id]&&<section aria-label={`Groups ${id}`}>
              <h4>{cs?'Skupiny a postup':'Groups and advancement'}</h4>
              {(view.groups[id].withdrawal_available_player_ids?.length??0)>0&&<fieldset disabled={busy||!view.saved}>
                <legend>{cs?'Odstoupení ze skupiny':'Group withdrawal'}</legend>
                <p>{cs?'Odehrané zápasy zůstanou zachované. Zbývající soupeři získají W/O bez skóre, rally a fyzických účinků. Náhled a potvrzení jsou oddělené od ručního Save.':'Played matches remain. Remaining opponents receive W/O without a score, rallies or physical effects. Review and confirmation are separate from manual Save.'}</p>
                <label>{cs?'Odstupující hráč':'Withdrawing player'}<select aria-label={`Withdraw player ${id}`} value={withdrawPlayer} onChange={e=>{setWithdrawPlayer(e.target.value);invalidate()}}>
                  <option value="">{cs?'Vyberte hráče':'Select player'}</option>
                  {view.groups[id].withdrawal_available_player_ids?.map(pid=><option key={pid} value={pid}>{names.get(pid)??pid}</option>)}
                </select></label>
                <label>{cs?'Kategorie důvodu':'Reason category'}<select aria-label={`Withdrawal reason ${id}`} value={withdrawReason} onChange={e=>{setWithdrawReason(e.target.value);invalidate()}}>
                  <option value="">{cs?'Vyberte důvod':'Select reason'}</option>
                  {Object.entries(withdrawalReasonLabels).map(([value,label])=><option key={value} value={value}>{label[cs?0:1]}</option>)}
                </select></label>
                <label>{cs?'Poznámka (nepovinná)':'Note (optional)'}<input aria-label={`Withdrawal note ${id}`} maxLength={1000} value={withdrawNote} onChange={e=>{setWithdrawNote(e.target.value);invalidate()}}/></label>
                <button disabled={!reason.trim()||!withdrawReason||!view.groups[id].withdrawal_available_player_ids?.includes(withdrawPlayer)} onClick={()=>void perform('withdraw-group',id)}>{cs?'Zkontrolovat odstoupení':'Review withdrawal'}</button>
              </fieldset>}
              {view.groups[id].withdrawals?.map(r=><p key={r.command_id}>{cs?'Odstoupil':'Withdrawn'}: {names.get(r.player_id)??r.player_id} · {withdrawalReasonLabels[r.reason_category]?.[cs?0:1]??r.reason_category}{r.note?' · '+r.note:''}</p>)}
              {view.groups[id].walkovers?.map(r=><p key={r.result.match_id}>W/O · {names.get(r.result.winner_player_id)??r.result.winner_player_id} / {names.get(r.result.loser_player_id)??r.result.loser_player_id}</p>)}
              {a.draw?.topology?.group_slots.map(s=><p key={s.player_id}>{cs?'Skupina':'Group'} {s.group_index} · {names.get(s.player_id)??s.player_id}</p>)}
              {view.groups[id].standings?.groups.map(g=><table key={g.group_index} aria-label={`Group ${g.group_index} standings`}><caption>{cs?'Skupina':'Group'} {g.group_index}</caption><thead><tr><th>#</th><th>{cs?'Hráč':'Player'}</th><th>{cs?'Výhry':'Wins'}</th><th>{cs?'Skupinové body':'Group points'}</th><th>{cs?'Hry':'Games'}</th><th>{cs?'Míčky':'Points'}</th></tr></thead><tbody>{g.rows.map(r=><tr key={r.player_id}><td>{r.position}</td><td>{names.get(r.player_id)??r.player_id}</td><td>{r.wins}</td><td>{r.group_points}</td><td>{r.games_won}/{r.games_lost}</td><td>{r.points_won}/{r.points_lost}</td></tr>)}</tbody></table>)}
              {view.groups[id].bracket?.matches.map(m=><p key={m.match_id}>{cs?'Kolo':'Round'} {m.round_number}: {m.participant_sources.map(s=>s.startsWith('player:')?names.get(s.slice(7))??s:s).join(' / ')}</p>)}
              {view.groups[id].tie_case&&<>
                <p role="alert">{cs?'Nevyřešená shoda: postup čeká na výslovné auditované rozhodnutí Adminu.':'Unresolved tie: advancement awaits an explicit audited Admin decision.'} {view.groups[id].tie_case!.reason}</p>
                <p>{view.groups[id].tie_case!.player_ids.join(', ')}</p>
                <label>{cs?'Pořadí ID hráčů oddělené čárkou':'Player IDs in order, separated by commas'}<input aria-label="Group tie order" value={tieOrder} onChange={e=>{setTieOrder(e.target.value);invalidate()}}/></label>
                <button disabled={busy||!reason.trim()||!tieOrder.trim()} onClick={()=>void perform('resolve-group-tie',id)}>{cs?'Zkontrolovat řešení shody':'Review tie resolution'}</button>
              </>}
            </section>}
            {view.edition_evidence[id]&&<>
              <table aria-label={`Played matches ${id}`}><thead><tr><th>Slot</th><th>{cs?'Zápas':'Match'}</th><th>{cs?'Vítěz':'Winner'}</th><th>{cs?'Rally':'Rallies'}</th></tr></thead><tbody>{view.edition_evidence[id].matches.map(m=><tr key={m.match_id}><td>{m.slot}</td><td>{names.get(m.player_a_id)} / {names.get(m.player_b_id)}</td><td>{names.get(m.winner_player_id)}</td><td>{m.rally_count}</td></tr>)}</tbody></table>
              {view.edition_evidence[id].results.some(r=>r.schema_version==='calendar_terminal_edition_result.v1'||r.schema_version==='calendar_terminal_edition_result.v2')&&<p>{cs?'Poslední týden původního Runu: potvrzení a ruční Save uloží výsledek pro Closing Ranking. Žádný další týden ani Official Ranking se neotevře. Závěrečné uzavření vyžaduje samostatné schválení a Save.':'Original Run final week: confirmation and manual Save retain this result for the Closing Ranking. No following week or Official Ranking opens. Final closure requires separate approval and Save.'}</p>}
              <table aria-label={`Edition results ${id}`}><thead><tr><th>{cs?'Hráč':'Player'}</th><th>{cs?'Výsledek':'Result'}</th><th>{cs?'Body':'Points'}</th></tr></thead><tbody>{view.edition_evidence[id].results.map(r=><tr key={r.player_id}><td>{names.get(r.player_id)??r.player_id}</td><td>{tourStageLabel(r.stage,cs)}</td><td>{tourPointLabel(r,cs)}</td></tr>)}</tbody></table>
            </>}
            {active&&!a.result_confirmed&&!(next==='play'&&['calendar_tournament_edition.v2','calendar_tournament_edition.v3','calendar_tournament_edition.v4'].includes(a.edition.schema_version??''))&&<button disabled={nativeOnly||!ready||(!view.saved&&(next==='play'||next==='confirm-result'))} onClick={()=>void perform(next,id)}>{actionLabels[next][cs?0:1]}</button>}
            {a.tournament_fingerprint&&finalMatchId&&a.edition.schema_version!=='calendar_tournament_edition.v3'&&<button disabled={busy} onClick={()=>{
              const stamp=epoch.current;setBusy(true)
              void replayCalendarContinuation(runId,branchId,finalMatchId).then(r=>{if(epoch.current===stamp)setNotice(`${cs?'Přesný replay':'Exact replay'}: ${r.exact_replay}`)}).catch(e=>{if(epoch.current===stamp)setError(formatApiError(e))}).finally(()=>{if(epoch.current===stamp)setBusy(false)})
            }}>{cs?'Replay finále':'Replay final'}</button>}
          </section>
        })}
        <h3>{cs?'Připravenost týdne':'Week readiness'}</h3>
        <NativeTransitionReadinessPanel view={view} disabled={busy}/>
        <NativeFullSimulationPanel key={`${runId}|${branchId}|${head}`} runId={runId} branchId={branchId} head={head} saved={view.saved}/>
        {view.transition_blockers.length?<ul>{view.transition_blockers.map(b=><li key={b}>{b.startsWith('edition_not_terminal:')?`${cs?'Edition není dokončena':'Edition is not complete'}: ${b.slice(21)}`:blockerLabels[b]?.[cs?0:1]??b}</li>)}</ul>:<p>{cs?'Povinné Edition dokončeny.':'Mandatory Editions completed.'}</p>}
        <button disabled={!ready||!view.saved||view.transition_blockers.length>0} onClick={()=>void perform('transition')}>{cs?'Zkontrolovat Week Transition':'Review Week Transition'}</button>
        {view.state.week.week===view.state.week.calendar.weeks_per_year&&<section aria-label="Native Season Transition readiness">
          <h3>{cs?'Přechod do další sezóny':'Transition to next season'}</h3>
          <p>{cs?'Závěrečný týden sezóny se dokončí podle uložených pravidel. Ranking nové sezóny využije účinnou sezónní politiku a skutečně odehrané výsledky.':'The final week uses its saved rules. The next season ranking uses its effective policy and actual played results.'}</p>
          {view.season_transition_blockers.length>0&&<ul>{view.season_transition_blockers.map(b=><li key={b}>{b.startsWith('edition_not_terminal:')?b:blockerLabels[b]?.[cs?0:1]??b}</li>)}</ul>}
          <button disabled={!ready||!view.saved||view.season_transition_blockers.length>0} onClick={()=>void perform('season-transition')}>{cs?'Zkontrolovat Season Transition':'Review Season Transition'}</button>
        </section>}
        {view.saved_completed_seasons.length>0&&<SeasonArchivePanel key={[runId,branchId,view.saved_head_revision_id].join('|')} runId={runId} branchId={branchId} savedHead={view.saved_head_revision_id} cs={cs} playerName={id=>names.get(id)??id}/>}
        {view.saved_completed_seasons.length>0&&<section aria-label="Saved native season summaries">
          <h3>{cs?'Uložená historie sezón':'Saved season history'}</h3>
          <p>{cs?'Pouze dokončené sezóny z ověřené Saved Revision. Udělené body nejsou totéž co aktuální Official Ranking.':'Only completed seasons from the verified Saved Revision. Awarded points differ from current Official Ranking points.'}</p>
          <label>{cs?'Sezóna':'Season'}<select aria-label="Signed season" value={historySeason} onChange={e=>{setHistorySeason(e.target.value);setSeasonReport(null);seasonReadRequest.current++}}>
            {view.saved_completed_seasons.map(index=><option key={index} value={index}>S{index+1}</option>)}
          </select></label>
          <label>{cs?'Porovnat s':'Compare with'}<select aria-label="Signed comparison season" value={comparisonSeason} onChange={e=>{setComparisonSeason(e.target.value);setSeasonReport(null);seasonReadRequest.current++}}>
            <option value="">{cs?'Bez porovnání':'No comparison'}</option>
            {view.saved_completed_seasons.filter(index=>index!==Number(historySeason)).map(index=><option key={index} value={index}>S{index+1}</option>)}
          </select></label>
          <button disabled={busy||!historySeason} onClick={()=>void loadSeasonReport()}>{cs?'Načíst přehled sezóny':'Load season summary'}</button>
          {seasonReport&&<div aria-label="Verified season summary">
            <p><strong>{cs?'Sezóna':'Season'} {seasonReport.selected.season_label}</strong> · {seasonReport.selected.completed_edition_count} {cs?'dokončených turnajů':'completed Editions'} · Saved HEAD <code>{seasonReport.saved_head_revision_id}</code></p>
            {seasonReport.selected.closing_ranking&&<><h4>Season Closing Ranking</h4><table aria-label="Saved Season Closing Ranking"><thead><tr><th>#</th><th>{cs?'Hráč':'Player'}</th><th>{cs?'Body':'Points'}</th></tr></thead><tbody>{seasonReport.selected.closing_ranking.rows.map(r=><tr key={r.player_id}><td>{r.rank}</td><td>{names.get(r.player_id)??r.player_id}</td><td>{r.points}</td></tr>)}</tbody></table></>}
            <table aria-label="Country season comparison"><thead><tr><th>{cs?'Země':'Country'}</th><th>{cs?'Tituly':'Titles'}</th><th>{cs?'Finále':'Finals'}</th><th>{cs?'Udělené body':'Awarded points'}</th>{seasonReport.comparison&&<th>{cs?'Rozdíl titulů / bodů':'Delta titles / points'}</th>}</tr></thead>
              <tbody>{seasonReport.selected.countries.map(row=>{
                const change=seasonReport.country_deltas.find(x=>x.country_code===row.country_code)
                return <tr key={row.country_code}><td>{row.country_code}</td><td>{row.titles}</td><td>{row.finals}</td><td>{row.awarded_points}</td>{seasonReport.comparison&&<td>{change?.titles_delta??0} / {change?.awarded_points_delta??0}</td>}</tr>
              })}</tbody></table>
            {seasonReport.comparison&&<p>{cs?'Srovnání proti sezóně':'Compared with season'} {seasonReport.comparison.season_label}. {cs?'Země přítomné pouze ve srovnávané sezóně':'Countries present only in the comparison season'}: {seasonReport.country_deltas.filter(r=>!seasonReport.selected.countries.some(c=>c.country_code===r.country_code)).map(r=>r.country_code).join(', ')||'—'}</p>}
            <details><summary>{cs?'Turnaje a finalisté':'Editions and finalists'}</summary>
              {seasonReport.selected.editions.map(e=><p key={e.edition_id}>{e.name} · W{e.week}: {e.champion_name} ({e.champion_country}) / {e.finalist_name} ({e.finalist_country})</p>)}
            </details>
            <details><summary>{cs?'Jednotliví hráči':'Individual players'}</summary>
              <table><thead><tr><th>{cs?'Hráč':'Player'}</th><th>{cs?'Země':'Country'}</th><th>{cs?'Tituly':'Titles'}</th><th>{cs?'Body':'Points'}</th></tr></thead><tbody>{seasonReport.selected.players.map(p=><tr key={p.player_id}><td>{p.name}</td><td>{p.country_code}</td><td>{p.titles}</td><td>{p.awarded_points}</td></tr>)}</tbody></table>
            </details>
            <p>{cs?'Poslední ranking publikovaný v sezóně':'Last ranking published within the season'}: W{seasonReport.selected.last_week_published_ranking.week}</p>
          </div>}
        </section>}
        {view.saved_completed_seasons.length>0&&<section aria-label="Signed career records">
          <h3>{cs?'Historické rekordy a rekordmani':'Historical records and holders'}</h3>
          <p>{cs?'Výhradně dokončené a uložené sezóny. Rekordy ze skutečných turnajů, nikoli aktuální body v Official Rankingu. Shoda na čele znamená více rekordmanů.':'Completed Saved seasons only. Real Edition records, not current Official Ranking points. Ties retain all record holders.'}</p>
          <label>{cs?'Konec období':'Period ends at'}<select aria-label="Records as of season" value={recordAsOf} onChange={e=>{setRecordAsOf(e.target.value);if(Number(recordStart)>Number(e.target.value))setRecordStart('0');setCareerRecords(null);careerReadRequest.current++}}>
            {view.saved_completed_seasons.map(i=><option key={i} value={i}>S{i+1}</option>)}
          </select></label>
          <label>{cs?'Začátek období':'Period begins at'}<select aria-label="Records from season" value={recordStart} onChange={e=>{setRecordStart(e.target.value);setCareerRecords(null);careerReadRequest.current++}}>
            {view.saved_completed_seasons.filter(i=>i<=Number(recordAsOf)).map(i=><option key={i} value={i}>S{i+1}</option>)}
          </select></label>
          <label>{cs?'Země (ISO-3, nepovinné)':'Country (ISO-3, optional)'}<input aria-label="Records country" maxLength={3} placeholder="CZE" value={recordCountry} onChange={e=>{setRecordCountry(e.target.value.trim().toUpperCase());setCareerRecords(null);careerReadRequest.current++}}/></label>
          <button disabled={busy||!recordAsOf||!view.saved_completed_seasons.includes(Number(recordStart))||(recordCountry!==''&&!/^[A-Z]{3}$/.test(recordCountry))} onClick={()=>void loadCareerRecords()}>{cs?'Načíst historické rekordy':'Load historical records'}</button>
          {careerRecords&&<div aria-label="Verified career records">
            <p><strong>{cs?'Období':'Period'} S{careerRecords.from_season_index+1}–S{careerRecords.as_of_season_index+1}</strong> · {careerRecords.completed_edition_count} {cs?'dokončených turnajů':'completed Editions'} · {cs?'Filtr':'Filter'} {careerRecords.country_code??(cs?'všechny země':'all countries')} · Saved HEAD <code>{careerRecords.saved_head_revision_id}</code></p>
            {careerRecords.records.map(entry=>{
              const name=entry.metric==='titles'?(cs?'Tituly':'Titles'):entry.metric==='finals'?(cs?'Finálové účasti bez titulu':'Runner-up finishes'):(cs?'Udělené body z turnajů':'Original Edition awarded points')
              return <details key={entry.record_id}>
                <summary>{entry.scope==='player'?(cs?'Hráči':'Players'):(cs?'Země':'Countries')} · {name} · {cs?'Rekord':'Record'}: {entry.value} · {cs?'Rekordmani':'Holders'}: {entry.holders.map(h=>h.label).join(', ')||'—'}</summary>
                <table aria-label={entry.record_id}><thead><tr><th>#</th><th>{cs?'Jméno / země':'Name / country'}</th><th>{cs?'Země':'Country'}</th><th>{cs?'Hodnota':'Value'}</th></tr></thead>
                  <tbody>{entry.leaderboard.map(h=><tr key={h.entity_id}><td>{h.rank}</td><td>{h.label}</td><td>{h.country_code}</td><td>{h[entry.metric]}</td></tr>)}</tbody></table>
                <p>{cs?'Historie rekordmanů – ke konci uložené sezóny':'Record-holder history at each Saved season closure'}</p>
                {entry.holder_history.map(change=><p key={change.season_index}>S{change.season_index+1}: {change.record_value} · {change.holder_labels.join(', ')} · {change.change} · <code>{change.boundary_command_id}</code></p>)}
              </details>
            })}
          </div>}
        </section>}
        {latest&&<><h3>{cs?'Oficiální ranking':'Official ranking'} · W{latest.week.week} · Best {latest.policy.best_n}</h3>
          <p>{view.saved?(cs?'Publikováno v Saved Revision.':'Published in Saved revision.'):(cs?'Kandidát ve Working Draft; Viewer stále čte poslední Saved Revision.':'Working Draft candidate; Viewer still reads the last Saved revision.')}</p>
          <table><thead><tr><th>#</th><th>{cs?'Hráč':'Player'}</th><th>{cs?'Body':'Points'}</th></tr></thead><tbody>{latest.rows.map(r=><tr key={r.player_id}><td>{r.rank}</td><td>{names.get(r.player_id)??r.player_id}</td><td><button onClick={()=>setContributions(view.contributions?.[r.player_id]??r.counted_results)}>{r.points}</button></td></tr>)}</tbody></table></>}
        {contributions&&<aside aria-label="Official point contributions"><h4>{cs?'Bodové příspěvky':'Point contributions'}</h4>{contributions.map(r=><p key={r.edition_id}>{r.edition_id}: {r.main_points+r.qualification_points} · {cs?pointStatus[r.status??'counted']:r.status??'counted'} · {r.first_publication_week?`${cs?'První ranking':'First ranking'} W${r.first_publication_week.week}`:(cs?'Výsledek pro Closing Ranking bez následujícího týdne':'Closing Ranking result without a following week')} · {r.validity_weeks} {cs?'týdnů':'weeks'} · <code>{r.source_fingerprint}</code></p>)}<button onClick={()=>setContributions(null)}>{cs?'Zavřít':'Close'}</button></aside>}
        <details><summary>{cs?'Aktuální stav hráče':'Current player state'}</summary>
          <select aria-label="Tour player state" value={player} disabled={busy} onChange={e=>{
            const id=e.target.value;setPlayer(id);setPlayerDetail(null);const request=++detailRequest.current,stamp=epoch.current
            if(!id)return
            void inspectCalendarTourPlayer(runId,branchId,id).then(detail=>{
              if(epoch.current!==stamp||request!==detailRequest.current)return
              if(detail.run_id!==runId||detail.branch_id!==branchId||detail.saved_head_revision_id!==view.saved_head_revision_id||detail.checkpoint_fingerprint!==view.checkpoint_fingerprint||detail.record.player_id!==id)throw Error('Player state source changed; refresh Tour')
              setPlayerDetail(detail)
            }).catch(e=>{if(epoch.current===stamp&&request===detailRequest.current)setError(formatApiError(e))})
          }}><option value="">{cs?'Vyberte hráče':'Select player'}</option>{view.players.map(p=><option key={p.player_id} value={p.player_id}>{p.name}</option>)}</select>
          {playerDetail&&<><p>{cs?'Věk / stav':'Age / status'}: {playerDetail.lifecycle?.age} / {playerDetail.lifecycle?.status} · Form: {playerDetail.record.current_form} · {cs?'Rozehranost':'Sharpness'}: {playerDetail.record.match_sharpness} · {cs?'Únava':'Fatigue'}: {playerDetail.record.long_term_fatigue}</p><table aria-label="Current 57 attributes"><tbody>{playerDetail.record.attributes.map(([name,value])=><tr key={name}><th>{name}</th><td>{value}</td></tr>)}</tbody></table></>}
        </details>
        <Link to={`/admin/runs/${encodeURIComponent(runId)}/branches?branch=${encodeURIComponent(branchId)}`}>{cs?'Uložená historie a obnova':'Saved history and restore'}</Link>
      </>}
      {review&&<section aria-label="Tour command review"><h3>{cs?'Kontrola operace':'Operation review'}: {review.command.action}</h3>
        {'admitted_player_ids' in review.impact&&Array.isArray(review.impact.admitted_player_ids)&&review.impact.admitted_player_ids.length>0&&<p>{cs?'Nově přijímaní hráči':'Newly admitted players'}: {review.impact.admitted_player_ids.join(', ')}</p>}
        <p>HEAD: <code>{review.command.expected_saved_head}</code></p>
        {review.command.action==='initialize'&&review.command.data.best_n===14&&
          <p>{cs?'Počet započítávaných výsledků':'Results counted toward ranking'}: Best 14</p>}
        {review.impact.selected_match_ids&&<p>Simulation Slot {review.impact.slot} · {cs?'Vybrané zápasy':'Selected matches'}: {review.impact.selected_match_ids.join(', ')} · {cs?'Zbývá před operací':'Remaining before operation'}: {review.impact.remaining}</p>}
        {review.command.action==='create-edition'&&review.command.data.edition_id===atpNextGenEditionId&&
          <p>{cs?'17.–21. prosince 2025 · 2 skupiny po 4 · semifinále a finále · bez rankingových bodů':'17–21 December 2025 · 2 groups of 4 · semifinals and final · no ranking points'}</p>}
        {review.command.action==='create-edition'&&Boolean(review.command.data.group_configuration)&&<p>
          {cs?'Body za odehranou výhru ve skupině se přičtou k bodům z pavouku':'Points per played group win are added to the knockout component'}: {String((review.command.data.group_configuration as {played_group_win_points:number}).played_group_win_points)}
        </p>}
        {review.command.action==='create-edition'&&<p>{String(review.command.data.name)} · W{String((review.command.data.week as {week:number}).week)} · {cs?'Účastníci':'Participants'}: {String(review.command.data.main_entrant_count)} · {Object.entries(review.command.data.point_table as Record<string,number>).map(([k,v])=>`${cs?stageLabels[k]:k} ${v}`).join(' · ')}</p>}
        {review.command.action==='submit'&&<p>{cs?'Přihlášky':'Applications'}: {(review.command.data.player_ids as string[]).map(id=>names.get(id)??id).join(', ')}</p>}
        {review.impact.approved_field&&<p>{cs?'Schválený field':'Approved field'}: {review.impact.approved_field.direct_main_player_ids.map(id=>names.get(id)??id).join(', ')}</p>}
        {review.impact.draw&&<ol>{tourDrawSlots(review.impact.draw).map(s=><li key={s.player_id??`slot:${s.slot_index}`}>{s.player_id?(names.get(s.player_id)??s.player_id):('placeholder_id' in s?s.placeholder_id:null)??(cs?'Volný los':'BYE')}</li>)}</ol>}
        {review.impact.entrant_ids&&<p>{cs?'Účastníci podle uloženého losu':'Participants from Saved draw'}: {review.impact.entrant_ids.map(id=>names.get(id)??id).join(', ')}</p>}
        {review.impact.results&&<p>{cs?'Výsledné body':'Result points'}: {review.impact.results.map(r=>`${names.get(r.player_id)??r.player_id}: ${tourPointLabel(r,cs)}`).join(' · ')}</p>}
        {review.impact.ranking&&<p>{cs?'Nový týden':'New week'}: {review.impact.target_week?.season_index!==undefined? `${review.impact.target_week.season_index+1}/W${review.impact.target_week.week}`:review.impact.target_week?.week} · {cs?'Klasifikovaní hráči':'Classified players'}: {review.impact.ranking.rows.length} · {cs?'Změnění hráči':'Changed players'}: {review.impact.sporting?.changed_player_count} · {cs?'Změny atributů':'Attribute changes'}: {review.impact.sporting?.attribute_change_count}</p>}
        {review.impact.sporting?.changes&&<details><summary>{cs?'Dopady na hráče':'Player impacts'}</summary><table><thead><tr><th>{cs?'Hráč':'Player'}</th><th>{cs?'Změny atributů':'Attribute changes'}</th><th>Form</th><th>{cs?'Rozehranost':'Sharpness'}</th><th>{cs?'Únava':'Fatigue'}</th></tr></thead><tbody>{review.impact.sporting.changes.map(p=><tr key={p.player_id}><td>{names.get(p.player_id)??p.player_id}</td><td>{p.changed_attributes}</td><td>{p.form_before} → {p.form_after}</td><td>{p.sharpness_before} → {p.sharpness_after}</td><td>{p.fatigue_before} → {p.fatigue_after}</td></tr>)}</tbody></table></details>}
        <label><input aria-label="Confirm Tour command" type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>{review.command.action==='season-transition'?(cs?'Výslovně potvrzuji přechod do další sezóny podle těchto uložených vstupů.':'I explicitly confirm the next season using these saved inputs.'):(cs?'Potvrzuji tuto operaci nad zobrazeným vstupem.':'I confirm this operation over the displayed inputs.')}</label>
        <button disabled={busy||!consent||
          (review.command.action==='initialize'&&review.command.data.best_n===14&&!useBest14)}
          onClick={()=>void perform('commit')}>{cs?'Provést potvrzenou operaci':'Execute confirmed operation'}</button></section>}
      {view.state&&!view.saved&&<><label><input aria-label="Confirm Tour Save" type="checkbox" checked={saveConsent} onChange={e=>setSaveConsent(e.target.checked)}/>{cs?'Uložit společně Tour, sportovní stav a ranking.':'Save Tour, sporting state and ranking together.'}</label><button disabled={busy||!saveConsent} onClick={()=>void perform('save')}>{cs?'Ruční Save Tour':'Manual Tour Save'}</button></>}
    </>}
  </section>
}
