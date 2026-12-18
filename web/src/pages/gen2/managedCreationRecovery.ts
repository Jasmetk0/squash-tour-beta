import {readManagedCreateConfirmation, type CreateConfirm} from '../../api/gen2Managed'

// UI recovery hint only: server reservations/history and signed proofs are authoritative.
// A pending Write is never sent automatically on mount, reload or navigation.
export const pendingManagedCreationKey = 'squash-engine:gen2-managed-create-v1'
const keys = ['display_name', 'profile_id', 'preview_fingerprint', 'command_id'] as const
function pendingValue(raw: string | null): CreateConfirm | undefined {
  if (raw === null) return undefined
  try { return readManagedCreateConfirmation(JSON.parse(raw)) }
  catch { return undefined } // malformed recovery record is never an executable review
}

const isSame = (a: CreateConfirm, b?: CreateConfirm) => Boolean(b && keys.every(key => a[key] === b[key]))

export function readPendingManagedCreation(): {review?: CreateConfirm; incompatible: boolean} {
  try {
    const raw = sessionStorage.getItem(pendingManagedCreationKey)
    const review = pendingValue(raw)
    return {review, incompatible: raw !== null && review === undefined}
  } catch {
    return {incompatible: true}
  }
}

export function storePendingManagedCreation(confirmed: CreateConfirm): void {
  const serialized = JSON.stringify(confirmed)
  const raw = sessionStorage.getItem(pendingManagedCreationKey)
  if (!isSame(confirmed, pendingValue(serialized)) || (raw !== null && !isSame(confirmed, pendingValue(raw)))) {
    throw new Error('A different or invalid Gen II creation recovery record is already present')
  }
  if (raw === null) sessionStorage.setItem(pendingManagedCreationKey, serialized)
}

export function clearPendingManagedCreation(confirmed: CreateConfirm): void {
  try {
    // Successful server confirmation must not look like failure if the browser
    // disallows removal. Leaving this exact idempotent retry hint is harmless.
    if (isSame(confirmed, pendingValue(sessionStorage.getItem(pendingManagedCreationKey)))) {
      sessionStorage.removeItem(pendingManagedCreationKey)
    }
  } catch { /* the server result remains authoritative */ }
}
