// Opt-in local Chromium acceptance for the synthetic ATP transfers.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch} from './phase6-chrome.mjs'

const [origin,phase,path,opening='prestart']=process.argv.slice(2)
assert.match(origin??'',/^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
assert.ok(['prestart','live','dense','dense-start','dense-offers'].includes(opening))
const fresh=opening==='dense-start',offers=opening==='dense-offers',dense=fresh||offers||opening==='dense'
const live=opening==='live',q=live?2:1,main=q+1
const name='W52 browser '+opening
const writes=[]
const browser=await launch((type,{request})=>{
  if(type==='Network.requestWillBeSent' && request.method==='POST') writes.push(new URL(request.url))
})
const expr=(fn,...args)=>browser.evaluate('('+fn.toString()+')('+args.map(x=>JSON.stringify(x)).join(',')+')')
const wait=(label,fn,...args)=>browser.until(label,()=>expr(fn,...args))
const text=value=>wait(value,v=>document.body.innerText.includes(v),value)
const click=(tag,value)=>wait(value,(tag,value)=>{
  const el=[...document.querySelectorAll(tag)].find(e=>e.textContent.trim()===value)
  if(!el || el.matches(':disabled') || !el.checkVisibility())return false
  el.click()
  return true
},tag,value)
const head=()=>[...document.querySelectorAll('p')].find(p=>p.textContent.startsWith('Saved revision'))?.querySelector('code')?.textContent
const ready=()=>wait('Saved controls',()=>[...document.querySelectorAll('button')]
  .some(b=>b.textContent.trim()==='Reload tournament state' && !b.disabled))

async function loadArchive(){
  const bytes=readFileSync(path)
  assert.ok(bytes.length<(dense?8000000:200000))
  await text('Import portable career')
  await expr(data=>{
    const file=new File([Uint8Array.from(atob(data),s=>s.charCodeAt(0))],'local-template.sqg2')
    const control=document.getElementById('portable-import-file')
    const transfer=new DataTransfer()
    transfer.items.add(file)
    control.files=transfer.files
    control.dispatchEvent(new Event('change',{bubbles:true}))
    return true
  },bytes.toString('base64'))
  await wait('editable transfer name',()=>{
    const field=document.getElementById('portable-import-name')
    if(field.disabled)return false
    field.focus()
    field.select()
    return true
  })
  await browser.fill(name)
  await click('button','Validate archive')
  await wait('explicit import confirmation',count=>document.querySelector('[aria-label="Archive validation preview"]')
    ?.textContent.includes(count+' revisions'),offers?8:dense&&!fresh?9:1)
  await click('button','Confirm career import')
  await text('Career imported successfully: '+name)
  await click('a','Open imported career')
}

const actions=[]
async function save(action,recovered=false){
  await ready()
  const before=await expr(head)
  assert.ok(before)
  if (!recovered) {
    await click('button','Review: '+action)
    await click('button','Execute tournament command')
    await text('Command executed in the Working Draft.')
    if(dense)await noPlay()
    if (phase==='draft') {
      await text('S1 · W1 · Working Draft')
      assert.equal(await expr(head),before)
      return
    }
  }
  await click('button','Save tournament career')
  await browser.until('new Saved revision after '+action,async()=>{
    const revision=await expr(head)
    return revision && revision!==before
  })
  await ready()
  actions.push(action)
}

async function checkHistory(editions){
  for(const [id,count] of editions){
    await wait('select '+id,id=>{
      const select=[...document.querySelectorAll('select')].find(s=>[...s.options].some(o=>o.value===id))
      if(!select || select.disabled)return false
      select.value=id
      select.dispatchEvent(new Event('change',{bubbles:true}))
      return true
    },id)
    await text('Played matches: '+count)
    await wait('rallies of '+id,n=>[...document.querySelectorAll('[data-played-matches]')].some(section=>{
      if (section.querySelector('[data-played-count]')?.textContent!=='Played matches: '+n)return false
      const games=[...section.querySelectorAll('tbody tr')]
      const total=games.reduce((sum,row)=>sum+Number(row.cells[3].textContent),0)
      return games.length===n && total>0 && section.querySelector('[data-rallies]')?.textContent==='Rallies: '+total
    }),count)
  }
}

async function noPlay(){
  assert.equal(await expr(()=>[...document.querySelectorAll('button')].some(b=>
    b.textContent.trim()==='Review: Play slot'&&!b.disabled)),false)
}

async function offerPlaces(){
  await text('S1 · W1 · Saved')
  const saved=await expr(head)
  const selected=()=>expr(()=>[...document.querySelectorAll('label')]
    .find(el=>el.textContent.trim().startsWith('Selected Edition'))?.querySelector('select')?.value)
  assert.equal(await selected(),'synthetic-side')
  await click('button','Review Lucky Loser offers · M28 / Q16')
  await text('Enter withdrawals in chronological order.')
  assert.equal(await selected(),'synthetic-centre')
  await noPlay()
  const choose=(index,value)=>wait('choose offer '+index,(index,value)=>{
    const form=document.querySelector('[aria-label="Lucky Loser offers"]')
    const select=form?.querySelectorAll('select')[index]
    if(!select || select.matches(':disabled'))return false
    const option=[...select.options].find(o=>index?o.value===value:o.textContent.startsWith('Position '+value+' · '))
    if(!option || select.value!=='')throw Error('Missing place or preselected answer')
    select.value=option.value
    select.dispatchEvent(new Event('change',{bubbles:true}))
    return true
  },index,value)
  await choose(0,1)
  await choose(0,5)
  for(let n=1;n<=12;n++){
    assert.equal(await expr(()=>[...document.querySelectorAll('button')]
      .find(b=>b.textContent.trim()==='Preview Lucky Loser places').disabled),true)
    await choose(n,n===1?'declined':n===2?'unavailable':'available')
  }
  await click('button','Preview Lucky Loser places')
  await text('LL1 · position 1')
  await text('LL2 · position 5')
  assert.equal(await selected(),'synthetic-centre')
  await text('(priority 3)')
  await text('(priority 4)')
  await text('(already assigned)')
  await noPlay()
  await click('button','Confirm Lucky Loser places')
  await text('Lucky Loser places are in the Working Draft.')
  await text('Draft draw replacements · Lucky Losers')
  assert.equal(await expr(head),saved)
}

async function densePhase(){
  if(phase==='offers')return offerPlaces()
  if(phase==='save-offers'){
    await text('The Working Draft was recovered on restart.')
    await text('Draft draw replacements · Lucky Losers')
    assert.deepEqual(writes,[])
    await save('Lucky Loser offers',true)
    await text('Saved draw replacements · Lucky Losers')
    assert.equal(await expr(()=>document.body.innerText.includes('Review Lucky Loser offers')),false)
    return
  }
  if(phase==='birth'){
    await text('S1 · W1 · Saved')
    await save('Schedule reviewed portfolio Editions')
    await save('Adopt the pre-start Draw: S1 W1 · M28 / Q16')
    await text('Adopt the pre-start Draw: S1 W1 · M32 / Q32')
    await noPlay()
    return
  }
  if(phase==='join'){
    await text('Adopt the pre-start Draw: S1 W1 · M32 / Q32')
    await noPlay()
    await save('Adopt the pre-start Draw: S1 W1 · M32 / Q32')
    for (const n of [1,2]){
      await noPlay()
      await save('Process portfolio applications · '+n)
    }
    await save('Play slot')
    await save('Play slot')
    await text('Next slot 3')
    return
  }
  if(phase==='repair' || phase==='q'){
    await text('S1 · W1 · Saved')
    await text('Next slot 3')
    if(fresh){
      assert.equal(await expr(()=>document.body.innerText.includes('Saved draw replacements')),false)
    }else{
      await text('Saved draw replacements · Lucky Losers')
      const rows=await expr(()=>Array.from([...document.querySelectorAll('table')]
        .find(t=>t.caption?.innerText==='Main draw changes').tBodies[0].rows,
        tr=>Array.from(tr.cells,td=>td.innerText)))
      assert.deepEqual(rows.map(row=>[row[1],row[4]]),[['1','Q4'],['5','Q3']])
      assert.match(rows[0][2],/ · original seed 1$/)
      assert.match(rows[1][2],/ · Q1$/)
      for (const [i,row] of rows.entries())assert.ok(row[3].startsWith('LL'+(i+1)+' · '))
    }
    if(phase==='q'){
      await save('Play slot')
      await save('Advance week')
      await text('S1 · W2 · Saved')
      await text('Process portfolio applications · 1')
      await noPlay()
    }
  }else if(phase==='entry'){
    for(const n of [1,2]){
      await text('Process portfolio applications · '+n)
      await noPlay()
      await save('Process portfolio applications · '+n)
    }
    await text('Next slot 1')
  }else if(phase==='main'){
    for(let i=0;i<5;i++)await save('Play slot')
    await text('Played matches: 39')
    await save('Confirm tournament result')
    await text('Played matches: 59')
    await save('Confirm tournament result')
    await save('Advance week')
    await text('S1 · W3 · Saved')
  }else{
    assert.equal(phase,'cold')
    await text('S1 · W3 · Saved')
    await checkHistory([['synthetic-centre',39],['synthetic-side',59]])
    assert.deepEqual(writes,[])
  }
}

try {
  await browser.navigate(origin+'/admin/gen2')
  await wait('managed catalogue',()=>!!document.getElementById('managed-gen2-run-name'))
  await expr(()=>localStorage.setItem('squash-engine-language-v1','en'))
  await browser.navigate(origin+'/admin/gen2')
  await text('New Gen II career')
  const importing=['draft','repair','birth','offers'].includes(phase)
  if(importing)await loadArchive()
  else await click('a','Open '+name)
  await text('Synthetic ATP template test.')
  await text('Reviewed automatic Editions')
  assert.deepEqual(await expr(()=>[...document.querySelectorAll('#portable-export-mode option')].map(e=>e.value)),
    ['full_run','custom_branches'])
  assert.equal(await expr(()=>document.body.innerText.includes('Adopt ranked field and draw')),false)
  if(dense){
    await densePhase()
  }else if(phase==='draft'){
    await text('S1 · W1 · Saved')
    await save('Schedule reviewed portfolio Editions')
  }else if(phase==='opening'){
    await text('The Working Draft was recovered on restart.')
    await text('S1 · W1 · Working Draft')
    assert.deepEqual(writes,[])
    await save('Schedule reviewed portfolio Editions',true)
    await save((live?'Draw the portfolio Edition':'Adopt the pre-start Draw')+': S1 · M28 / Q16')
    if(live){
      await text('S1 · W1 · Saved')
      await noPlay()
      await save('Advance week')
      await text('S1 · W2 · Saved')
    }
    await text('Next slot 1')
    await text('Qualification slots: '+[1,2].map(n=>'S1 W'+q+' #'+n).join(', ')+'.')
    await text('Main draw slots: '+[1,2,3,4,5].map(n=>'S1 W'+main+' #'+n).join(', ')+'.')
    assert.equal(await expr(()=>document.body.innerText.includes('[object Object]')),false)
  }else if(phase==='play'){
    await text('Next slot 1')
    for(let i=0;i<2;i++)await save('Play slot')
    await save('Advance week')
    await text('S1 · W'+main+' · Saved')
    for(let i=0;i<5;i++)await save('Play slot')
    await text('Played matches: 39')
    await save('Confirm tournament result')
    await save('Advance week')
    await text('S1 · W'+(main+1)+' · Saved')
  }else if(phase==='cutoff'){
    await text('S1 · W'+(main+1)+' · Saved')
    for(let w=main+1;w<11;w++)await save('Advance week')
    await text('S1 · W11 · Saved')
    await text('Review: Admit the Finals field')
  }else if(phase==='finals'){
    await save('Admit the Finals field')
    await text('Saved Finals field · S1 W11')
    await text('Event winner · S1 · M28 / Q16')
    const participants=await expr(()=>[...document.querySelectorAll('table')]
      .find(t=>t.caption?.innerText==='Seeding and qualification at the cutoff')?.tBodies[0].rows.length)
    assert.equal(participants,8)
    await save('Draw the Finals groups')
    for(let i=0;i<5;i++)await save('Play slot')
    await text('Played matches: 15')
    await save('Confirm tournament result')
    await save('Advance week')
    await text('S1 · W12 · Saved')
  }else{
    assert.equal(phase,'cold')
    await text('S1 · W12 · Saved')
    await text('Saved Finals field · S1 W11')
    await checkHistory([['synthetic-finals',15],['synthetic-template-open',39]])
    assert.deepEqual(writes,[])
  }
  assert.ok(writes.every(url=>url.origin===origin))
  const tour=writes.filter(url=>url.pathname.includes('/calendar-tour/'))
  const transfers=writes.filter(url=>!tour.includes(url)).map(url=>url.pathname)
  assert.deepEqual(transfers,importing?['preview','confirm'].map(step=>'/admin/gen2/archives/jobs/import/'+step):[])
  const [run,branch]=await expr(()=>location.pathname.split('/').slice(-2))
  const base='/admin/gen2/runs/'+run+'/branches/'+branch+'/calendar-tour/'
  const steps=phase==='offers'?['atp-lucky-losers/preview','atp-lucky-losers/execute']:
    phase==='save-offers'?['save']:phase==='draft'?['preview','execute']:actions.flatMap((_,i)=>
    phase==='opening' && i===0 ? ['save'] : ['preview','execute','save'])
  assert.deepEqual(tour.map(url=>url.pathname),steps.map(step=>base+step))
  console.log(JSON.stringify({phase,opening,run,branch,actions:actions.length,head:await expr(head)}))
} finally {
  await browser.close()
}
