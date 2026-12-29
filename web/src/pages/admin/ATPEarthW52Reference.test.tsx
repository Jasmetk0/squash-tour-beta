import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { LanguageProvider } from '../../i18n/LanguageContext'
import { ATPEarthW52Reference } from './ATPEarthW52Reference'

const request=vi.fn()
const panel=(revisionId='H')=><LanguageProvider>
  <ATPEarthW52Reference key={revisionId} runId="R" branchId="B" revisionId={revisionId}/>
</LanguageProvider>
const input=()=>screen.getByLabelText('slam-w52.json')
const select=(file:Blob)=>fireEvent.change(input(),{target:{files:[file]}})
const delayRead=()=>{
  let release!:()=>void
  const pending=new Promise<ArrayBuffer>((resolve)=>{release=()=>resolve(new ArrayBuffer(1405))})
  const file=new File([new Uint8Array(1405)],'private-not-valid.json')
  Object.defineProperty(file,'arrayBuffer',{value:()=>pending})
  select(file)
  expect(screen.getByText('Ověřuji místní soubor…')).toBeInTheDocument()
  return ()=>act(async()=>{release()})
}
beforeEach(()=>{
  localStorage.clear()
  vi.stubGlobal('fetch',request)
  // Neither jsdom nor the component is allowed to supply a matching signature.
  // Real SHA-256 is tested under Node and in the Chromium acceptance.
  vi.stubGlobal('crypto',{subtle:{digest:async()=>new ArrayBuffer(32)}})
})
afterEach(()=>{
  expect(request).not.toHaveBeenCalled()
  vi.unstubAllGlobals()
})

it('explains why verification is unavailable on an insecure origin',()=>{
  vi.stubGlobal('crypto',{})
  render(panel())
  expect(input()).toBeDisabled()
  expect(screen.getByText(/Web Crypto/)).toBeInTheDocument()
})
it('does not disclose the selected filename or the contents of an invalid file',async()=>{
  render(panel())
  select(new File(['sensitive payload'],'sensitive name'))
  expect(await screen.findByText(/Soubor GS neodpovídá/)).toBeInTheDocument()
  expect(document.body).not.toHaveTextContent('sensitive')
  expect(input()).toHaveValue('')
})
it('clears an unfinished file read without letting a late answer reappear',async()=>{
  render(panel())
  const finish=delayRead()
  fireEvent.click(screen.getByText('Vymazat porovnání'))
  await finish()
  expect(screen.queryByText(/Soubor GS neodpovídá|Ověřuji místní soubor/)).toBeNull()
})
it('drops private work from an old Saved head on target replacement',async()=>{
  const {rerender}=render(panel())
  const finish=delayRead()
  rerender(panel('new'))
  await finish()
  expect(screen.queryByText(/Soubor GS neodpovídá|Ověřuji místní soubor/)).toBeNull()
  expect(screen.queryByText('Vymazat porovnání')).toBeNull()
})
