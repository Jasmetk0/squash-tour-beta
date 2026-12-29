import {describe, expect, it} from 'vitest'
import {stagedSource} from '../test/atpSourceFixture'
import {
  appliedATPSource, validATPReferenceReceipt, validATPSaveReceipt,
  ATP_REFERENCE_SETUP_ID, ATP_REFERENCE_CHILD_IDS,
} from './atpReferencePackages'

const hash=(letter:string)=>letter.repeat(64)
const children=ATP_REFERENCE_CHILD_IDS.map((package_id,i)=>({
  package_id,package_type:i===0?'Category':'Series',source_version:1,
  source_fingerprint:hash(i===0?'b':'c'),entity_count:i===0?11:164,
}))
const setup={
  package_type:'Setup' as const,package_id:ATP_REFERENCE_SETUP_ID,
  source_version:1,source_fingerprint:hash('a'),children,
}
const frozen=children.map(c=>c.package_id+'@1:'+c.source_fingerprint)
const target={run_id:'r',branch_id:'b'}
const state=stagedSource(setup,'r','b')
const versions=state.package_versions
const preview={...target,draft_version:4,current_state_fingerprint:hash('d')}
const result={
  command_id:'cmd',state,state_fingerprint:hash('e'),draft_version:5,already_applied:false,
}
const valid=(value:unknown)=>validATPReferenceReceipt(value,setup,preview,'cmd')

describe('ATP reference confirmation',()=>{
  it('accepts a new Draft, a lost reply and an unchanged source at the reviewed state',()=>{
    expect(valid(result)).toBe(true)
    expect(valid({...result,already_applied:true})).toBe(true)
    expect(valid({...result,already_applied:true,draft_version:4,state_fingerprint:hash('d')})).toBe(true)
  })
  it.each([
    {command_id:'another'}, {draft_version:6}, {draft_version:4}, {draft_version:'5'},
    {already_applied:1}, {already_applied:true,draft_version:4}, {state_fingerprint:hash('d')},
    {state_fingerprint:null},{state:null}, {state:{...state,branch_id:'another'}},
    {state:{...state,run_id:'another'}},
  ])('refuses a response inconsistent with the reviewed command %#',overrides=>{
    expect(valid({...result,...overrides})).toBe(false)
  })
  it.each([
    versions.slice(1), versions.slice(0,2), [...versions,versions[1]],
    [{...versions[0],source_version:2},...versions.slice(1)],
    [{...versions[0],frozen_child_versions:[...frozen].reverse()},...versions.slice(1)],
    [versions[0],{...versions[1],source_fingerprint:hash('f')},versions[2]],
    [versions[0],versions[1],{...versions[2],package_type:'Category'}],
  ].map(package_versions=>({package_versions})))('requires the complete reviewed Setup for recovery %#',bad=>{
    const changed={...state,...bad}
    expect(appliedATPSource(changed,setup,'r','b')).toBe(false)
    expect(valid({...result,state:changed})).toBe(false)
  })
  it('refuses partial generic Setup selection even with all child fingerprints',()=>{
    const subset=stagedSource({...setup,children:children.map(child=>({...child,entity_count:1}))},'r','b')
    expect(appliedATPSource(subset,setup,'r','b')).toBe(false)
    expect(valid({...result,state:subset})).toBe(false)
  })
  it.each([0,1,2])('refuses duplicated, missing or foreign IDs on package index %i',i=>{
    for(const action of ['duplicate','missing','foreign']){
      const bad=structuredClone(state)
      const ids=bad.package_versions[i].applied_entity_ids
      if(action==='missing')ids.pop()
      else ids[0]=action==='foreign'?'foreign':ids[1]
      expect(valid({...result,state:bad})).toBe(false)
    }
  })
  it('requires the selected identities to have actual Run entities',()=>{
    expect(valid({...result,state:{...state,entities:state.entities.slice(1)}})).toBe(false)
  })
  it('preserves older versions and unrelated packages in a reviewed Working Draft',()=>{
    expect(appliedATPSource({...state,package_versions:[
      {...versions[0],source_version:2},...versions,{...children[1],package_id:'other'},
    ]},setup,'r','b')).toBe(true)
  })
})

describe('ATP manual Save',()=>{
  const saved={
    ...target,saved_revision:{revision_id:'r2',parent_revision_id:'r1',kind:'run_package_state',
      change_summary:{kind:'run_package_state',run_package_fingerprint:hash('e')}},
    working_draft:{...target,status:'clean',base_saved_revision_id:'r2',draft_version:6},
  }
  it('acknowledges only a new revision and the matching clean target',()=>{
    expect(validATPSaveReceipt(saved,'r','b','r1',5,hash('e'))).toBe(true)
    expect(validATPSaveReceipt(saved,'r','b','r2',5,hash('e'))).toBe(false)
    expect(validATPSaveReceipt(saved,'r','b','another',5,hash('e'))).toBe(false)
    expect(validATPSaveReceipt(saved,'r','b','r1',5,hash('a'))).toBe(false)
    for(const delta of [{kind:'other'},{change_summary:null},{change_summary:{kind:'other'}}])
      expect(validATPSaveReceipt({...saved,saved_revision:{...saved.saved_revision,...delta}},
        'r','b','r1',5,hash('e'))).toBe(false)
    for(const delta of [{run_id:'other'},{branch_id:'other'},{base_saved_revision_id:'old'},{status:'dirty'},
      {draft_version:5},{draft_version:7},{draft_version:'6'}])
      expect(validATPSaveReceipt({...saved,working_draft:{...saved.working_draft,...delta}},
        'r','b','r1',5,hash('e'))).toBe(false)
  })
})
