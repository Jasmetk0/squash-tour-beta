import {Link,useParams,useLocation} from 'react-router-dom'
import {useAdminBranch} from '../admin/AdminBranchContext'
import {CalendarTourPanel} from './CalendarTourPanel'
import {NativeProspectSourceEpochPanel} from './NativeProspectSourceEpochPanel'
import {useLanguage} from '../i18n/LanguageContext'

import { ActiveTour } from './gen2/ActiveTour'

export function CalendarTourPage(){
  const {runId=''}=useParams(),{selectedBranch}=useAdminBranch(),cs=useLanguage().language==='cs'
  const branch=selectedBranch?.run_id===runId?selectedBranch:null
  const query = new URLSearchParams(useLocation().search)
  const requested = query.get('branch')
  const loopback = ['127.0.0.1', 'localhost', '[::1]'].includes(window.location.hostname)
  const rankingOnly = query.get('gen2') === 'ranking'
  if (query.get('gen2') === 'active' || rankingOnly) {
    // The dedicated loopback API cannot supply the Gen I Branch directory.
    // Never use a default Branch or send a command to a different engine.
    const valid = loopback && requested && query.getAll('branch').length === 1 &&
      query.getAll('gen2').length === 1 && (!branch || branch.branch_id === requested)
    return <section className="panel">
      {!rankingOnly && <Link to={'/admin/runs/' + encodeURIComponent(runId) + '/tour/calendar'}>{cs ? 'Kalendář Tour' : 'Tour calendar'}</Link>}
      {valid && requested ? <ActiveTour key={JSON.stringify([runId, requested, rankingOnly])} rankingOnly={rankingOnly} runId={runId} branchId={requested}/> :
        <p role="alert">{cs ? 'Zkontrolujte lokální adresu a Branch.' : 'Check loopback address and Branch.'}</p>}
    </section>
  }
  return <section className="panel"><Link to={`/admin/runs/${encodeURIComponent(runId)}/tour/calendar`}>{cs?'Kalendář Tour':'Tour calendar'}</Link>
    {!branch ? <p role="status">{cs ? 'Vyberte Branch tohoto Runu.' : 'Select a Branch of this Run.'}</p>
      : !branch.saved_head_revision_id ? <p role="status">{cs
        ? 'Vybraná Branch zatím nemá uloženou HEAD revizi. Kalendář Tour nelze načíst.'
        : 'The selected Branch has no saved HEAD revision yet. Tour calendar cannot be loaded.'}</p>
      : <><CalendarTourPanel runId={runId} branchId={branch.branch_id} head={branch.saved_head_revision_id}/><NativeProspectSourceEpochPanel runId={runId} branchId={branch.branch_id} head={branch.saved_head_revision_id}/></>}
  </section>
}
