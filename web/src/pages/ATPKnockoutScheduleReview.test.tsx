import {act,fireEvent,render,screen} from '@testing-library/react'
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import {LanguageProvider} from '../i18n/LanguageContext'
import {scheduleReceipt,syntheticKnockout} from '../test/atpKnockoutFixture'
import {ATPKnockoutScheduleReview} from './ATPKnockoutScheduleReview'

const api=vi.hoisted(()=>({inspectATPSourcedEditions:vi.fn(),previewATPKnockoutSchedule:vi.fn()}))
vi.mock('../api/client',()=>({...api,ApiError:class ApiError extends Error{status=400}}))
const panel=(enabled=true,id='h',refreshing=false)=><LanguageProvider>
  <ATPKnockoutScheduleReview enabled={enabled} refreshing={refreshing} runId="r" branchId="b" revisionId={id}/>
</LanguageProvider>
const change=(input:HTMLElement,value:string)=>fireEvent.change(input,{target:{value}})
const load=()=>fireEvent.click(screen.getByRole('button',{name:'Load Saved ATP knockouts'}))
const propose=()=>screen.getByRole('button',{name:'Check proposed slots'})

beforeEach(async()=>{
  localStorage.setItem('squash-engine-language-v1','en')
  vi.stubGlobal('crypto',(await vi.importActual<{webcrypto:Crypto}>('node:crypto')).webcrypto)
  vi.resetAllMocks()
})
afterEach(()=>vi.unstubAllGlobals())

async function choose(){
  const data=await syntheticKnockout()
  api.inspectATPSourcedEditions.mockResolvedValue(data)
  const page=render(panel())
  expect(api.inspectATPSourcedEditions).not.toHaveBeenCalled()
  load()
  change(await screen.findByLabelText('Saved ATP knockout'),'atp_2030_synthetic')
  const fields=await screen.findAllByRole('textbox')
  expect(fields).toHaveLength(5)
  expect(fields.every(item=>(item as HTMLInputElement).value==='')).toBe(true)
  expect(propose()).toBeDisabled()
  return {page,data,fields}
}

describe('Manual ATP slot proposals',()=>{
  it('identifies an unavailable secure context before the catalog request',()=>{
    vi.stubGlobal('crypto',{})
    render(panel())
    expect(screen.getByText(/HTTPS or on localhost/)).toBeInTheDocument()
    expect(api.inspectATPSourcedEditions).not.toHaveBeenCalled()
  })
  it('previews once, replaces no state and clears the receipt on a slot change',async()=>{
    const {fields,data}=await choose()
    api.previewATPKnockoutSchedule.mockImplementation((_run,_branch,_id,input)=>scheduleReceipt(data,input))
    fields.forEach((f,i)=>change(f,['1','2','1','1','8'][i]))
    expect(propose()).toBeDisabled()
    change(fields[3],'4')
    expect(api.previewATPKnockoutSchedule).not.toHaveBeenCalled()
    fireEvent.click(propose())
    expect(await screen.findByText(/Slots fit the Saved weeks/)).toBeInTheDocument()
    expect(api.previewATPKnockoutSchedule).toHaveBeenCalledTimes(1)
    expect(api.previewATPKnockoutSchedule).toHaveBeenCalledWith('r','b','atp_2030_synthetic',
      expect.objectContaining({expected_saved_head:'h',expected_profile_fingerprint:'a'.repeat(64)}))
    change(fields[4],'9')
    expect(screen.queryByText(/Slots fit/)).not.toBeInTheDocument()
    expect(screen.queryByRole('button',{name:/Play|Create|Execute|Save revision/})).not.toBeInTheDocument()
  })
  it('invalidates delayed previews and drops the catalog on head change',async()=>{
    const {fields,page,data}=await choose()
    let finish!:()=>void
    api.previewATPKnockoutSchedule.mockImplementation(async(_r,_b,_id,input)=>{
      await new Promise<void>(resolve=>{finish=resolve})
      return scheduleReceipt(data,input)
    })
    fields.forEach((f,i)=>change(f,String(i+1)))
    fireEvent.click(propose())
    change(fields[1],'8')
    await act(async()=>finish())
    expect(screen.queryByText(/Slots fit/)).not.toBeInTheDocument()
    page.rerender(panel(true,'new'))
    expect(screen.queryByLabelText('Saved ATP knockout')).not.toBeInTheDocument()
    load()
    expect(await screen.findByRole('alert')).toHaveTextContent('ATP source changed')
    expect(screen.queryAllByRole('textbox')).toHaveLength(0)
  })
  it('drops the proposal when the target has pending edits',async()=>{
    const {page}=await choose()
    page.rerender(panel(false))
    expect(screen.queryAllByRole('button')).toHaveLength(0)
    page.rerender(panel())
    expect(screen.queryAllByRole('textbox')).toHaveLength(0)
    expect(api.previewATPKnockoutSchedule).not.toHaveBeenCalled()
  })
  it('keeps entered slots across a refocus that verifies the very same revision',async()=>{
    const {fields,page}=await choose()
    fields.forEach((f,i)=>change(f,String(i+1)))
    page.rerender(panel(true,'h',true))
    expect(propose()).toBeDisabled()
    page.rerender(panel())
    expect(propose()).toBeEnabled()
    expect(screen.getByLabelText('Main · Round 3')).toHaveValue('5')
    expect(api.inspectATPSourcedEditions).toHaveBeenCalledTimes(1)
  })
})
