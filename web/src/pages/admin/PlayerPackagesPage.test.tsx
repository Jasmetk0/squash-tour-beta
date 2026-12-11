/**
 * UI contract tests with mocked HTTP responses in jsdom.
 *
 * These verify browser-side consent, repair serialization and delayed replies.
 * They do not prove parser/domain validity, real HTTP, SQLite persistence or
 * Chromium behavior; those are covered by the dedicated API/browser acceptance.
 */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter, useNavigate } from 'react-router-dom'
import { LanguageProvider } from '../../i18n/LanguageContext'
import { PlayerPackagesPage } from './PlayerPackagesPage'

type Entity = {
  source_entity_id:string
  entity_kind:string
  entity_schema_version:number
  scope:string
  payload:Record<string,unknown>
  references:unknown[]
  valid:boolean
}
type Candidate = {
  schema_version:number
  package_type:string
  package_id:string
  source_version:number
  provenance:Record<string,unknown>
  explicit_scope:string[]
  entities:Entity[]
  children:unknown[]
  parent_source_fingerprint:null
}
type Stage = ReturnType<typeof stage>
type Call = {method:string;path:string;body:Record<string,unknown>|null}
type Handler = (call:Call)=>Promise<Response>|Response

const API='/admin/player-packages'
const consentLabel='I confirm publishing exactly the selected definitions as a source version.'
const previewLabel='Preview selected content'
const confirmLabel='Confirm source package'
let requests:Call[]
let handler:Handler

function entity(id:string, height:unknown=180):Entity {
  return {
    source_entity_id:id,entity_kind:'player.definition.v1',entity_schema_version:1,
    scope:'players',references:[],valid:true,
    payload:{given_name:'Alex',family_name:'Synthetic',height_cm:height,weight_kg:73},
  }
}
function document(id='a',height:unknown=180):Candidate {
  return {
    schema_version:1,package_type:'Player',package_id:'synthetic-'+id,source_version:1,
    provenance:{synthetic:true},explicit_scope:['players'],children:[],
    parent_source_fingerprint:null,entities:[entity(id+'-player',height)],
  }
}
function stage(id='a',candidate=document(id),revision=1) {
  return {
    stage_id:id,revision,stage_fingerprint:'stage-'+id+'-'+revision,format:'csv',
    document:candidate,document_json:JSON.stringify(candidate),rows:[],issues:[],
    identity_assignments:[],
  }
}
function review(current:Stage,selection:string[]=current.document.entities.map(e=>e.source_entity_id)) {
  return {
    stage_id:current.stage_id,revision:current.revision,
    stage_fingerprint:current.stage_fingerprint,preview_fingerprint:'preview-'+current.stage_id+'-'+current.revision,
    selected_entity_ids:selection,allow_drafts:false,
    rows:current.document.entities.map((e,index)=>({
      entity_index:index,source_entity_id:e.source_entity_id,row_number:index+3,sheet:'Players',
      status:'ready',selected:selection.includes(e.source_entity_id),missing_fields:[],issues:[],
    })),
    issues:[],source_document:current.document,source_fingerprint:'source-'+current.stage_id,
    latest_source_version:null,latest_source_fingerprint:null,publication:'create',can_publish:true,
  }
}
function response(value:unknown,status=200) {
  return new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}})
}
function deferred<T>() {
  let resolve!:(value:T)=>void
  const promise=new Promise<T>(done=>{resolve=done})
  return {promise,resolve}
}
function defaults(call:Call) {
  if(call.path===API && call.method==='GET')return response({packages:[]})
  const match=call.path.match(/\/stages\/([ab])(?:\/(preview|confirm))?$/)
  if(match){
    const current=stage(match[1])
    if(call.method==='GET')return response(current)
    if(match[2]==='preview')return response(review(current,call.body?.selected_entity_ids as string[]))
    if(match[2]==='confirm')return response({
      package_id:current.document.package_id,source_version:1,
      source_fingerprint:'source-'+current.stage_id,document:current.document,
      command_id:call.body?.command_id,stage_id:current.stage_id,stage_revision:1,created:true,
    })
  }
  throw new Error('Unexpected mocked HTTP request '+call.method+' '+call.path)
}
function Navigation() {
  const navigate=useNavigate()
  return <button onClick={()=>navigate('/admin/packages/players?stage=b')}>Open another staging</button>
}
function mount(language:'cs'|'en'='en') {
  localStorage.setItem('squash-engine-language-v1',language)
  return render(<LanguageProvider><MemoryRouter initialEntries={['/admin/packages/players?stage=a']}>
    <Navigation/><PlayerPackagesPage/>
  </MemoryRouter></LanguageProvider>)
}
async function loaded(id='a') {
  await screen.findByLabelText('Select '+id+'-player')
  await waitFor(()=>expect(screen.getByRole('button',{name:previewLabel,exact:true})).toBeEnabled())
}
function preview() {
  fireEvent.click(screen.getByRole('button',{name:previewLabel,exact:true}))
}
async function reviewed() {
  await screen.findByRole('region',{name:'Player import preview'})
  await waitFor(()=>expect(screen.getByLabelText(consentLabel)).toBeEnabled())
}
function openRaw() {
  fireEvent.click(screen.getByText('Full document — repair structure and metadata',{exact:true}))
  return screen.getByLabelText('Player staging document') as HTMLTextAreaElement
}

beforeEach(()=>{
  requests=[]
  handler=call=>defaults(call)
  vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
    const call:Call={
      method:init?.method??'GET',
      path:new URL(typeof input==='string'?input:input instanceof URL?input.href:input.url).pathname,
      body:init?.body?JSON.parse(String(init.body)) as Record<string,unknown>:null,
    }
    requests.push(call)
    return handler(call)
  }))
})
afterEach(()=>{
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('Player source UI contract (mocked HTTP)',()=>{
  it('requires fresh consent after changing the selected scope',async()=>{
    const initial=stage()
    initial.document.entities.push(entity('independent-player'))
    handler=call=>{
      if(call.path===API+'/stages/a'&&call.method==='GET')return response(initial)
      if(call.path===API+'/stages/a/preview')return response(review(initial,call.body?.selected_entity_ids as string[]))
      return defaults(call)
    }
    mount()
    await loaded()
    preview()
    await reviewed()
    expect(screen.getByRole('button',{name:confirmLabel})).toBeDisabled()
    fireEvent.click(screen.getByLabelText(consentLabel))
    expect(screen.getByRole('button',{name:confirmLabel})).toBeEnabled()
    fireEvent.click(screen.getByLabelText('Select independent-player'))
    expect(screen.queryByRole('region',{name:'Player import preview'})).not.toBeInTheDocument()
    expect(requests.filter(r=>r.path.endsWith('/confirm'))).toHaveLength(0)
    preview()
    await reviewed()
    expect(screen.getByLabelText(consentLabel)).not.toBeChecked()
    expect(screen.getByRole('button',{name:confirmLabel})).toBeDisabled()
    fireEvent.click(screen.getByLabelText(consentLabel))
    fireEvent.click(screen.getByRole('button',{name:confirmLabel}))
    await waitFor(()=>expect(requests.filter(r=>r.path.endsWith('/confirm'))).toHaveLength(1))
    const confirmed=requests.find(r=>r.path.endsWith('/confirm'))!
    expect(confirmed.body).toMatchObject({
      explicit_confirmation:true,selected_entity_ids:['a-player'],expected_revision:1,
      expected_preview_fingerprint:'preview-a-1',
    })
    await screen.findByText('Source version saved. No Run has changed.')
  })

  it('repairs invalid numeric text with a typed leaf edit and no whole-document overwrite',async()=>{
    const initial=stage('a',document('a','not-a-height'))
    const corrected=stage('a',document('a',181),2)
    handler=call=>{
      if(call.path===API+'/stages/a')return response(call.method==='PUT'?corrected:initial)
      if(call.path===API+'/stages/a/preview')return response(review(corrected))
      return defaults(call)
    }
    mount()
    await loaded()
    fireEvent.click(screen.getByText('Edit player fields',{exact:true}))
    fireEvent.change(await screen.findByLabelText('a-player height_cm'),{target:{value:'181'}})
    preview()
    await reviewed()
    const edited=requests.find(r=>r.method==='PUT')!
    expect(edited.body).toEqual({
      expected_revision:1,edits:[{path:['entities',0,'payload','height_cm'],value:181}],
    })
    expect(requests.filter(r=>r.path.endsWith('/confirm'))).toHaveLength(0)
  })

  it('blocks preview while raw text has unapplied changes',async()=>{
    mount()
    await loaded()
    preview()
    await reviewed()
    fireEvent.click(screen.getByLabelText(consentLabel))
    const raw=openRaw()
    fireEvent.change(raw,{target:{value:JSON.stringify(document('unapplied'))}})
    expect(screen.queryByRole('region',{name:'Player import preview'})).not.toBeInTheDocument()
    expect(screen.getByRole('button',{name:previewLabel})).toBeDisabled()
    expect(requests.filter(r=>r.method==='PUT'||r.path.endsWith('/confirm'))).toHaveLength(0)
  })

  it('retains the original numeric spelling in the raw editor and sends the text to the server',async()=>{
    const initial=stage()
    initial.document_json=initial.document_json.replace('"weight_kg":73','"weight_kg":73.0')
    const corrected=stage('a',document(),2)
    handler=call=>{
      if(call.path===API+'/stages/a')return response(call.method==='PUT'?corrected:initial)
      if(call.path===API+'/stages/a/preview')return response(review(corrected))
      return defaults(call)
    }
    mount()
    await loaded()
    const raw=openRaw()
    await waitFor(()=>expect(raw.value).toContain('"weight_kg":73.0'))
    fireEvent.change(raw,{target:{value:raw.value.replace('"Alex"','"Robin"')}})
    fireEvent.click(screen.getByRole('button',{name:'Use corrected document'}))
    await waitFor(()=>expect(screen.getByRole('button',{name:previewLabel})).toBeEnabled())
    preview()
    await reviewed()
    const edited=requests.find(r=>r.method==='PUT')!
    expect(edited.body?.document).toBeUndefined()
    expect(edited.body?.document_json).toContain('"weight_kg":73.0')
    expect(edited.body?.document_json).toContain('"Robin"')
  })


  it('preserves untouched numeric tokens when switching from field repair to raw editing',async()=>{
    const initial=stage('a',document('a','not-a-height'))
    initial.document_json=initial.document_json.replace('"weight_kg":73','"weight_kg":73.0')
    const corrected=stage('a',document('a',181),2)
    corrected.document_json=corrected.document_json.replace('"weight_kg":73','"weight_kg":73.0')
    handler=call=>{
      if(call.path===API+'/stages/a')return response(call.method==='PUT'?corrected:initial)
      if(call.path===API+'/stages/a/preview')return response(review(corrected))
      return defaults(call)
    }
    mount()
    await loaded()
    fireEvent.click(screen.getByText('Edit player fields',{exact:true}))
    fireEvent.change(await screen.findByLabelText('a-player height_cm'),{target:{value:'181'}})
    const raw=openRaw()
    const apply=screen.getByRole('button',{name:'Use corrected document'}) as HTMLButtonElement
    // Either save the field edits before entering raw mode, or block raw mode
    // until the user previews those edits. Both must keep server numeric tokens.
    if(raw.disabled||apply.disabled){
      preview()
      await reviewed()
    }
    await waitFor(()=>expect(raw.value).toContain('"weight_kg":73.0'))
    fireEvent.change(raw,{target:{value:raw.value.replace('"Alex"','"Robin"')}})
    fireEvent.click(apply)
    await waitFor(()=>expect(requests.some(r=>r.method==='PUT'&&r.body?.document_json)).toBe(true))
    const edited=requests.find(r=>r.method==='PUT'&&r.body?.document_json)!
    expect(edited.body?.document_json).toContain('"weight_kg":73.0')
    expect(edited.body?.document_json).toContain('"Robin"')
  })

  it('keeps numeric-looking text in a nullable text field as text',async()=>{
    const initial=stage()
    initial.document.entities[0].payload.nickname=null
    const corrected=stage('a',document(),2)
    corrected.document.entities[0].payload.nickname='123'
    handler=call=>{
      if(call.path===API+'/stages/a')return response(call.method==='PUT'?corrected:initial)
      if(call.path===API+'/stages/a/preview')return response(review(corrected))
      return defaults(call)
    }
    mount()
    await loaded()
    fireEvent.click(screen.getByText('Edit player fields',{exact:true}))
    fireEvent.change(await screen.findByLabelText('a-player nickname'),{target:{value:'123'}})
    preview()
    await reviewed()
    const edited=requests.find(r=>r.method==='PUT')!
    expect(edited.body).toEqual({
      expected_revision:1,edits:[{path:['entities',0,'payload','nickname'],value:'123'}],
    })
  })

  it('keeps malformed imported entity structure reachable for raw repair',async()=>{
    const malformed=stage()
    malformed.document.entities=[{}] as Entity[]
    malformed.document_json=JSON.stringify(malformed.document)
    handler=call=>call.path===API+'/stages/a'?response(call.method==='PUT'?stage('a',document(),2):malformed):defaults(call)
    mount()
    await screen.findByText('Full document — repair structure and metadata',{exact:true})
    const raw=openRaw()
    expect(raw).toBeInTheDocument()
    expect(screen.getByRole('heading',{name:'Player Packages',exact:true})).toBeInTheDocument()
    fireEvent.change(raw,{target:{value:JSON.stringify(document())}})
    fireEvent.click(screen.getByRole('button',{name:'Use corrected document'}))
    await screen.findByLabelText('Select a-player')
    expect(requests.filter(r=>r.path.endsWith('/confirm'))).toHaveLength(0)
  })

  it('ignores a delayed stage load after navigation to another staging',async()=>{
    const old=deferred<Response>()
    handler=call=>call.path===API+'/stages/a'?old.promise:defaults(call)
    mount()
    await waitFor(()=>expect(requests.some(r=>r.path===API+'/stages/a')).toBe(true))
    fireEvent.click(screen.getByRole('button',{name:'Open another staging'}))
    await screen.findByLabelText('Select b-player')
    await act(async()=>{old.resolve(response(stage('a')));await old.promise})
    expect(screen.queryByLabelText('Select a-player')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Select b-player')).toBeInTheDocument()
    expect(requests.filter(r=>r.path.endsWith('/confirm'))).toHaveLength(0)
  })

  it('ignores a delayed preview for the previous staging and requires consent for the new one',async()=>{
    const old=deferred<Response>()
    handler=call=>call.path===API+'/stages/a/preview'?old.promise:defaults(call)
    mount()
    await loaded()
    preview()
    await waitFor(()=>expect(requests.some(r=>r.path===API+'/stages/a/preview')).toBe(true))
    fireEvent.click(screen.getByRole('button',{name:'Open another staging'}))
    await screen.findByLabelText('Select b-player')
    await act(async()=>{old.resolve(response(review(stage('a'))));await old.promise})
    expect(screen.queryByRole('region',{name:'Player import preview'})).not.toBeInTheDocument()
    await loaded('b')
    preview()
    await reviewed()
    expect(screen.getByLabelText(consentLabel)).not.toBeChecked()
    expect(screen.getByRole('button',{name:confirmLabel})).toBeDisabled()
    fireEvent.click(screen.getByLabelText(consentLabel))
    fireEvent.click(screen.getByRole('button',{name:confirmLabel}))
    await waitFor(()=>expect(requests.filter(r=>r.path.endsWith('/confirm'))).toHaveLength(1))
    const confirmed=requests.find(r=>r.path.endsWith('/confirm'))!
    expect(confirmed.path).toBe(API+'/stages/b/confirm')
    expect(confirmed.body?.expected_preview_fingerprint).toBe('preview-b-1')
    await screen.findByText('Source version saved. No Run has changed.')
  })

  it('shows Czech row and field diagnostics for a malformed numeric cell',async()=>{
    const initial=stage('a',document('a','not-a-height'))
    const bad=review(initial)
    bad.can_publish=false
    bad.publication='blocked'
    const issue={
      code:'invalid_number',message:'Expected a finite number',field:'payload.height_cm',
      row_number:4,sheet:'Players',
    }
    const diagnosed={...bad,rows:[{...bad.rows[0],status:'invalid',row_number:4,issues:[issue]}]}
    handler=call=>{
      if(call.path===API+'/stages/a')return response(initial)
      if(call.path===API+'/stages/a/preview')return response(diagnosed)
      return defaults(call)
    }
    mount('cs')
    await screen.findByLabelText('Select a-player')
    fireEvent.click(screen.getByRole('button',{name:'Zkontrolovat vybraný obsah'}))
    const errors=await screen.findByLabelText('Chyby importu')
    expect(errors).toHaveTextContent('řádek 4')
    expect(errors).toHaveTextContent('payload.height_cm')
    expect(errors).toHaveTextContent(/Zadejte.*číslo/)
    expect(screen.getByRole('button',{name:'Potvrdit zdrojový balíček'})).toBeDisabled()
  })
})
