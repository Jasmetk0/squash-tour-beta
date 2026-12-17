export type CalendarPlanWindow = {week: string; template: 's' | 'x'}
export type CalendarPlan = CalendarPlanWindow[]
const minWindows = 2
const maxWindows = 8

export const plannerId = 'synthetic-reviewed-calendar-editor'
const privateKey = 'squash-engine:gen2-managed-plan-v1'
const initial = (): CalendarPlan => [{week: '', template: 's'}, {week: '', template: 'x'}]

function storedCalendarPlan(): CalendarPlan | undefined {
  try {
    const raw: unknown = JSON.parse(sessionStorage.getItem(privateKey) ?? 'null')
    if (Array.isArray(raw) && raw.length >= minWindows && raw.length <= maxWindows && raw.every(value => value && typeof value === 'object'
        && typeof value.week === 'string' && /^[0-9]{0,2}$/.test(value.week)
        && ['s', 'x'].includes(value.template))) {
      return raw.map(({week, template}) => ({week, template}))
    }
  } catch { /* an unavailable private draft never blocks unrelated workflows */ }
}

export const readCalendarPlan = () => storedCalendarPlan() ?? initial()
export const hasCalendarPlan = () => storedCalendarPlan() !== undefined
export function storeCalendarPlan(plan: CalendarPlan): void {
  sessionStorage.setItem(privateKey, JSON.stringify(plan))
}
export function clearCalendarPlan(): void {
  try { sessionStorage.removeItem(privateKey) } catch { /* confirmation is authoritative */ }
}
export function calendarPlanKey(plan: CalendarPlan): string | undefined {
  if (plan.length < minWindows || plan.length > maxWindows || plan.some(row => !/^[0-9]{1,2}$/.test(row.week)
      || Number(row.week) < 4 || Number(row.week) > (row.template === 'x' ? 51 : 52))) return
  const windows = plan.map(row => row.template + String(Number(row.week)).padStart(2, '0'))
  const version = plan.length === minWindows ? 'v1' : 'v2'
  return 'synthetic-w52-plan-' + version + '-' + windows.join('-')
}

export function ManagedCalendarPlan({plan, changed, disabled, cs}: {
  plan: CalendarPlan; changed: (plan: CalendarPlan) => void; disabled: boolean; cs: boolean
}) {
  const update = (index: number, patch: Partial<CalendarPlanWindow>) => {
    changed(plan.map((item, position) => position === index ? {...item, ...patch} : item))
  }
  return <fieldset disabled={disabled}>
    <legend>{cs ? 'Sestavit ověřený kalendář W52' : 'Compose a reviewed W52 calendar'}</legend>
    <p>{cs
      ? 'Dvě až osm oken, každé pro dvojici syntetických turnajů. Šablona určuje kvalifikaci, formát a body. Zatím jsou přihlášky ruční.'
      : 'Two to eight windows, each for a pair of generated tournaments. The template fixes qualifying, format and points. Entries are currently manual.'}</p>
    {plan.map((item, index) => <div key={index}>
      <label htmlFor={'managed-plan-week-' + index}>{cs ? 'Týden kvalifikace' : 'Qualification week'} {index + 1}</label>
      <input id={'managed-plan-week-' + index} inputMode="numeric" pattern="[0-9]{0,2}" maxLength={2}
        value={item.week} onChange={event => {
          if (/^[0-9]{0,2}$/.test(event.target.value)) update(index, {week: event.target.value})
        }} />
      <label htmlFor={'managed-plan-template-' + index}>{cs ? 'Šablona' : 'Template'} {index + 1}</label>
      <select id={'managed-plan-template-' + index} value={item.template}
        onChange={event => update(index, {template: event.target.value === 'x' ? 'x' : 's'})}>
        <option value="s">{cs ? 'Oba hlavní losy ve stejném týdnu' : 'Both main draws in the same week'}</option>
        <option value="x">{cs ? 'Druhý hlavní los o týden později' : 'Second main draw one week later'}</option>
      </select>
      {plan.length > minWindows && <button type="button" onClick={() => changed(plan.filter((_, n) => n !== index))}>
        {cs ? 'Odebrat okno' : 'Remove window'} {index + 1}
      </button>}
    </div>)}
    {plan.length < maxWindows && <button type="button" onClick={() => changed([...plan, {week: '', template: 's'}])}>
      {cs ? 'Přidat okno' : 'Add window'}
    </button>}
    <p>{cs ? 'Každé okno musí skončit před kontrolou dalšího. Kvalifikace může začít nejdřív ve W4.'
      : 'Each window must finish before the next review. Qualifying can start no earlier than W4.'}</p>
  </fieldset>
}
