import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [base,run,branch] = process.argv.slice(2)
assert.match(base, /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
for (const id of [run,branch]) assert.match(id, /^[a-zA-Z0-9_-]+$/)
const writes = []
const page = await launch((kind,data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.method === 'POST')
    writes.push(new URL(data.request.url).pathname.split('/').pop())
})
async function transition() {
  await page.click('reason')
  await page.fill('Check synthetic publication after a rule change')
  await page.click('transition',true)
  await page.until('transition preview',async ()=>(await page.get('review'))?.action==='transition',15000)
}
async function commit() {
  const before = await page.get('active')
  await page.click('consent')
  await page.click('execute')
  await page.until('draft',async ()=>(await page.get('active'))?.saved==='false',20000)
  assert.equal((await page.get('active')).head,before.head)
  await page.click('save-consent')
  await page.click('save')
  const after = await page.until('saved',async ()=>{
    const view=await page.get('active')
    return view?.saved==='true' && view.head!==before.head && view
  },20000)
  return after.week
}
try {
  await page.navigate(base+'/admin/runs/'+run+'/tour/editions?gen2=ranking&branch='+branch)
  await page.until('initial load',()=>page.get('active'),20000)
  await transition()
  await page.click('consent')
  await page.click('best-n')
  await page.fill('1')
  await page.until('transition confirmation withdrawn',async ()=>!await page.get('execute'),5000)
  await page.click('review-best-n')
  await page.until('impact',()=>page.get('best-n-impact'),15000)
  const rows = await page.evaluate('document.querySelectorAll(\'[data-testid="best-n-impact"] tbody tr\').length')
  assert.equal(rows,12)
  assert(await page.evaluate('document.querySelector(\'[data-testid="execute"]\').disabled'))
  assert.deepEqual(writes,['preview','impact','preview'])
  assert.equal(await commit(),'10')
  await transition()
  assert.equal(await page.get('best-n'),null)
  assert.equal(await commit(),'11')
  assert.deepEqual(writes,['preview','impact','preview','execute','save','preview','execute','save'])
  console.log('Chrome verified',rows,'changed rows and two separate Saves')
} finally {
  await page.close()
}
