import { useEffect, useState, useRef } from 'react'
import {
  fetchUserLibraryRecords, createUserLibraryRecord, updateUserLibraryRecord,
  deleteUserLibraryRecord, importUserLibraryRecords, exportUserLibraryUrl,
  type UserLibraryRecord, type ImportResult,
} from '../services/libraries'

// Phases AH, AI, AJ -- User / Company Library UI
// CREATE / COPY / EDIT / DELETE for user/company records.
// Canonical records remain protected.
// Import: UPLOAD -> VALIDATE -> PREVIEW -> ERROR LIST -> COMMIT
// Export: CSV / XLSX / JSON (filtered)

const CATEGORIES = [
  'MACHINES', 'CUTTING_TOOLS', 'TOOL_HOLDERS', 'MATERIALS',
  'FIXTURES', 'CUTTING_DATA', 'COST_DATA', 'POSTPROCESSORS',
]

type Owner = 'USER' | 'COMPANY'

export default function UserCompanyLibraryPage() {
  const [owner, setOwner] = useState<Owner>('USER')
  const [category, setCategory] = useState('')
  const [records, setRecords] = useState<UserLibraryRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [view, setView] = useState<'list' | 'create' | 'edit' | 'import'>('list')
  const [editing, setEditing] = useState<UserLibraryRecord | null>(null)

  const load = () => {
    setLoading(true)
    fetchUserLibraryRecords({ owner, category: category || undefined })
      .then(d => setRecords(d.records))
      .catch(() => {/* silent */})
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [owner, category]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleDelete = async (id: string) => {
    await deleteUserLibraryRecord(id)
    load()
  }

  const handleEdit = (r: UserLibraryRecord) => {
    setEditing(r)
    setView('edit')
  }

  return (
    <div className="p-6 max-w-5xl">
      <h1 className="text-lg font-semibold text-gray-900 dark:text-white mb-1">User &amp; Company Library</h1>
      <p className="text-xs text-gray-500 dark:text-gray-400 mb-4">
        Records you create here are independent of canonical library data.
        Canonical records cannot be modified here.
      </p>

      {/* Toolbar */}
      <div className="flex gap-2 mb-4 flex-wrap">
        <div className="flex border border-gray-300 dark:border-gray-600 rounded overflow-hidden text-sm">
          {(['USER', 'COMPANY'] as Owner[]).map(o => (
            <button
              key={o}
              onClick={() => setOwner(o)}
              className={`px-3 py-1 ${owner === o ? 'bg-blue-600 text-white' : 'bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300'}`}
            >
              {o}
            </button>
          ))}
        </div>
        <select
          className="text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
          value={category}
          onChange={e => setCategory(e.target.value)}
        >
          <option value="">All categories</option>
          {CATEGORIES.map(c => <option key={c}>{c}</option>)}
        </select>
        <div className="ml-auto flex gap-2">
          <button
            onClick={() => { setView('import') }}
            className="px-3 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded hover:bg-gray-50 dark:hover:bg-gray-700"
          >
            Import
          </button>
          <ExportMenu owner={owner} category={category} />
          <button
            onClick={() => { setEditing(null); setView('create') }}
            className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            + New Record
          </button>
        </div>
      </div>

      {view === 'list' && (
        <RecordList
          records={records}
          loading={loading}
          onEdit={handleEdit}
          onDelete={handleDelete}
        />
      )}
      {view === 'create' && (
        <RecordForm
          owner={owner}
          onSaved={() => { setView('list'); load() }}
          onCancel={() => setView('list')}
        />
      )}
      {view === 'edit' && editing && (
        <RecordForm
          owner={owner}
          existing={editing}
          onSaved={() => { setView('list'); load() }}
          onCancel={() => setView('list')}
        />
      )}
      {view === 'import' && (
        <ImportPanel
          owner={owner}
          onDone={() => { setView('list'); load() }}
          onCancel={() => setView('list')}
        />
      )}
    </div>
  )
}

// Record list

function RecordList({
  records, loading, onEdit, onDelete,
}: {
  records: UserLibraryRecord[]
  loading: boolean
  onEdit: (r: UserLibraryRecord) => void
  onDelete: (id: string) => void
}) {
  if (loading) return <div className="text-sm text-gray-400">Loading...</div>
  if (records.length === 0) return <div className="text-sm text-gray-400">No records found.</div>

  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="text-xs text-gray-500 uppercase border-b border-gray-200 dark:border-gray-700">
          <th className="text-left pb-2">Name</th>
          <th className="text-left pb-2">Category</th>
          <th className="text-left pb-2">Owner</th>
          <th className="text-left pb-2">Status</th>
          <th className="text-left pb-2">Provenance</th>
          <th className="pb-2"></th>
        </tr>
      </thead>
      <tbody>
        {records.map(r => (
          <tr key={r.record_id} className="border-b border-gray-100 dark:border-gray-700">
            <td className="py-2 text-gray-900 dark:text-white">{r.name}</td>
            <td className="py-2 text-gray-500">{r.category}</td>
            <td className="py-2">
              <span className={`text-xs px-1 rounded ${r.owner === 'COMPANY' ? 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300' : 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300'}`}>
                {r.owner}
              </span>
            </td>
            <td className="py-2">
              <span className={`text-xs px-1 rounded ${r.validation_status === 'VALID' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
                {r.validation_status}
              </span>
              {r.validation_errors.length > 0 && (
                <span className="ml-1 text-xs text-red-500" title={r.validation_errors.join('; ')}>!</span>
              )}
            </td>
            <td className="py-2 text-xs text-gray-500">{r.provenance}</td>
            <td className="py-2 flex gap-2">
              <button onClick={() => onEdit(r)} className="text-xs text-blue-500 hover:text-blue-700">Edit</button>
              <button onClick={() => onDelete(r.record_id)} className="text-xs text-red-500 hover:text-red-700">Delete</button>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

// Record create/edit form

function RecordForm({
  owner, existing, onSaved, onCancel,
}: {
  owner: Owner
  existing?: UserLibraryRecord | null
  onSaved: () => void
  onCancel: () => void
}) {
  const [name, setName] = useState(existing?.name ?? '')
  const [category, setCategory] = useState(existing?.category ?? CATEGORIES[0])
  const [dataText, setDataText] = useState(
    existing ? JSON.stringify(existing.data, null, 2) : '{\n  \n}'
  )
  const [error, setError] = useState<string | null>(null)

  const submit = async () => {
    let data: Record<string, unknown>
    try {
      data = JSON.parse(dataText)
    } catch {
      setError('Data must be valid JSON')
      return
    }
    try {
      if (existing) {
        await updateUserLibraryRecord(existing.record_id, { name, data })
      } else {
        await createUserLibraryRecord({ owner, category, name, data })
      }
      onSaved()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Save failed')
    }
  }

  return (
    <div className="max-w-lg">
      <h3 className="text-sm font-semibold mb-3">{existing ? 'Edit Record' : 'New Record'}</h3>
      <div className="space-y-3">
        <div>
          <label className="text-xs text-gray-500">Name *</label>
          <input
            className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
            value={name}
            onChange={e => setName(e.target.value)}
          />
        </div>
        {!existing && (
          <div>
            <label className="text-xs text-gray-500">Category *</label>
            <select
              className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
              value={category}
              onChange={e => setCategory(e.target.value)}
            >
              {CATEGORIES.map(c => <option key={c}>{c}</option>)}
            </select>
          </div>
        )}
        <div>
          <label className="text-xs text-gray-500">Data (JSON)</label>
          <textarea
            className="w-full text-sm font-mono border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200 h-32"
            value={dataText}
            onChange={e => setDataText(e.target.value)}
          />
        </div>
      </div>
      {error && <div className="text-xs text-red-500 mt-2">{error}</div>}
      <div className="flex gap-2 mt-3">
        <button onClick={submit} className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700">
          {existing ? 'Save Changes' : 'Create'}
        </button>
        <button onClick={onCancel} className="px-3 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded">Cancel</button>
      </div>
    </div>
  )
}

// Import panel (Phase AI): UPLOAD -> VALIDATE -> PREVIEW -> ERROR LIST -> COMMIT

type ImportStep = 'upload' | 'preview' | 'done'

function ImportPanel({ owner, onDone, onCancel }: { owner: Owner; onDone: () => void; onCancel: () => void }) {
  const [step, setStep] = useState<ImportStep>('upload')
  const [category, setCategory] = useState(CATEGORIES[0])
  const [fmt, setFmt] = useState('json')
  const [content, setContent] = useState('')
  const [preview, setPreview] = useState<ImportResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const validate = async () => {
    if (!content.trim()) { setError('No content to import'); return }
    try {
      const result = await importUserLibraryRecords({ content, fmt, category, owner, commit: false })
      setPreview(result)
      setStep('preview')
      setError(null)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Validation failed')
    }
  }

  const commit = async () => {
    if (!preview) return
    try {
      const result = await importUserLibraryRecords({ content, fmt, category, owner, commit: true })
      setPreview(result)
      setStep('done')
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Commit failed')
    }
  }

  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = ev => setContent(ev.target?.result as string)
    reader.readAsText(file)
  }

  return (
    <div className="max-w-2xl">
      <h3 className="text-sm font-semibold mb-3">Import Library Records</h3>
      <p className="text-xs text-gray-500 mb-4">
        UPLOAD &rarr; VALIDATE &rarr; PREVIEW &rarr; ERROR LIST &rarr; COMMIT.
        Invalid rows are never committed.
      </p>

      {step === 'upload' && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-gray-500">Category</label>
              <select
                className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
                value={category} onChange={e => setCategory(e.target.value)}
              >
                {CATEGORIES.map(c => <option key={c}>{c}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs text-gray-500">Format</label>
              <select
                className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
                value={fmt} onChange={e => setFmt(e.target.value)}
              >
                <option value="json">JSON</option>
                <option value="csv">CSV</option>
              </select>
            </div>
          </div>
          <div>
            <label className="text-xs text-gray-500">Upload File</label>
            <input ref={fileRef} type="file" accept=".json,.csv,.xlsx" onChange={handleFile}
              className="block text-sm text-gray-600 dark:text-gray-300 mt-1" />
          </div>
          <div>
            <label className="text-xs text-gray-500">Or paste content</label>
            <textarea
              className="w-full text-sm font-mono border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200 h-32"
              value={content}
              onChange={e => setContent(e.target.value)}
              placeholder={fmt === 'json' ? '[{"name": "...", "data": {}}]' : 'name,rate\nMy Tool,42.5'}
            />
          </div>
          {error && <div className="text-xs text-red-500">{error}</div>}
          <div className="flex gap-2">
            <button onClick={validate} className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700">Validate</button>
            <button onClick={onCancel} className="px-3 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded">Cancel</button>
          </div>
        </div>
      )}

      {step === 'preview' && preview && (
        <div>
          <div className="flex gap-4 mb-4 text-sm">
            <span className="text-gray-600 dark:text-gray-300">Total rows: <b>{preview.total_rows}</b></span>
            <span className="text-green-600">Valid: <b>{preview.valid_rows}</b></span>
            {preview.invalid_rows > 0 && <span className="text-red-600">Invalid: <b>{preview.invalid_rows}</b></span>}
          </div>
          {preview.parse_error && (
            <div className="text-xs text-red-500 mb-3">Parse error: {preview.parse_error}</div>
          )}
          <table className="w-full text-xs mb-4">
            <thead>
              <tr className="text-gray-500 uppercase border-b border-gray-200 dark:border-gray-700">
                <th className="text-left pb-1">Row</th>
                <th className="text-left pb-1">Name</th>
                <th className="text-left pb-1">Status</th>
                <th className="text-left pb-1">Errors</th>
              </tr>
            </thead>
            <tbody>
              {preview.rows.map(r => (
                <tr key={r.row_index} className="border-b border-gray-100 dark:border-gray-700">
                  <td className="py-1">{r.row_index + 1}</td>
                  <td className="py-1">{r.name || '(unnamed)'}</td>
                  <td className="py-1">
                    <span className={`px-1 rounded ${r.valid ? 'text-green-600 bg-green-50' : 'text-red-600 bg-red-50'}`}>
                      {r.valid ? 'VALID' : 'INVALID'}
                    </span>
                  </td>
                  <td className="py-1 text-red-500">{r.errors.join('; ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {error && <div className="text-xs text-red-500 mb-2">{error}</div>}
          <div className="flex gap-2">
            {preview.valid_rows > 0 && (
              <button onClick={commit} className="px-3 py-1 text-sm bg-green-600 text-white rounded hover:bg-green-700">
                Commit {preview.valid_rows} valid row{preview.valid_rows !== 1 ? 's' : ''}
              </button>
            )}
            <button onClick={() => setStep('upload')} className="px-3 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded">Back</button>
            <button onClick={onCancel} className="px-3 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded">Cancel</button>
          </div>
        </div>
      )}

      {step === 'done' && preview && (
        <div>
          <div className="text-sm text-green-600 mb-3">
            Imported {preview.committed_ids.length} record{preview.committed_ids.length !== 1 ? 's' : ''} successfully.
          </div>
          <button onClick={onDone} className="px-3 py-1 text-sm bg-blue-600 text-white rounded">Done</button>
        </div>
      )}
    </div>
  )
}

// Export menu (Phase AJ)

function ExportMenu({ owner, category }: { owner: Owner; category: string }) {
  const [open, setOpen] = useState(false)

  const download = (fmt: string) => {
    const url = exportUserLibraryUrl({ fmt, owner, category: category || undefined })
    const a = document.createElement('a')
    a.href = url
    a.download = `library_export_${owner.toLowerCase()}.${fmt}`
    a.click()
    setOpen(false)
  }

  return (
    <div className="relative">
      <button
        onClick={() => setOpen(o => !o)}
        className="px-3 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded hover:bg-gray-50 dark:hover:bg-gray-700"
      >
        Export
      </button>
      {open && (
        <div className="absolute right-0 mt-1 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded shadow-md z-10 text-sm">
          {['json', 'csv'].map(fmt => (
            <button
              key={fmt}
              onClick={() => download(fmt)}
              className="block w-full text-left px-4 py-2 hover:bg-gray-50 dark:hover:bg-gray-700 uppercase"
            >
              {fmt}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
