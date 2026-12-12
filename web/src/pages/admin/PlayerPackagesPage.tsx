import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useLanguage } from '../../i18n/LanguageContext'
import {
  getPlayerStage, listPlayerPackages, listPlayerVersions, getPlayerSource,
  uploadPlayerFile, revisePlayerStage, revisePlayerStageJson, previewPlayerStage, publishPlayerStage, playerExportUrl,
} from '../../api/playerPackages'
import type {
  Json, PlayerDocument, PlayerEntity, PlayerIssue, PlayerStage, PlayerStagePreview, PlayerSource,
} from '../../api/playerPackages'

const clone=<T,>(value:T):T=>JSON.parse(JSON.stringify(value)) as T
function parseCell(text:string,previous:Json,path:(string|number)[]=[]):Json {
  const numeric=path[0]==='baseline' && (path[1]==='attributes'||path[1]==='behaviour_traits')
    || ['birth_year','birth_year_week','height_cm','weight_kg'].includes(String(path[0]))
    || path[0]==='time_basis' && ['weeks_per_year','season_start_year_week'].includes(String(path[1]))
    || path[0]==='baseline' && ['potential_ovr','current_form','long_term_form_norm','match_sharpness','long_term_fatigue'].includes(String(path[1]))
    || path[0]==='baseline' && path[1]==='as_of'
  if(path[0]==='nickname')return text===''?null:text
  if(numeric || previous===null || typeof previous==='number' || typeof previous==='boolean'){
    try {return JSON.parse(text) as Json} catch {return text}
  }
  return text
}
function editableEntity(value:unknown):value is PlayerEntity {
  if(value===null||typeof value!=='object')return false
  const e=value as Partial<PlayerEntity>
  return typeof e.source_entity_id==='string' && e.payload!==null
    && typeof e.payload==='object' && !Array.isArray(e.payload)
}
function entityList(document:PlayerDocument|null):unknown[] {
  return Array.isArray(document?.entities)?document.entities:[]
}
function selectedIds(document:PlayerDocument|null):string[] {
  return entityList(document).filter(editableEntity).map(e=>e.source_entity_id)
}
function leaves(value:Json,path:(string|number)[]=[]):{path:(string|number)[];value:Json}[]{
  if(Array.isArray(value))return value.flatMap((item,i)=>leaves(item,[...path,i]))
  if(value!==null && typeof value==='object')return Object.entries(value).flatMap(([k,v])=>leaves(v,[...path,k]))
  return [{path,value}]
}
function replaceValue(document:PlayerDocument,index:number,path:(string|number)[],value:Json):PlayerDocument {
  const next=clone(document)
  let current=next.entities[index].payload as Json
  for(const key of path.slice(0,-1))current=(current as Record<string,Json>)[String(key)]
  ;(current as Record<string,Json>)[String(path[path.length-1])]=value
  return next
}
function fieldName(path:(string|number)[],entity:PlayerEntity,cs:boolean):string {
  if(path[0]==='baseline' && path[1]==='attributes' && typeof path[2]==='number'){
    const a=entity.payload.baseline as Record<string,Json>
    const pairs=a.attributes as Json[][]
    return String(pairs[path[2]]?.[0]??path[2])
  }
  const key=path.join('.')
  const labels:Record<string,string>={
    given_name:'Jméno',family_name:'Příjmení',nickname:'Přezdívka',birth_year:'Rok narození',
    birth_year_week:'Týden narození',height_cm:'Výška (cm)',weight_kg:'Hmotnost (kg)',
    handedness:'Hrající ruka','baseline.potential_ovr':'Potenciál OVR',
    'baseline.potential_label':'Třída potenciálu','baseline.current_form':'Aktuální forma',
    'baseline.long_term_form_norm':'Dlouhodobá norma formy','baseline.match_sharpness':'Rozehranost',
    'baseline.long_term_fatigue':'Dlouhodobá únava','baseline.lifecycle_status':'Počáteční status',
    'baseline.as_of.year':'Rok počátečního stavu','baseline.as_of.year_week':'Týden počátečního stavu',
    'time_basis.weeks_per_year':'Týdnů v roce','time_basis.season_start_year_week':'Začátek sezony',
  }
  return cs?(labels[key]??key):key
}
export function playerIssueText(issue:PlayerIssue,cs:boolean):string {
  if(!cs)return issue.message
  const code=issue.code.replace(/^invalid_/,'')
  const messages:Record<string,string>={
    int_type:'Zadejte celé číslo; text ani ano/ne nejsou čísla.',
    int_parsing:'Hodnotu nelze převést na celé číslo.',
    float_type:'Zadejte číslo.',bool_type:'Zadejte true nebo false.',
    string_type:'Zadejte text.',literal_error:'Vyberte podporovanou hodnotu.',
    greater_than_equal:'Hodnota je pod povoleným minimem.',less_than_equal:'Hodnota je nad povoleným maximem.',
    greater_than:'Hodnota musí být kladná.',string_too_short:'Text je příliš krátký.',
    string_pattern_mismatch:'Identifikátor má nepovolený formát.',extra_forbidden:'Neznámé pole; opravte název nebo jej odeberte.',
    value_error:'Hodnota neodpovídá pravidlům tohoto pole.',json:'Soubor neobsahuje platný JSON.',
    duplicate_source_id:'Zdrojová identita je v tabulce opakovaná.',
    duplicate_identity:'Zdrojová identita je v tabulce opakovaná.',
    week_out_of_range:'Týden se nevejde do uvedeného kalendáře.',
    birth_after_baseline:'Narození je později než počáteční stav.',
    unknown_attribute:'Neznámý název hráčského atributu.',duplicate_attribute:'Atribut je uveden vícekrát.',
    reference_declarations_mismatch:'Odkazy na země neodpovídají deklarovaným závislostem.',
    source_version_collision:'Tato verze již existuje s jiným obsahem. Připravte novou verzi.',
    source_downgrade:'Starší verze nemůže nahradit novější.',
    missing_fields:'Profil je neúplný; lze jej uchovat jako Draft.',
    formula_not_allowed:'Vzorce nejsou povoleny; vložte pouze hodnoty.',
    date_cell_not_supported:'Použijte samostatný rok a týden podle uvedeného kalendáře; datum Excelu se nepřevádí.',
    invalid_cell:'Buňka má chybný datový typ nebo formát. Opravte její hodnotu.',
    duplicate_source_identity:'Zdrojová identita je v tabulce opakovaná.',
    extra_cells:'Za posledním sloupcem jsou další hodnoty. Zkontrolujte původní řádek a opravte celý dokument nebo tabulku.',
    source_version_divergence:'Tato verze již existuje s jiným obsahem. Připravte novou verzi.',
    source_ancestry_conflict:'Nová verze musí navazovat na poslední uloženou verzi a její otisk.',
    formula_forbidden:'Vzorce nejsou povoleny; vložte pouze hodnoty.',
    xlsx_formula:'Vzorce nejsou povoleny; vložte pouze hodnoty.',
    invalid_number:'Zadejte platné číslo.',invalid_integer:'Zadejte celé číslo.',
    unknown_column:'Neznámý sloupec.',duplicate_column:'Název sloupce se opakuje.',
  }
  return messages[issue.code]??messages[code]??'Tento údaj je potřeba opravit ('+issue.code+').'
}
function Issues({issues,cs}:{issues:PlayerIssue[];cs:boolean}):JSX.Element|null {
  if(!issues.length)return null
  return <ul className="error" aria-label={cs?'Chyby importu':'Import errors'}>{issues.map((issue,i)=><li key={i}>
    {issue.sheet?issue.sheet+' · ':''}{issue.row_number??issue.row? (cs?'řádek ':'row ')+(issue.row_number??issue.row)+' · ':''}
    <strong>{issue.field??issue.path??(cs?'soubor':'file')}</strong>: {playerIssueText(issue,cs)}
    <details><summary>{cs?'Podrobnosti':'Details'}</summary>{issue.message}</details>
  </li>)}</ul>
}
function RowEditor({entity,index,document,onChange,cs}:{entity:PlayerEntity;index:number;document:PlayerDocument;onChange:(d:PlayerDocument)=>void;cs:boolean}):JSX.Element {
  const [open,setOpen]=useState(false)
  return <details onToggle={e=>setOpen(e.currentTarget.open)}><summary>{cs?'Opravit pole hráče':'Edit player fields'}</summary>
    {open&&<div className="form-grid">{leaves(entity.payload).filter(x=>!(
      x.path[0]==='baseline'&&x.path[1]==='attributes'&&x.path[3]===0
    )).map(({path,value})=><label key={path.join('.')}>
      {fieldName(path,entity,cs)}
      <input aria-label={entity.source_entity_id+' '+path.join('.')}
        value={value===null?'null':String(value)}
        onChange={e=>onChange(replaceValue(document,index,path,parseCell(e.target.value,value,path)))} />
    </label>)}</div>}
  </details>
}
export function PlayerPackagesPage():JSX.Element {
  const {language}=useLanguage(),cs=language==='cs'
  const [query,setQuery]=useSearchParams()
  const [catalog,setCatalog]=useState<Record<string,unknown>[]>([])
  const [versions,setVersions]=useState<Record<string,unknown>[]>([])
  const [source,setSource]=useState<PlayerSource|null>(null)
  const [stage,setStage]=useState<PlayerStage|null>(null)
  const [document,setDocument]=useState<PlayerDocument|null>(null)
  const [selection,setSelection]=useState<string[]>([])
  const [review,setReview]=useState<PlayerStagePreview|null>(null)
  const [allowDrafts,setAllowDrafts]=useState(false),[consent,setConsent]=useState(false)
  const [dirty,setDirty]=useState(false),[raw,setRaw]=useState(''),[rawDirty,setRawDirty]=useState(false)
  const [command,setCommand]=useState<string|null>(null)
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('')
  const lock=useRef(false),epoch=useRef(0),stageId=query.get('stage')
  const [loading,setLoading]=useState(false)
  const invalidate=()=>{epoch.current+=1;setReview(null);setConsent(false);setCommand(null);setNotice('')}
  const refresh=async()=>setCatalog((await listPlayerPackages()).packages)
  useEffect(()=>{let ignore=false;listPlayerPackages().then(v=>{if(!ignore)setCatalog(v.packages)}).catch(e=>{if(!ignore)setError(String(e))});return()=>{ignore=true}},[])
  useEffect(()=>{
    // Upload already returned this exact stage. Do not fetch it again and erase edits.
    if(stage?.stage_id===stageId)return
    let ignore=false
    epoch.current+=1
    setStage(null);setDocument(null);setSelection([]);setDirty(false);setRawDirty(false)
    setReview(null);setConsent(false);setCommand(null);setLoading(Boolean(stageId))
    if(stageId)getPlayerStage(stageId).then(s=>{
      if(!ignore){setStage(s);setDocument(s.document);setRaw(s.document_json??JSON.stringify(s.document??{},null,2));
        setSelection(selectedIds(s.document));setDirty(false);setRawDirty(false)}
    }).catch(e=>{if(!ignore)setError(String(e))}).finally(()=>{if(!ignore)setLoading(false)})
    return()=>{ignore=true}
  },[stageId])
  async function act(work:()=>Promise<void>){
    if(lock.current)return
    lock.current=true;setBusy(true);setError('')
    try{await work()}catch(e){setError(String(e))}
    finally{lock.current=false;setBusy(false)}
  }
  function edit(next:PlayerDocument){if(rawDirty){setError(cs?'Nejprve použijte nebo zahoďte rozepsaný JSON.':'Use or discard the pending JSON edits first.');return}setDocument(next);setDirty(true);setRawDirty(false);invalidate()}
  async function imported(file:File){
    invalidate()
    const ticket=epoch.current
    await act(async()=>{
      const next=await uploadPlayerFile(file)
      if(ticket!==epoch.current)return
      setStage(next);setDocument(next.document);setRaw(next.document_json??JSON.stringify(next.document??{},null,2))
      setSelection(selectedIds(next.document));setDirty(false);setRawDirty(false)
      setQuery({stage:next.stage_id})
    })
  }
  async function preview(){
    if(!stage||rawDirty)return
    invalidate()
    const ticket=epoch.current
    await act(async()=>{
      let current=stage
      if(dirty&&document){current=await revisePlayerStage(stage,document);if(ticket!==epoch.current)return;setStage(current);setDocument(current.document);setRaw(current.document_json??JSON.stringify(current.document??{},null,2));setDirty(false)}
      const next=await previewPlayerStage(current,selection,allowDrafts)
      if(ticket!==epoch.current)return
      if(next.stage_id!==current.stage_id||next.revision!==current.revision)throw new Error('Stale staging response')
      setReview(next);setCommand(crypto.randomUUID())
    })
  }
  async function publish(){
    if(!stage||!review||!consent||!review.can_publish||dirty||rawDirty||!command)return
    const ticket=epoch.current
    await act(async()=>{
      const result=await publishPlayerStage(stage,review,command)
      if(ticket!==epoch.current)return
      setSource(result);setConsent(false);setReview(null);setCommand(null)
      setNotice(cs?'Zdrojová verze uložena. Run se zatím nezměnil.':'Source version saved. No Run has changed.')
      await refresh()
    })
  }
  async function inspectPackage(id:string){
    await act(async()=>{
      const result=await listPlayerVersions(id);setVersions(result.versions)
      const last=result.versions[result.versions.length-1]
      if(last)setSource(await getPlayerSource(id,Number(last.source_version)))
    })
  }
  return <section className="panel" aria-label="Player Packages">
    <p><Link to="/admin/packages">← {cs?'Balíčky':'Packages'}</Link></p>
    <h2>{cs?'Hráčské balíčky':'Player Packages'}</h2>
    <p>{cs?'Nahrajte CSV, XLSX nebo JSON, opravte označená pole a potvrďte vybraný obsah. Zdrojové verze jsou neměnné; každý Run používá vlastní kopii.':'Upload CSV, XLSX or JSON, correct marked fields and confirm the selected content. Source versions are immutable; every Run uses its own copy.'}</p>
    {loading&&<p role="status">{cs?'Načítám uloženou přípravu…':'Loading saved staging…'}</p>}
    {error&&<p role="alert" className="error">{error==='Error: file_too_large'?(cs?'Soubor smí mít nejvýše 8 MiB.':'Maximum file size is 8 MiB.'):error}</p>}
    {notice&&<p role="status">{notice}</p>}
    <fieldset disabled={busy||loading}>
      <legend>{cs?'Import do přípravy':'Stage an import'}</legend>
      <label>{cs?'Soubor hráčů':'Player file'}<input aria-label="Player file" type="file" accept=".csv,.xlsx,.json" onChange={e=>{const f=e.target.files?.[0];if(f)void imported(f)}} /></label>
      <p>{cs?'Podporované tabulkové sloupce získáte exportem. Vzorce, makra a externí odkazy se nespouštějí.':'Export a package to get the supported table columns. Formulas, macros and external links are not executed.'}</p>
    </fieldset>
    {stage&&<fieldset disabled={busy||loading}>
      <legend>{cs?'Příprava importu':'Import staging'} · {stage.stage_id} · {cs?'revize':'revision'} {stage.revision}</legend>
      <Issues issues={stage.issues} cs={cs} />
      {document&&<>
        <div className="form-grid">
          <label>{cs?'ID balíčku':'Package ID'}<input value={String(document.package_id??'')} onChange={e=>edit({...document,package_id:e.target.value})}/></label>
          <label>{cs?'Verze zdroje':'Source version'}<input value={String(document.source_version??'')} onChange={e=>edit({...document,source_version:parseCell(e.target.value,0) as number})}/></label>
          <label>{cs?'Otisk předchozí verze':'Parent source fingerprint'}<input value={document.parent_source_fingerprint??''} onChange={e=>edit({...document,parent_source_fingerprint:e.target.value||null})}/></label>
        </div>
        <table><thead><tr><th>{cs?'Vybrat':'Select'}</th><th>{cs?'Zdrojová identita':'Source identity'}</th><th>{cs?'Jméno':'Name'}</th><th>{cs?'Stav a opravy':'Status and repairs'}</th></tr></thead>
          <tbody>{entityList(document).map((candidate,index)=>{
            if(!editableEntity(candidate))return <tr key={index}><td colSpan={4} className="error">{cs?'Řádek '+(index+1)+': opravte strukturu v úplném dokumentu.':'Row '+(index+1)+': repair the structure in the full document.'}</td></tr>
            const entity=candidate
            const row=review?.rows.find(r=>r.source_entity_id===entity.source_entity_id)
            return <tr key={index}><td><input type="checkbox" aria-label={'Select '+entity.source_entity_id} checked={selection.includes(entity.source_entity_id)}
              onChange={e=>{setSelection(s=>e.target.checked?[...s,entity.source_entity_id]:s.filter(id=>id!==entity.source_entity_id));invalidate()}}/></td>
              <td>{entity.source_entity_id}</td><td>{String(entity.payload.given_name??'')} {String(entity.payload.family_name??'')}</td>
              <td>{row&&<><strong>{row.status==='ready'?(cs?'Úplná definice':'Complete definition'):row.status}</strong>
                <Issues issues={row.issues} cs={cs}/>{row.missing_fields.length>0&&<p>{cs?'Chybí: ':'Missing: '}{row.missing_fields.join(', ')}</p>}</>}
                <RowEditor {...{entity,index,document,cs}} onChange={edit}/>
              </td></tr>
          })}</tbody></table>
        <p><label><input type="checkbox" checked={allowDrafts} onChange={e=>{setAllowDrafts(e.target.checked);invalidate()}}/>
          {cs?'Povolit uložení neúplných definic jako Draft (nevytvoří hratelné hráče).':'Allow incomplete definitions as Draft (does not create playable players).'}</label></p>
      </>}
      <details onToggle={e=>{if(e.currentTarget.open&&!rawDirty&&!dirty)setRaw(stage.document_json??JSON.stringify(document??{},null,2))}}>
        <summary>{cs?'Úplný dokument — oprava struktury a metadat':'Full document — repair structure and metadata'}</summary>
        <textarea disabled={dirty} aria-label="Player staging document" rows={16} value={raw} onChange={e=>{setRaw(e.target.value);setRawDirty(true);invalidate()}}/>
        {dirty&&<p role="status">{cs?'Nejprve zkontrolujte opravy polí. Potom lze upravit úplný dokument.':'Review field edits before editing the full document.'}</p>}
        <button type="button" disabled={dirty} onClick={()=>void act(async()=>{
          if(dirty)return
          const ticket=epoch.current
          const next=await revisePlayerStageJson(stage,raw)
          if(ticket!==epoch.current)return
          setStage(next);setDocument(next.document);setSelection(selectedIds(next.document))
          setRaw(next.document_json??JSON.stringify(next.document??{},null,2));setRawDirty(false);setDirty(false);invalidate()
        })}>
          {cs?'Použít opravený dokument':'Use corrected document'}</button>
      </details>
      {rawDirty&&<p role="status">{cs?'Použijte upravený JSON, nebo změny zahoďte. Náhled je do té doby zablokován.':'Use the edited JSON or discard it before requesting a preview.'}<button type="button" onClick={()=>{setRaw(stage.document_json??JSON.stringify(document??{},null,2));setRawDirty(false)}}>{cs?'Zahodit úpravy JSON':'Discard JSON edits'}</button></p>}
      <button type="button" disabled={rawDirty} onClick={()=>void preview()}>{cs?'Zkontrolovat vybraný obsah':'Preview selected content'}</button>
      {dirty&&<p role="status">{cs?'Opravy ještě nejsou zkontrolovány.':'Edits have not been reviewed yet.'}</p>}
      {review&&<section aria-label="Player import preview">
        <h3>{cs?'Náhled před potvrzením':'Preview before confirmation'}</h3>
        <p>{cs?'Vybrané řádky: ':'Selected rows: '}{review.selected_entity_ids.length} · {review.publication}</p>
        <Issues issues={review.issues} cs={cs}/>
        {review.latest_source_version!==null&&document&&<button type="button" onClick={()=>edit({...document,
          source_version:review.latest_source_version!+1,parent_source_fingerprint:review.latest_source_fingerprint})}>
          {cs?'Připravit následující verzi':'Prepare the next version'}</button>}
        <p><label><input type="checkbox" checked={consent} disabled={!review.can_publish} onChange={e=>setConsent(e.target.checked)}/>
          {cs?'Potvrzuji uložení přesně vybraných definic do zdrojové verze.':'I confirm publishing exactly the selected definitions as a source version.'}</label></p>
        <button type="button" disabled={!consent||!review.can_publish||dirty||rawDirty} onClick={()=>void publish()}>
          {cs?'Potvrdit zdrojový balíček':'Confirm source package'}</button>
      </section>}
    </fieldset>}
    <h3>{cs?'Uložené zdrojové balíčky':'Saved source packages'}</h3>
    <ul>{catalog.map(item=><li key={String(item.package_id)}><button disabled={busy} type="button" onClick={()=>void inspectPackage(String(item.package_id))}>
      {String(item.package_id)} · v{String(item.latest_source_version??item.source_version??'')}</button></li>)}</ul>
    {!catalog.length&&<p>{cs?'Zatím není uložen žádný hráčský balíček.':'No Player Package has been saved yet.'}</p>}
    {source&&<section aria-label="Player source version">
      <h3>{source.package_id} · v{source.source_version}</h3>
      <p>{cs?'Definice hráčů: ':'Player definitions: '}{source.document.entities.length}</p>
      <p>{['json','csv','xlsx'].map(format=><span key={format}><a href={playerExportUrl(source.package_id,source.source_version,format)}>Export {format.toUpperCase()}</a>{' · '}</span>)}</p>
      <p>{cs?'Verze: ':'Versions: '}{versions.map(v=><button key={String(v.source_version)} disabled={busy} type="button"
        onClick={()=>void act(async()=>setSource(await getPlayerSource(source.package_id,Number(v.source_version))))}>v{String(v.source_version)}</button>)}</p>
      <p><Link to={'/admin/packages/players/'+encodeURIComponent(source.package_id)+'/versions/'+source.source_version+'/apply'}>
        {cs?'Použít tuto verzi v Runu':'Apply this version to a Run'} →</Link></p>
      <details><summary>{cs?'Provenance a obsah':'Provenance and content'}</summary><pre>{JSON.stringify(source.document,null,2)}</pre></details>
    </section>}
  </section>
}
