import type {LifecycleCoverage, SportPage} from '../../api/gen2SavedSport'

function position(week:{season_index:number;week:number}): string {
  return 'S' + (week.season_index+1) + ' · W' + week.week
}

function recordedRange(cs:boolean, coverage:LifecycleCoverage): string {
  const {first_transition:first,last_transition:last} = coverage
  if (!first || !last) return cs ? 'Bez evidovaného přechodu týdne.' : 'No recorded Week Transition.'
  const label = cs ? 'Evidované přechody' : 'Recorded transitions'
  return label + ': ' + position(first) + ' – ' + position(last) + ' (' + coverage.transition_count + ')'
}

function eventLabel(cs:boolean, event:unknown): string {
  if (event === 'turn_pro') return 'Turn Pro'
  return cs ? 'Ukončení kariéry' : 'Retirement'
}

function sourceLabel(cs:boolean, source:unknown): string {
  if (source === 'pre-tour') return cs ? 'Před vytvořením Tour' : 'Before Tour initialization'
  return cs ? 'Přechod týdne Tour' : 'Tour Week Transition'
}

export function ManagedPlayerLifecycle({cs,page}:{cs:boolean;page:SportPage}): JSX.Element {
  const coverage = page.lifecycleCoverage!
  return <section aria-label={cs ? 'Evidované kariérní události' : 'Recorded career events'}>
    <p>{cs ? 'Vybraný uložený stav' : 'Selected Saved position'}: {position(coverage.as_of)}</p>
    <p>{recordedRange(cs,coverage)}</p>
    <p>{cs ? 'Předstartovní minulost a dosud neevidované události nejsou doplněny.'
      : 'Pre-Run history and unrecorded events are not reconstructed.'}</p>
    {coverage.opening_professional && <p>{cs ? 'Již profesionál při začátku Runu; nejde o evidovanou událost Turn Pro.'
      : 'Already professional at Run opening; not a recorded Turn Pro event.'}</p>}
    <ul>{page.rows.map(row => <li key={String(row.event)}>
      S{Number(row.season_index)+1} · W{String(row.week)}{' · '}
      {eventLabel(cs,row.event)}{' · '}{sourceLabel(cs,row.source)}
    </li>)}</ul>
  </section>
}
