import { useEffect, useState } from 'react'
import {
  fetchCostData, fetchCostSummary, createCostRecord, deleteCostRecord,
  fetchRfqs, createRfq, deleteRfq,
  type CostRecord, type RfqRecord,
} from '../services/libraries'

// Phase AF -- Cost / RFQ UI
// Company/user cost inputs + RFQ generation.
// No fake commercial values. Missing values remain NOT_PROVIDED.

const NOT_PROVIDED = 'NOT_PROVIDED'

export default function CostRfqPage() {
  const [tab, setTab] = useState<'cost' | 'rfq'>('cost')

  return (
    <div className="p-6 max-w-5xl">
      <h1 className="text-lg font-semibold text-gray-900 dark:text-white mb-1">Cost & RFQ Data</h1>
      <p className="text-xs text-amber-600 dark:text-amber-400 mb-4">
        Company/user-provided values only. No manufacturer or OEM commercial prices are stored.
        Missing values remain NOT_PROVIDED.
      </p>
      <div className="flex gap-2 mb-6">
        {(['cost', 'rfq'] as const).map(t => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-1.5 text-sm rounded ${tab === t ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300'}`}
          >
            {t === 'cost' ? 'Cost Records' : 'RFQ Records'}
          </button>
        ))}
      </div>
      {tab === 'cost' ? <CostTab /> : <RfqTab />}
    </div>
  )
}

// Cost records tab

function CostTab() {
  const [records, setRecords] = useState<CostRecord[]>([])
  const [summary, setSummary] = useState<{ canonical_records_read_only: boolean } | null>(null)
  const [loading, setLoading] = useState(true)
  const [scope, setScope] = useState('')
  const [showCreate, setShowCreate] = useState(false)

  const load = () => {
    setLoading(true)
    Promise.all([fetchCostData(scope || undefined), fetchCostSummary()])
      .then(([data, s]) => { setRecords(data.records); setSummary(s) })
      .catch(() => {/* silent */})
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [scope]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleDelete = async (id: string) => {
    try { await deleteCostRecord(id); load() } catch { /* canonical records will refuse */ }
  }

  return (
    <div>
      <div className="flex gap-2 mb-4 items-center">
        <select
          className="text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
          value={scope}
          onChange={e => setScope(e.target.value)}
        >
          <option value="">All scopes</option>
          <option value="CANONICAL">CANONICAL (read-only)</option>
          <option value="COMPANY">COMPANY</option>
          <option value="USER">USER</option>
        </select>
        <button
          onClick={() => setShowCreate(true)}
          className="ml-auto px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700"
        >
          + Add Cost Record
        </button>
      </div>

      {summary?.canonical_records_read_only && (
        <div className="text-xs text-amber-600 dark:text-amber-400 mb-3">
          CANONICAL records are read-only. Create COMPANY or USER records to add custom rates.
        </div>
      )}

      {loading ? (
        <div className="text-sm text-gray-400">Loading...</div>
      ) : (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs text-gray-500 uppercase border-b border-gray-200 dark:border-gray-700">
              <th className="text-left pb-2">ID</th>
              <th className="text-left pb-2">Type</th>
              <th className="text-left pb-2">Scope</th>
              <th className="text-right pb-2">Rate</th>
              <th className="text-left pb-2">Unit</th>
              <th className="text-left pb-2">Source</th>
              <th className="text-left pb-2">Provenance</th>
              <th className="pb-2"></th>
            </tr>
          </thead>
          <tbody>
            {records.map(r => (
              <tr key={r.cost_record_id} className="border-b border-gray-100 dark:border-gray-700">
                <td className="py-2 font-mono text-xs">{r.cost_record_id}</td>
                <td className="py-2">{r.cost_type}</td>
                <td className="py-2">
                  <span className={`text-xs px-1 rounded ${r.scope === 'CANONICAL' ? 'bg-gray-100 dark:bg-gray-700 text-gray-500' : r.scope === 'COMPANY' ? 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300' : 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300'}`}>
                    {r.scope}
                  </span>
                </td>
                <td className="py-2 text-right font-mono">{r.rate === 0 ? NOT_PROVIDED : r.rate}</td>
                <td className="py-2">{r.unit}</td>
                <td className="py-2 text-xs text-gray-500">{r.source}</td>
                <td className="py-2 text-xs text-gray-500">{r.provenance}</td>
                <td className="py-2">
                  {r.scope !== 'CANONICAL' && (
                    <button
                      onClick={() => handleDelete(r.cost_record_id)}
                      className="text-xs text-red-500 hover:text-red-700"
                    >
                      Delete
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {records.length === 0 && (
              <tr><td colSpan={8} className="py-4 text-center text-gray-400 text-sm">No records for selected scope.</td></tr>
            )}
          </tbody>
        </table>
      )}

      {showCreate && (
        <CreateCostForm
          onCreated={() => { setShowCreate(false); load() }}
          onCancel={() => setShowCreate(false)}
        />
      )}
    </div>
  )
}

function CreateCostForm({ onCreated, onCancel }: { onCreated: () => void; onCancel: () => void }) {
  const [form, setForm] = useState({
    scope: 'USER', cost_type: 'MACHINE_HOUR', rate: '', unit: 'EUR/h', currency: 'EUR', note: '', source: 'USER_PROVIDED',
  })
  const [error, setError] = useState<string | null>(null)

  const submit = async () => {
    if (!form.rate || isNaN(Number(form.rate))) { setError('Rate must be a number'); return }
    try {
      await createCostRecord({ ...form, rate: Number(form.rate) })
      onCreated()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Create failed')
    }
  }

  return (
    <div className="mt-6 p-4 border border-gray-200 dark:border-gray-700 rounded">
      <h3 className="text-sm font-semibold mb-3">Add Cost Record</h3>
      <div className="grid grid-cols-2 gap-3">
        {[
          ['Scope', 'scope', ['USER', 'COMPANY']],
          ['Cost Type', 'cost_type', ['MACHINE_HOUR', 'LABOR', 'ENERGY', 'TOOL_UNIT', 'MATERIAL_KG', 'SETUP', 'QUALITY']],
        ].map(([label, key, options]) => (
          <div key={String(key)}>
            <label className="text-xs text-gray-500">{label}</label>
            <select
              className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
              value={form[key as keyof typeof form]}
              onChange={e => setForm({ ...form, [String(key)]: e.target.value })}
            >
              {(options as string[]).map(o => <option key={o}>{o}</option>)}
            </select>
          </div>
        ))}
        {[
          ['Rate', 'rate', 'number'], ['Unit', 'unit', 'text'], ['Currency', 'currency', 'text'], ['Note', 'note', 'text'],
        ].map(([label, key, type]) => (
          <div key={String(key)}>
            <label className="text-xs text-gray-500">{label}</label>
            <input
              type={String(type)}
              className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
              value={form[key as keyof typeof form]}
              onChange={e => setForm({ ...form, [String(key)]: e.target.value })}
            />
          </div>
        ))}
      </div>
      {error && <div className="text-xs text-red-500 mt-2">{error}</div>}
      <div className="flex gap-2 mt-3">
        <button onClick={submit} className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700">Save</button>
        <button onClick={onCancel} className="px-3 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded">Cancel</button>
      </div>
    </div>
  )
}

// RFQ records tab

function RfqTab() {
  const [rfqs, setRfqs] = useState<RfqRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [selected, setSelected] = useState<RfqRecord | null>(null)

  const load = () => {
    setLoading(true)
    fetchRfqs()
      .then(d => setRfqs(d.rfqs))
      .catch(() => {/* silent */})
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  const handleDelete = async (id: string) => {
    await deleteRfq(id)
    load()
  }

  const displayVal = (v: number | string | null) =>
    v === NOT_PROVIDED || v === null ? <span className="text-gray-400 text-xs">NOT_PROVIDED</span> : v

  return (
    <div>
      <div className="flex justify-end mb-4">
        <button
          onClick={() => setShowCreate(true)}
          className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700"
        >
          + New RFQ
        </button>
      </div>
      {loading ? (
        <div className="text-sm text-gray-400">Loading...</div>
      ) : rfqs.length === 0 ? (
        <div className="text-sm text-gray-400">No RFQ records. Create one to generate a quote.</div>
      ) : (
        <div className="space-y-2">
          {rfqs.map(r => (
            <div
              key={r.rfq_id}
              className={`border rounded p-3 cursor-pointer ${selected?.rfq_id === r.rfq_id ? 'border-blue-500' : 'border-gray-200 dark:border-gray-700'}`}
              onClick={() => setSelected(r)}
            >
              <div className="flex justify-between items-center">
                <div className="text-sm font-medium text-gray-900 dark:text-white">
                  {r.part_id ?? 'Part TBD'} — {r.material ?? NOT_PROVIDED}
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-mono text-gray-700 dark:text-gray-300">
                    Total: {displayVal(r.total_cost)} {r.currency}
                  </span>
                  <button
                    onClick={e => { e.stopPropagation(); handleDelete(r.rfq_id) }}
                    className="text-xs text-red-500"
                  >
                    Delete
                  </button>
                </div>
              </div>
              {selected?.rfq_id === r.rfq_id && <RfqDetail rfq={r} />}
            </div>
          ))}
        </div>
      )}
      {showCreate && (
        <CreateRfqForm
          onCreated={() => { setShowCreate(false); load() }}
          onCancel={() => setShowCreate(false)}
        />
      )}
    </div>
  )
}

function RfqDetail({ rfq }: { rfq: RfqRecord }) {
  const disp = (v: number | string | null) =>
    v === NOT_PROVIDED || v === null ? <span className="text-gray-400">NOT_PROVIDED</span> : v

  const rows: [string, unknown][] = [
    ['Quantity', rfq.quantity], ['Material', rfq.material], ['Process', rfq.process],
    ['Machine', rfq.machine], ['Setup Time (h)', rfq.setup_time_h], ['Cycle Time (min)', rfq.cycle_time_min],
    ['Material Cost', rfq.material_cost], ['Machine Cost', rfq.machine_cost],
    ['Labor Cost', rfq.labor_cost], ['Tooling Cost', rfq.tooling_cost],
    ['Quality Cost', rfq.quality_cost], ['Other Cost', rfq.other_cost],
    ['Overhead %', rfq.overhead_pct], ['Margin %', rfq.margin_pct],
    ['Total Cost', rfq.total_cost], ['Quote Price', rfq.quote_price],
    ['Currency', rfq.currency], ['Validity (days)', rfq.validity_days],
  ]
  return (
    <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
      {rows.map(([label, val]) => (
        <div key={String(label)} className="flex justify-between border-b border-gray-100 dark:border-gray-700 py-1">
          <span className="text-gray-500 text-xs">{label}</span>
          <span className="text-gray-900 dark:text-white text-xs">{disp(val as number | string | null)}</span>
        </div>
      ))}
      {rfq.assumptions.length > 0 && (
        <div className="col-span-2 mt-2">
          <div className="text-xs text-gray-500">Assumptions</div>
          <ul className="text-xs text-gray-700 dark:text-gray-300 mt-1 space-y-0.5">
            {rfq.assumptions.map((a, i) => <li key={i}>- {a}</li>)}
          </ul>
        </div>
      )}
    </div>
  )
}

function CreateRfqForm({ onCreated, onCancel }: { onCreated: () => void; onCancel: () => void }) {
  const [form, setForm] = useState({
    part_id: '', material: '', process: '', machine: '',
    setup_time_h: '', cycle_time_min: '',
    material_cost: '', machine_cost: '', labor_cost: '', tooling_cost: '',
    quality_cost: '', other_cost: '', overhead_pct: '', margin_pct: '',
    currency: 'EUR', validity_days: '',
  })

  const submit = async () => {
    const body: Record<string, unknown> = { currency: form.currency }
    if (form.part_id) body.part_id = form.part_id
    if (form.material) body.material = form.material
    if (form.process) body.process = form.process
    if (form.machine) body.machine = form.machine
    ;(['setup_time_h', 'cycle_time_min', 'material_cost', 'machine_cost',
      'labor_cost', 'tooling_cost', 'quality_cost', 'other_cost',
      'overhead_pct', 'margin_pct'] as const).forEach(k => {
      if (form[k] !== '') body[k] = Number(form[k])
    })
    if (form.validity_days) body.validity_days = Number(form.validity_days)
    await createRfq(body)
    onCreated()
  }

  const fields: [string, keyof typeof form][] = [
    ['Part ID', 'part_id'], ['Material', 'material'], ['Process', 'process'], ['Machine', 'machine'],
    ['Setup Time (h)', 'setup_time_h'], ['Cycle Time (min)', 'cycle_time_min'],
    ['Material Cost', 'material_cost'], ['Machine Cost', 'machine_cost'],
    ['Labor Cost', 'labor_cost'], ['Tooling Cost', 'tooling_cost'],
    ['Quality Cost', 'quality_cost'], ['Other Cost', 'other_cost'],
    ['Overhead %', 'overhead_pct'], ['Margin %', 'margin_pct'],
    ['Currency', 'currency'], ['Validity Days', 'validity_days'],
  ]

  return (
    <div className="mt-6 p-4 border border-gray-200 dark:border-gray-700 rounded">
      <h3 className="text-sm font-semibold mb-3">New RFQ</h3>
      <p className="text-xs text-gray-500 mb-3">Leave fields blank to mark as NOT_PROVIDED.</p>
      <div className="grid grid-cols-2 gap-3">
        {fields.map(([label, key]) => (
          <div key={key}>
            <label className="text-xs text-gray-500">{label}</label>
            <input
              className="w-full text-sm border border-gray-300 dark:border-gray-600 rounded px-2 py-1 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-200"
              value={form[key]}
              onChange={e => setForm({ ...form, [key]: e.target.value })}
              placeholder="NOT_PROVIDED"
            />
          </div>
        ))}
      </div>
      <div className="flex gap-2 mt-3">
        <button onClick={submit} className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700">Create</button>
        <button onClick={onCancel} className="px-3 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded">Cancel</button>
      </div>
    </div>
  )
}
