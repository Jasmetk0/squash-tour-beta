// Chrome DevTools pipe. No listening debugger port or persistent browser profile.
import {spawn} from 'node:child_process'
import {mkdtemp, rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {setTimeout as wait} from 'node:timers/promises'

export async function launch(measure) {
  const profile = await mkdtemp(join(tmpdir(), 'gen2-browser-'))
  const child = spawn(process.env.CHROME_BIN || 'google-chrome', [
    '--user-data-dir=' + profile, '--remote-debugging-pipe', '--headless=new',
    '--disable-background-networking', '--disable-sync', '--no-first-run',
    '--disable-default-apps', '--disable-dev-shm-usage', '--window-size=1440,1000', 'about:blank'
  ], {stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe']})
  const exited = new Promise(resolve => {
    child.once("exit", resolve)
    child.once("error", resolve)
  })
  const pending = new Map()
  let cursor = 0
  let buffer = ''
  let failure
  const stop = reason => {
    failure = reason
    for (const {reject} of pending.values()) reject(reason)
    pending.clear()
  }
  child.on('error', stop)
  child.once('exit', code => stop(Error('Chrome exited (' + code + ')')))
  child.stdio[3].on('error', stop)
  child.stdio[4].setEncoding('utf8').on('error', stop).on('data', data => {
    buffer += data
    let end
    while ((end = buffer.indexOf('\0')) >= 0) {
      const message = JSON.parse(buffer.slice(0, end))
      buffer = buffer.slice(end + 1)
      if (message.method?.startsWith("Network.")) measure(message.method, message.params)
      const task = pending.get(message.id)
      if (!task) continue
      pending.delete(message.id)
      if (message.error) task.reject(Error(message.error.message))
      else task.resolve(message.result)
    }
  })
  function call(method, params = {}, sessionId) {
    return new Promise((resolve, reject) => {
      if (failure) return reject(failure)
      const id = ++cursor
      const timer = setTimeout(() => {
        pending.delete(id)
        reject(Error('Chrome timeout on ' + method))
      }, 30000)
      pending.set(id, {
        resolve(value) {clearTimeout(timer); resolve(value)},
        reject(error) {clearTimeout(timer); reject(error)}
      })
      child.stdio[3].write(JSON.stringify({id, method, params, sessionId}) + '\0')
    })
  }
  async function close() {
    try { await call('Browser.close') } catch { /* Already closed */ }
    await Promise.race([exited, wait(3000, undefined, {ref:false})])
    if (child.exitCode === null && child.signalCode === null && child.pid) {
      child.kill()
      await Promise.race([exited, wait(3000, undefined, {ref:false})])
    }
    await rm(profile, {force:true, recursive:true, maxRetries:4})
  }
  try {
    const {targetId} = await call('Target.createTarget', {url:'about:blank'})
    const {sessionId} = await call('Target.attachToTarget', {targetId, flatten:true})
    const send = (method, params) => call(method, params, sessionId)
    await send('Network.enable')
    await send('Page.enable')
    await send('Page.bringToFront')
    await send('Runtime.enable')
    async function evaluate(expression) {
      const {result, exceptionDetails} = await send('Runtime.evaluate',
        {expression, awaitPromise:true, returnByValue:true})
      if (exceptionDetails) throw Error('Browser evaluation failed: ' + exceptionDetails.text)
      return result.value
    }
    const selector = (id, action = false) => 'document.querySelector(' +
      JSON.stringify((action ? 'button[data-action=' : '[data-testid=') + JSON.stringify(id) + ']') + ')'
    const get = id => evaluate(selector(id) + '?.dataset ? {...' + selector(id) + '.dataset} : null')
    async function until(description, probe, timeout = 124000) {
      const start = Date.now()
      while (Date.now() - start < timeout) {
        const error = await evaluate(selector('gen2-error') + '?.textContent')
        if (error) throw Error('Admin rejected ' + description + ' (' + (error.match(/HTTP \d+/)?.[0] ?? 'validation') + ')')
        const value = await probe()
        if (value) return value
        await wait(35)
      }
      throw Error('Timed out waiting for ' + description)
    }
    async function click(id, action = false) {
      const element = selector(id, action)
      const point = await until(id, () => evaluate('(() => { const el=' + element + ';' +
        'if (!el || el.matches(":disabled")) return null; el.scrollIntoView({block:"center",behavior:"instant"});' +
        'const r=el.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2} })()'), 20000)
      for (const type of ['mousePressed','mouseReleased'])
        await send('Input.dispatchMouseEvent', {...point, type, button:'left', clickCount:1})
    }
    return {
      get, click, until, evaluate, close, pid:child.pid,
      beforeDocument: source => send('Page.addScriptToEvaluateOnNewDocument', {source}),
      navigate: url => send('Page.navigate', {url}),
      fill: text => send('Input.insertText', {text}),
      rendered: () => evaluate('new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true))))'),
      available: action => evaluate('!!' + selector(action, true) + ' && !' + selector(action, true) + '.matches(":disabled")')
    }
  } catch (error) {
    await close()
    throw error
  }
}
