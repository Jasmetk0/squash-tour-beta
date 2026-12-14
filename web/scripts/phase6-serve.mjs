// Serve a private build and only one explicit Admin branch on loopback.
import http from 'node:http'
import { readFile } from 'node:fs/promises'
import { pathToFileURL } from 'node:url'

const asset = /^\/assets\/[a-zA-Z0-9._-]+\.(js|css|svg|woff2)$/
const allowedRead = /^\/(calendar-tour\/v2\/(active|verified|history(\/[0-9]+)?|players\/[^/]+\/contributions)|packages\/fax-opening\/adoptions)$/
const allowedWrite = /^\/calendar-tour\/(preview|execute|save)$/
const id = value => typeof value === 'string' && /^[a-zA-Z0-9._-]{1,128}$/.test(value) && !['.', '..'].includes(value)

export async function serve(port, run, branch) {
  if (!id(run) || !id(branch) || !/^[1-9]\d{0,4}$/.test(port) || Number(port) > 65535)
    throw Error('Expected backend PORT, Run and Branch')
  const root = '/admin/runs/' + run + '/branches/' + branch
  const path = '/admin/runs/' + run + '/tour/editions'
  const requests = []
  let origin
  const server = http.createServer((req, res) => {
    res.setHeader('Cache-Control', 'no-store')
    res.setHeader('X-Content-Type-Options', 'nosniff')
    res.setHeader('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
    res.setHeader('Referrer-Policy', 'no-referrer')
    const reject = status => { res.writeHead(status); res.end() }
    if ('http://' + req.headers.host !== origin || (req.headers.origin && req.headers.origin !== origin) ||
      !['none', 'same-origin', undefined].includes(req.headers['sec-fetch-site'])) return reject(403)
    const pathname = req.url.split('?')[0]
    if (pathname.startsWith('/internal-gen2' + root + '/')) {
      const suffix = pathname.slice('/internal-gen2'.length + root.length)
      const headers = {}
      if (req.method === 'POST' && allowedWrite.test(suffix)) {
        const token = req.headers['x-gen2-snapshot']
        if (req.headers.origin !== origin || req.headers['content-type'] !== 'application/json' ||
          !/^[a-f0-9]{64}$/.test(token ?? '')) return reject(403)
        headers['content-type'] = 'application/json'
        headers['x-gen2-snapshot'] = token
      } else if (req.method !== 'GET' || !allowedRead.test(suffix)) return reject(404)
      // No request/response bodies, authorization headers, player IDs or query tokens in telemetry.
      const measurement = { route: suffix.includes('/players/') ? 'contributions' : suffix.split('/').pop(),
        start: Date.now() }
      requests.push(measurement)
      if (requests.length > 1024) requests.shift()
      const upstream = http.request({
        hostname: '127.0.0.1', port: Number(port), path: req.url.slice('/internal-gen2'.length),
        headers, method: req.method
      }, reply => {
        measurement.status = reply.statusCode
        res.writeHead(reply.statusCode, { 'Content-Type': 'application/json' })
        reply.on('error', () => res.destroy())
        reply.pipe(res)
      })
      const timeout = setTimeout(() => upstream.destroy(), 120000)
      res.once('close', () => {
        clearTimeout(timeout)
        measurement.end = Date.now()
        measurement.ms = measurement.end - measurement.start
        measurement.complete = res.writableFinished
        upstream.destroy()
      })
      upstream.on('error', () => {
        if (!res.headersSent) reject(502)
        else res.destroy()
      })
      req.pipe(upstream)
      return
    }
    if (req.method !== 'GET') return reject(404)
    const isPage = pathname === path || (pathname.startsWith('/admin/') && req.headers.accept?.includes('text/html'))
    if (!isPage && !asset.test(pathname)) return reject(404)
    const file = isPage ? '/index.html' : pathname
    const types = {html:'text/html', js:'text/javascript', css:'text/css', svg:'image/svg+xml', woff2:'font/woff2'}
    readFile(new URL('../dist' + file, import.meta.url)).then(data => {
      res.writeHead(200, {'Content-Type': types[file.split('.').pop()]})
      res.end(data)
    }).catch(() => reject(404))
  })
  await new Promise((resolve, reject) => {
    server.once('error', reject)
    server.listen(0, '127.0.0.1', resolve)
  })
  origin = 'http://127.0.0.1:' + server.address().port
  return { url: origin + path + '?gen2=active&branch=' + branch, requests,
    close() {server.close(); server.closeAllConnections()} }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const app = await serve(...process.argv.slice(2))
  console.log(app.url)
}
