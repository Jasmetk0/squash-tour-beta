// Opt-in check for the large synthetic two-season transfer on a disposable loopback installation.
import assert from 'node:assert/strict'
import {createReadStream,readFileSync} from 'node:fs'
import {launch} from './phase6-chrome.mjs'

const [origin,phase,path,summary]=process.argv.slice(2)
assert.match(origin??'',/^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
assert.ok(['import','cold'].includes(phase))
const scope=JSON.parse(readFileSync(summary,'utf8'))
assert.equal(scope.editions.length,10)
assert.ok(scope.bytes>0 && scope.bytes<536870912 && path.endsWith('.sqg2'))

const writes=[],polled=new Set(),opened=[]
const browser=await launch((type,{request})=>{
  if(type!=='Network.requestWillBeSent')return
  const url=new URL(request.url)
  if(request.method==='POST')writes.push(url)
  if(request.method==='GET' && url.pathname.includes('/archives/jobs/'))polled.add(url.pathname)
  if(request.method==='GET' && url.pathname.endsWith('/calendar-tour/closed-history')){
    opened.push(url.searchParams.get('edition_id'))
  }
})
const expr=(fn,...args)=>browser.evaluate('('+fn.toString()+')('+args.map(x=>JSON.stringify(x)).join(',')+')')
const wait=(label,fn,...args)=>browser.until(label,async()=>{
  const result=await expr(fn,...args)
  if(!result){
    const error=await expr(()=>document.querySelector('[role=alert]')?.textContent)
    if(error)throw Error('Admin rejected '+label+' ('+error.slice(0,200)+')')
  }
  return result
},1800000)
const text=value=>wait(value,v=>document.body.innerText.includes(v),value)
const name='Played ATP review'
const click=(tag,value)=>wait(value,(tag,value)=>{
  const el=[...document.querySelectorAll(tag)].find(e=>e.textContent.trim()===value)
  if(!el || el.matches(':disabled') || !el.checkVisibility())return false
  el.click()
  return true
},tag,value)

async function selectFile(){
  // Limit each local Chrome protocol message. The application still receives a single real File.
  await expr(()=>{window.atpPieces=[]})
  for await (const bytes of createReadStream(path,{highWaterMark:1024*1024})){
    await expr(data=>{
      const part=typeof Uint8Array.fromBase64==='function'
        ? Uint8Array.fromBase64(data) : Uint8Array.from(atob(data),s=>s.charCodeAt(0))
      window.atpPieces.push(new Blob([part]))
    },bytes.toString('base64'))
  }
  const size=await expr(()=>{
    const file=new File(window.atpPieces,'two-seasons-played.sqg2')
    delete window.atpPieces
    const input=document.getElementById('portable-import-file')
    const transfer=new DataTransfer()
    transfer.items.add(file)
    input.files=transfer.files
    input.dispatchEvent(new Event('change',{bubbles:true}))
    return input.files[0].size
  })
  assert.equal(size,scope.bytes)
  await wait('editable transfer name',()=>{
    const field=document.getElementById('portable-import-name')
    if(field.disabled)return false
    field.focus()
    field.select()
    return true
  })
  await browser.fill(name)
}

async function transfer(){
  await text('Import portable career')
  await selectFile()
  await click('button','Validate archive')
  await click('button','Cancel operation')
  await text('Archive validation discarded.')
  assert.equal(await expr(()=>Boolean(document.querySelector('[aria-label="Archive validation preview"]'))),false)
  const base='/admin/gen2/archives/jobs/'
  assert.deepEqual(writes.map(r=>r.pathname).slice(0,1),[base+'import/preview'])
  assert.equal(writes.length,2)
  assert.match(writes[1].pathname,/^\/admin\/gen2\/archives\/jobs\/archjob-[a-zA-Z0-9]+\/cancel$/)
  const cancelled=writes[1].pathname.slice(0,-7)
  assert.ok(polled.has(cancelled))
  await click('button','Validate archive')
  await wait('full reviewed transfer',count=>document.querySelector('[aria-label="Archive validation preview"]')
    ?.textContent.includes(count+' revisions'),scope.revisions)
  assert.equal(writes.length,3)
  await click('button','Confirm career import')
  await text('Career imported successfully: '+name)
  assert.deepEqual(writes.map(r=>r.pathname),[
    base+'import/preview',cancelled+'/cancel',base+'import/preview',base+'import/confirm',
  ])
  await click('a','Open imported career')
}

async function checkSeason(index,editions){
  const totals={ordinary:0,finals:0}
  await wait('choose S'+(index+1),index=>{
    const season=[...document.querySelectorAll('select')].find(e=>
      [...e.options].some(o=>o.textContent.startsWith('S'+(index+1)+' · tournaments:')))
    if(!season || season.disabled)return false
    season.value=String(index)
    season.dispatchEvent(new Event('change',{bubbles:true}))
    return true
  },index)
  for(const row of editions){
    await wait('open S'+(index+1)+' W'+row.week,week=>{
      const list=document.querySelector('[aria-label="Tournaments of the season"]')
      const buttons=[...list.querySelectorAll('button')].filter(el=>el.textContent.startsWith('W'+week+' · '))
      if(buttons.length!==1 || buttons[0].disabled)return false
      buttons[0].click()
      return true
    },row.week)
    await browser.until('history request for '+row.id,()=>opened.at(-1)===row.id)
    const actual=await wait('published totals for '+row.id,()=>{
      const list=document.querySelector('[aria-label="Tournaments of the season"]')
      const played=list.parentElement.querySelector('[data-played-matches]')
      if(!played || list.querySelector('button:disabled'))return false
      const matches=[...played.querySelectorAll('tbody tr')]
      const points=list.parentElement.querySelector('[aria-label="Tournament points"]')
      return {
        label:played.querySelector('[data-played-count]').textContent,
        displayed:played.querySelector('[data-rallies]').textContent,
        matches:matches.length,rallies:matches.reduce((n,r)=>n+Number(r.cells[3].textContent),0),
        results:points?.children.length,
      }
    })
    assert.ok(actual.rallies>0)
    assert.deepEqual(actual,{label:'Played matches: '+row.matches,displayed:'Rallies: '+actual.rallies,
      matches:row.matches,rallies:actual.rallies,results:row.results})
    totals[row.kind]+=actual.rallies
  }
  assert.deepEqual(totals,scope.rallies[index])
}

try{
  await browser.navigate(origin+'/admin/gen2')
  await wait('managed catalogue',()=>Boolean(document.getElementById('managed-gen2-run-name')))
  await expr(()=>localStorage.setItem('squash-engine-language-v1','en'))
  await browser.navigate(origin+'/admin/gen2')
  if(phase==='import')await transfer()
  else await click('a','Open '+name)
  await text('Synthetic ATP template test.')
  await text('S3 · W1 · Saved')
  await text('Finished tournaments')
  const count=await wait('official ranking',()=>{
    const ranking=[...document.querySelectorAll('table')].find(t=>
      t.tHead?.rows[0].cells[0].textContent==='#' && t.tHead.rows[0].cells[2]?.textContent==='Points')
    return ranking?.tBodies[0].rows.length
  })
  assert.equal(count,scope.ranking)
  for(const i of [1,0])await checkSeason(i,scope.editions.filter(r=>r.season===i))
  assert.deepEqual(opened.slice(-10),[1,0].flatMap(i=>scope.editions.filter(r=>r.season===i).map(r=>r.id)))
  const head=await expr(()=>[...document.querySelectorAll('p')].find(p=>
    p.textContent.startsWith('Saved revision'))?.querySelector('code')?.textContent)
  assert.equal(head,scope.head)
  const [run,branch]=await expr(()=>location.pathname.split('/').slice(-2))
  assert.ok(writes.every(url=>url.origin===origin))
  assert.equal(writes.length,phase==='import'?4:0)
  console.log(JSON.stringify({phase,run,branch,head,ranking:count,posts:writes.length,jobs:[...polled],
    cancelled:phase==='import'?writes[1].pathname.slice(0,-7):null}))
}finally{
  await browser.close()
}
