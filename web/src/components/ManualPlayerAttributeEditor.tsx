import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { RunBranchListResponse } from '../api/types'
import {
  confirmAttribute, publishAttributeDraft, readAttributeEditBasis, reviewAttribute,
  type AttributeEditBasis, type AttributeEditScope, type AttributeInput, type AttributeReview,
} from '../api/manualPlayerAttribute'
import { formatApiError } from '../utils/apiErrors'

type Props = AttributeEditScope & { cs: boolean }
type Basis = Extract<AttributeEditBasis, { status: 'ready' }>

function SaveAttributeDraft({ scope, review }: { scope: Props; review: AttributeReview }): JSX.Element {
  const { cs, runId, branchId, savedHead } = scope
  const client = useQueryClient()
  const key = ['admin-run-branches', runId]
  const save = useMutation({
    mutationFn: () => publishAttributeDraft(scope, review),
    onSuccess: revisionId => {
      client.setQueryData<RunBranchListResponse>(key, previous => previous && ({
        ...previous,
        run_branches: previous.run_branches.map(branch => branch.branch_id === branchId
          && branch.run_id === runId && branch.saved_head_revision_id === savedHead
          ? { ...branch, saved_head_revision_id: revisionId }
          : branch),
      }))
      void client.invalidateQueries({ queryKey: key })
    },
    onError: () => { void client.invalidateQueries({ queryKey: key }) },
  })
  return <>
    <p role="status">{save.isSuccess
      ? (cs ? 'Změna je uložená v nové revizi.' : 'The change is Saved in a new revision.')
      : (cs ? 'Změna je ve Working Draftu. Save uloží celý návrh Tour této větve.'
        : 'The change is in the Working Draft. Save publishes the entire Tour draft of this Branch.')}</p>
    {save.isError && <p role="alert">{formatApiError(save.error)}</p>}
    {!save.isSuccess && <button type="button" disabled={save.isPending} onClick={() => save.mutate()}>
      {cs ? 'Ruční Save Tour' : 'Manual Tour Save'}
    </button>}
  </>
}

function ConfirmAttribute({ scope, review, edit }: {
  scope: Props
  review: AttributeReview
  edit: () => void
}): JSX.Element {
  const { cs } = scope
  const { impact } = review
  const commit = useMutation({ mutationFn: () => confirmAttribute(scope, review) })
  if (commit.isSuccess) return <SaveAttributeDraft scope={scope} review={review} />
  return <>
    <dl className="metadata-list">
      <dt>{impact.attribute}</dt><dd>{impact.value_before} → {impact.value_after}</dd>
      <dt>OVR</dt><dd>{impact.ovr_before} → {impact.ovr_after}</dd>
      <dt>{cs ? 'Účinnost' : 'Effective'}</dt>
      <dd>S{impact.effective_week.season_index + 1} / W{impact.effective_week.week}</dd>
    </dl>
    {commit.isError && <p role="alert">{formatApiError(commit.error)}</p>}
    <button type="button" disabled={commit.isPending} onClick={() => commit.mutate()}>
      {cs ? 'Potvrdit ruční změnu' : 'Confirm manual change'}
    </button>
    <button type="button" disabled={commit.isPending} onClick={edit}>
      {cs ? 'Zpět k zadání' : 'Back to inputs'}
    </button>
  </>
}

function AttributeInputs({ scope, basis }: { scope: Props; basis: Basis }): JSX.Element {
  const { cs } = scope
  const [name, setName] = useState('')
  const [value, setValue] = useState('')
  const [operator, setOperator] = useState('')
  const [reason, setReason] = useState('')
  const before = basis.attributes.find(([attribute]) => name === attribute)?.[1]
  const number = Number(value)
  const complete = before !== undefined && /^\d{1,3}$/.test(value) && number <= 200 &&
    number !== before && Boolean(operator.trim() && reason.trim())
  const review = useMutation({
    mutationFn: (input: AttributeInput) => reviewAttribute(scope, basis, input),
  })
  if (review.data) {
    return <ConfirmAttribute scope={scope} review={review.data} edit={() => review.reset()} />
  }
  return <form onSubmit={event => {
    event.preventDefault()
    if (complete && before !== undefined && !review.isPending) {
      review.mutate({ name, value: number, before, operator: operator.trim(), reason: reason.trim() })
    }
  }}>
    <fieldset disabled={review.isPending}>
      <label>{cs ? 'Atribut' : 'Attribute'}
        <select aria-label={cs ? 'Atribut' : 'Attribute'} value={name}
          onChange={event => setName(event.target.value)} required>
          <option value="">{cs ? 'Vyberte atribut' : 'Choose an attribute'}</option>
          {basis.attributes.map(([attribute, current]) =>
            <option key={attribute} value={attribute}>{attribute} ({current})</option>)}
        </select>
      </label>
      <label>{cs ? 'Nová hodnota' : 'New value'}
        <input type="number" min={0} max={200} step={1} value={value}
          onChange={event => setValue(event.target.value)} required />
      </label>
      <label>{cs ? 'Jméno operátora' : 'Operator label'}
        <input maxLength={160} value={operator} onChange={event => setOperator(event.target.value)} required />
      </label>
      <label>{cs ? 'Důvod změny' : 'Reason for the change'}
        <textarea maxLength={1000} value={reason} onChange={event => setReason(event.target.value)} required />
      </label>
      <button type="submit" disabled={!complete}>
        {cs ? 'Zkontrolovat změnu' : 'Review attribute change'}
      </button>
    </fieldset>
    {review.isError && <p role="alert">{formatApiError(review.error)}</p>}
  </form>
}

function LoadAttributeInputs(props: Props): JSX.Element {
  const { cs, runId, branchId, savedHead, playerId } = props
  const basis = useQuery({
    queryKey: ['manual-player-attribute-basis', runId, branchId, savedHead, playerId],
    queryFn: ({ signal }) => readAttributeEditBasis(props, signal),
    retry: false,
    gcTime: 0,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  })
  if (basis.isPending) return <p role="status">{cs ? 'Načítám Working stav…' : 'Loading Working state…'}</p>
  if (basis.isError) return <p role="alert">{formatApiError(basis.error)}</p>
  if (basis.data.status === 'unsupported') return <p role="status">{cs
    ? 'Ruční změnu nabízí nativní fork Runu.'
    : 'Manual attribute editing is available on native Run forks.'}</p>
  if (basis.data.status === 'started') return <p role="status">{cs
    ? 'Hra už v tomto týdnu začala. Pro změnu zvolte jiný bod větvení.'
    : 'Play has started this week. Choose a different branch point to edit.'}</p>
  return <AttributeInputs scope={props} basis={basis.data} />
}

export function ManualPlayerAttributeEditor(props: Props): JSX.Element {
  const [open, setOpen] = useState(false)
  const label = props.cs ? 'Nastavit atribut od tohoto týdne' : 'Set an attribute from this week'
  return <section aria-label={label}>
    <button type="button" aria-expanded={open} onClick={() => setOpen(value => !value)}>
      {open ? (props.cs ? 'Zavřít ruční úpravu' : 'Close manual edit') : label}
    </button>
    {open && <LoadAttributeInputs {...props} />}
  </section>
}
