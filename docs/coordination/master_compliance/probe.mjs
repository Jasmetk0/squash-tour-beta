// Dependency-free contract cases. Call with the four functions described in profiles.md.
export function probe({selection, roster, validatePage, checkPlayerPage}) {
  const passed = []
  function check(name, condition) {
    if (!condition) throw Error(name)
    passed.push(name)
  }
  function rejects(name, run) {
    let rejected = false
    try { run() } catch (e) {
      if (e.constructor !== Error) throw e
      rejected = true
    }
    check(name, rejected)
  }
  function select(options) {
    const params = new Map(Object.entries(options))
    params.getAll = key => [params.get(key)]
    return selection(params, '')
  }
  const exact = {view:'players', revision_id:'rev-12', player_id:'A'}
  const chosen = select(exact)
  check('player and revision retained', chosen.player === 'A' && chosen.revision === 'rev-12')
  rejects('unbound detail', () => select({view:'players', player_id:'A'}))
  rejects('unbound page', () => select({view:'players', offset:'30'}))
  rejects('detail with offset', () => select({...exact, offset:'0'}))
  const person = {player_id:'A',display_name:'Jan Novák',country_code:'CZE',age:20,status:'active',
    tour_entry_season_index:0,tour_entry_week:2,current_ovr:178}
  const other = {...person,player_id:'B'}
  const reply = {run_id:'r1',viewer_branch_id:'b1',revision_id:'rev-12',offset:0,
    schema_version:'gen2_managed_viewer_players.v1',week:{season_index:0,week:5},
    player_id:'A',total_rows:1,rows:[person],next_offset:null}
  const projected = roster(reply,'r1',chosen)
  check('public detail omits internal OVR', projected.rows.length === 1 && !('current_ovr' in projected.rows[0]))
  rejects('different revision', () => roster({...reply,revision_id:'rev-13'},'r1',chosen))
  rejects('different run', () => roster(reply,'r2',chosen))
  rejects('same name wrong ID', () => roster({...reply,rows:[other]},'r1',chosen))
  rejects('future entry', () => roster({...reply,rows:[{...person,tour_entry_week:6}]},'r1',chosen))
  const list = {...reply,player_id:null,rows:[person,other],total_rows:2}
  const page = select({view:'players',revision_id:'rev-12'})
  const result = roster(list,'r1',page)
  check('same name distinct IDs', result.rows.map(p=>p.player_id).join() === 'A,B')
  rejects('duplicate ID', () => roster({...list,rows:[person,person]},'r1',page))
  const late = select({view:'players',revision_id:'rev-12',offset:'1020'})
  const tail = Array.from({length:20},(_,i)=>({...person,player_id:'p'+(1021+i)}))
  const last = roster({...list,offset:1020,total_rows:1040,rows:tail},'r1',late)
  check('last page of 1040',last.next === null && last.rows[19].player_id === 'p1040')
  const view = {run_id:'r1',branch_id:'b1'}
  const saved = {revision_id:'rev-12',root:'root-12'}
  const admin = {...view,...saved,offset:1020,total_rows:1040,next_offset:null,rows:tail}
  check('Admin last page',validatePage(admin,view,saved,1020).next === null)
  for (const key of ['run_id','branch_id','revision_id','root'])
    rejects('wrong Admin '+key, () => validatePage({...admin,[key]:'other'},view,saved,1020))
  rejects('truncated page', () => validatePage({...admin,rows:tail.slice(1)},view,saved,1020))
  check('no other player results',!checkPlayerPage('player-results',[{player_id:'B',edition_id:'ed'}],'A'))
  check('no unrelated match',!checkPlayerPage('player-matches',[{match_id:'m',player_a_id:'B',player_b_id:'C'}],'A'))
  check('publication ordering',!checkPlayerPage('player-publications',[{ordinal:2},{ordinal:3}],'A'))
  check('player is second participant',checkPlayerPage('player-matches',[{match_id:'m',player_a_id:'B',player_b_id:'A'}],'A'))
  return passed
}
