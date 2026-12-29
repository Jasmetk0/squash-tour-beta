/** Verify the Saved knockout round plan, without decoding raw match seeds in JS. */
import {
  atpScheduleDigest, isATPRecord as record, isATPDigest as digest, sameATPValue,
  type KnockoutCheck, type ScheduleRequest,
} from './atpKnockoutSchedule'
import type {ATPSourcedEditionCatalog} from './atpSourcedEditions'

type Pair={id:string;left:string;right:string}
type Seeds={template:string;mainSeeds:number;qSeeds:number;qWildCards:number}
export type VerifiedATPDraw=Seeds & {draw:string;plan:string;receipt:string;pairs:Pair[];byes:string[]}
const validId=(x:unknown):x is string=>typeof x==='string'&&x.trim()===x&&x.length>0
const invalid=()=>new Error('The round plan does not match the Saved ATP Draw')

// TournamentDrawAuthority numbers each Q section independently. Every
// physical node is either played or a first-round bye, exactly once.
function physicalNodes(check:KnockoutCheck){
  const nodes=new Map<string,{phase:'main'|'qualification';round:number;section:number}>()
  const groups=[check.byes-check.qualificationByes.reduce((a,b)=>a+b,0),...check.qualificationByes]
  groups.forEach((_,section)=>{
    const phase=section?'qualification':'main',scope=section?'qualification:Q'+section:'main'
    const rounds=check.rounds[phase].length
    for(let round=1;round<=rounds;round++){
      for(let n=1;n<=2**(rounds-round);n++){
        nodes.set(check.id+':'+scope+':R'+round+'-N'+n,{phase,round,section})
      }
    }
  })
  return {nodes,groups}
}

async function stamped(item:Record<string,unknown>,key:string){
  const {[key]:stamp,...content}=item
  if(!digest(stamp)||stamp!==await atpScheduleDigest(content))throw invalid()
  return stamp
}

// Compare the plan's complete v3/v12 field. A profile alone contains no Q seed rule.
async function initialTemplate(raw:Record<string,unknown>,catalog:ATPSourcedEditionCatalog,check:KnockoutCheck):Promise<Seeds>{
  const entry=catalog.entries.find(e=>e.profile.occurrence_id===check.id&&e.profile_fingerprint===check.profile)
  const p=entry?.profile,shape=raw.initial_template
  if(!p||p.main_entrants===undefined||p.wild_cards===undefined||p.byes===undefined||p.seeds_count===undefined||
    p.qualification_entrants===undefined||p.qualifier_spots!==check.qualificationByes.length||!record(shape))throw invalid()
  const cap=2**check.rounds.qualification.length,main=2**check.rounds.main.length
  const sections=check.qualificationByes.map(byes=>cap-byes)
  const direct=p.main_entrants-p.wild_cards-p.qualifier_spots
  const qSeeds=Math.min(p.qualification_entrants,p.qualifier_spots*Math.max(1,cap/4))
  const mainSeeds=Math.min(direct+p.wild_cards,Math.max(1,main/4))
  if(!sections.length||new Set(sections).size!==1||mainSeeds!==p.seeds_count)throw invalid()
  const geometry={
    main_entrants:p.main_entrants,direct_main_entrants:direct,main_wild_cards:p.wild_cards,other_main_reserved:0,
    main_byes:p.byes,qualification_sections:sections,qualification_wild_cards:0,main_seeds:mainSeeds,
    qualification_seed_policy:'master-classic.v1',qualification_seeds:qSeeds,
  }
  const id='saved-atp:initial:'+await atpScheduleDigest(geometry)
  const template={schema_version:'ordinary_knockout_template.v1',template_id:id,revision:1,...geometry}
  const hash=await atpScheduleDigest(template)
  const input=check.qualificationByes.some(Boolean)?'v12':'v3'
  if(!sameATPValue(shape,{
    schema_version:'ordinary_knockout_template_projection.v1',template,
    edition:{edition_id:check.id,template_id:id,template_revision:1,template_fingerprint:hash},
    main_physical_capacity:main,qualification_physical_capacities:sections.map(()=>cap),qualification_byes:check.qualificationByes,
    nominal_played_match_count:check.matches,main_master_seed_count:mainSeeds,qualification_master_seed_count:qSeeds,
    initial_draw_input_schema:'tournament_draw_input_authority.'+input,
    initial_entry_capacity:{main_draw_size:main,qualification_draw_size:p.qualification_entrants,
      qualifier_spots:p.qualifier_spots,wild_card_slots:p.wild_cards,bye_slots:p.byes},
    blockers:[],sporting_execution_ready:false,
  })||raw.template_projection_fingerprint!==await atpScheduleDigest(shape))throw invalid()
  return {template:hash,mainSeeds,qSeeds,qWildCards:geometry.qualification_wild_cards}
}

export async function verifyATPSavedDraw(
  raw:unknown,catalog:ATPSourcedEditionCatalog,check:KnockoutCheck,request:ScheduleRequest,preview:string,
):Promise<VerifiedATPDraw>{
  if(!digest(preview)||request.expected_saved_head!==catalog.saved_head_revision_id||
    request.expected_profile_fingerprint!==check.profile||!sameATPValue(request.schedule.calendar,catalog.run_calendar)||
    !record(raw)||raw.schema_version!=='saved_atp_round_review.v1'||raw.readiness_scope!=='scheduled_feeder_only'||
    raw.run_id!==catalog.run_id||raw.branch_id!==catalog.branch_id||raw.saved_head_revision_id!==catalog.saved_head_revision_id||
    raw.occurrence_id!==check.id||raw.profile_fingerprint!==check.profile||raw.schedule_preview!==preview||
    !digest(raw.source_content_hash)||!digest(raw.feeder_plan_fingerprint)||raw.run_mutated!==false||
    raw.qualification_blocking_main!==true||raw.sporting_execution_ready!==false)throw invalid()
  const plan=raw.match_plan
  if(!record(plan)||plan.schema_version!=='knockout_run_match_schedule.v1'||plan.sporting_execution_ready!==false||
    !digest(plan.draw_fingerprint)||plan.schedule_fingerprint!==await atpScheduleDigest(request.schedule)||
    !Array.isArray(plan.matches)||plan.matches.length!==check.matches||
    !Array.isArray(plan.bye_match_ids)||plan.bye_match_ids.length!==check.byes||
    !Array.isArray(raw.opening_pairs)||raw.opening_pairs.length!==check.rounds.qualification[0])throw invalid()
  const receipt=await stamped(raw,'review_fingerprint')
  await stamped(plan,'fingerprint')
  const seeds=await initialTemplate(raw,catalog,check)
  const {nodes,groups}=physicalNodes(check),opening=new Set<string>()
  const remaining={qualification:[...check.rounds.qualification],main:[...check.rounds.main]}
  for(const row of plan.matches){
    if(!record(row)||!validId(row.match_id)||
      (row.draw_type!=='qualification'&&row.draw_type!=='main')||
      typeof row.round_number!=='number'||!Number.isSafeInteger(row.round_number))throw invalid()
    const phase=row.draw_type,index=row.round_number-1
    const node=nodes.get(row.match_id)
    if(!node||node.phase!==phase||node.round!==row.round_number||
       index<0||index>=remaining[phase].length||--remaining[phase][index]<0||
       !sameATPValue(request.schedule[phase][index],row.position))throw invalid()
    nodes.delete(row.match_id)
    if(phase==='qualification'&&index===0)opening.add(row.match_id)
  }
  if([...remaining.main,...remaining.qualification].some(n=>n!==0))throw invalid()
  const byes:string[]=[]
  for(const id of plan.bye_match_ids){
    const node=nodes.get(id)
    if(!validId(id)||!node||node.round!==1||--groups[node.section]<0)throw invalid()
    nodes.delete(id);byes.push(id)
  }
  if(nodes.size||groups.some(n=>n!==0))throw invalid()
  const players=new Set<string>(),pairs:Pair[]=[]
  for(const pair of raw.opening_pairs){
    if(!record(pair)||!validId(pair.match_id)||!opening.delete(pair.match_id)||
      !Array.isArray(pair.player_ids)||pair.player_ids.length!==2)throw invalid()
    const [left,right]=pair.player_ids
    if(!validId(left)||!validId(right)||left===right||players.has(left)||players.has(right))throw invalid()
    players.add(left);players.add(right);pairs.push({id:pair.match_id,left,right})
  }
  if(opening.size!==0)throw invalid()
  return {draw:plan.draw_fingerprint,plan:raw.feeder_plan_fingerprint,receipt,pairs,byes,...seeds}
}
