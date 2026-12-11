/** Copy review and exact uncertain-command retry; presentation never constructs a second command. */
import {useEffect, useRef, useState} from 'react'
import {ArchiveRestoreRejected, type SavedBranchImportPreview} from '../api/runBranchArchiveImportPreview'
import {confirmArchiveCopy, previewArchiveCopy, type ArchiveCopyAudit} from '../api/runArchiveCopyImport'
import type {ArchiveCopyPreview, ArchiveCopyReceipt, ArchiveCopyRequest} from '../api/runArchiveCopyContract'
import {formatApiError} from '../utils/apiErrors'

export type ArchiveCopyActivity = 'idle' | 'preview' | 'confirm' | 'uncertain' | 'complete'
export type ArchiveCopyProps = {
  file: File
  source: SavedBranchImportPreview
  disabled: boolean
  onActivity: (activity: ArchiveCopyActivity) => boolean
}
type PendingCopy = {file: File; review: ArchiveCopyPreview; audit: ArchiveCopyAudit}
const reviewAgainCodes = new Set([
  'stale_copy_preview','copy_identity_conflict','command_id_reused',
  'copy_source_changed','copy_candidate_changed','copy_plan_changed'
])

export function useSavedRunArchiveCopy(props: ArchiveCopyProps, refreshMessage: string) {
  const {file, source, disabled, onActivity} = props
  const [name,setName] = useState('')
  const [operator,setOperator] = useState('')
  const [reason,setReason] = useState('')
  const [consent,setConsent] = useState(false)
  const [review,setReview] = useState<ArchiveCopyPreview | null>(null)
  const [receipt,setReceipt] = useState<ArchiveCopyReceipt | null>(null)
  const [error,setError] = useState<string | null>(null)
  const [busy,setBusy] = useState<'preview' | 'confirm' | null>(null)
  const [pending,setPending] = useState<PendingCopy | null>(null)
  const pendingRef = useRef<PendingCopy | null>(null)
  const commandId = useRef<string>()
  const createdAt = useRef<string>()
  const generation = useRef(0)
  const inFlight = useRef<AbortController | null>(null)

  useEffect(() => () => {
    generation.current += 1
    inFlight.current?.abort()
  }, [])

  const changeName = (value: string) => {
    if (disabled || pendingRef.current || receipt) return
    generation.current += 1
    inFlight.current?.abort()
    inFlight.current = null
    setName(value)
    setReview(null)
    setConsent(false)
    setError(null)
    setBusy(null)
    onActivity('idle')
  }
  const changeAudit = (field: 'operator' | 'reason', value: string) => {
    if (disabled || pendingRef.current || receipt) return
    if (field === 'operator') setOperator(value)
    else setReason(value)
    setConsent(false)
  }

  const prepare = async () => {
    if (disabled || inFlight.current || pendingRef.current || receipt) return
    if (!onActivity('preview')) return
    const current = ++generation.current
    const controller = new AbortController()
    inFlight.current = controller
    setBusy('preview')
    setReview(null)
    setConsent(false)
    setError(null)
    try {
      commandId.current ??= crypto.randomUUID()
      const request: ArchiveCopyRequest = {commandId: commandId.current}
      if (name.trim()) request.targetDisplayName = name.trim()
      if (createdAt.current) request.createdAt = createdAt.current
      const answer = await previewArchiveCopy(file,source,request,controller.signal)
      if (current !== generation.current || controller.signal.aborted) return
      createdAt.current = answer.created_at
      setName(answer.target_display_name)
      setReview(answer)
    } catch (cause) {
      if (current === generation.current && !controller.signal.aborted) setError(formatApiError(cause))
    } finally {
      if (inFlight.current === controller) inFlight.current = null
      if (current === generation.current) {
        setBusy(null)
        onActivity('idle')
      }
    }
  }

  const reject = (cause: unknown) => {
    if (cause instanceof ArchiveRestoreRejected && reviewAgainCodes.has(cause.code ?? '')) {
      pendingRef.current = null
      setPending(null)
      setReview(null)
      setConsent(false)
      if (cause.code === 'command_id_reused') {
        commandId.current = undefined
        createdAt.current = undefined
      }
      setError(refreshMessage + ' ' + formatApiError(cause))
      onActivity('idle')
    } else {
      setError(formatApiError(cause))
      onActivity('uncertain')
    }
  }

  const confirm = async () => {
    if (disabled || inFlight.current || receipt || !review?.can_copy ||
        !consent || !operator.trim() || !reason.trim()) return
    if (!onActivity('confirm')) return
    const command = pendingRef.current ?? {
      file, review, audit: {operatorLabel: operator.trim(), auditReason: reason.trim()}
    }
    pendingRef.current = command
    setPending(command)
    const current = ++generation.current
    const controller = new AbortController()
    inFlight.current = controller
    setBusy('confirm')
    setError(null)
    try {
      const result = await confirmArchiveCopy(command.file,command.review,command.audit,controller.signal)
      if (current !== generation.current || controller.signal.aborted) return
      setReceipt(result)
      pendingRef.current = null
      setPending(null)
      setConsent(false)
      onActivity('complete')
    } catch (cause) {
      if (current === generation.current && !controller.signal.aborted) reject(cause)
    } finally {
      if (inFlight.current === controller) inFlight.current = null
      if (current === generation.current) setBusy(null)
    }
  }

  return {
    name, operator, reason, consent, review, receipt, error, busy, pending,
    changeName, changeAudit, prepare, confirm,
    changeConsent: (value: boolean) => {
      if (!disabled && !pendingRef.current && !receipt) setConsent(value)
    }
  }
}
