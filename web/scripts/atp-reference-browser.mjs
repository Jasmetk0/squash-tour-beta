// Opt-in live browser test. No network fixtures or edits to the reference sources.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch} from './phase6-chrome.mjs'

const [origin,run,branch,phase] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
assert.ok(['stage','recover','inspect','viewer','knockouts'].includes(phase))
const writes = []
const reads = []
const proposals = []
const drawChecks = []
let privateCompared = false
let monitor = false
const comparisonRequests = []
const browser = await launch((kind,{request})=>{
  if(kind !== 'Network.requestWillBeSent') return
  const url = new URL(request.url)
  if(monitor)comparisonRequests.push({method:request.method,url,body:request.postData!==undefined})
  if(url.origin !== origin) return
  if(request.method === 'GET') reads.push(url)
  else if(request.method==='POST' && url.pathname.endsWith('/schedule-preview'))proposals.push(url.pathname)
  else if(request.method==='POST' && url.pathname.endsWith('/feeder-preview'))drawChecks.push(url)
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

async function checkKnockouts(){
  await click('Načíst uložené pavouky ATP')
  const label='Saved ATP knockout'
  const ids=await wait('Saved tournament choices',label=>{
    const select=[...document.querySelectorAll('select')].find(e=>e.getAttribute('aria-label')===label)
    return select && [...select.options].map(e=>e.value).filter(Boolean)
  },label)
  assert.equal(new Set(ids).size,19)
  assert.equal(ids.length,19)
  const counts={}
  const setSlot=(i,text)=>expr((i,text)=>{
    const el=document.querySelectorAll('[data-atp-slot-fields] input')[i]
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,text)
    el.dispatchEvent(new Event('input',{bubbles:true}))
    return true
  },i,text)
  for(const id of ids){
    await choose(label,id)
    const n=await wait('verified geometry '+id,id=>{
      const el=document.querySelector('[data-atp-slot-fields]')
      if(el?.dataset.atpSlotFields!==id)return false
      const fields=[...el.querySelectorAll('input')]
      return fields.length===7 && fields.every(f=>!f.value) && el.dataset.atpMatchCount
    },id)
    counts[n]=(counts[n]??0)+1
    const roundCounts=await expr(()=>[...document.querySelectorAll('[data-atp-round-matches]')].map(e=>Number(e.textContent)))
    assert.deepEqual(roundCounts,[8,4,Number(n)===39?12:16,8,4,2,1])
    assert.equal(await expr(()=>!!document.querySelector('[data-atp-bye-rule]')),Number(n)===39)
    assert.ok(await expr(()=>[...document.querySelectorAll('button')].some(b=>b.disabled && b.textContent==='Ověřit navržené sloty')))
    // Test proposal only. No default slot or approval is stored.
    for (const [i,value] of ['2','4','1','3','5','7','9'].entries())await setSlot(i,value)
    await click('Ověřit navržené sloty')
    await wait('Saved round proposal '+id,()=>document.querySelector('[data-atp-slot-review]')?.innerText.includes('Turnaj nevznikl.'))
    if(['atp_2025_stuttgart','atp_2025_rotterdam','atp_2025_dallas'].includes(id)){
      const stamp=await expr(()=>[...document.querySelectorAll('[data-atp-slot-review] code')].at(-1).textContent)
      assert.match(stamp,/^[a-f0-9]{64}$/)
      await click('Ověřit uložený los')
      if(id==='atp_2025_dallas'){
        await wait('No separately Saved Draw',()=>document.querySelector('[data-atp-draw-error]')?.innerText.includes('chybí uložený vstup'))
      }else{
        const evidence=await wait('Saved first Q pairs '+id,id=>{
          const element=document.querySelector('[data-atp-saved-draw]')
          if(!element||element.dataset.atpSavedDraw!==id)return false
          return {players:[...element.querySelectorAll('tbody td')].map(e=>e.textContent),
            seeds:element.querySelector('[data-atp-draw-seeds]')?.innerText.match(/\d+/g),
            matches:element.querySelectorAll('tbody tr').length,byes:element.querySelectorAll('li').length}
        },id)
        assert.deepEqual([evidence.matches,new Set(evidence.players).size,evidence.byes],[8,16,Number(n)===39?4:0])
        assert.deepEqual(evidence.seeds,['8','4','0'])
      }
      assert.equal(drawChecks.at(-1).search,'?schedule_preview='+stamp)
      assert.ok(drawChecks.at(-1).pathname.endsWith('/'+id+'/feeder-preview'))
    }
    await setSlot(0,'4')
    await wait('conflicting slot invalidates the receipt',()=>!document.querySelector('[data-atp-slot-review]')&&
      [...document.querySelectorAll('button')].some(b=>b.disabled && b.textContent==='Ověřit navržené sloty'))
  }
  assert.deepEqual(counts,{'39':6,'43':13})
  const prefix='/admin/runs/'+run+'/branches/'+branch+'/calendar-tour/atp-source-editions'
  assert.equal(reads.filter(r=>r.pathname===prefix).length,1)
  assert.deepEqual(proposals,ids.map(id=>prefix+'/'+id+'/schedule-preview'))
  assert.equal(drawChecks.length,3)
  assert.deepEqual(writes,[])
}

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
  const boundaries=await expr(()=>[...document.querySelectorAll('[data-w52-boundary]')].map(e=>({
    date:e.querySelector('p time')?.dateTime,
    intervals:[...e.querySelectorAll('li')].map(item=>[...item.querySelectorAll('time')].map(t=>t.dateTime)),
    majority:e.innerText.includes('týden s většinou dnů'),
    difference:e.innerText.includes('Promítnuté týdny se nepřekrývají'),
  })))
  assert.equal(boundaries.length,1)
  const [{date,intervals,majority,difference}]=boundaries
  assert.ok(majority && difference && date.startsWith('2001-'))
  assert.equal(intervals.length,2)
  assert.equal(date,intervals[0][0])
  assert.equal(date,intervals[1][1])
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
  } else if(phase==='knockouts'){
    await checkKnockouts()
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
  console.log(JSON.stringify({phase,writes,privateCompared,proposals:proposals.length,drawChecks:drawChecks.length}))
} finally {
  await browser.close()
}
