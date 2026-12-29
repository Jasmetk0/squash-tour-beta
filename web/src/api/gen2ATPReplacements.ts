import {digest,record} from './gen2Managed'
import type {TourEdition} from './calendarTour'

export type ATPReplacement = {
  editionId:string;slot:number;label:string;withdrawn:string;replacement:string
  qualifier?:string;previousSeed?:number;section:string
}

const invalid=()=>new Error('Saved ATP replacements do not match the frozen Main draw')
const positive=(v:unknown):v is number=>typeof v==='number' && Number.isSafeInteger(v) && v>0
const present=(id:unknown):id is string=>typeof id==='string' && id.length>0

// The server owns the loss, eligibility, ordered offers and consent.
// Describe only the actual successor slots of a Saved template. A
// replacement takes the physical position without the previous seed.
export function readATPReplacements(editions:TourEdition[]):ATPReplacement[] {
  return editions.flatMap(e=>{
    const editionId=e.edition.edition_id
    const binding:unknown=e.canonical_binding,draw:unknown=e.draw
    if (!record(binding)) return []
    const slots=record(draw) && record(draw.main) && Array.isArray(draw.main.slots)?draw.main.slots:[]
    const filled=slots.filter(s=>record(s) && s.entry_status==='lucky_loser')
    const repair=binding.main_repair
    if (repair==null && !filled.length) return []
    if (!record(repair) || repair.schema_version!=='frozen_template_seats.v1' ||
        !Array.isArray(repair.seats) || !repair.seats.length || repair.seats.length!==filled.length ||
        !digest(repair.previous_draw) || !digest(repair.preview_fingerprint) ||
        !present(repair.command_id) || !record(draw) || draw.generated_by_command_id!==repair.command_id ||
        draw.event_id!==editionId || !record(binding.draw_input) || binding.draw_input.event_id!==editionId ||
        !Array.isArray(draw.qualification_sections)) throw invalid()
    const sections=draw.qualification_sections
    const {direct_main_player_ids:direct,main_seed_player_ids:seeds,qualification_player_ids:qualifiers}=binding.draw_input
    if (!Array.isArray(direct) || !Array.isArray(seeds) || !Array.isArray(qualifiers)) throw invalid()
    const sectionOf=(playerId:string)=>{
      const matches=sections.filter(s=>record(s) && Array.isArray(s.slots) &&
        s.slots.some(p=>record(p) && p.player_id===playerId))
      if (matches.length!==1 || !qualifiers.includes(playerId)) throw invalid()
      const section:unknown=matches[0]
      if (!record(section) || !present(section.section_id) || !Array.isArray(section.nodes)) throw invalid()
      return {id:section.section_id,nodes:section.nodes}
    }
    const seen=new Set<string>()
    return repair.seats.map((seat:unknown,i:number):ATPReplacement=>{
      if (!record(seat) || !record(seat.previous) || !digest(seat.vacancy_fingerprint)) throw invalid()
      const {previous:old,withdrawn,replacement,elimination_match_id:loss}=seat
      if (!positive(old.slot_index) || !positive(old.idealized_slot_number) ||
          !present(withdrawn) || !present(replacement) || !present(loss)) throw invalid()
      seen.add(withdrawn);seen.add(replacement)
      const current:unknown=slots[old.slot_index-1],label='LL'+(i+1)
      if (seen.size!==2*(i+1) || !record(current) || current.slot_index!==old.slot_index ||
          current.idealized_slot_number!==old.idealized_slot_number || current.entrant_kind!=='player' ||
          current.player_id!==replacement || current.entry_status!=='lucky_loser' ||
          current.lucky_loser_placeholder_id!==label || current.seed_number!==null ||
          current.is_seed_protected!==false || current.placeholder_id!==null) throw invalid()
      const section=sectionOf(replacement)
      if (!section.nodes.some(node=>record(node) && node.node_id===loss)) throw invalid()
      const result={editionId,slot:old.slot_index,label,withdrawn,replacement,section:section.id}
      if (old.entrant_kind==='qualifier_placeholder') {
        if (old.player_id!==null || old.seed_number!==null || old.is_seed_protected!==false ||
            old.placeholder_id!==sectionOf(withdrawn).id) throw invalid()
        return {...result,qualifier:old.placeholder_id}
      }
      const seed=seeds.indexOf(withdrawn)+1
      if (old.entrant_kind!=='player' || old.player_id!==withdrawn || !direct.includes(withdrawn) ||
          old.placeholder_id!==null || old.seed_number!==(seed || null) || old.is_seed_protected!==Boolean(seed)) throw invalid()
      return {...result,...(seed?{previousSeed:seed}:{})}
    })
  })
}
