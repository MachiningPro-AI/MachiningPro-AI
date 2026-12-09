import { useEffect, useState } from 'react'
import { fetchStandards, fetchStandardsSummary, fetchStandardRelationships, type StandardRecord } from '../services/libraries'

// Phase AG -- Standards Library UI
// Displays metadata only. No standard body text is stored or reproduced.

export default function StandardsLibraryPage() {
  const [standards, setStandards] = useState<StandardRecord[]>([])
  const [summary, setSummary] = useState<{ by_domain: Record<string, number>; domains: string[] } | null>(null)
  const [selected, setSelected] = useState<StandardRecord | null>(null)
  const [filterDomain, setFilterDomain] = useState('')
  const [filterOrg, setFilterOrg] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    Promise.all([fetchStandards(), fetchStandardsSummary()])
      .then(([data, sumData]) => {
        setStandards(data.standards)
        setSummary(sumData)
      })
      .catch(() => setError('Failed to load standards library'))
      .finally(() => setLoading(false))
  }, [])

  const filtered = standards.filter(s => {
    if (filterDomain && s.domain !== filterDomain) return false
    if (filterOrg && !s.organization.toLowerCase().includes(filterOrg.toLowerCase())) return false
    return true
  })

  if (loading) return <div className="p-6 text-sm text-gray-500">Loading standards...</div>
  if (error) return <div className="p-6 text-sm text-red-500">{error}</div>

  return (
    <div className="flex h-full">
      {/* List panel */}
      <div className="w-96 border-r border-gray-200 dark:border-gray-700 flex flex-col">
        <div className="p-4 border-b border-gray-200 dark:border-gray-700">
          <h1 className="text-lg font-semibold text-gray-900 dark:text-white mb-1">Standards Library</h1>
          <p className="text-xs text-amber-600 dark:text-amber-400 mb-3">
            Metadata only. Standard body text is not stored or reproduced.
          </p>
          <div className="space-y-2">
            <select
              className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
              value={filterDomain}
              onChange={e => setFilterDomain(e.target.value)}
            >
              <option value="">All domains</option>
              {summary?.domains.map(d => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
            <input
              className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
              placeholder="Filter by organization..."
              value={filterOrg}
              onChange={e => setFilterOrg(e.target.value)}
            />
          </div>
          <div className="mt-2 text-xs text-gray-500">{filtered.length} standard{filtered.length !== 1 ? 's' : ''}</div>
        </div>

        <div className="flex-1 overflow-y-auto">
          {filtered.map(s => (
            <button
              key={s.standard_id}
              className={`w-full text-left px-4 py-3 border-b border-gray-100 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors ${selected?.standard_id === s.standard_id ? 'bg-blue-50 dark:bg-blue-900/20' : ''}`}
              onClick={() => setSelected(s)}
            >
              <div className="text-sm font-medium text-gray-900 dark:text-white">
                {s.organization} {s.standard_number}
              </div>
              <div className="text-xs text-gray-500 dark:text-gray-400 truncate">{s.title}</div>
              <div className="mt-1 flex gap-1">
                <span className="text-xs bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300 px-1 rounded">{s.domain}</span>
                <span className="text-xs bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300 px-1 rounded">{s.year}</span>
              </div>
            </button>
          ))}
          {filtered.length === 0 && (
            <div className="p-4 text-sm text-gray-400">No standards match the current filter.</div>
          )}
        </div>
      </div>

      {/* Detail panel */}
      <div className="flex-1 overflow-y-auto p-6">
        {selected ? (
          <StandardDetail record={selected} />
        ) : (
          <div className="text-sm text-gray-400 mt-8 text-center">Select a standard to view its metadata.</div>
        )}
      </div>
    </div>
  )
}

function StandardDetail({ record }: { record: StandardRecord }) {
  return (
    <div className="max-w-2xl">
      <div className="mb-4">
        <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
          {record.organization} {record.standard_number}
        </h2>
        <div className="text-sm text-gray-600 dark:text-gray-300 mt-1">{record.title}</div>
        <div className="text-xs text-amber-600 dark:text-amber-400 mt-2">{record.note}</div>
      </div>

      <table className="w-full text-sm mb-6">
        <tbody>
          {[
            ['Organization', record.organization],
            ['Standard Number', record.standard_number],
            ['Edition', record.edition],
            ['Year', record.year],
            ['Domain', record.domain],
            ['Validation Status', record.validation_status],
            ['Source Reference', record.source_reference],
          ].map(([label, value]) => (
            <tr key={String(label)} className="border-b border-gray-100 dark:border-gray-700">
              <td className="py-2 pr-4 text-gray-500 dark:text-gray-400 w-40">{label}</td>
              <td className="py-2 text-gray-900 dark:text-white">{String(value)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="mb-4">
        <div className="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase mb-1">Scope Summary</div>
        <div className="text-sm text-gray-800 dark:text-gray-200 bg-gray-50 dark:bg-gray-800 rounded p-3">
          {record.scope_summary}
        </div>
      </div>

      {record.related_modules.length > 0 && (
        <div className="mb-4">
          <div className="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase mb-1">Related Modules</div>
          <div className="flex flex-wrap gap-1">
            {record.related_modules.map(m => (
              <span key={m} className="text-xs bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300 px-2 py-0.5 rounded">{m}</span>
            ))}
          </div>
        </div>
      )}

      {record.limitations.length > 0 && (
        <div className="mb-4">
          <div className="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase mb-1">Limitations</div>
          <ul className="text-sm text-gray-700 dark:text-gray-300 space-y-1">
            {record.limitations.map((l, i) => (
              <li key={i} className="flex gap-1">
                <span className="text-gray-400">-</span> {l}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
