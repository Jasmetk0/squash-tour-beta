// Opt-in live browser test. No network fixtures or edits to the reference sources.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch} from './phase6-chrome.mjs'

const [origin,run,branch,phase] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
assert.ok(['stage','recover','inspect','viewer'].includes(phase))
const writes = []
const reads = []
let privateCompared = false
let monitor = false
const comparisonRequests = []
const browser = await launch((kind,{request})=>{
  if(kind !== 'Network.requestWillBeSent') return
  const url = new URL(request.url)
  if(monitor)comparisonRequests.push({method:request.method,url,body:request.postData!==undefined})
  if(url.origin !== origin) return
  if(request.method === 'GET') reads.push(url)
  else if(!url.pathname.endsWith('/source-atp-reference-calendar/preview')) writes.push(url.pathname)
})
const expr = (fn,...args) => browser.evaluate('(' + fn.toString() + ')(' + args.map(v=>JSON.stringify(v)).join(',') + ')')
const wait = (name,fn,...args) => browser.until(name,()=>expr(fn,...args),60000)
const choose = (label,value) => wait(label,(label,value)=>{
  const field = [...document.querySelectorAll('select')].find(el=>
    el.getAttribute('aria-label')===label || el.parentElement?.firstChild?.textContent.trim()===label)
  if(!field || field.disabled || ![...field.options].some(o=>o.value===value)) return false
  field.value = value
  field.dispatchEvent(new Event('change',{bubbles:true}))
  return true
},label,value)
const click = text => wait(text,text=>{
  const button = [...document.querySelectorAll('button')].find(b=>b.textContent.trim()===text)
  if(!button || button.disabled || !button.checkVisibility()) return false
  button.click()
  return true
},text)

async function comparePrivateFile(path){
  const bytes = readFileSync(path)
  assert.equal(bytes.length,1405)
  await expr(()=>document.querySelector('[aria-label="slam-w52.json"]').closest('details').open=true)
  // Use the browser's File and change-event path. Never post the private bytes.
  const select = data=>expr(values=>{
    const file = new File([new Uint8Array(values)],'slam-w52.json',{type:'application/json'})
    const input = document.querySelector('[aria-label="slam-w52.json"]')
    const transfer = new DataTransfer()
    transfer.items.add(file)
    input.files = transfer.files
    input.dispatchEvent(new Event('change',{bubbles:true}))
    return true
  },Array.from(data))
  const changed = Buffer.from(bytes)
  changed[100]^=1
  monitor=true
  await select(changed)
  await wait('changed file refused',()=>document.body.innerText.includes('Soubor GS neodpovídá'))
  assert.equal(comparisonRequests.length,0)
  await select(bytes)
  await wait('verified W52 windows',()=>!!document.querySelector('[data-w52-comparison]'))
  const rows=await expr(()=>[...document.querySelectorAll('[data-w52-comparison] tbody tr')]
    .map(row=>[...row.cells].map(cell=>cell.textContent.trim())))
  assert.deepEqual(rows,[['2000 · S1','65','4','45','21','3'],['2001 · S2','65','4','43','21','3']])
  assert.ok(await expr(()=>document.querySelector('[data-w52-comparison]').innerText.includes('0 / 138')))
  await click('Vymazat porovnání')
  await wait('cleared',()=>!document.querySelector('[data-w52-comparison]'))
  monitor=false
  assert.equal(comparisonRequests.length,1)
  const [{method,url,body}]=comparisonRequests
  assert.equal(method,'GET')
  assert.equal(body,false)
  assert.equal(url.origin,origin)
  assert.equal(url.pathname,`/admin/runs/${run}/branches/${branch}/packages/saved-source-atp-reference-calendar/run-week-preview`)
  assert.deepEqual(url.searchParams.getAll('year'),['2000','2001'])
  assert.ok(url.searchParams.get('w52_reference_head'))
  assert.deepEqual([...url.searchParams.keys()].sort(),[
    'report_outside_horizon','validate_tour_bindings','w52_reference_head','year','year',
  ])
  privateCompared=true
}

try {
  await browser.navigate(origin+'/admin/packages/atp-tour-calendar-reference')
  await wait('source profiles',()=>document.body?.innerText.includes('Sportovní profily pro squash'))
  if(phase==='stage'){
    for(const year of ['2000','2001']){
      await choose('ATP Calendar Year',year)
      await wait('source dates '+year,y=>{
        const rows = [...document.querySelectorAll('.package-apply-step table tbody tr')]
        return rows.length===65 && rows.some(r=>r.cells[1].textContent.startsWith(y+'-'))
      },year)
    }
  }
  await choose('Target Run',run)
  await choose('Target Branch',branch)
  if(phase==='viewer'){
    await wait('unrelated Viewer change',()=>document.body.innerText.includes(
      'Nelze ověřit, že Working Draft obsahuje pouze změny balíčků.'))
    assert.ok(await expr(()=>{
      const approval = document.querySelector('.package-apply-approval input')
      const buttons = [...document.querySelectorAll('button')]
      const writes = ['Obnovit Save pro ATP reference','Potvrdit do Working Draftu','Uložit Saved Revision']
      return approval?.disabled && !buttons.some(b=>writes.includes(b.textContent.trim()) && !b.disabled)
    }))
  } else {
    await wait('reviewed preview',()=>!!document.querySelector('.package-apply-approval input:enabled'))
  }
  assert.deepEqual(writes,[])
  if(phase==='stage'){
    assert.ok(await expr(()=>[...document.querySelectorAll('button')].some(b=>
      b.textContent.trim()==='Potvrdit do Working Draftu' && b.disabled)))
    await expr(()=>document.querySelector('.package-apply-approval input').click())
    await click('Potvrdit do Working Draftu')
    await wait('manual Save',()=>[...document.querySelectorAll('button')].some(b=>
      b.textContent.trim()==='Uložit Saved Revision' && !b.disabled))
  } else if(phase==='recover'){
    await click('Obnovit Save pro ATP reference')
    assert.deepEqual(writes,[])
    await click('Uložit Saved Revision')
    await wait('five changed packages',()=>document.querySelectorAll(
      '[aria-label="Kontrola celé změny"] tbody tr').length===5)
    assert.deepEqual(writes,[])
    await click('Potvrdit uložení všech změn')
    await wait('new Saved revision',()=>document.body.innerText.includes('Nová Saved Revision byla uložena.'))
  } else if(phase==='inspect'){
    for(const [year,season] of [['2000','S1/'],['2001','S2/']]){
      await choose('ATP ročník pro Run',year)
      await click('Načíst týdny z uloženého ATP balíčku')
      await wait('Saved W52 '+year,s=>{
        const section = document.querySelector('[data-run-navigation-readonly] [aria-label="Kontrola referenčního mapování"]')?.parentElement
        return section?.querySelectorAll('tbody tr').length===65 && section.innerText.includes('('+s)
      },season)
      assert.ok(reads.some(url=>url.pathname.endsWith('/saved-source-atp-reference-calendar/run-week-preview') &&
        url.searchParams.get('year')===year))
    }
    if(process.env.SQUASH_ATP_W52_WINDOW_FILE)await comparePrivateFile(process.env.SQUASH_ATP_W52_WINDOW_FILE)
  }
  console.log(JSON.stringify({phase,writes,privateCompared}))
} finally {
  await browser.close()
}
