import type { CalendarDateReview, RunSourcePackagePreview } from '../api/runPackageSetup'

export type CalendarChoices = {
  weeks: Record<string, number>
  excluded: string[]
}

export const emptyChoices: CalendarChoices = { weeks: {}, excluded: [] }

export function reviewedWeeksMatch(preview: RunSourcePackagePreview, weeks: CalendarChoices['weeks']) {
  const dates = preview.calendar_dates ?? {}
  return Object.keys(weeks).every(key => dates[key]?.explicit && weeks[key] === dates[key].target_week) &&
    Object.entries(dates).every(([key, date]) => !date.explicit || weeks[key] === date.target_week)
}

export function selectionForCopy(preview: RunSourcePackagePreview, choices: CalendarChoices) {
  const { weeks, excluded } = choices
  if (!excluded.length && !Object.keys(weeks).length) return {}
  const labels = preview.document.entities.map(item => {
    const id = (item as { source_entity_id?: string } | null)?.source_entity_id
    if (!id) throw new Error('Review the Calendar source again. An event identity is missing.')
    return preview.document.package_id + '/' + id
  })
  return {
    ...(excluded.length ? { selected_entities: labels.filter(label => !excluded.includes(label)) } : {}),
    ...(Object.keys(weeks).length ? { calendar_weeks: weeks } : {})
  }
}

function weekRange(start: number | null, end: number | null, year: number | null, yearWeek: number | null) {
  if (start === null) return 'Unreadable week'
  const range = end === null || start === end ? 'W' + start : 'W' + start + '–W' + end
  return year === null || yearWeek === null ? range : range + ' · ' + year + ' YW' + yearWeek
}

function Dependencies({ dates }: { dates: CalendarDateReview }) {
  const items = Object.entries(dates.dependencies)
  if (!items.length) return null
  return <details>
    <summary>Entry and Qualification dates</summary>
    <ul>{items.map(([name, date]) => <li key={name}>
      {name.replace(/_/g, ' ')} · S{date.season_index + 1} W{date.week}
    </li>)}</ul>
  </details>
}

type Props = {
  dates: Record<string, CalendarDateReview>
  choices: CalendarChoices
  onChange: (next: CalendarChoices) => void
  disabled: boolean
}

export function CalendarImportDates({ dates, choices, onChange, disabled }: Props) {
  const { weeks, excluded } = choices
  function edit(key: string, value: string) {
    const next = { ...weeks }
    if (!value) delete next[key]
    else next[key] = Number(value)
    onChange({ ...choices, weeks: next })
  }
  function exclude(key: string, skipped: boolean) {
    const next = { ...weeks }
    delete next[key]
    onChange({ weeks: next, excluded: skipped ? [...excluded, key] : excluded.filter(k => k !== key) })
  }
  return <fieldset disabled={disabled}>
    <legend>Calendar dates in this Run</legend>
    <p>Review the source and Run dates. To move an event, enter its new first week and use Preview copy again.
      You can also exclude a conflicting event from this copy. Excluding an event keeps any existing Run copy.</p>
    <div style={{ overflowX: 'auto' }}>
      <table>
        <thead><tr><th>Event</th><th>Source</th><th>Run preview</th><th>Decision</th></tr></thead>
        <tbody>{Object.entries(dates).map(([key, date]) => {
          const id = key.slice(key.indexOf('/') + 1)
          const skipped = excluded.includes(key)
          return <tr key={key}>
            <th scope="row">{id}</th>
            <td>{weekRange(date.original_week, date.original_end_week, date.original_year, date.original_year_week)}</td>
            <td>
              {skipped ? 'Excluded' : <>
                {date.target_year_week === null ? 'No matching date' :
                  weekRange(date.target_week, date.target_end_week, date.target_year, date.target_year_week)}
                {date.blocker && <p className="error">{date.blocker}</p>}
                <Dependencies dates={date} />
              </>}
            </td>
            <td>
              {date.blocker || date.explicit ? <>
                <label>New week (1–{date.target_weeks_per_year}){' '}
                  <input aria-label={'New week for ' + id} type="number" min={1} max={date.target_weeks_per_year}
                    step={1} disabled={skipped} value={weeks[key] ?? ''}
                    onChange={event => edit(key, event.target.value)} />
                </label>{' '}
                <label><input aria-label={'Exclude ' + id} type="checkbox" checked={skipped}
                  onChange={event => exclude(key, event.target.checked)} /> Exclude</label>
              </> : 'Keep source date'}
            </td>
          </tr>
        })}</tbody>
      </table>
    </div>
    {excluded.length > 0 && <p role="status">{excluded.length} excluded from this copy</p>}
  </fieldset>
}
