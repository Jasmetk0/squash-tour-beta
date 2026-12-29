import type { ATPPackageChange } from '../../api/atpReferencePackages'

/** Present every changed package in this Draft, including earlier staging actions. */
export function ATPSourceSaveReview({rows,cs,head,onSave,onCancel,busy}:{
  rows:ATPPackageChange[];cs:boolean;head:string;onSave:()=>void;onCancel:()=>void;busy:boolean
}): JSX.Element {
  return <section aria-label={cs?'Kontrola celé změny':'Review all changes'}>
    <h4>{cs?'Změny balíčků oproti uložené revizi':'Package changes since Saved revision'}</h4>
    <p><code>{head}</code></p>
    <div className="table-scroll">
      <table>
        <thead><tr>
          <th>{cs?'Balíček':'Package'}</th><th>{cs?'Dotčené verze':'Changed versions'}</th>
          <th>{cs?'Přidáno':'Added'}</th><th>{cs?'Změněno':'Updated'}</th><th>{cs?'Odebráno':'Removed'}</th>
        </tr></thead>
        <tbody>{rows.map(row=><tr key={row.package_id}>
          <th scope="row"><code>{row.package_id}</code></th>
          <td>{row.versions.map(v=>'v'+v).join(', ')||'—'}</td>
          <td>{row.added}</td><td>{row.updated}</td><td>{row.removed}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <p>{cs?'Uloží se také všechny výše uvedené dřívější změny balíčků.':
      'Saving includes earlier changes to every package listed here.'}</p>
    <button type="button" disabled={busy} onClick={onSave}>
      {cs?'Potvrdit uložení všech změn':'Confirm Save of all changes'}
    </button>
    <button type="button" disabled={busy} onClick={onCancel}>{cs?'Zpět':'Back'}</button>
  </section>
}
