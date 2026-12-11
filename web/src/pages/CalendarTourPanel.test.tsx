import {act,fireEvent,render,screen,within} from '@testing-library/react'
import {StrictMode} from 'react'
import {QueryClient,QueryClientProvider,useQuery} from '@tanstack/react-query'
import {MemoryRouter} from 'react-router-dom'
import {beforeEach,describe,expect,it,vi} from 'vitest'
import {LanguageProvider} from '../i18n/LanguageContext'
import {CalendarTourPanel} from './CalendarTourPanel'
import type {TourCommand,TourPreview,TourView} from '../api/calendarTour'

const api=vi.hoisted(()=>({inspectCalendarTour:vi.fn(),getRunCalendarPopulation:vi.fn(),previewCalendarTour:vi.fn(),previewATPNextGenEdition:vi.fn(),executeCalendarTour:vi.fn(),saveCalendarTour:vi.fn(),replayCalendarContinuation:vi.fn(),inspectCalendarTourSeason:vi.fn(),inspectCalendarTourRecords:vi.fn(),inspectNativeTourProspectIntake:vi.fn(),previewCalendarTourNativeBirthSporting:vi.fn()}))
vi.mock('../api/client',()=>({...api,ApiError:class ApiError extends Error { status=400 }}))
const view=(run='r',branch='b'):TourView=>({schema_version:'calendar_tour_inspection.v1',run_id:run,branch_id:branch,saved_head_revision_id:'head',draft_version:1,checkpoint_fingerprint:'a'.repeat(64),tour_fingerprint:null,saved:false,can_initialize:true,players:[],transition_blockers:['tour_authority_missing'],season_transition_blockers:['tour_authority_missing'],saved_completed_seasons:[],edition_evidence:{},state:null})
const panel=(run='r',branch='b')=><QueryClientProvider client={new QueryClient()}><MemoryRouter><LanguageProvider><CalendarTourPanel runId={run} branchId={branch} head="head"/></LanguageProvider></MemoryRouter></QueryClientProvider>
const preview=(c:TourCommand):TourPreview=>({schema_version:'calendar_tour_command_preview.v1',run_id:'r',branch_id:'b',command:c,preview_fingerprint:'f'.repeat(64),impact:{}})

describe('configured Tour consent (HTTP boundary mocked)',()=>{
  beforeEach(()=>{vi.clearAllMocks();localStorage.setItem('squash-engine-language-v1','en');api.inspectCalendarTour.mockImplementation((r,b)=>Promise.resolve(view(r,b)))})
  const historicalClock={schema_version:'run_calendar.v1',weeks_per_year:52,
    season_start_year_week:1,start_year:1990,season_count:3} as const
  const historicalPopulation=(world:string)=>({
    fingerprint:'a'.repeat(64),lifecycle_fingerprint:'b'.repeat(64),sporting_execution_supported:false,
    state:{schema_version:'initial_world_state.v2',run_id:'r',branch_id:'b',run_calendar:historicalClock,
      world_package_id:world,players:[{player_id:'p1',name:'Alex',birth_year:1970,birth_year_week:1,
        age_years_at_season_start:20,age_weeks_at_season_start:1040,active_status:'active'}]},
  })

  it('reviews explicit Best 14 only for the historical ATP Earth population and requires fresh consent',async()=>{
    api.inspectCalendarTour.mockResolvedValue({...view(),run_calendar:historicalClock})
    api.getRunCalendarPopulation.mockResolvedValue(historicalPopulation('atp_earth'))
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    api.executeCalendarTour.mockResolvedValue({result:{}})
    render(panel())
    const choice=await screen.findByRole('checkbox',{name:'Use Best 14 to initialize ATP Earth Tour'})
    expect(choice).not.toBeChecked()
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'ATP ranking trial'}})
    const reviewButton=screen.getByRole('button',{name:'Review Tour initialization'})
    fireEvent.click(reviewButton)
    fireEvent.click(await screen.findByLabelText('Confirm Tour command'))
    expect(api.previewCalendarTour.mock.calls[0]?.[2].data).toEqual({})

    fireEvent.click(choice)
    expect(screen.queryByLabelText('Confirm Tour command')).not.toBeInTheDocument()
    fireEvent.click(reviewButton)
    const reviewed=await screen.findByLabelText('Tour command review')
    expect(reviewed).toHaveTextContent('Results counted toward ranking: Best 14')
    expect(api.previewCalendarTour.mock.calls[1]?.[2].data).toEqual({best_n:14})
    expect(screen.getByRole('button',{name:'Execute confirmed operation'})).toBeDisabled()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()

    fireEvent.click(screen.getByLabelText('Confirm Tour command'))
    fireEvent.click(screen.getByRole('button',{name:'Execute confirmed operation'}))
    expect(api.executeCalendarTour).toHaveBeenCalledWith(
      'r','b',expect.objectContaining({data:{best_n:14}}),'f'.repeat(64),true,
    )
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })

  it('keeps the existing initialization payload for a non-ATP World in the same W52 years',async()=>{
    api.inspectCalendarTour.mockResolvedValue({...view(),run_calendar:historicalClock})
    api.getRunCalendarPopulation.mockResolvedValue(historicalPopulation('fifa_earth'))
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    render(panel())
    const reviewButton=await screen.findByRole('button',{name:'Review Tour initialization'})
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Ordinary initialization'}})
    fireEvent.click(reviewButton)
    await screen.findByLabelText('Confirm Tour command')
    expect(api.getRunCalendarPopulation).toHaveBeenCalledWith('r','b')
    expect(screen.queryByRole('checkbox',{name:'Use Best 14 to initialize ATP Earth Tour'})).not.toBeInTheDocument()
    expect(api.previewCalendarTour.mock.calls[0]?.[2].data).toEqual({})
  })

  const slotView=(run='r',branch='b'):TourView=>({...view(run,branch),saved:true,sporting_saved:true,tour_fingerprint:'c'.repeat(64),next_slot:{schema_version:'calendar_global_slot_inspection.v1',number:14,snapshot_fingerprint:null,completed:0,remaining:2,matches:[{edition_id:'a',match_id:'a:sf1',player_a_id:'p1',player_b_id:'p2',completed:false},{edition_id:'b',match_id:'b:sf1',player_a_id:'p3',player_b_id:'p4',completed:false}]},state:{week:{calendar:{schema_version:'run_calendar.v1',weeks_per_year:80,season_start_year_week:80,start_year:2030,season_count:2},season_index:0,week:4},editions:[],rankings:[],transitions:[]}})

  it.each(['en','cs'])('consumes an immutable canonical Saved draw and confirms its real terminal in %s',async language=>{
    localStorage.setItem('squash-engine-language-v1',language)
    const current=slotView(),week=current.state!.week
    current.state!.editions=[{edition:{schema_version:'calendar_tournament_edition.v4',edition_id:'canonical',name:'Canonical Q/Main',week,announcement_week:{...week,week:3},start_slot:1,main_entrant_count:32,ranked:false,point_table:{},validity_weeks:80},submissions:[],field:null,
      draw:{main:{slots:[{slot_index:1,player_id:'p1'},{slot_index:2,player_id:null,placeholder_id:'Q1'},{slot_index:3,player_id:null,entrant_kind:'bye'}]}},
      canonical_binding:{saved_revision_id:'original-source',draw_input:{qualification_player_ids:['p3','p4']},schedule:{qualification:[1,2,3],main:[4,5,6,7,8]}},tournament_fingerprint:'d'.repeat(64),result_confirmed:false}]
    current.edition_evidence.canonical={results:[],matches:[{match_id:'canonical:main:R5-N1',slot:8,player_a_id:'p1',player_b_id:'p2',winner_player_id:'p1',rally_count:120}]}
    api.inspectCalendarTour.mockResolvedValue(current)
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    render(panel());await screen.findByRole('heading',{name:/Canonical Q\/Main/})
    expect(screen.queryByLabelText('Tour applicants canonical')).not.toBeInTheDocument()
    expect(screen.queryByRole('button',{name:language==='cs'?'Zkontrolovat schválení':'Review approval'})).not.toBeInTheDocument()
    expect(screen.getByText('Q1')).toBeInTheDocument()
    expect(screen.getByText(language==='cs'?/Kvalifikace a hlavní los bez bodů do žebříčku/:/Unranked qualification and Main/)).toBeInTheDocument()
    expect(screen.getByText(language==='cs'?'Volný los':'BYE')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Independent terminal confirmation'}})
    fireEvent.click(screen.getByRole('button',{name:language==='cs'?'Zkontrolovat výsledky':'Review results'}))
    await screen.findByLabelText('Confirm Tour command')
    expect(api.previewCalendarTour.mock.calls[api.previewCalendarTour.mock.calls.length-1]?.[2]).toMatchObject({action:'confirm-result',edition_id:'canonical'})
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })

  it.each(['en','cs'])('shows qualification and Main points before confirming a Ranked result in %s',async language=>{
    localStorage.setItem('squash-engine-language-v1',language)
    const cs=language==='cs',current=slotView(),week=current.state!.week
    current.players=[{player_id:'p1',name:'Alex'},{player_id:'p2',name:'Robin'}]
    current.state!.editions=[{edition:{schema_version:'calendar_tournament_edition.v4',edition_id:'ranked',name:'Ranked Gold',week,announcement_week:{...week,week:3},start_slot:1,main_entrant_count:24,ranked:true,point_table:{champion:100,qualification_winner:17,qualification_final:11},validity_weeks:61},submissions:[],field:null,
      draw:{main:{slots:[{slot_index:1,player_id:'p1'},{slot_index:2,player_id:null,placeholder_id:'Q1'}]}},
      canonical_binding:{saved_revision_id:'original-source',draw_input:{qualification_player_ids:['p1','p2']},schedule:{qualification:[1,2],main:[4,5,6,7,8]}},tournament_fingerprint:'d'.repeat(64),result_confirmed:false}]
    const result={edition_id:'ranked',validity_weeks:61,completed_week:{season_index:0,week:4},first_publication_week:{season_index:0,week:5}}
    const awards=[
      {...result,player_id:'p1',source_fingerprint:'1'.repeat(64),main_points:100,qualification_points:17,stage:'champion'},
      {...result,player_id:'p2',source_fingerprint:'2'.repeat(64),main_points:0,qualification_points:11,stage:'qualification_final'},
    ]
    current.edition_evidence.ranked={results:awards,matches:[]}
    api.inspectCalendarTour.mockResolvedValue(current)
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve({...preview(c),impact:{results:awards}}))
    render(panel())
    const table=await screen.findByRole('table',{name:'Edition results ranked'})
    expect(screen.getByText(cs?/Kvalifikace a hlavní los s body do žebříčku/:/Ranked qualification and Main/)).toBeInTheDocument()
    expect(screen.queryByText(cs?/bez bodů do žebříčku/:/Unranked qualification and Main/)).not.toBeInTheDocument()
    const total=cs?'117 (kvalifikace 17 + hlavní los 100)':'117 (qualification 17 + main draw 100)'
    const qualification=cs?'11 (kvalifikace 11 + hlavní los 0)':'11 (qualification 11 + main draw 0)'
    expect(within(table).getByRole('row',{name:/Alex/})).toHaveTextContent(total)
    expect(within(table).getByRole('row',{name:/Robin/})).toHaveTextContent(qualification)
    expect(within(table).getByText(cs?'Finále kvalifikace':'Qualification final')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Verify both awards'}})
    fireEvent.click(screen.getByRole('button',{name:cs?'Zkontrolovat výsledky':'Review results'}))
    await screen.findByLabelText('Confirm Tour command')
    const review=screen.getByLabelText('Tour command review')
    expect(review).toHaveTextContent(`Alex: ${total}`)
    expect(review).toHaveTextContent(`Robin: ${qualification}`)
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })

  it.each(['en','cs'])('reviews an explicit group withdrawal without mutation or Save in %s',async language=>{
    localStorage.setItem('squash-engine-language-v1',language)
    const current=slotView()
    current.state!.editions=[{edition:{schema_version:'calendar_tournament_edition.v3',
      edition_id:'groups',name:'Groups',week:current.state!.week,announcement_week:current.state!.week,
      start_slot:1,main_entrant_count:4,point_table:{},validity_weeks:80},submissions:[],
      field:{direct_main_player_ids:['p1','p2','p3','p4'],below_qualification_cut_player_ids:[]},
      draw:{topology:{group_slots:[{group_index:1,slot_index:1,player_id:'p1'}]}},
      tournament_fingerprint:null,result_confirmed:false}]
    current.groups={groups:{standings:null,tie_case:null,bracket:null,withdrawal_available_player_ids:['p1']}}
    api.inspectCalendarTour.mockResolvedValue(current)
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    render(panel());await screen.findByLabelText('Withdraw player groups')
    const button=screen.getByRole('button',{name:language==='cs'?'Zkontrolovat odstoupení':'Review withdrawal'})
    expect(button).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Reviewed withdrawal'}})
    fireEvent.change(screen.getByLabelText('Withdraw player groups'),{target:{value:'p1'}})
    fireEvent.change(screen.getByLabelText('Withdrawal reason groups'),{target:{value:'illness'}})
    fireEvent.change(screen.getByLabelText('Withdrawal note groups'),{target:{value:'A reviewed note'}})
    expect(api.previewCalendarTour).not.toHaveBeenCalled()
    fireEvent.click(button);await screen.findByLabelText('Confirm Tour command')
    expect(api.previewCalendarTour.mock.calls[0][2]).toMatchObject({action:'withdraw-group',edition_id:'groups',
      data:{player_id:'p1',reason_category:'illness',note:'A reviewed note'}})
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
    fireEvent.change(screen.getByLabelText('Withdrawal note groups'),{target:{value:'Changed reason'}})
    expect(screen.queryByLabelText('Confirm Tour command')).not.toBeInTheDocument()
  })

  it.each(['en','cs'])('blocks slot execution while a group tie awaits review in %s',async language=>{
    localStorage.setItem('squash-engine-language-v1',language)
    const current=slotView()
    current.next_slot!.blockers=['group_tie_resolution_required:groups']
    api.inspectCalendarTour.mockResolvedValue(current)
    render(panel());await screen.findByLabelText('Global slot match')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Reviewed slot'}})
    const nextSlot=screen.getByRole('button',{name:language==='cs'?'Zkontrolovat Next Slot':'Review Next Slot'})
    const nextMatch=screen.getByRole('button',{name:language==='cs'?'Zkontrolovat Next Match':'Review Next Match'})
    expect(nextSlot).toBeDisabled();expect(nextMatch).toBeDisabled()
    expect(screen.getByRole('alert')).toHaveTextContent('group_tie_resolution_required:groups')
    fireEvent.click(nextSlot);fireEvent.click(nextMatch)
    expect(api.previewCalendarTour).not.toHaveBeenCalled()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it('uses the verified post-write inspection without another full Tour read or implicit Save',async()=>{
    const current=slotView()
    const next={...current,saved:false,checkpoint_fingerprint:'d'.repeat(64)}
    api.inspectCalendarTour.mockResolvedValue(current)
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    api.executeCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve({schema_version:'calendar_tour_execution_inspection.v1',result:{command_id:c.command_id,action:c.action},inspection:next}))
    render(panel());await screen.findByLabelText('Global slot match')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Verified post-write state'}})
    fireEvent.click(screen.getByRole('button',{name:'Review Next Slot'}))
    await screen.findByLabelText('Confirm Tour command')
    fireEvent.click(screen.getByLabelText('Confirm Tour command'))
    fireEvent.click(screen.getByRole('button',{name:'Execute confirmed operation'}))
    await screen.findByText('Change is in Working Draft. Save manually.')
    expect(api.executeCalendarTour.mock.calls[0][4]).toBe(true)
    expect(api.inspectCalendarTour).toHaveBeenCalledTimes(1)
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it.each(['foreign Run','changed Saved HEAD','different command','unknown envelope'])('rejects %s in the post-write inspection',async(problem)=>{
    const current=slotView()
    api.inspectCalendarTour.mockResolvedValue(current)
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    api.executeCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve({
      schema_version:problem==='unknown envelope'?'unexpected.v1':'calendar_tour_execution_inspection.v1',
      result:{command_id:problem==='different command'?'foreign-command':c.command_id,action:c.action},
      inspection:{...current,saved:false,
        run_id:problem==='foreign Run'?'foreign':current.run_id,
        saved_head_revision_id:problem==='changed Saved HEAD'?'foreign-head':current.saved_head_revision_id},
    }))
    render(panel());await screen.findByLabelText('Global slot match')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Reviewed frozen input'}})
    fireEvent.click(screen.getByRole('button',{name:'Review Next Slot'}))
    await screen.findByLabelText('Confirm Tour command')
    fireEvent.click(screen.getByLabelText('Confirm Tour command'))
    fireEvent.click(screen.getByRole('button',{name:'Execute confirmed operation'}))
    await screen.findByRole('alert')
    expect(screen.queryByText('Change is in Working Draft. Save manually.')).not.toBeInTheDocument()
    expect(api.inspectCalendarTour).toHaveBeenCalledTimes(1)
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it('selects an independent match in the shared slot and retains the exact confirmed request after a lost reply',async()=>{
    api.inspectCalendarTour.mockResolvedValue(slotView())
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    api.executeCalendarTour.mockRejectedValueOnce(Error('Lost actual response')).mockResolvedValue({})
    render(panel());await screen.findByLabelText('Global slot match')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Independent match review'}})
    fireEvent.change(screen.getByLabelText('Global slot match'),{target:{value:'b:sf1'}})
    fireEvent.click(screen.getByRole('button',{name:'Review Next Match'}))
    await screen.findByLabelText('Confirm Tour command')
    fireEvent.click(screen.getByLabelText('Confirm Tour command'))
    fireEvent.click(screen.getByRole('button',{name:'Execute confirmed operation'}))
    await screen.findByRole('alert')
    expect(api.executeCalendarTour.mock.calls[0][2]).toMatchObject({action:'next-match',edition_id:null,data:{match_id:'b:sf1'}})
    const original=api.executeCalendarTour.mock.calls[0]
    fireEvent.click(screen.getByRole('button',{name:'Execute confirmed operation'}))
    await act(async()=>{})
    expect(api.executeCalendarTour.mock.calls[1]).toEqual(original)
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it('does not apply a late shared-slot reply or redirect its confirmed request after the Run changes',async()=>{
    let finish!:(v:unknown)=>void
    api.inspectCalendarTour.mockImplementation((r,b)=>Promise.resolve(slotView(r,b)))
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve({...preview(c),run_id:'r',branch_id:'b'}))
    api.executeCalendarTour.mockImplementation(()=>new Promise(resolve=>{finish=resolve}))
    const page=render(panel());await screen.findByLabelText('Global slot match')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Frozen original source'}})
    fireEvent.click(screen.getByRole('button',{name:'Review Next Slot'}))
    await screen.findByLabelText('Confirm Tour command')
    fireEvent.click(screen.getByLabelText('Confirm Tour command'))
    fireEvent.click(screen.getByRole('button',{name:'Execute confirmed operation'}))
    page.rerender(panel('other'))
    await act(async()=>finish({}))
    expect(api.executeCalendarTour).toHaveBeenCalledTimes(1)
    expect(api.executeCalendarTour.mock.calls[0].slice(0,2)).toEqual(['r','b'])
    expect(screen.queryByText('Change is in Working Draft. Save manually.')).not.toBeInTheDocument()
  })
  it('renders verified next-week prospect source without writing to Tour',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:35,start_year:2030,season_count:3}
    api.inspectCalendarTour.mockResolvedValue({...view(),saved:true,tour_fingerprint:'c'.repeat(64),checkpoint_fingerprint:'a'.repeat(64),state:{week:{calendar,season_index:0,week:2},editions:[],rankings:[],transitions:[]}})
    api.inspectNativeTourProspectIntake.mockResolvedValue({schema_version:'native_tour_prospect_intake_preflight.v1',run_id:'r',branch_id:'b',saved_head_revision_id:'head',checkpoint_fingerprint:'a'.repeat(64),preflight_fingerprint:'f'.repeat(64),source_fingerprint:'c'.repeat(64),target_week:{season_index:0,week:3},due:[{player_id:'new-prospect',display_name:'Young Player',country_code:'CZE',profile_fingerprint:'d'.repeat(64)}],due_count:1,problems:[],blocked:true,native_activation_supported:false})
    render(panel());await screen.findByRole('button',{name:'Check next-week prospects'})
    fireEvent.click(screen.getByRole('button',{name:'Check next-week prospects'}))
    const section=await screen.findByLabelText('Verified next-week prospect intake')
    expect(section).toHaveTextContent('Young Player')
    expect(section).toHaveTextContent('S1/W3')
    expect(section).toHaveTextContent('This component check does not activate players')
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
  })
  it('keeps unsupported competition disabled on a real v3 authority shape',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:1,start_year:2030,season_count:3}
    api.inspectCalendarTour.mockResolvedValue({...view(),saved:true,tour_fingerprint:'b'.repeat(64),transition_blockers:[],state:{schema_version:'calendar_tour_authority.v3',week:{calendar,season_index:0,week:3},editions:[],rankings:[],transitions:[]}})
    render(panel());await screen.findByLabelText('Tour operation reason')
    fireEvent.click(screen.getByText('New Tournament Edition'))
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Reviewed'}})
    fireEvent.change(screen.getByLabelText('Tour Edition ID'),{target:{value:'new-edition'}})
    fireEvent.change(screen.getByLabelText('Tour Edition name'),{target:{value:'Unsupported'}})
    expect(screen.getByRole('button',{name:'Review new Edition'})).toBeDisabled()
    expect(screen.queryByRole('button',{name:'Check next-week prospects'})).not.toBeInTheDocument()
    expect(screen.getByRole('button',{name:'Check transition capability'})).toBeEnabled()
    expect(screen.getByRole('button',{name:'Review Week Transition'})).toBeEnabled()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
  })
  it('reviews a new Edition after real native capability without auto executing or saving (component)',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:1,start_year:2030,season_count:3}
    api.inspectCalendarTour.mockResolvedValue({...view(),saved:true,sporting_saved:true,post_birth_competition_supported:true,tour_fingerprint:'b'.repeat(64),transition_blockers:[],state:{schema_version:'calendar_tour_authority.v3',week:{calendar,season_index:0,week:3},editions:[],rankings:[],transitions:[]}})
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    render(panel());await screen.findByLabelText('Tour operation reason')
    fireEvent.click(screen.getByText('New Tournament Edition'))
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Review genuine admitted population'}})
    fireEvent.change(screen.getByLabelText('Tour Edition ID'),{target:{value:'native-new'}})
    fireEvent.change(screen.getByLabelText('Tour Edition name'),{target:{value:'Admitted Tour'}})
    expect(screen.getByRole('button',{name:'Review new Edition'})).toBeEnabled()
    fireEvent.click(screen.getByRole('button',{name:'Review new Edition'}))
    await screen.findByLabelText('Confirm Tour command')
    expect(api.previewCalendarTour.mock.calls[0][2].action).toBe('create-edition')
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
    expect(screen.queryByRole('button',{name:'Check next-week prospects'})).not.toBeInTheDocument()
  })
  it('requires separate explicit command consent and never saves automatically',async()=>{
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    api.executeCalendarTour.mockResolvedValue({})
    render(panel());await screen.findByLabelText('Tour operation reason')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Reviewed native Tour'}})
    fireEvent.click(screen.getByRole('button',{name:'Review Tour initialization'}))
    await screen.findByLabelText('Confirm Tour command')
    expect(screen.getByRole('button',{name:'Execute confirmed operation'})).toBeDisabled()
    fireEvent.click(screen.getByLabelText('Confirm Tour command'))
    fireEvent.click(screen.getByRole('button',{name:'Execute confirmed operation'}))
    await act(async()=>{})
    expect(api.executeCalendarTour).toHaveBeenCalledTimes(1)
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it('drops a delayed review after its decisive input changes',async()=>{
    let resolve!:(p:TourPreview)=>void,cmd!:TourCommand
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>{cmd=c;return new Promise(r=>{resolve=r})})
    render(panel());await screen.findByLabelText('Tour operation reason')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'First input'}})
    fireEvent.click(screen.getByRole('button',{name:'Review Tour initialization'}))
    await act(async()=>{})
    fireEvent.change(screen.getByLabelText('Tour seed'),{target:{value:'232'}})
    await act(async()=>resolve(preview(cmd)))
    expect(screen.queryByLabelText('Confirm Tour command')).not.toBeInTheDocument()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
  })
  it('dispatches one StrictMode mount read and keeps its command review independently pending',async()=>{
    let finishPreview!:(v:TourPreview)=>void,command!:TourCommand
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>{command=c;return new Promise(r=>{finishPreview=r})})
    render(<StrictMode>{panel()}</StrictMode>)
    await screen.findByLabelText('Tour operation reason')
    expect(api.inspectCalendarTour).toHaveBeenCalledTimes(1)
    expect(api.inspectCalendarTour.mock.calls[0][2].aborted).toBe(false)
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Current review'}})
    fireEvent.click(screen.getByRole('button',{name:'Review Tour initialization'}))
    expect(screen.getByRole('button',{name:'Refresh state'})).toBeDisabled()
    await act(async()=>finishPreview(preview(command)))
    await screen.findByLabelText('Confirm Tour command')
    expect(screen.getByRole('button',{name:'Review Tour initialization'})).toBeEnabled()
  })
  it('does not revive responses after switching Run A→B→A',async()=>{
    let resolve!:(v:TourView)=>void
    api.inspectCalendarTour.mockReturnValueOnce(new Promise(r=>{resolve=r})).mockImplementation((r,b)=>Promise.resolve(view(r,b)))
    const page=render(panel());await act(async()=>{})
    page.rerender(panel('other'));page.rerender(panel())
    await screen.findByLabelText('Tour operation reason')
    await act(async()=>resolve({...view(),can_initialize:false}))
    expect(api.inspectCalendarTour.mock.calls[0][2].aborted).toBe(true)
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Current input'}})
    expect(screen.getByRole('button',{name:'Review Tour initialization'})).toBeEnabled()
  })
  it.each([false,true])('reads or safely hands off the confirmed Save when complete-payload continuity is %s',async(continuity)=>{
    let serverHead='head'
    const state={week:{calendar:{schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:35,start_year:2030,season_count:3},season_index:0,week:2},editions:[],rankings:[],transitions:[]}
    api.inspectCalendarTour.mockImplementation(()=>Promise.resolve({...view(),state,tour_fingerprint:'c'.repeat(64),saved:serverHead==='saved',saved_head_revision_id:serverHead,save_projection_fingerprint:continuity?'e'.repeat(64):null}))
    api.saveCalendarTour.mockImplementation(()=>{serverHead='saved';return Promise.resolve({schema_version:'calendar_tour_save_receipt.v1',run_id:'r',branch_id:'b',saved_revision:{revision_id:'saved',run_id:'r',branch_id:'b',content_hash:'d'.repeat(64)},
      working_draft:{status:'clean',change_count:0,draft_version:2,base_saved_revision_id:'saved'},
      saved_projection:continuity?{schema_version:'calendar_tour_saved_projection.v1',payload_fingerprint:'e'.repeat(64),run_id:'r',branch_id:'b',previous_saved_head_revision_id:'head',saved_head_revision_id:'saved',draft_version:2,checkpoint_fingerprint:'a'.repeat(64),tour_fingerprint:'c'.repeat(64)}:null})})
    function Host(){
      const {data}=useQuery({queryKey:['admin-run-branches','r'],queryFn:async()=>({run_branches:[{branch_id:'b',run_id:'r',saved_head_revision_id:serverHead}]})})
      return data?<CalendarTourPanel runId="r" branchId="b" head={data.run_branches[0].saved_head_revision_id}/>:null
    }
    render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><LanguageProvider><Host/></LanguageProvider></MemoryRouter></QueryClientProvider>)
    await screen.findByLabelText('Confirm Tour Save')
    fireEvent.click(screen.getByLabelText('Confirm Tour Save'))
    fireEvent.click(screen.getByRole('button',{name:'Manual Tour Save'}))
    await screen.findByText(/State: Saved/)
    expect(api.inspectCalendarTour).toHaveBeenCalledTimes(continuity?1:2)
    expect(api.saveCalendarTour).toHaveBeenCalledTimes(1)
  })
  it('reviews and explicitly confirms a terminal Season Transition without implicit Save',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:4,season_start_year_week:2,start_year:2030,season_count:3}
    const terminal:TourView={...view(),tour_fingerprint:'c'.repeat(64),saved:true,
      transition_blockers:['season_transition_required'],season_transition_blockers:[],
      state:{week:{calendar,season_index:0,week:4},editions:[],rankings:[],transitions:[]}}
    api.inspectCalendarTour.mockResolvedValue(terminal)
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    api.executeCalendarTour.mockResolvedValue({})
    render(panel())
    await screen.findByRole('button',{name:'Review Season Transition'})
    expect(screen.getByRole('button',{name:'Review Week Transition'})).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'End of season 2030'}})
    fireEvent.click(screen.getByRole('button',{name:'Review Season Transition'}))
    await screen.findByLabelText('Confirm Tour command')
    const passed=api.previewCalendarTour.mock.calls[0][2] as TourCommand
    expect(passed.action).toBe('season-transition')
    expect(screen.getByRole('button',{name:'Execute confirmed operation'})).toBeDisabled()
    fireEvent.click(screen.getByLabelText('Confirm Tour command'))
    fireEvent.click(screen.getByRole('button',{name:'Execute confirmed operation'}))
    await act(async()=>{})
    expect(api.executeCalendarTour).toHaveBeenCalledOnce()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })


  it('plans and explicitly reviews next-season Edition without crossing the Run horizon',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:1,start_year:2030,season_count:3}
    const state={week:{calendar,season_index:0,week:51},editions:[],rankings:[],transitions:[]}
    api.inspectCalendarTour.mockResolvedValue({...view(),state,tour_fingerprint:'c'.repeat(64),saved:true})
    api.previewCalendarTour.mockImplementation((_r,_b,c)=>Promise.resolve(preview(c)))
    render(panel())
    await screen.findByLabelText('Tour Edition season')
    expect((screen.getByLabelText('Tour Edition season') as HTMLInputElement).value).toBe('2')
    expect((screen.getByLabelText('Tour Edition week') as HTMLInputElement).value).toBe('1')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Real next-season calendar'}})
    fireEvent.change(screen.getByLabelText('Tour Edition ID'),{target:{value:'new-season-cup'}})
    fireEvent.change(screen.getByLabelText('Tour Edition name'),{target:{value:'Season 2 Cup'}})
    fireEvent.click(screen.getByRole('button',{name:'Review new Edition'}))
    await screen.findByLabelText('Confirm Tour command')
    const cmd=api.previewCalendarTour.mock.calls[0][2] as TourCommand
    expect(cmd.action).toBe('create-edition')
    const scheduled=cmd.data.week as {season_index:number;week:number}
    const announcement=cmd.data.announcement_week as {season_index:number;week:number}
    expect(scheduled).toMatchObject({season_index:1,week:1})
    expect(announcement).toMatchObject({season_index:0,week:52})
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it('prevents Edition review when the future Run horizon has no two available weeks',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:1,start_year:2030,season_count:1}
    api.inspectCalendarTour.mockResolvedValue({...view(),tour_fingerprint:'c'.repeat(64),saved:true,
      state:{week:{calendar,season_index:0,week:51},editions:[],rankings:[],transitions:[]}})
    render(panel())
    await screen.findByLabelText('Tour Edition season')
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'End of horizon'}})
    fireEvent.change(screen.getByLabelText('Tour Edition ID'),{target:{value:'bad-cup'}})
    fireEvent.change(screen.getByLabelText('Tour Edition name'),{target:{value:'Bad Cup'}})
    expect(screen.getByRole('button',{name:'Review new Edition'})).toBeDisabled()
    expect(api.previewCalendarTour).not.toHaveBeenCalled()
  })


  it('shows only Saved completed seasons and validates provenance before rendering',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:4,season_start_year_week:2,start_year:2030,season_count:3}
    const complete={...view(),tour_fingerprint:'c'.repeat(64),saved:true,saved_completed_seasons:[0],
      state:{week:{calendar,season_index:1,week:1},editions:[],rankings:[],transitions:[]}}
    api.inspectCalendarTour.mockResolvedValue(complete)
    const summary={schema_version:'native_tour_signed_season_summary.v1',run_id:'r',branch_id:'b',source_tour_fingerprint:'c'.repeat(64),
      season_index:0,season_label:'2030/2031',weeks_per_season:4,boundary_command_id:'season-1',next_season_index:1,
      completed_edition_count:1,countries:[{country_code:'CZE',titles:1,finals:0,semifinals:1,quarterfinals:0,awarded_points:130,distinct_players:2,edition_appearances:1}],
      editions:[{edition_id:'cup',name:'Cup',week:3,champion_player_id:'a',champion_name:'Alpha',champion_country:'CZE',finalist_player_id:'b',finalist_name:'Beta',finalist_country:'USA',source_tournament_fingerprint:'d'.repeat(64)}],
      players:[],last_week_published_ranking:{week:4,source_fingerprint:'e'.repeat(64),top_players:[]}}
    api.inspectCalendarTourSeason.mockResolvedValue({schema_version:'calendar_tour_season_comparison.v1',run_id:'r',branch_id:'b',saved_head_revision_id:'head',selected:summary,comparison:null,country_deltas:[]})
    render(panel())
    await screen.findByLabelText('Signed season')
    fireEvent.click(screen.getByRole('button',{name:'Load season summary'}))
    await screen.findByLabelText('Verified season summary')
    expect(screen.getByLabelText('Country season comparison')).toHaveTextContent('CZE')
    expect(screen.getByLabelText('Country season comparison')).toHaveTextContent('130')
    expect(api.inspectCalendarTourSeason).toHaveBeenCalledWith('r','b',0,null)
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it('does not present an unsaved or pending season as Signed history',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:4,season_start_year_week:2,start_year:2030,season_count:3}
    api.inspectCalendarTour.mockResolvedValue({...view(),saved:false,saved_completed_seasons:[],tour_fingerprint:'c'.repeat(64),
      state:{week:{calendar,season_index:1,week:1},editions:[],rankings:[],transitions:[]}})
    render(panel())
    await screen.findByLabelText('Tour operation reason')
    expect(screen.queryByLabelText('Signed season')).not.toBeInTheDocument()
    expect(api.inspectCalendarTourSeason).not.toHaveBeenCalled()
  })


  it('reads only Signed career records with selected national and historical filters',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:4,season_start_year_week:2,start_year:2030,season_count:3}
    api.inspectCalendarTour.mockResolvedValue({...view(),saved:true,saved_completed_seasons:[0,1],tour_fingerprint:'c'.repeat(64),
      state:{week:{calendar,season_index:2,week:1},editions:[],rankings:[],transitions:[]}})
    const item=(scope:'player'|'country',metric:'titles'|'finals'|'awarded_points')=>({
      record_id:`native_tour.${scope}.${metric}.v1`,scope,metric,value:metric==='titles'?2:0,
      holders:metric==='titles'?[{entity_id:'player-a',label:'Alpha',country_code:'CZE',titles:2,finals:0,awarded_points:230}]:[],
      holder_history:metric==='titles'?[{season_index:1,season_label:'S2',record_value:2,holder_ids:['player-b'],holder_labels:['Former Champion'],change:'improved',boundary_command_id:'close-1'}]:[],
      leaderboard:metric==='titles'?[{entity_id:'player-a',label:'Alpha',country_code:'CZE',titles:2,finals:0,awarded_points:230,rank:1}]:[],
      leaderboard_total:metric==='titles'?1:0
    })
    api.inspectCalendarTourRecords.mockResolvedValue({
      schema_version:'calendar_tour_signed_records_response.v1',run_id:'r',branch_id:'b',
      saved_head_revision_id:'head',source_tour_fingerprint:'c'.repeat(64),
      as_of_season_index:1,from_season_index:0,country_code:'CZE',leaderboard_limit:20,
      completed_seasons:[0,1],completed_edition_count:2,source_seasons:[],
      records:(['player','country'] as const).flatMap(scope=>(['titles','finals','awarded_points'] as const).map(metric=>item(scope,metric)))
    })
    render(panel())
    await screen.findByLabelText('Records as of season')
    fireEvent.change(screen.getByLabelText('Records country'),{target:{value:'cze'}})
    expect((screen.getByLabelText('Records country') as HTMLInputElement).value).toBe('CZE')
    fireEvent.click(screen.getByRole('button',{name:'Load historical records'}))
    await screen.findByLabelText('Verified career records')
    expect(screen.getByLabelText('Verified career records')).toHaveTextContent('CZE')
    expect(screen.getByLabelText('Verified career records')).toHaveTextContent('Alpha')
    // Former record-holder identity remains readable after the lead changes.
    expect(screen.getByLabelText('Verified career records')).toHaveTextContent('Former Champion')
    expect(api.inspectCalendarTourRecords).toHaveBeenCalledWith('r','b',1,0,'CZE')
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it('rejects stale Signed record reads from the wrong immutable Saved HEAD',async()=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:4,season_start_year_week:2,start_year:2030,season_count:3}
    api.inspectCalendarTour.mockResolvedValue({...view(),saved:true,saved_completed_seasons:[0],
      tour_fingerprint:'c'.repeat(64),state:{week:{calendar,season_index:1,week:1},editions:[],rankings:[],transitions:[]}})
    api.inspectCalendarTourRecords.mockResolvedValue({
      schema_version:'calendar_tour_signed_records_response.v1',run_id:'r',branch_id:'b',
      saved_head_revision_id:'foreign',source_tour_fingerprint:'c'.repeat(64),
      as_of_season_index:0,from_season_index:0,country_code:null,leaderboard_limit:20,
      completed_seasons:[0],completed_edition_count:0,source_seasons:[],records:[]
    })
    render(panel())
    await screen.findByLabelText('Records as of season')
    fireEvent.click(screen.getByRole('button',{name:'Load historical records'}))
    await screen.findByRole('alert')
    expect(screen.queryByLabelText('Verified career records')).not.toBeInTheDocument()
  })

  it.each([
    ['season','filter','resolve'],['season','reason','reject'],
    ['records','filter','resolve'],['records','reason','reject'],
  ])('releases busy after a superseded %s read (%s / %s)',async(kind,edit,outcome)=>{
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:4,season_start_year_week:2,start_year:2030,season_count:3}
    api.inspectCalendarTour.mockResolvedValue({...view(),saved:true,saved_completed_seasons:[0,1],tour_fingerprint:'c'.repeat(64),
      state:{week:{calendar,season_index:2,week:1},editions:[],rankings:[],transitions:[]}})
    let resolve!:(v:unknown)=>void,reject!:(e:Error)=>void
    const deferred=new Promise((ok,no)=>{resolve=ok;reject=no})
    if(kind==='season')api.inspectCalendarTourSeason.mockReturnValueOnce(deferred)
    else api.inspectCalendarTourRecords.mockReturnValueOnce(deferred)
    render(panel())
    await screen.findByLabelText('Records as of season')
    fireEvent.click(screen.getByRole('button',{name:kind==='season'?'Load season summary':'Load historical records'}))
    expect(screen.getByRole('button',{name:'Refresh state'})).toBeDisabled()
    if(edit==='reason')fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Changed during read'}})
    else if(kind==='season')fireEvent.change(screen.getByLabelText('Signed season'),{target:{value:'0'}})
    else fireEvent.change(screen.getByLabelText('Records country'),{target:{value:'CZE'}})
    const response=kind==='season'?{
      schema_version:'calendar_tour_season_comparison.v1',run_id:'r',branch_id:'b',saved_head_revision_id:'head',
      selected:{season_index:1,run_id:'r',branch_id:'b',countries:[],editions:[]},comparison:null,country_deltas:[],
    }:{
      schema_version:'calendar_tour_signed_records_response.v1',run_id:'r',branch_id:'b',saved_head_revision_id:'head',
      as_of_season_index:1,from_season_index:0,country_code:null,completed_seasons:[0,1],source_seasons:[],
      records:Array.from({length:6},()=>({holders:[],holder_history:[],leaderboard:[]})),
    }
    await act(async()=>{if(outcome==='reject')reject(Error('obsolete failure'));else resolve(response)})
    expect(screen.getByRole('button',{name:'Refresh state'})).toBeEnabled()
    expect(screen.queryByLabelText(kind==='season'?'Verified season summary':'Verified career records')).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })

  it('reviews the Saved ATP edition before explicit confirmation or Save', async()=>{
    const current=slotView()
    current.state!.week.calendar={schema_version:'run_calendar.v1',weeks_per_year:52,
      season_start_year_week:48,start_year:2025,season_count:2}
    current.state!.week.week=2
    api.inspectCalendarTour.mockResolvedValue(current)
    api.previewATPNextGenEdition.mockImplementation((_r,_b,input)=>{
      const {start_slot,...command}=input
      return Promise.resolve(preview({...command,action:'create-edition',edition_id:null,
        data:{edition_id:'atp_2025_next_gen_atp_finals',name:'Next Gen ATP Finals 2025',
          week:{week:4},main_entrant_count:8,ranked:false,point_table:{},start_slot}}))
    })
    render(panel())
    const button=await screen.findByRole('button',{name:'Review ATP Next Gen 2025 import'})
    expect(button).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Tour operation reason'),{target:{value:'Review saved ATP source'}})
    fireEvent.click(button)
    await screen.findByText(/2 groups of 4/)
    expect(api.previewATPNextGenEdition.mock.calls[0][2]).toMatchObject({
      expected_saved_head:'head',expected_tour_fingerprint:'c'.repeat(64),start_slot:1,
    })
    expect(screen.getByRole('button',{name:'Execute confirmed operation'})).toBeDisabled()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })

  it.each([
    {start:2024,offset:1,currentWeek:4,visible:false},
    {start:2024,offset:52,currentWeek:4,visible:true},
    {start:2025,offset:48,currentWeek:3,visible:false},
  ])('offers the ATP pilot only with a reachable play and announcement week ($start/$offset/$currentWeek)',async(
    {start,offset,currentWeek,visible},
  )=>{
    const current=slotView()
    current.state!.week={season_index:0,week:currentWeek,calendar:{
      schema_version:'run_calendar.v1',weeks_per_year:52,
      season_start_year_week:offset,start_year:start,season_count:1,
    }}
    api.inspectCalendarTour.mockResolvedValue(current)
    render(panel())
    await screen.findByText(new RegExp(`Week ${currentWeek}/52`))
    const button=screen.queryByRole('button',{name:'Review ATP Next Gen 2025 import'})
    if(visible)expect(button).toBeInTheDocument()
    else expect(button).not.toBeInTheDocument()
    expect(api.previewATPNextGenEdition).not.toHaveBeenCalled()
  })
})


describe('Signed 15yo sporting review (Admin-only read, never a commit)',()=>{
  const hex=(c:string)=>c.repeat(64)
  const calendar={schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:35,start_year:2030,season_count:3}
  const target={calendar,season_index:0,week:3}
  const source=()=>({
    schema_version:'native_tour_prospect_intake_preflight.v1',
    run_id:'r',branch_id:'b',saved_head_revision_id:'head',
    checkpoint_fingerprint:hex('a'),source_fingerprint:hex('e'),
    preflight_fingerprint:hex('f'),target_week:target,
    due:[{player_id:'born-15',display_name:'New Prospect',country_code:'CZE',profile_fingerprint:hex('d')}],
    due_count:1,problems:[],blocked:true,native_activation_supported:false,
  })
  const signed=(seed=231)=>({
    ...source(),sporting_week_projection:{
      schema_version:'native_tour_sporting_week_preflight.v1',
      seed,source_saved_head:'head',
      played_player_count:4,old_population_count:8,new_population_count:9,
      played_counts_fingerprint:hex('1'),developed_players_fingerprint:hex('2'),
      recovered_players_fingerprint:hex('3'),target_players_fingerprint:hex('4'),
      sporting_birth_advance_fingerprint:hex('5'),signed_admission_week_fingerprint:hex('6'),
      completed_week:{calendar,season_index:0,week:2},target_week:target,signed_writer_supported:false,
    },
  })
  beforeEach(()=>{
    vi.clearAllMocks()
    localStorage.setItem('squash-engine-language-v1','en')
    api.inspectCalendarTour.mockResolvedValue({
      ...view(),saved:true,tour_fingerprint:hex('c'),
      state:{week:{calendar,season_index:0,week:2},editions:[],rankings:[],transitions:[]},
    })
    api.inspectNativeTourProspectIntake.mockResolvedValue(source())
    api.previewCalendarTourNativeBirthSporting.mockResolvedValue(signed())
  })
  it('reviews actual Signed 8→9 birthday sporting without any Execute or Save',async()=>{
    render(panel())
    const button=await screen.findByRole('button',{name:'Check next-week prospects'})
    fireEvent.click(button)
    await screen.findByText(/New Prospect/)
    fireEvent.click(screen.getByRole('button',{name:'Review newborn sporting development'}))
    const data=await screen.findByLabelText('Verified read-only native sporting review')
    expect(data).toHaveTextContent('Players: 8 → 9')
    expect(data).toHaveTextContent('Played last week: 4')
    expect(data).toHaveTextContent('No write. Activation requires the ordinary Week/Season Transition review and confirmation.')
    expect(api.previewCalendarTourNativeBirthSporting).toHaveBeenCalledWith('r','b',{
      expected_saved_head:'head',expected_checkpoint_fingerprint:hex('a'),
      expected_tour_fingerprint:hex('c'),seed:231,
    })
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
  })
  it('rejects forged server roster despite syntactically valid model hashes',async()=>{
    api.previewCalendarTourNativeBirthSporting.mockResolvedValue({
      ...signed(),sporting_week_projection:{...signed().sporting_week_projection,new_population_count:100},
    })
    render(panel())
    fireEvent.click(await screen.findByRole('button',{name:'Check next-week prospects'}))
    await screen.findByText(/New Prospect/)
    fireEvent.click(screen.getByRole('button',{name:'Review newborn sporting development'}))
    await screen.findByRole('alert')
    expect(screen.queryByLabelText('Verified read-only native sporting review')).not.toBeInTheDocument()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
  })
  it('reviews an extended Run without rewriting the historical completed week',async()=>{
    const extended={...calendar,season_count:5}
    api.inspectCalendarTour.mockResolvedValue({
      ...view(),saved:true,tour_fingerprint:hex('c'),run_calendar:extended,
      state:{week:{calendar,season_index:0,week:2},editions:[],rankings:[],transitions:[]},
    })
    const response=signed()
    response.target_week={...target,calendar:extended}
    response.sporting_week_projection.target_week=response.target_week
    api.inspectNativeTourProspectIntake.mockResolvedValue({...source(),target_week:response.target_week})
    api.previewCalendarTourNativeBirthSporting.mockResolvedValue(response)
    render(panel())
    fireEvent.click(await screen.findByRole('button',{name:'Check next-week prospects'}))
    await screen.findByText(/New Prospect/)
    fireEvent.click(screen.getByRole('button',{name:'Review newborn sporting development'}))
    await screen.findByLabelText('Verified read-only native sporting review')
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
  it.each(['completed-week','target-week','calendar'])(
    'rejects a valid-hash sporting response for another %s',async(damage)=>{
      const response=signed()
      if(damage==='completed-week')response.sporting_week_projection.completed_week.week=1
      if(damage==='target-week'){
        response.target_week={...target,week:4}
        response.sporting_week_projection.target_week=response.target_week
      }
      if(damage==='calendar')response.sporting_week_projection.completed_week.calendar={...calendar,weeks_per_year:61}
      api.previewCalendarTourNativeBirthSporting.mockResolvedValue(response)
      render(panel())
      fireEvent.click(await screen.findByRole('button',{name:'Check next-week prospects'}))
      await screen.findByText(/New Prospect/)
      fireEvent.click(screen.getByRole('button',{name:'Review newborn sporting development'}))
      await screen.findByRole('alert')
      expect(screen.queryByLabelText('Verified read-only native sporting review')).not.toBeInTheDocument()
      expect(api.executeCalendarTour).not.toHaveBeenCalled()
      expect(api.saveCalendarTour).not.toHaveBeenCalled()
    },
  )
  it('drops a pending Signed birth proposal immediately after seed edit',async()=>{
    let resolve!:(value:unknown)=>void
    api.previewCalendarTourNativeBirthSporting.mockReturnValue(new Promise(r=>{resolve=r}))
    render(panel())
    fireEvent.click(await screen.findByRole('button',{name:'Check next-week prospects'}))
    await screen.findByText(/New Prospect/)
    fireEvent.click(screen.getByRole('button',{name:'Review newborn sporting development'}))
    fireEvent.change(screen.getByLabelText('Tour seed'),{target:{value:'999'}})
    await act(async()=>resolve(signed(231)))
    expect(screen.queryByLabelText('Verified read-only native sporting review')).not.toBeInTheDocument()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
  })
  it('disables unsaved or invalid seed review even with a valid due cohort',async()=>{
    api.inspectCalendarTour.mockResolvedValue({
      ...view(),saved:false,tour_fingerprint:hex('c'),
      state:{week:{calendar,season_index:0,week:2},editions:[],rankings:[],transitions:[]},
    })
    render(panel())
    fireEvent.click(await screen.findByRole('button',{name:'Check next-week prospects'}))
    await screen.findByText(/New Prospect/)
    expect(screen.getByRole('button',{name:'Review newborn sporting development'})).toBeDisabled()
    expect(api.previewCalendarTourNativeBirthSporting).not.toHaveBeenCalled()
  })
})

describe('terminal Edition result presentation (API mocked)',()=>{
  it.each(['en','cs'])('shows the closing boundary without inventing publication in %s',async(language)=>{
    vi.clearAllMocks();localStorage.setItem('squash-engine-language-v1',language)
    const calendar={schema_version:'run_calendar.v1',weeks_per_year:4,season_start_year_week:2,start_year:2040,season_count:1}
    const week={calendar,season_index:0,week:4}
    const result={schema_version:'calendar_terminal_edition_result.v1' as const,edition_id:'final-cup',player_id:'p',main_points:100,qualification_points:0,source_fingerprint:'f'.repeat(64),validity_weeks:4,completed_week:{season_index:0,week:4},closing_eligibility_ordinal:4}
    api.inspectCalendarTour.mockResolvedValue({...view(),saved:true,tour_fingerprint:'b'.repeat(64),players:[{player_id:'p',name:'Player'}],
      edition_evidence:{'final-cup':{results:[{...result,stage:'champion'}],matches:[]}},contributions:{p:[{...result,status:'closing_only'}]},
      state:{week,transitions:[],editions:[{edition:{edition_id:'final-cup',name:'Final Cup',week,announcement_week:{...week,week:3},start_slot:1,main_entrant_count:4,point_table:{champion:100,finalist:60,semifinal:30},validity_weeks:4},submissions:[],field:null,draw:null,tournament_fingerprint:'c'.repeat(64),result_confirmed:true}],
        rankings:[{week,policy:{policy_id:'outgoing',best_n:1},rows:[{rank:1,player_id:'p',points:0,counted_results:[]}]}]}})
    render(panel())
    await screen.findByText(language==='cs'?/Poslední týden původního Runu:/:/Original Run final week:/)
    fireEvent.click(screen.getByRole('button',{name:'0'}))
    expect(await screen.findByLabelText('Official point contributions')).toHaveTextContent(language==='cs'?'Výsledek pro Closing Ranking bez následujícího týdne':'Closing Ranking result without a following week')
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
  })
})
