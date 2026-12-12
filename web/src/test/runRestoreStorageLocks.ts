/** Unit-test Web Locks boundary. It models exclusive per-name queues, not browser/process integration. */
import {vi} from 'vitest'

type ExclusiveLock = Readonly<{name: string; mode: 'exclusive'}>
type LockCallback = (lock: ExclusiveLock) => unknown | PromiseLike<unknown>
type LockRequest = (name: string, options: {mode: 'exclusive'}, callback: LockCallback) => Promise<unknown>

/** Hold the lock through an asynchronous callback and release on either resolution or rejection. */
function queueExclusive(
  tails: Map<string, Promise<void>>, name: string, callback: LockCallback
): Promise<unknown> {
  const previous = tails.get(name) ?? Promise.resolve()
  let release!: () => void
  const completed = new Promise<void>(resolve => {release = resolve})
  const tail = previous.then(() => completed)
  tails.set(name, tail)
  return previous.then(async () => {
    try {
      return await callback(Object.freeze({name, mode: 'exclusive'}))
    } finally {
      release()
      if (tails.get(name) === tail) tails.delete(name)
    }
  })
}

/** Install once per test; vi.unstubAllGlobals restores the original Navigator afterwards. */
export function stubRestoreStorageLocks() {
  const tails = new Map<string, Promise<void>>()
  const request = vi.fn<LockRequest>((name, options, callback) => {
    if (options?.mode !== 'exclusive') {
      return Promise.reject(new Error('This test helper supports explicit exclusive locks only.'))
    }
    return queueExclusive(tails, name, callback)
  })
  const manager = {request}
  const original = navigator
  // Keep the real Navigator getters and method receivers used by other components.
  const scoped = new Proxy(original, {
    get(target, key) {
      if (key === 'locks') return manager
      const value = Reflect.get(target, key, target)
      return typeof value === 'function' ? value.bind(target) : value
    },
    has(target, key) {return key === 'locks' || Reflect.has(target, key)}
  })
  vi.stubGlobal('navigator', scoped)
  return request
}
