import {describe, expect, it} from 'vitest'

import {readAutoEntryOutcome, readCommitmentAttention, readPendingAutoEntry, readPendingPortfolioEntry, readPortfolio} from './gen2ManagedTour'

describe('managed automatic Entry review authority', () => {
  const valid = {
    edition_id: 'synthetic-automatic-entry',
    stage: 'qualification',
    command_id: 'native-entry:synthetic-automatic-entry:qualification',
  }

  it('accepts only exact Edition and stage command identities', () => {
    expect(readPendingAutoEntry(valid)).toEqual(valid)
    expect(readPendingAutoEntry(undefined)).toBeUndefined()
    expect(readPendingAutoEntry(null)).toBeUndefined()
    expect(() => readPendingAutoEntry({...valid, stage: 'main'})).toThrow('exact Edition')
    expect(() => readPendingAutoEntry({...valid, edition_id: 'synthetic-other'})).toThrow('exact Edition')
    expect(() => readPendingAutoEntry({...valid, stage: 'manual'})).toThrow('exact Edition')
  })

  it('only recognizes signed final Draw outcomes', () => {
    const value = {edition_id:valid.edition_id, stage:'draw', outcome:'insufficient_applications'}
    expect(readAutoEntryOutcome(value)).toEqual(value)
    expect(() => readAutoEntryOutcome({...value, outcome:'manual_fill'})).toThrow('Invalid saved automatic Entry outcome')
    expect(() => readAutoEntryOutcome({...value, stage:'qualification'})).toThrow('Invalid saved automatic Entry outcome')
  })
})

it('binds exact portfolio slots to the Run position and keeps them separate from a single Edition', () => {
  const valid = {edition_id:'entry-portfolio',stage:'decide',command_id:'native-portfolio:decide:4:2',
    data:{schema_version:'native_entry_portfolio_slot.v1',stage:'decide',ordinal:2,edition_id:null}}
  expect(readPendingPortfolioEntry(valid,4)).toEqual({command_id:valid.command_id,data:valid.data})
  expect(() => readPendingPortfolioEntry(valid,5)).toThrow('exact Run position')
  expect(() => readPendingPortfolioEntry({...valid,data:{...valid.data,players:['injected']}},4)).toThrow('exact Run position')
  const draw = {edition_id:'synthetic-portfolio-a',stage:'draw',command_id:'native-portfolio:draw:synthetic-portfolio-a',
    data:{...valid.data,stage:'draw',ordinal:1,edition_id:'synthetic-portfolio-a'}}
  expect(readPendingPortfolioEntry(draw,6)?.data).toEqual(draw.data)
  expect(() => readPendingPortfolioEntry({...draw,edition_id:'synthetic-portfolio-b'},6)).toThrow('exact Run position')
})

it('binds pre-start adoption to the original Draw command at the first W52 position', () => {
  const command = (edition_id='synthetic-template-open') => ({
    edition_id,stage:'adopt-draw',command_id:'native-portfolio:draw:'+edition_id,
    data:{schema_version:'native_entry_portfolio_slot.v1',stage:'adopt-draw',ordinal:1,edition_id},
  })
  const valid=command()
  expect(readPendingPortfolioEntry(valid,0)).toEqual({command_id:valid.command_id,data:valid.data})
  expect(() => readPendingPortfolioEntry(valid,1)).toThrow('exact Run position')
  for (const bad of [command('FAX-V03-B01'), {...valid,stage:'draw'},
    {...valid,command_id:'native-portfolio:adopt-draw:synthetic-template-open'},
    {...valid,edition_id:'synthetic-other'}, {...valid,data:{...valid.data,ordinal:2}},
    {...valid,data:{...valid.data,schema_version:'native_entry_portfolio_slot.v2'}},
    {...valid,data:{...valid.data,player_ids:[]}}]) {
    expect(() => readPendingPortfolioEntry(bad,0)).toThrow('exact Run position')
  }
})

it('summarizes signed portfolio application origins without exposing per-player internals', () => {
  const row = {edition_id:'synthetic-portfolio-a',draw_outcome:'insufficient_applications',
    applications:[{player_id:'applicant-1',origin:'main',status:'provisional'},
      {player_id:'applicant-2',origin:'qualification',status:'confirmed',ranking_priority:'sentinel-ignored'}]}
  expect(readPortfolio({edition_lists:[row],saved_slot:[6,2]})).toEqual({
    editions:[{edition_id:'synthetic-portfolio-a',main:1,qualification:1,outcome:'insufficient_applications'}],slot:[6,2],
  })
  expect(() => readPortfolio({edition_lists:[row,row],saved_slot:[6,2]})).toThrow('Invalid authenticated Entry')
  expect(() => readPortfolio({edition_lists:[row],saved_slot:[6,9]})).toThrow('Invalid authenticated Entry')
  // Lists of finished Editions stay out of the view; only their number is known here.
  expect(readPortfolio({edition_lists:[],saved_slot:[6,2],past_editions:76})).toEqual({editions:[],slot:[6,2],past:76})
  expect(() => readPortfolio({edition_lists:[],saved_slot:[6,2],past_editions:0})).toThrow('Invalid authenticated Entry')
})

it('accepts versioned forecast decide only and authenticates Admin-only cutoff notices', () => {
  const cmd = {edition_id:'entry-portfolio',stage:'decide',command_id:'native-portfolio:decide:4:2',
    data:{schema_version:'native_entry_portfolio_slot.v2',stage:'decide',ordinal:2,edition_id:null}}
  expect(readPendingPortfolioEntry(cmd,4)?.data).toEqual(cmd.data)
  expect(() => readPendingPortfolioEntry({...cmd,stage:'schedule',command_id:'native-portfolio:schedule:4:1',
    data:{...cmd.data,stage:'schedule',ordinal:1}},4)).toThrow('exact Run position')
  const editions = ['synthetic-a','synthetic-b']
  const context = {slot:null,editions:editions.map(edition_id => ({edition_id,main:0,qualification:0,outcome:null}))}
  const warning = {player_id:'p01',editions,reason:'travel_unresolved',timing:'main_close'}
  expect(readCommitmentAttention([{...warning,hidden:'ignored'}],context)).toEqual([warning])
  expect(() => readCommitmentAttention([{...warning,editions:[...editions].reverse()}],context)).toThrow('Invalid authenticated')
  expect(() => readCommitmentAttention([{...warning,reason:'automatic_penalty'}],context)).toThrow('Invalid authenticated')
})

it('reads the Entry view and commands of the complete FAX season', () => {
  const ids = Array.from({length:75},(_,i) => `FAX-V03-E${String(i).padStart(2,'0')}`).concat('FAX-V03-WTF')
  const lists = ids.map(edition_id => ({edition_id,draw_outcome:null,applications:[]}))
  expect(readPortfolio({edition_lists:lists,saved_slot:[57,1]})?.editions).toHaveLength(76)
  expect(() => readPortfolio({edition_lists:[{...lists[0],edition_id:'FAX-V03-../x'}],saved_slot:null})).toThrow('Invalid authenticated')
  const base = {schema_version:'native_entry_portfolio_slot.v1',ordinal:1}
  const draw = {edition_id:'FAX-V03-B01',stage:'draw',command_id:'native-portfolio:draw:FAX-V03-B01',
    data:{...base,stage:'draw',edition_id:'FAX-V03-B01'}}
  expect(readPendingPortfolioEntry(draw,62)?.data).toEqual(draw.data)
  for (const stage of ['finals-admission','finals-draw']) {
    const finals = {edition_id:'entry-portfolio',stage,command_id:`native-portfolio:${stage}:115:1`,
      data:{...base,stage,edition_id:null}}
    expect(readPendingPortfolioEntry(finals,115)?.data).toEqual(finals.data)
    expect(() => readPendingPortfolioEntry(finals,116)).toThrow('exact Run position')
    expect(() => readPendingPortfolioEntry({...finals,command_id:`native-portfolio:${stage}:115:2`,
      data:{...finals.data,ordinal:2}},115)).toThrow('exact Run position')
  }
})
