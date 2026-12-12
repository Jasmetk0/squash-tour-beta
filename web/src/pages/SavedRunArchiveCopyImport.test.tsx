import {act,fireEvent,render,screen,within} from '@testing-library/react'
import {MemoryRouter} from 'react-router-dom'
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import {SavedBranchArchiveImportPage} from './SavedBranchArchiveImportPage'
import type {ArchiveCopyPreview} from '../api/runArchiveCopyContract'
import {
  archiveCopySource,archiveCopyReview,archiveCopyReceipt,copyArchiveFile,copyCommandId,copyAudit
} from '../test/archiveCopyFixtures'

const mocks = vi.hoisted(()=>({
  language:'en' as 'en' | 'cs',
  previewSavedBranchImport:vi.fn(),confirmSavedBranchImport:vi.fn(),
  previewArchiveCopy:vi.fn(),confirmArchiveCopy:vi.fn(),
  ArchiveRestoreRejected:class extends Error {
    constructor(message: string,readonly status: number,readonly code: string) {super(message)}
  }
}))
vi.mock('../api/runBranchArchiveImportPreview',async importOriginal=>({
  ...await importOriginal<typeof import('../api/runBranchArchiveImportPreview')>(),
  ...mocks,MAX_IMPORT_ARCHIVE_BYTES:128*1024*1024
}))
vi.mock('../api/runArchiveCopyImport',()=>({
  previewArchiveCopy:mocks.previewArchiveCopy,confirmArchiveCopy:mocks.confirmArchiveCopy
}))
vi.mock('../i18n/LanguageContext',()=>({useLanguage:()=>({language:mocks.language})}))

const labels = {
  en:{file:'Select an archive up to 128 MiB',review:'Validate archive and conflicts',clear:'Clear review',
    title:'Import as copy',prepare:'Preview copy',name:'Copy name',operator:'Copy operator name',reason:'Copy reason',
    consent:'I confirm creating this Run as a separate copy.',confirm:'Import as copy',
    open:'Open copied Run',scope:'Other sporting formats and checkpoints remain unsupported.'},
  cs:{file:'Vybrat archiv do 128 MiB',review:'Ověřit archiv a konflikty',clear:'Zrušit náhled',
    title:'Importovat jako kopii',prepare:'Zkontrolovat kopii',name:'Název kopie',operator:'Jméno operátora kopie',
    reason:'Důvod vytvoření kopie',consent:'Potvrzuji vytvoření tohoto Runu jako samostatné kopie.',
    confirm:'Importovat jako kopii',open:'Otevřít kopii Runu',
    scope:'Jiné sportovní formáty a checkpointy zůstávají nepodporované.'}
}
const currentLabels = () => labels[mocks.language]
const panel = () => screen.getByRole('region',{name:currentLabels().title})
const chooseFile = (name = 'world.sqbranch') => {
  const file = copyArchiveFile(name)
  fireEvent.change(screen.getByLabelText(currentLabels().file),{target:{files:[file]}})
  return file
}
async function openReview() {
  render(<MemoryRouter><SavedBranchArchiveImportPage/></MemoryRouter>)
  const file = chooseFile()
  fireEvent.click(screen.getByRole('button',{name:currentLabels().review}))
  await screen.findByRole('button',{name:currentLabels().prepare})
  return file
}
async function prepareCopy() {
  fireEvent.click(within(panel()).getByRole('button',{name:currentLabels().prepare}))
  await within(panel()).findByRole('button',{name:currentLabels().confirm})
}
function consentToCopy() {
  const l = currentLabels()
  fireEvent.change(within(panel()).getByLabelText(l.operator),{target:{value:copyAudit.operatorLabel}})
  fireEvent.change(within(panel()).getByLabelText(l.reason),{target:{value:copyAudit.auditReason}})
  fireEvent.click(within(panel()).getByRole('checkbox',{name:l.consent}))
}
function consentToColdRestore() {
  fireEvent.change(screen.getByLabelText('Operator name'),{target:{value:'Original operator'}})
  fireEvent.change(screen.getByLabelText('Restore reason'),{target:{value:'Cold recovery'}})
  fireEvent.click(screen.getByRole('checkbox',{name:'I confirm restoration from the reviewed file.'}))
}
function formFor(button: HTMLElement): HTMLFormElement {
  const form = button.closest('form')
  if (!form) throw new Error('Missing command form')
  return form
}
function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason: Error) => void
  const promise = new Promise<T>((done,fail)=>{resolve=done;reject=fail})
  return {promise,resolve,reject}
}

describe('Admin explicitly reviewed independent copy',()=>{
  beforeEach(()=>{
    vi.resetAllMocks()
    mocks.language = 'en'
    mocks.previewSavedBranchImport.mockResolvedValue(archiveCopySource())
    mocks.confirmSavedBranchImport.mockResolvedValue(undefined)
    mocks.previewArchiveCopy.mockResolvedValue(archiveCopyReview())
    mocks.confirmArchiveCopy.mockResolvedValue(archiveCopyReceipt())
    vi.stubGlobal('crypto',{randomUUID:vi.fn(()=>copyCommandId)})
  })
  afterEach(()=>vi.unstubAllGlobals())

  it.each([
    ['en','run_identity_exists'],['cs','run_identity_exists'],
    ['en','run_name_exists'],['cs','run_name_exists']
  ] as const)('copies a supported archive in %s despite %s only after review and fresh consent',async (language,code)=>{
    mocks.language = language
    const l = currentLabels()
    const source = archiveCopySource()
    source.can_restore = false
    source.conflicts = [{code,identity:code === 'run_name_exists' ? source.display_name : source.run_id,area:'runs'}]
    mocks.previewSavedBranchImport.mockResolvedValue(source)
    const file = await openReview()
    expect(mocks.previewArchiveCopy).not.toHaveBeenCalled()
    expect(panel()).toHaveTextContent(l.scope)
    expect(within(panel()).queryByRole('checkbox')).not.toBeInTheDocument()
    await prepareCopy()
    expect(within(panel()).getByLabelText(l.name)).toHaveValue('Portable Run (copy)')
    expect(panel().querySelector('[data-copy-adapter="metadata_only_archive_copy.v1"]')).toBeInTheDocument()
    expect(within(panel()).getByRole('button',{name:l.confirm})).toBeDisabled()
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
    consentToCopy()
    fireEvent.change(within(panel()).getByLabelText(l.reason),{target:{value:'Changed audit reason'}})
    expect(within(panel()).getByRole('checkbox',{name:l.consent})).not.toBeChecked()
    expect(within(panel()).getByRole('button',{name:l.confirm})).toBeDisabled()
    fireEvent.click(within(panel()).getByRole('checkbox',{name:l.consent}))
    fireEvent.click(within(panel()).getByRole('button',{name:l.confirm}))
    expect(await screen.findByRole('link',{name:l.open})).toHaveAttribute('href','/admin/runs/copy-run')
    expect(mocks.confirmArchiveCopy.mock.calls[0].slice(0,3)).toEqual([
      file,archiveCopyReview(),{...copyAudit,auditReason:'Changed audit reason'}
    ])
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
    expect(screen.queryByRole('region',{name:/Saved Branch comparison|Porovnání uložených/})).not.toBeInTheDocument()
  })

  it.each([
    ['en','standalone_match_archive_copy.v1','one unforked Branch'],
    ['cs','standalone_match_archive_copy.v1','v jedné nerozvětvené větvi'],
    ['en','standalone_match_archive_copy.v2','ordinary Branches sharing the empty initial Save'],
    ['cs','standalone_match_archive_copy.v2','běžné větve sdílející prázdný počáteční Save']
  ] as const)('shows the server-verified %s %s scope',async (language,adapter,description)=>{
    mocks.language = language
    mocks.previewArchiveCopy.mockResolvedValueOnce({
      ...archiveCopyReview(),copy_adapter:adapter
    })
    await openReview()
    await prepareCopy()
    const scope = panel().querySelector('[data-copy-adapter="' + adapter + '"]')
    expect(scope).toHaveTextContent(description)
    expect(scope).toHaveTextContent(language === 'cs' ? 'záznamy replay' : 'replay logs')
    expect(within(panel()).getByRole('button',{name:currentLabels().confirm})).toBeDisabled()
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
  })

  it('invalidates consent after a name edit and ignores a late preview for the previous name',async()=>{
    await openReview()
    await prepareCopy()
    consentToCopy()
    const initialRequest = mocks.previewArchiveCopy.mock.calls[0][2]
    fireEvent.change(within(panel()).getByLabelText('Copy name'),{target:{value:'First edit'}})
    expect(within(panel()).queryByRole('button',{name:'Import as copy'})).not.toBeInTheDocument()
    const late = deferred<ArchiveCopyPreview>()
    mocks.previewArchiveCopy.mockReturnValueOnce(late.promise)
    fireEvent.click(within(panel()).getByRole('button',{name:'Preview copy'}))
    fireEvent.change(within(panel()).getByLabelText('Copy name'),{target:{value:'Final edit'}})
    await act(async()=>late.resolve(archiveCopyReview('First edit')))
    expect(within(panel()).getByLabelText('Copy name')).toHaveValue('Final edit')
    expect(within(panel()).queryByRole('checkbox')).not.toBeInTheDocument()
    mocks.previewArchiveCopy.mockResolvedValueOnce(archiveCopyReview('Final edit'))
    await prepareCopy()
    expect(mocks.previewArchiveCopy.mock.calls[2][2]).toEqual({
      commandId:initialRequest.commandId,targetDisplayName:'Final edit',createdAt:archiveCopyReview().created_at
    })
    expect(within(panel()).getByRole('checkbox')).not.toBeChecked()
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
  })

  it('discards a delayed copy preview when its file review is cleared and replaced',async()=>{
    await openReview()
    const late = deferred<ArchiveCopyPreview>()
    mocks.previewArchiveCopy.mockReturnValueOnce(late.promise)
    fireEvent.click(within(panel()).getByRole('button',{name:'Preview copy'}))
    fireEvent.click(screen.getByRole('button',{name:'Clear review'}))
    chooseFile('replacement.sqbranch')
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    await screen.findByRole('button',{name:'Preview copy'})
    await act(async()=>late.resolve(archiveCopyReview()))
    expect(within(panel()).getByLabelText('Copy name')).toHaveValue('')
    expect(within(panel()).queryByRole('checkbox')).not.toBeInTheDocument()
    expect(mocks.previewArchiveCopy).toHaveBeenCalledOnce()
  })

  it('locks source, audit and cold restore through a lost copy response and retries the exact command',async()=>{
    const file = await openReview()
    await prepareCopy()
    consentToColdRestore()
    consentToCopy()
    const pending = deferred<ReturnType<typeof archiveCopyReceipt>>()
    mocks.confirmArchiveCopy.mockReturnValueOnce(pending.promise)
    const coldForm = formFor(screen.getByRole('button',{name:'Restore Run'}))
    const copyForm = formFor(within(panel()).getByRole('button',{name:'Import as copy'}))
    const clear = screen.getByRole('button',{name:'Clear review'})
    act(()=>{fireEvent.submit(copyForm);fireEvent.submit(coldForm);fireEvent.click(clear)})
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
    expect(mocks.confirmArchiveCopy).toHaveBeenCalledOnce()
    expect(screen.getByText('world.sqbranch · 3 B')).toBeInTheDocument()
    await act(async()=>pending.reject(new Error('Connection lost')))
    const retry = await within(panel()).findByRole('button',{name:'Retry the same copy'})
    expect(screen.getByLabelText('Select an archive up to 128 MiB')).toBeDisabled()
    expect(screen.queryByRole('button',{name:'Clear review'})).not.toBeInTheDocument()
    expect(within(panel()).getByLabelText('Copy name')).toBeDisabled()
    expect(within(panel()).getByLabelText('Copy reason')).toBeDisabled()
    fireEvent.change(within(panel()).getByLabelText('Copy reason'),{target:{value:'Must not change'}})
    fireEvent.submit(coldForm)
    expect(within(panel()).getByLabelText('Copy reason')).toHaveValue(copyAudit.auditReason)
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
    fireEvent.click(retry)
    expect(await screen.findByRole('link',{name:'Open copied Run'})).toHaveAttribute('href','/admin/runs/copy-run')
    expect(mocks.confirmArchiveCopy.mock.calls[1].slice(0,3))
      .toEqual([file,...mocks.confirmArchiveCopy.mock.calls[0].slice(1,3)])
    expect(mocks.confirmArchiveCopy.mock.calls[1][1]).toBe(mocks.confirmArchiveCopy.mock.calls[0][1])
    expect(mocks.confirmArchiveCopy.mock.calls[1][2]).toBe(mocks.confirmArchiveCopy.mock.calls[0][2])
  })

  it('refuses a simultaneous copy submit and remains locked while a cold restore outcome is unknown',async()=>{
    await openReview()
    await prepareCopy()
    consentToColdRestore()
    consentToCopy()
    const pending = deferred<void>()
    mocks.confirmSavedBranchImport.mockReturnValueOnce(pending.promise)
    const coldForm = formFor(screen.getByRole('button',{name:'Restore Run'}))
    const copyForm = formFor(within(panel()).getByRole('button',{name:'Import as copy'}))
    const clear = screen.getByRole('button',{name:'Clear review'})
    act(()=>{fireEvent.submit(coldForm);fireEvent.submit(copyForm);fireEvent.click(clear)})
    expect(mocks.confirmSavedBranchImport).toHaveBeenCalledOnce()
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
    await act(async()=>pending.reject(new Error('Cold response lost')))
    await screen.findByRole('button',{name:'Retry the same restore'})
    expect(screen.getByText('world.sqbranch · 3 B')).toBeInTheDocument()
    expect(within(panel()).getByRole('button',{name:'Import as copy'})).toBeDisabled()
    fireEvent.submit(copyForm)
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
  })

  it.each(['clear','replace'])('rejects captured copy and cold forms after synchronous source %s',async action=>{
    await openReview()
    await prepareCopy()
    consentToColdRestore()
    consentToCopy()
    const coldForm = formFor(screen.getByRole('button',{name:'Restore Run'}))
    const copyForm = formFor(within(panel()).getByRole('button',{name:'Import as copy'}))
    const clear = screen.getByRole('button',{name:'Clear review'})
    act(()=>{
      if (action === 'clear') fireEvent.click(clear)
      else chooseFile('replacement.sqbranch')
      fireEvent.submit(copyForm)
      fireEvent.submit(coldForm)
    })
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
    expect(screen.queryByRole('region',{name:'Import as copy'})).not.toBeInTheDocument()
    expect(screen.getByLabelText('Select an archive up to 128 MiB')).toBeEnabled()
  })

  it.each(['Copy name','Copy operator name','Copy reason'])('revokes captured confirmation synchronously after editing %s',async label=>{
    await openReview()
    await prepareCopy()
    consentToCopy()
    const copyForm = formFor(within(panel()).getByRole('button',{name:'Import as copy'}))
    const field = within(panel()).getByLabelText(label)
    act(()=>{
      fireEvent.change(field,{target:{value:'Changed before submit'}})
      fireEvent.submit(copyForm)
    })
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
    expect(within(panel()).getByLabelText(label)).toHaveValue('Changed before submit')
    if (label === 'Copy name') {
      expect(within(panel()).queryByRole('checkbox')).not.toBeInTheDocument()
    } else {
      expect(within(panel()).getByRole('checkbox')).not.toBeChecked()
    }
  })

  it('uses the latest audit after explicit consent and rejects a captured submit after success',async()=>{
    await openReview()
    await prepareCopy()
    const copyForm = formFor(within(panel()).getByRole('button',{name:'Import as copy'}))
    const pending = deferred<ReturnType<typeof archiveCopyReceipt>>()
    mocks.confirmArchiveCopy.mockReturnValueOnce(pending.promise)
    act(()=>{
      fireEvent.change(within(panel()).getByLabelText('Copy operator name'),{target:{value:'Latest operator'}})
      fireEvent.change(within(panel()).getByLabelText('Copy reason'),{target:{value:'Latest reason'}})
      fireEvent.click(within(panel()).getByRole('checkbox'))
      fireEvent.submit(copyForm)
    })
    expect(mocks.confirmArchiveCopy.mock.calls[0][2]).toEqual({
      operatorLabel:'Latest operator',auditReason:'Latest reason'
    })
    await act(async()=>{
      pending.resolve(archiveCopyReceipt())
      await Promise.resolve()
      fireEvent.submit(copyForm)
    })
    expect(await screen.findByRole('link',{name:'Open copied Run'})).toBeInTheDocument()
    expect(mocks.confirmArchiveCopy).toHaveBeenCalledOnce()
  })

  it('keeps ordinary cold restore available when sporting copy is unsupported',async()=>{
    mocks.previewArchiveCopy.mockRejectedValueOnce(new mocks.ArchiveRestoreRejected(
      'Sporting content is not supported by this copy adapter',409,'unsupported_copy_content'
    ))
    await openReview()
    consentToColdRestore()
    fireEvent.click(within(panel()).getByRole('button',{name:'Preview copy'}))
    expect(await within(panel()).findByRole('alert')).toHaveTextContent('Sporting content is not supported')
    expect(within(panel()).queryByRole('checkbox')).not.toBeInTheDocument()
    expect(screen.getByRole('button',{name:'Restore Run'})).toBeEnabled()
    fireEvent.click(screen.getByRole('button',{name:'Restore Run'}))
    expect(await screen.findByRole('link',{name:'Open restored Run'})).toHaveAttribute('href','/admin/runs/run')
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
  })

  it.each(['stale_copy_preview','command_id_reused'])('requires a new review after definitive %s rejection',async code=>{
    const nextCommand = '8c6de2a7-c8dd-45fc-8d55-669d38c57cd9'
    vi.stubGlobal('crypto',{randomUUID:vi.fn().mockReturnValueOnce(copyCommandId).mockReturnValue(nextCommand)})
    mocks.confirmArchiveCopy.mockRejectedValueOnce(new mocks.ArchiveRestoreRejected('Target changed',409,code))
    await openReview()
    await prepareCopy()
    consentToCopy()
    fireEvent.click(within(panel()).getByRole('button',{name:'Import as copy'}))
    expect(await within(panel()).findByRole('alert')).toHaveTextContent('Review the copy again')
    expect(within(panel()).queryByRole('checkbox')).not.toBeInTheDocument()
    const next = archiveCopyReview()
    if (code === 'command_id_reused') {
      next.command_id = nextCommand
      next.plan.command_id = nextCommand
    }
    mocks.previewArchiveCopy.mockResolvedValueOnce(next)
    await prepareCopy()
    expect(mocks.previewArchiveCopy.mock.calls[1][2].commandId)
      .toBe(code === 'command_id_reused' ? nextCommand : copyCommandId)
    expect(within(panel()).getByRole('checkbox')).not.toBeChecked()
    expect(mocks.confirmArchiveCopy).toHaveBeenCalledOnce()
  })

  it('shows copy-specific target conflicts without exposing a confirmation action',async()=>{
    mocks.previewArchiveCopy.mockResolvedValueOnce({
      ...archiveCopyReview(),can_copy:false,
      target_conflicts:[{code:'run_name_exists',identity:'Portable Run (copy)'}]
    })
    await openReview()
    fireEvent.click(within(panel()).getByRole('button',{name:'Preview copy'}))
    expect(await within(panel()).findByRole('alert')).toHaveTextContent('proposed copy has target conflicts')
    expect(within(panel()).getByRole('list',{name:'Copy target conflicts'})).toHaveTextContent('run_name_exists')
    expect(within(panel()).queryByRole('checkbox')).not.toBeInTheDocument()
    expect(within(panel()).getByLabelText('Copy name')).toBeEnabled()
    expect(mocks.confirmArchiveCopy).not.toHaveBeenCalled()
  })
})
