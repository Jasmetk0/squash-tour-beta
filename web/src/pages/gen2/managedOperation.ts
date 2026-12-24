import { useEffect, useRef, useState } from 'react'

/** One request at a time; the synchronous fence also covers duplicate clicks
 * in the same render turn. Page changes discard old responses, not server work.
 */
export function useManagedOperation() {
  const operation = useRef<AbortController | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  useEffect(() => () => {
    operation.current?.abort()
    operation.current = null
  }, [])

  async function run<T>(work: (signal: AbortSignal) => Promise<T>, onSuccess: (value: T) => void,
    onFailure?: () => void): Promise<void> {
    if (operation.current) return
    const handle = new AbortController()
    operation.current = handle
    setBusy(true)
    setError(undefined)
    try {
      const result = await work(handle.signal)
      if (!handle.signal.aborted) onSuccess(result)
    } catch (reason) {
      if (!handle.signal.aborted) {
        setError(reason instanceof Error ? reason.message : String(reason))
        onFailure?.()
      }
    } finally {
      if (operation.current === handle) {
        operation.current = null
        setBusy(false)
      }
    }
  }

  return { busy, error, run, clearError: () => setError(undefined) }
}
