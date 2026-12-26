import {runWeek, type W52Review} from '../../api/gen2W52Review'

function span(first: number, last: number) {
  return first === last ? runWeek(first) : `${runWeek(first)} – ${runWeek(last)}`
}

export function ManagedW52Review({row, cs}: {row: W52Review; cs: boolean}) {
  return <>
    <div>
      {cs ? 'Přihlášky do hlavní soutěže' : 'Main entry'} {span(row.main_open, row.main_close)}
      {' · '}{cs ? 'Uzávěrka kvalifikace' : 'Qualification closes'} {runWeek(row.qualification_close)}
    </div>
    <div>
      {cs ? 'Vydání žebříčku' : 'Ranking publication'} {runWeek(row.ranking)}
      {' · '}{cs ? 'Los' : 'Draw'} {runWeek(row.draw)}
    </div>
    <div>
      {cs ? 'Kvalifikace' : 'Qualification'} {runWeek(row.qualification)} ({row.qualification_size}
      {cs ? ' míst, postupuje ' : ' places, advancing '}{row.qualifier_spots})
      {' · '}{cs ? 'Hlavní soutěž' : 'Main draw'} {span(row.main_start, row.main_end)}
    </div>
  </>
}
