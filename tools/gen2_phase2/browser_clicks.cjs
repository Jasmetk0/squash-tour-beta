// Play a managed career in the real Admin page and time every click until the page can be used again.
//
//   python -m beta_engine.experiment_gen2.internal serve-managed COPY_OF_ROOT --port 8113
//   node tools/gen2_phase2/browser_clicks.cjs 8113 RUN_ID BRANCH_ID 40
//
// Needs web/dist and Playwright. It saves into the career, so serve a copy. Each line has the
// button, the time until the next button is usable and the API requests with their own times.
const {chromium} = require('playwright')

const [port, run, branch, rounds = '10'] = process.argv.slice(2)
const url = `http://127.0.0.1:${port}/admin/gen2/${run}/${branch}`
const NEXT = [/Odehrát/, /Potvrdit výsledek/, /Vyhodnotit/, /Posunout/]
const STEPS = [
  {choose: names => NEXT.map(next => names.find(name => name.startsWith('Zkontrolovat:') && next.test(name))).find(Boolean),
    ready: '^Provést'},
  {choose: names => names.find(name => name.startsWith('Provést')), ready: '^Uložit turnajovou'},
  {choose: names => names.find(name => name.startsWith('Uložit turnajovou')), ready: '^Zkontrolovat:'},
]

async function main() {
  const browser = await chromium.launch()
  const page = await browser.newPage({viewport: {width: 1400, height: 1000}})
  let requests = []
  const started = new Map()
  page.on('request', request => started.set(request, Date.now()))
  page.on('requestfinished', request => {
    if (['fetch', 'xhr'].includes(request.resourceType())) {
      requests.push([request.method(), Date.now() - started.get(request),
        new URL(request.url()).pathname.replace(/.*branch-[a-f0-9]+/, '')])
    }
  })
  const usable = pattern => page.waitForFunction(source => [...document.querySelectorAll('button')].some(
    button => !button.disabled && new RegExp(source).test(button.textContent.trim())), pattern, {timeout: 180000})
  const names = () => page.$$eval('button', all => all.filter(button => !button.disabled && button.checkVisibility())
    .map(button => button.textContent.trim()))
  const report = (name, from) => console.log(JSON.stringify({click: name, ms: Date.now() - from, requests}))

  let from = Date.now()
  await page.goto(url)
  await usable('^Zkontrolovat:')
  report('open', from)
  for (let round = 0; round < Number(rounds); round++) {
    for (const {choose, ready} of STEPS) {
      const name = choose(await names())
      if (!name) {
        console.log(JSON.stringify({stopped: await names()}))
        return browser.close()
      }
      requests = []
      from = Date.now()
      await page.click(`button:text-is(${JSON.stringify(name)})`)
      await usable(ready)
      report(name, from)
      await page.waitForTimeout(60)
    }
  }
  await browser.close()
}

main().catch(error => { console.error(error); process.exit(1) })
