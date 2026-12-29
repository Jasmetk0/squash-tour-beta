import {describe, expect, it} from 'vitest'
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
const versions=[{...setup,frozen_child_versions:frozen},...children]
const target={run_id:'r',branch_id:'b'}
const state={...target,package_versions:versions}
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
    [{...versions[0],source_version:2},...children],
    [{...versions[0],frozen_child_versions:[...frozen].reverse()},...children],
    [versions[0],{...children[0],source_fingerprint:hash('f')},children[1]],
    [versions[0],children[0],{...children[1],package_type:'Category'}],
  ].map(package_versions=>({package_versions})))('requires the complete reviewed Setup for recovery %#',bad=>{
    const changed={...state,...bad}
    expect(appliedATPSource(changed,setup,'r','b')).toBe(false)
    expect(valid({...result,state:changed})).toBe(false)
  })
  it('preserves older versions and unrelated packages in a reviewed Working Draft',()=>{
    expect(appliedATPSource({...state,package_versions:[
      {...versions[0],source_version:2},...versions,{...children[1],package_id:'other'},
    ]},setup,'r','b')).toBe(true)
  })
})

describe('ATP manual Save',()=>{
  const saved={
    ...target,saved_revision:{revision_id:'r2'},
    working_draft:{...target,status:'clean',base_saved_revision_id:'r2'},
  }
  it('acknowledges only a new revision and the matching clean target',()=>{
    expect(validATPSaveReceipt(saved,'r','b','r1')).toBe(true)
    expect(validATPSaveReceipt(saved,'r','b','r2')).toBe(false)
    for(const delta of [{run_id:'other'},{branch_id:'other'},{base_saved_revision_id:'old'},{status:'dirty'}])
      expect(validATPSaveReceipt({...saved,working_draft:{...saved.working_draft,...delta}},'r','b','r1')).toBe(false)
  })
})
