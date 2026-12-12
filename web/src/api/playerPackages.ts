/** Player source staging is global; Run application remains a separate command. */
export type Json = null | boolean | number | string | Json[] | {[key:string]:Json}
export type PlayerEntity = {
  source_entity_id:string; entity_kind:string; entity_schema_version:number; scope:string
  payload:Record<string,Json>; references:Json[]; valid:boolean
}
export type PlayerDocument = {
  schema_version:number; package_type:'Player'; package_id:string; source_version:number
  provenance:Record<string,Json>; explicit_scope:string[]; entities:PlayerEntity[]
  children:Json[]; parent_source_fingerprint:string|null
}
export type PlayerIssue = {
  code:string; message:string; field?:string; path?:string; row_number?:number|null
  row?:number|null; sheet?:string|null; source_entity_id?:string
}
export type PlayerStage = {
  stage_id:string; revision:number; stage_fingerprint:string; format:string
  document:PlayerDocument|null; document_json:string|null; rows:Record<string,unknown>[]; issues:PlayerIssue[]
  identity_assignments:unknown[]
}
export type PlayerRowReview = {
  source_entity_id:string; row_number:number|null; sheet:string|null; status:string
  missing_fields:string[]; issues:PlayerIssue[]
}
export type PlayerStagePreview = {
  stage_id:string; revision:number; preview_fingerprint:string; stage_fingerprint:string
  selected_entity_ids:string[]; allow_drafts:boolean; rows:PlayerRowReview[]; issues:PlayerIssue[]
  source_document:PlayerDocument|null; source_fingerprint:string|null
  latest_source_version:number|null; latest_source_fingerprint:string|null
  publication:'create'|'new_version'|'unchanged'|'blocked'; can_publish:boolean
}
export type PlayerSource = {
  package_id:string; source_version:number; source_fingerprint:string; document:PlayerDocument
}
export type PlayerPublication = PlayerSource & {command_id:string; stage_id:string; stage_revision:number; created:boolean}
export const PLAYER_API = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'
const root='/admin/player-packages'
const enc=encodeURIComponent

export async function playerRequest<T>(path:string,body?:unknown,method?:string):Promise<T> {
  const response=await fetch(PLAYER_API+path,{
    method:method??(body===undefined?'GET':'POST'),
    ...(body===undefined?{}:{body:JSON.stringify(body)}),
    headers:{'Content-Type':'application/json'},
  })
  if(!response.ok){
    const text=await response.text()
    let message=text
    try {const d=JSON.parse(text).detail;message=typeof d==='string'?d:JSON.stringify(d)} catch { /* retain response */ }
    throw new Error(message||String(response.status))
  }
  return response.json() as Promise<T>
}
export const listPlayerPackages=()=>playerRequest<{packages:Record<string,unknown>[]}>(root)
export const listPlayerVersions=(id:string)=>playerRequest<{versions:Record<string,unknown>[]}>(root+'/'+enc(id)+'/versions')
export const getPlayerSource=(id:string,version:number)=>playerRequest<PlayerSource>(root+'/'+enc(id)+'/versions/'+version)
export const getPlayerStage=(id:string)=>playerRequest<PlayerStage>(root+'/stages/'+enc(id))
type FieldEdit={path:(string|number)[];value?:unknown;remove?:boolean}
function fieldEdits(before:unknown,after:unknown,path:(string|number)[]=[]):FieldEdit[]{
  if(before===after)return []
  if(Array.isArray(before)&&Array.isArray(after)&&before.length===after.length){
    return after.flatMap((v,i)=>fieldEdits(before[i],v,[...path,i]))
  }
  if(before!==null&&after!==null&&typeof before==='object'&&typeof after==='object'
      &&!Array.isArray(before)&&!Array.isArray(after)){
    const a=before as Record<string,unknown>,b=after as Record<string,unknown>
    return [...Object.keys(a).filter(k=>!(k in b)).map(k=>({path:[...path,k],remove:true})),
      ...Object.keys(b).flatMap(k=>k in a?fieldEdits(a[k],b[k],[...path,k]):[{path:[...path,k],value:b[k]}])]
  }
  return [{path,value:after}]
}
export const revisePlayerStage=(stage:PlayerStage,document:PlayerDocument)=>playerRequest<PlayerStage>(
  root+'/stages/'+enc(stage.stage_id),{expected_revision:stage.revision,edits:fieldEdits(stage.document,document)},'PUT')
export const revisePlayerStageJson=(stage:PlayerStage,documentJson:string)=>playerRequest<PlayerStage>(
  root+'/stages/'+enc(stage.stage_id),{expected_revision:stage.revision,document_json:documentJson},'PUT')
export const previewPlayerStage=(stage:PlayerStage,selection:string[],allowDrafts:boolean)=>playerRequest<PlayerStagePreview>(
  root+'/stages/'+enc(stage.stage_id)+'/preview',{selected_entity_ids:selection,allow_drafts:allowDrafts})
export const publishPlayerStage=(stage:PlayerStage,preview:PlayerStagePreview,commandId:string)=>playerRequest<PlayerPublication>(
  root+'/stages/'+enc(stage.stage_id)+'/confirm',{expected_revision:stage.revision,
    expected_preview_fingerprint:preview.preview_fingerprint,selected_entity_ids:preview.selected_entity_ids,
    allow_drafts:preview.allow_drafts,command_id:commandId,explicit_confirmation:true})
export function playerExportUrl(id:string,version:number,format:string):string {
  return PLAYER_API+root+'/'+enc(id)+'/versions/'+version+'/export?format='+enc(format)
}
export async function uploadPlayerFile(file:File):Promise<PlayerStage>{
  if(file.size>8*1024*1024)throw new Error('file_too_large')
  const format=file.name.split('.').pop()?.toLowerCase()
  if(!['json','csv','xlsx'].includes(format??''))throw new Error('unsupported_format')
  const content=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader()
    reader.onerror=()=>reject(new Error('file_read_error'))
    reader.onload=()=>resolve(String(reader.result).split(',',2)[1])
    reader.readAsDataURL(file)
  })
  return playerRequest<PlayerStage>(root+'/stages',{format,content_base64:content})
}
