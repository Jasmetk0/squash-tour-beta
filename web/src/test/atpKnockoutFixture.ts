import {atpScheduleDigest, type ScheduleRequest} from '../api/atpKnockoutSchedule'
import {validateATPSourcedEditionCatalog, type ATPSourcedEditionCatalog} from '../api/atpSourcedEditions'

// All dates, sources and points in this client fixture are hypothetical.
export async function syntheticKnockout(){
  const calendar={schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:1,start_year:2030,season_count:2}
  const evidence={source_urls:['https://example.invalid/test'],published_dates:['2030-01-08'],start_date:'2030-02-02',end_date:'2030-02-03'}
  const p={
    schema_version:'atp_squash_knockout_profile.v2',occurrence_id:'atp_2030_synthetic',name:'Synthetic',
    source_start_date:'2030-02-04',source_end_date:'2030-02-10',qualification_date_status:'verified',
    qualification_date_evidence:evidence,entrant_selection:'admin_selected_no_automatic_race_or_age',
    main_entrants:6,qualification_entrants:8,qualifier_spots:2,seeds_count:2,byes:2,wild_cards:1,ranked:true,
    main_points:{champion:80,finalist:35,semifinal:10,quarterfinal:1},
    qualification_points:{qualifier:8,round_2_loss:3,round_1_loss:1},
  } as const
  const g={
    schema_version:'atp_knockout_geometry.v1',profile_fingerprint:await atpScheduleDigest(p),sporting_execution_ready:false,
    main:{source_main_entrants:6,bracket_capacity:8,direct_main_slots:3,wild_card_slots:1,unplaced_byes:2},
    qualification_sections:[1,2].map(n=>({section_id:'Q'+n,qualifier_placeholder_id:'Q'+n,source_entrant_count:4,bracket_capacity:4,unplaced_byes:0})),
    actual_match_count:11,
  }
  const stages=(data:Record<string,number>)=>Object.entries(data).map(([stage,points])=>({stage,points}))
  const table={
    schema_version:'knockout_award_template.v1',template_id:'synthetic',revision:1,award_rule:'fixed-stage.v1',
    ranking_status:'ranked',main_physical_capacity:8,qualification_section_physical_capacity:4,
    main_awards:stages(p.main_points),qualification_awards:stages(p.qualification_points),
  }
  const projection={
    schema_version:'knockout_award_projection.v1',template:table,sporting_execution_ready:false,blockers:[],
    qualification_physical_capacities:[4,4],
    canonical_point_distribution:stages({...p.main_points,qualification_winner:8,qualification_final:3,qualification_semifinal:1}),
    edition:{edition_id:p.occurrence_id,format_fingerprint:await atpScheduleDigest(g),award_template_id:table.template_id,
      award_template_revision:1,award_template_fingerprint:await atpScheduleDigest(table)},
  }
  const review={
    schema_version:'atp_saved_knockout_award_review.v1',format_scope:'saved_atp_geometry_only',
    profile_fingerprint:'a'.repeat(64),projection,projection_fingerprint:await atpScheduleDigest(projection),
    comparison:'exact',blockers:[],sporting_execution_ready:false,run_mutated:false,
  }
  const entry={
    profile:p,profile_fingerprint:review.profile_fingerprint,execution_supported:false,knockout_geometry:g,
    knockout_award_review:{...review,review_fingerprint:await atpScheduleDigest(review)},
    calendar_projection:{source_identity:p.occurrence_id,source_start_date:p.source_start_date,source_end_date:p.source_end_date,
      source_finish_after_mapped_occupancy:false,run_ordinals:[5],run_weeks:[{season_index:0,season_week:6,calendar_year:2030,year_week:6}]},
    qualification_calendar_projection:{
      schema_version:'atp_qualification_week_projection.v1',sporting_execution_ready:false,outside_year_weeks:[],
      source_start_date:evidence.start_date,source_end_date:evidence.end_date,source_urls:evidence.source_urls,
      source_published_dates:evidence.published_dates,iso_year_weeks:[{calendar_year:2030,year_week:5}],
      run_ordinals:[4],run_weeks:[{season_index:0,season_week:5}],
    },
  }
  const data={run_id:'r',branch_id:'b',saved_head_revision_id:'h',run_calendar:calendar,entries:[entry]}
  // Runtime validation distinguishes the group-only fields from a knockout.
  return validateATPSourcedEditionCatalog(data as unknown as ATPSourcedEditionCatalog,'r','b','h')
}

export async function scheduleReceipt(catalog:ATPSourcedEditionCatalog,request:ScheduleRequest,patch:Record<string,unknown>={}){
  const entry=catalog.entries[0]
  const data={
    schema_version:'atp_knockout_schedule_preview.v1',run_id:catalog.run_id,branch_id:catalog.branch_id,
    saved_head_revision_id:catalog.saved_head_revision_id,occurrence_id:entry.profile.occurrence_id,
    profile_fingerprint:entry.profile_fingerprint,schedule:request.schedule,schedule_fingerprint:await atpScheduleDigest(request.schedule),
    source_main_projection:entry.calendar_projection,source_qualification_projection:entry.qualification_calendar_projection,
    qualification_dates_verified:true,requires_explicit_source_chronology_review:true,actual_match_count:11,
    sporting_execution_ready:false,run_mutated:false,...patch,
  }
  return {...data,preview_fingerprint:await atpScheduleDigest(data)}
}

export async function savedDrawReceipt(catalog:ATPSourcedEditionCatalog,request:ScheduleRequest,preview:string){
  const occurrence=catalog.entries[0].profile.occurrence_id
  const row=(phase:'qualification'|'main',i:number,node:number,q='')=>({
    draw_type:phase,round_number:i,match_id:occurrence+':'+phase+q+':R'+i+'-N'+node,position:request.schedule[phase][i-1],
  })
  const matches=[
    ...[1,2].flatMap(n=>[1,2].map(j=>row('qualification',1,j,':Q'+n))),
    ...[1,2].map(n=>row('qualification',2,1,':Q'+n)),
    row('main',1,2),row('main',1,3),row('main',2,1),row('main',2,2),row('main',3,1),
  ]
  const plan={
    schema_version:'knockout_run_match_schedule.v1',sporting_execution_ready:false,
    matches,bye_match_ids:[1,4].map(n=>row('main',1,n).match_id),draw_fingerprint:'d'.repeat(64),
    schedule_fingerprint:await atpScheduleDigest(request.schedule),
  }
  const geometry={main_entrants:6,direct_main_entrants:3,main_wild_cards:1,other_main_reserved:0,main_byes:2,
    qualification_sections:[4,4],qualification_wild_cards:0,main_seeds:2,qualification_seed_policy:'master-classic.v1',qualification_seeds:2}
  const template={schema_version:'ordinary_knockout_template.v1',template_id:'saved-atp:initial:'+await atpScheduleDigest(geometry),
    revision:1,...geometry}
  const shape={
    schema_version:'ordinary_knockout_template_projection.v1',template,
    edition:{edition_id:catalog.entries[0].profile.occurrence_id,template_id:template.template_id,template_revision:1,
      template_fingerprint:await atpScheduleDigest(template)},
    main_physical_capacity:8,qualification_physical_capacities:[4,4],qualification_byes:[0,0],
    nominal_played_match_count:11,main_master_seed_count:2,qualification_master_seed_count:2,
    initial_draw_input_schema:'tournament_draw_input_authority.v3',
    initial_entry_capacity:{main_draw_size:8,qualification_draw_size:8,qualifier_spots:2,wild_card_slots:1,bye_slots:2},
    blockers:[],sporting_execution_ready:false,
  }
  const data={
    schema_version:'saved_atp_round_review.v1',run_id:catalog.run_id,branch_id:catalog.branch_id,
    initial_template:shape,template_projection_fingerprint:await atpScheduleDigest(shape),
    saved_head_revision_id:catalog.saved_head_revision_id,occurrence_id:catalog.entries[0].profile.occurrence_id,
    profile_fingerprint:request.expected_profile_fingerprint,source_content_hash:'b'.repeat(64),schedule_preview:preview,
    readiness_scope:'scheduled_feeder_only',run_mutated:false,sporting_execution_ready:false,qualification_blocking_main:true,
    feeder_plan_fingerprint:'c'.repeat(64),match_plan:{...plan,fingerprint:await atpScheduleDigest(plan)},
    opening_pairs:matches.slice(0,4).map(({match_id},i)=>({match_id,player_ids:['a'+i,'b'+i]})),
  }
  return {...data,review_fingerprint:await atpScheduleDigest(data)}
}
