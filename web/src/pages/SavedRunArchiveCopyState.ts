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
type CopyDecision = {
  name: string
  review: ArchiveCopyPreview | null
  consent: boolean
  audit: ArchiveCopyAudit
}

/** Capture the reviewed inputs once; an uncertain command keeps its original snapshot. */
function captureCopyCommand(file: File, decision: CopyDecision, pending: PendingCopy | null): PendingCopy | null {
  const {review,consent,audit} = decision
  if (!review?.can_copy || !consent || !audit.operatorLabel.trim() || !audit.auditReason.trim()) return null
  return pending ?? {
    file, review,
    audit: {operatorLabel: audit.operatorLabel.trim(), auditReason: audit.auditReason.trim()}
  }
}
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
  const decision = useRef<CopyDecision>({
    name: '',
    review: null,
    consent: false,
    audit: {operatorLabel: '', auditReason: ''}
  })
  const completed = useRef(false)
  const pendingRef = useRef<PendingCopy | null>(null)
  const commandId = useRef<string>()
  const createdAt = useRef<string>()
  const generation = useRef(0)
  const inFlight = useRef<AbortController | null>(null)

  useEffect(() => () => {
    generation.current += 1
    inFlight.current?.abort()
  }, [])

  const revokeConsent = () => {
    decision.current.consent = false
    setConsent(false)
  }
  const replaceReview = (value: ArchiveCopyPreview | null) => {
    decision.current.review = value
    setReview(value)
    revokeConsent()
  }
  const changeName = (value: string) => {
    if (disabled || pendingRef.current || completed.current) return
    generation.current += 1
    inFlight.current?.abort()
    inFlight.current = null
    decision.current.name = value
    setName(value)
    replaceReview(null)
    setError(null)
    setBusy(null)
    onActivity('idle')
  }
  const changeAudit = (field: 'operator' | 'reason', value: string) => {
    if (disabled || pendingRef.current || completed.current) return
    if (field === 'operator') {
      decision.current.audit = {...decision.current.audit,operatorLabel: value}
      setOperator(value)
    } else {
      decision.current.audit = {...decision.current.audit,auditReason: value}
      setReason(value)
    }
    revokeConsent()
  }

  const prepare = async () => {
    if (disabled || inFlight.current || pendingRef.current || completed.current) return
    if (!onActivity('preview')) return
    const current = ++generation.current
    const controller = new AbortController()
    inFlight.current = controller
    setBusy('preview')
    replaceReview(null)
    setError(null)
    try {
      commandId.current ??= crypto.randomUUID()
      const request: ArchiveCopyRequest = {commandId: commandId.current}
      if (decision.current.name.trim()) request.targetDisplayName = decision.current.name.trim()
      if (createdAt.current) request.createdAt = createdAt.current
      const answer = await previewArchiveCopy(file,source,request,controller.signal)
      if (current !== generation.current || controller.signal.aborted) return
      createdAt.current = answer.created_at
      decision.current.name = answer.target_display_name
      setName(answer.target_display_name)
      replaceReview(answer)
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
      replaceReview(null)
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

  const sendConfirmedCopy = async (command: PendingCopy, current: number, controller: AbortController) => {
    try {
      const result = await confirmArchiveCopy(command.file,command.review,command.audit,controller.signal)
      if (current !== generation.current || controller.signal.aborted) return
      completed.current = true
      setReceipt(result)
      pendingRef.current = null
      setPending(null)
      revokeConsent()
      onActivity('complete')
    } catch (cause) {
      if (current === generation.current && !controller.signal.aborted) reject(cause)
    } finally {
      if (inFlight.current === controller) inFlight.current = null
      if (current === generation.current) setBusy(null)
    }
  }

  const confirm = async () => {
    if (disabled || inFlight.current || completed.current) return
    const command = captureCopyCommand(file,decision.current,pendingRef.current)
    if (!command || !onActivity('confirm')) return
    pendingRef.current = command
    setPending(command)
    const current = ++generation.current
    const controller = new AbortController()
    inFlight.current = controller
    setBusy('confirm')
    setError(null)
    await sendConfirmedCopy(command,current,controller)
  }

  return {
    name, operator, reason, consent, review, receipt, error, busy, pending,
    changeName, changeAudit, prepare, confirm,
    changeConsent: (value: boolean) => {
      if (!disabled && !pendingRef.current && !completed.current && decision.current.review?.can_copy) {
        decision.current.consent = value
        setConsent(value)
      }
    }
  }
}
