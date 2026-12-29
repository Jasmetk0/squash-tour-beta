/** Synthetic, fully selected Setup records at the stock Admin API boundary. */
import type {ATPSetupIdentity} from '../api/atpReferencePackages'

export function stagedSource(
  catalog:Omit<ATPSetupIdentity,'package_type'> & {package_type:string},run_id:string,branch_id:string,
) {
  const {children,...setup}=catalog
  const frozen_child_versions=children.map(c=>c.package_id+'@'+c.source_version+':'+c.source_fingerprint)
  const leaves=children.map(c=>({...c,applied_entity_ids:Array.from({length:c.entity_count},(_,i)=>'id-'+i)}))
  const entities=leaves.flatMap(c=>c.applied_entity_ids.map(source_entity_id=>({
    source_package_id:c.package_id,source_entity_id,
  })))
  const applied_entity_ids=entities.map(e=>e.source_package_id+'/'+e.source_entity_id).sort()
  return {run_id,branch_id,entities,package_versions:[
    {...setup,frozen_child_versions,applied_entity_ids},...leaves,
  ]}
}
