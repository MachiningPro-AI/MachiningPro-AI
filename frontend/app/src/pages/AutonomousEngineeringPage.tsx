import { useState } from 'react'

// ============================================================================
// Types
// ============================================================================

type AutonomousStageStatus =
  | 'NOT_STARTED' | 'READY' | 'RUNNING' | 'PASS' | 'PARTIAL'
  | 'BLOCKED' | 'NOT_PERFORMED' | 'NOT_VERIFIABLE' | 'FAILED' | 'STALE'

interface AutonomousStageResult {
  stage: string
  status: AutonomousStageStatus
  duration_ms: number
  outputs: Record<string, unknown>
  warnings: string[]
  errors: string[]
  missing_inputs: string[]
  blockers: string[]
  method: string
  provenance: string
}

interface InputCompletenessResult {
  cad_file: string
  material: string
  quantity: string
  stock: string
  fixture: string
  commercial_rates: string
  can_proceed: boolean
  missing_critical: string[]
  missing_optional: string[]
}

interface EngineeringQuestion {
  question_id: string
  stage: string
  priority: string
  field: string
  question_text: string
  impact: string
  answered: boolean
}

interface ProcessStrategyResult {
  recommended: string
  alternatives: string[]
  rationale: string
  confidence: string
  limitations: string[]
}

interface MachineCandidate {
  machine_id: string
  manufacturer: string
  model: string
  axis_count: number
  rank: number
  selection_reason: string
  confidence: string
}

interface AutonomousMachineSelectionResult {
  selected: MachineCandidate | null
  alternatives: MachineCandidate[]
  rejected: MachineCandidate[]
  selection_status: string
  selection_reason: string
  confidence: string
}

interface CycleTimeResult {
  cutting_time_s: number | null
  total_estimated_time_s: number | null
  status: string
}

interface CostAnalysisResult {
  total_cost: number | null
  currency: string
  status: string
  missing_rates: string[]
}

interface EngineeringConfidence {
  geometry_confidence: string
  feature_confidence: string
  machine_selection_confidence: string
  tool_selection_confidence: string
  parameter_confidence: string
  cam_confidence: string
  nc_confidence: string
  overall_confidence: string
  confidence_note: string
}

interface EngineeringAlternative {
  alternative_id: string
  category: string
  description: string
  rationale: string
  trade_off: string
}

interface AutonomousWorkflowResult {
  request_id: string
  overall_status: string
  total_duration_ms: number
  stages: AutonomousStageResult[]
  input_completeness: InputCompletenessResult | null
  engineering_questions: EngineeringQuestion[]
  process_strategy: ProcessStrategyResult | null
  machine_selection: AutonomousMachineSelectionResult | null
  cycle_time: CycleTimeResult | null
  cost_analysis: CostAnalysisResult | null
  confidence: EngineeringConfidence | null
  alternatives: EngineeringAlternative[]
  full_analysis_request_id: string | null
  full_analysis_overall_status: string
  // Safety invariants — always false
  autonomous_workflow_can_approve_production: false
  nc_program_can_dispatch_cnc: false
  real_machine_write_enabled: false
  production_ready: false
}

// ============================================================================
// Helpers
// ============================================================================

const STATUS_COLOR: Record<string, string> = {
  PASS: '#16a34a',
  PARTIAL: '#d97706',
  BLOCKED: '#dc2626',
  FAILED: '#dc2626',
  NOT_PERFORMED: '#6b7280',
  NOT_VERIFIABLE: '#6b7280',
  NOT_STARTED: '#6b7280',
  RUNNING: '#2563eb',
  STALE: '#d97706',
}

const CONF_COLOR: Record<string, string> = {
  HIGH: '#16a34a',
  MEDIUM: '#d97706',
  LOW: '#dc2626',
}

function statusChip(status: string) {
  const color = STATUS_COLOR[status] ?? '#6b7280'
  return (
    <span style={{
      background: color, color: '#fff', borderRadius: 4, padding: '1px 7px',
      fontSize: 11, fontWeight: 700, letterSpacing: 0.5,
    }}>
      {status}
    </span>
  )
}

function confChip(conf: string) {
  const color = CONF_COLOR[conf] ?? '#6b7280'
  return (
    <span style={{
      background: color, color: '#fff', borderRadius: 4, padding: '1px 6px',
      fontSize: 11, fontWeight: 700,
    }}>
      {conf}
    </span>
  )
}

function sec(s: number | null): string {
  if (s === null || s === undefined) return 'N/A'
  if (s >= 60) return `${(s / 60).toFixed(1)} min`
  return `${s.toFixed(1)} s`
}

function ms(d: number): string {
  if (d >= 1000) return `${(d / 1000).toFixed(2)} s`
  return `${d.toFixed(0)} ms`
}

// ============================================================================
// Main Component
// ============================================================================

export default function AutonomousEngineeringPage() {
  const [fileRef, setFileRef] = useState('')
  const [materialId, setMaterialId] = useState('')
  const [machineId, setMachineId] = useState('')
  const [quantity, setQuantity] = useState('')
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<AutonomousWorkflowResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [expandedStage, setExpandedStage] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState('overview')

  const BASE = import.meta.env.VITE_API_BASE ?? ''

  async function runWorkflow() {
    if (!fileRef.trim()) { setError('File reference is required.'); return }
    setRunning(true)
    setError(null)
    setResult(null)
    try {
      const body: Record<string, unknown> = { file_ref: fileRef.trim() }
      if (materialId.trim()) body.material_id = materialId.trim()
      if (machineId.trim()) body.machine_id = machineId.trim()
      if (quantity.trim()) body.quantity = parseInt(quantity.trim(), 10)

      const resp = await fetch(`${BASE}/api/autonomous/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!resp.ok) {
        const txt = await resp.text()
        throw new Error(`HTTP ${resp.status}: ${txt}`)
      }
      const data = await resp.json()
      // API returns [result, headers] tuple
      const r = Array.isArray(data) ? data[0] : data
      setResult(r as AutonomousWorkflowResult)
    } catch (e) {
      setError(String(e))
    } finally {
      setRunning(false)
    }
  }

  const TABS = [
    'overview', 'stages', 'strategy', 'machine', 'parameters',
    'digital_twin', 'nc', 'cost', 'confidence', 'questions',
  ]

  return (
    <div style={{ padding: 24, fontFamily: 'monospace', maxWidth: 1100, margin: '0 auto' }}>
      {/* Header */}
      <div style={{ marginBottom: 20 }}>
        <h2 style={{ margin: 0, fontSize: 20, color: '#1e3a5f' }}>
          Autonomous Manufacturing Engineering
        </h2>
        <div style={{
          marginTop: 8, background: '#fef3c7', border: '1px solid #d97706',
          borderRadius: 6, padding: '8px 14px', fontSize: 12, color: '#92400e',
        }}>
          ⚠ ENGINEERING PREVIEW — PRODUCTION_READY=NO · NC_PROGRAM_CAN_DISPATCH_CNC=NO ·
          AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO · REAL_MACHINE_WRITE_ENABLED=NO
        </div>
      </div>

      {/* Input Panel */}
      <div style={{
        background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 8, padding: 20,
        marginBottom: 20,
      }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 12, marginBottom: 14 }}>
          <div>
            <label style={{ display: 'block', fontSize: 11, marginBottom: 4, color: '#475569' }}>
              File Reference *
            </label>
            <input
              value={fileRef} onChange={e => setFileRef(e.target.value)}
              placeholder="e.g. bracket_v3.step"
              style={{ width: '100%', padding: '6px 8px', borderRadius: 4, border: '1px solid #cbd5e1', fontFamily: 'monospace' }}
            />
          </div>
          <div>
            <label style={{ display: 'block', fontSize: 11, marginBottom: 4, color: '#475569' }}>
              Material ID (optional)
            </label>
            <input
              value={materialId} onChange={e => setMaterialId(e.target.value)}
              placeholder="e.g. 42crmo4"
              style={{ width: '100%', padding: '6px 8px', borderRadius: 4, border: '1px solid #cbd5e1', fontFamily: 'monospace' }}
            />
          </div>
          <div>
            <label style={{ display: 'block', fontSize: 11, marginBottom: 4, color: '#475569' }}>
              Machine ID (optional)
            </label>
            <input
              value={machineId} onChange={e => setMachineId(e.target.value)}
              placeholder="e.g. ml-haas-vf-2ss"
              style={{ width: '100%', padding: '6px 8px', borderRadius: 4, border: '1px solid #cbd5e1', fontFamily: 'monospace' }}
            />
          </div>
          <div>
            <label style={{ display: 'block', fontSize: 11, marginBottom: 4, color: '#475569' }}>
              Quantity (optional)
            </label>
            <input
              value={quantity} onChange={e => setQuantity(e.target.value)}
              placeholder="e.g. 50"
              type="number" min={1}
              style={{ width: '100%', padding: '6px 8px', borderRadius: 4, border: '1px solid #cbd5e1', fontFamily: 'monospace' }}
            />
          </div>
        </div>
        <button
          onClick={runWorkflow} disabled={running}
          style={{
            background: running ? '#94a3b8' : '#1e3a5f', color: '#fff',
            border: 'none', borderRadius: 6, padding: '10px 28px',
            fontSize: 14, fontWeight: 700, cursor: running ? 'default' : 'pointer',
          }}
        >
          {running ? '⏳ Running Analysis...' : '▶ FULL AUTOMATIC ENGINEERING ANALYSIS'}
        </button>
        {error && (
          <div style={{ marginTop: 10, color: '#dc2626', fontSize: 12 }}>Error: {error}</div>
        )}
      </div>

      {/* Results */}
      {result && (
        <div>
          {/* Summary Bar */}
          <div style={{
            display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap',
            background: '#f1f5f9', border: '1px solid #e2e8f0', borderRadius: 8,
            padding: '12px 16px', marginBottom: 16,
          }}>
            <span style={{ fontWeight: 700, color: '#1e3a5f' }}>{result.request_id}</span>
            {statusChip(result.overall_status)}
            <span style={{ fontSize: 12, color: '#475569' }}>
              {ms(result.total_duration_ms)}
            </span>
            <span style={{ fontSize: 11, color: '#6b7280' }}>
              FA: {result.full_analysis_overall_status || 'N/A'}
            </span>
            <span style={{ fontSize: 11, color: '#6b7280', marginLeft: 'auto' }}>
              {result.stages.length} stages
            </span>
          </div>

          {/* Tab Nav */}
          <div style={{ display: 'flex', gap: 4, marginBottom: 16, flexWrap: 'wrap' }}>
            {TABS.map(tab => (
              <button key={tab} onClick={() => setActiveTab(tab)}
                style={{
                  padding: '5px 12px', borderRadius: 4, border: '1px solid',
                  borderColor: activeTab === tab ? '#1e3a5f' : '#e2e8f0',
                  background: activeTab === tab ? '#1e3a5f' : '#fff',
                  color: activeTab === tab ? '#fff' : '#374151',
                  fontSize: 12, fontWeight: activeTab === tab ? 700 : 400,
                  cursor: 'pointer',
                }}
              >
                {tab.replace('_', ' ').toUpperCase()}
              </button>
            ))}
          </div>

          {/* Tab Content */}
          {activeTab === 'overview' && <OverviewTab result={result} />}
          {activeTab === 'stages' && (
            <StagesTab
              stages={result.stages}
              expanded={expandedStage}
              setExpanded={setExpandedStage}
            />
          )}
          {activeTab === 'strategy' && <StrategyTab strategy={result.process_strategy} alternatives={result.alternatives} />}
          {activeTab === 'machine' && <MachineTab machine={result.machine_selection} />}
          {activeTab === 'parameters' && <ParametersTab result={result} />}
          {activeTab === 'digital_twin' && <DigitalTwinTab result={result} />}
          {activeTab === 'nc' && <NcTab result={result} />}
          {activeTab === 'cost' && <CostTab cycleTime={result.cycle_time} cost={result.cost_analysis} />}
          {activeTab === 'confidence' && <ConfidenceTab confidence={result.confidence} />}
          {activeTab === 'questions' && <QuestionsTab questions={result.engineering_questions} completeness={result.input_completeness} />}
        </div>
      )}
    </div>
  )
}

// ============================================================================
// Tab Components
// ============================================================================

function OverviewTab({ result }: { result: AutonomousWorkflowResult }) {
  const ic = result.input_completeness
  const ms_sel = result.machine_selection
  const strategy = result.process_strategy

  const rows = [
    ['Request ID', result.request_id],
    ['File', result.request?.file_ref ?? '—'],
    ['Material', result.request?.material_id ?? 'NOT_PROVIDED'],
    ['Overall Status', result.overall_status],
    ['FA Status', result.full_analysis_overall_status || 'NOT_PERFORMED'],
    ['Process Strategy', strategy?.recommended ?? 'NOT_PERFORMED'],
    ['Strategy Confidence', strategy?.confidence ?? '—'],
    ['Machine', ms_sel?.selected?.machine_id ?? (ms_sel?.selection_status ?? 'NOT_PERFORMED')],
    ['Input Can Proceed', ic?.can_proceed ? 'YES' : 'NO'],
    ['Missing Critical', ic?.missing_critical.join(', ') || 'NONE'],
    ['Missing Optional', ic?.missing_optional.join(', ') || 'NONE'],
    ['Questions', String(result.engineering_questions.length)],
    ['Duration', `${result.total_duration_ms.toFixed(0)} ms`],
    ['PRODUCTION_READY', 'NO'],
    ['CAN_APPROVE_PRODUCTION', 'NO'],
    ['CAN_DISPATCH_CNC', 'NO'],
  ]

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
      {rows.map(([k, v]) => (
        <div key={k} style={{
          display: 'flex', justifyContent: 'space-between',
          background: '#f8fafc', borderRadius: 4, padding: '5px 10px',
          border: '1px solid #e2e8f0', fontSize: 12,
        }}>
          <span style={{ color: '#475569' }}>{k}</span>
          <span style={{ fontWeight: 600, color: '#1e293b' }}>{String(v)}</span>
        </div>
      ))}
    </div>
  )
}

function StagesTab({
  stages, expanded, setExpanded,
}: {
  stages: AutonomousStageResult[]
  expanded: string | null
  setExpanded: (s: string | null) => void
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      {stages.map(sr => (
        <div key={sr.stage} style={{
          border: '1px solid #e2e8f0', borderRadius: 6, overflow: 'hidden',
        }}>
          <button
            onClick={() => setExpanded(expanded === sr.stage ? null : sr.stage)}
            style={{
              width: '100%', background: '#f8fafc', border: 'none',
              display: 'flex', alignItems: 'center', gap: 10,
              padding: '8px 12px', cursor: 'pointer',
            }}
          >
            {statusChip(sr.status)}
            <span style={{ fontWeight: 600, fontSize: 12 }}>{sr.stage}</span>
            <span style={{ fontSize: 11, color: '#6b7280', marginLeft: 'auto' }}>
              {ms(sr.duration_ms)}
            </span>
            <span style={{ fontSize: 11, color: '#94a3b8' }}>
              {expanded === sr.stage ? '▲' : '▼'}
            </span>
          </button>
          {expanded === sr.stage && (
            <div style={{ padding: 12, fontSize: 11, background: '#fff' }}>
              {sr.method && <div><b>Method:</b> {sr.method}</div>}
              {sr.provenance && <div><b>Provenance:</b> {sr.provenance}</div>}
              {sr.warnings.length > 0 && (
                <div style={{ color: '#d97706', marginTop: 4 }}>
                  <b>Warnings:</b> {sr.warnings.join(' · ')}
                </div>
              )}
              {sr.blockers.length > 0 && (
                <div style={{ color: '#dc2626', marginTop: 4 }}>
                  <b>Blockers:</b> {sr.blockers.join(' · ')}
                </div>
              )}
              {sr.missing_inputs.length > 0 && (
                <div style={{ color: '#6b7280', marginTop: 4 }}>
                  <b>Missing:</b> {sr.missing_inputs.join(' · ')}
                </div>
              )}
              {Object.keys(sr.outputs).length > 0 && (
                <div style={{ marginTop: 6 }}>
                  <b>Outputs:</b>
                  <pre style={{
                    marginTop: 4, background: '#f1f5f9', borderRadius: 4,
                    padding: '6px 10px', fontSize: 10, overflowX: 'auto',
                  }}>
                    {JSON.stringify(sr.outputs, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

function StrategyTab({
  strategy, alternatives,
}: {
  strategy: ProcessStrategyResult | null
  alternatives: EngineeringAlternative[]
}) {
  if (!strategy) return <div style={{ color: '#6b7280', fontSize: 12 }}>No strategy result.</div>
  return (
    <div>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
        <tbody>
          {[
            ['Recommended', strategy.recommended],
            ['Confidence', strategy.confidence],
            ['Rationale', strategy.rationale],
            ['Alternatives', strategy.alternatives.join(', ') || 'NONE'],
            ['Limitations', strategy.limitations.join(', ') || 'NONE'],
          ].map(([k, v]) => (
            <tr key={k} style={{ borderBottom: '1px solid #f1f5f9' }}>
              <td style={{ padding: '5px 8px', color: '#475569', width: 160 }}>{k}</td>
              <td style={{ padding: '5px 8px', fontWeight: 600 }}>{v}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {alternatives.length > 0 && (
        <div style={{ marginTop: 16 }}>
          <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>Engineering Alternatives</div>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
            <thead>
              <tr style={{ background: '#f1f5f9' }}>
                {['ID', 'Category', 'Description', 'Trade-off'].map(h => (
                  <th key={h} style={{ padding: '5px 8px', textAlign: 'left', fontWeight: 600 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {alternatives.map(a => (
                <tr key={a.alternative_id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                  <td style={{ padding: '4px 8px' }}>{a.alternative_id}</td>
                  <td style={{ padding: '4px 8px' }}>{a.category}</td>
                  <td style={{ padding: '4px 8px' }}>{a.description}</td>
                  <td style={{ padding: '4px 8px', color: '#6b7280' }}>{a.trade_off}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function MachineTab({ machine }: { machine: AutonomousMachineSelectionResult | null }) {
  if (!machine) return <div style={{ color: '#6b7280', fontSize: 12 }}>No machine selection result.</div>
  const sel = machine.selected
  return (
    <div>
      <div style={{ marginBottom: 12, fontSize: 12 }}>
        <b>Status:</b> {machine.selection_status} · <b>Confidence:</b> {machine.confidence}
      </div>
      {sel && (
        <div style={{ background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 6, padding: 12, marginBottom: 12 }}>
          <div style={{ fontWeight: 700, fontSize: 13 }}>Selected: {sel.machine_id}</div>
          <div style={{ fontSize: 12, color: '#475569' }}>
            {sel.manufacturer} {sel.model} · {sel.axis_count}-axis · {sel.confidence} confidence
          </div>
          <div style={{ fontSize: 11, color: '#6b7280', marginTop: 4 }}>{sel.selection_reason}</div>
        </div>
      )}
      {machine.alternatives.length > 0 && (
        <div style={{ marginBottom: 12 }}>
          <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 6 }}>Alternatives</div>
          {machine.alternatives.map(a => (
            <div key={a.machine_id} style={{
              fontSize: 11, background: '#f8fafc', border: '1px solid #e2e8f0',
              borderRadius: 4, padding: '5px 10px', marginBottom: 4,
            }}>
              #{a.rank} {a.machine_id} — {a.manufacturer} {a.model} ({a.axis_count}-axis)
            </div>
          ))}
        </div>
      )}
      {machine.rejected.length > 0 && (
        <div>
          <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 6, color: '#6b7280' }}>
            Rejected ({machine.rejected.length})
          </div>
          {machine.rejected.slice(0, 5).map(r => (
            <div key={r.machine_id} style={{
              fontSize: 11, color: '#6b7280', background: '#fafafa',
              borderRadius: 4, padding: '3px 8px', marginBottom: 2,
            }}>
              {r.machine_id} — {r.rejection_reason}
            </div>
          ))}
          {machine.rejected.length > 5 && (
            <div style={{ fontSize: 11, color: '#94a3b8' }}>
              ...and {machine.rejected.length - 5} more
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function ParametersTab({ result }: { result: AutonomousWorkflowResult }) {
  const params = result.cutting_parameters ?? []
  if (!params.length) {
    return (
      <div style={{ color: '#6b7280', fontSize: 12 }}>
        No cutting parameters available. Provide material_id to enable parameter recommendations.
      </div>
    )
  }
  return (
    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
      <thead>
        <tr style={{ background: '#f1f5f9' }}>
          {['Operation', 'Tool', 'Vc m/min', 'RPM', 'RPM Final', 'Feed mm/min', 'Clamped', 'Source'].map(h => (
            <th key={h} style={{ padding: '5px 8px', textAlign: 'left', fontWeight: 600 }}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {params.map((p, i) => (
          <tr key={i} style={{ borderBottom: '1px solid #f1f5f9' }}>
            <td style={{ padding: '4px 8px' }}>{p.operation || '—'}</td>
            <td style={{ padding: '4px 8px' }}>{p.tool_id || '—'}</td>
            <td style={{ padding: '4px 8px' }}>{p.vc_m_min?.toFixed(0) ?? 'N/A'}</td>
            <td style={{ padding: '4px 8px' }}>{p.rpm_raw?.toFixed(0) ?? 'N/A'}</td>
            <td style={{ padding: '4px 8px', color: p.rpm_clamped ? '#dc2626' : undefined }}>
              {p.rpm_final?.toFixed(0) ?? 'N/A'}{p.rpm_clamped ? ' ⚠' : ''}
            </td>
            <td style={{ padding: '4px 8px', color: p.feed_clamped ? '#dc2626' : undefined }}>
              {p.feed_mm_min?.toFixed(0) ?? 'N/A'}{p.feed_clamped ? ' ⚠' : ''}
            </td>
            <td style={{ padding: '4px 8px' }}>{p.rpm_clamped || p.feed_clamped ? 'YES' : 'NO'}</td>
            <td style={{ padding: '4px 8px', color: '#6b7280' }}>{p.source}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function DigitalTwinTab({ result }: { result: AutonomousWorkflowResult }) {
  const dtStage = result.stages.find(s => s.stage === 'S15_DIGITAL_TWIN')
  const rows = [
    ['Digital Twin Stage', dtStage?.status ?? 'NOT_PERFORMED'],
    ['FA Overall', result.full_analysis_overall_status || 'NOT_PERFORMED'],
    ['Provenance', dtStage?.provenance ?? '—'],
  ]
  return (
    <div>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
        <tbody>
          {rows.map(([k, v]) => (
            <tr key={k} style={{ borderBottom: '1px solid #f1f5f9' }}>
              <td style={{ padding: '5px 8px', color: '#475569', width: 200 }}>{k}</td>
              <td style={{ padding: '5px 8px', fontWeight: 600 }}>{v}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div style={{
        marginTop: 12, background: '#fef3c7', border: '1px solid #d97706',
        borderRadius: 4, padding: '8px 12px', fontSize: 11, color: '#92400e',
      }}>
        MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO · FULL_5AXIS_PRODUCTION_VERIFICATION=NO
      </div>
    </div>
  )
}

function NcTab({ result }: { result: AutonomousWorkflowResult }) {
  const ncStage = result.stages.find(s => s.stage === 'S17_NC_VERIFICATION')
  const ncGenStage = result.stages.find(s => s.stage === 'S16_NC_GENERATION')
  return (
    <div>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
        <tbody>
          {[
            ['NC Generation', ncGenStage?.status ?? 'NOT_PERFORMED'],
            ['NC Verification', ncStage?.status ?? 'NOT_PERFORMED'],
            ['FA NC Overall', result.full_analysis_overall_status || 'N/A'],
          ].map(([k, v]) => (
            <tr key={k} style={{ borderBottom: '1px solid #f1f5f9' }}>
              <td style={{ padding: '5px 8px', color: '#475569', width: 200 }}>{k}</td>
              <td style={{ padding: '5px 8px', fontWeight: 600 }}>{v}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div style={{
        marginTop: 12, background: '#fef3c7', border: '1px solid #d97706',
        borderRadius: 4, padding: '8px 12px', fontSize: 11, color: '#92400e',
      }}>
        NC_PROGRAM_CAN_DISPATCH_CNC=NO · POST_PROCESSOR_CERTIFICATION=ENGINEERING_PREVIEW
      </div>
    </div>
  )
}

function CostTab({ cycleTime, cost }: {
  cycleTime: CycleTimeResult | null
  cost: CostAnalysisResult | null
}) {
  return (
    <div>
      <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>Cycle Time</div>
      {cycleTime ? (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12, marginBottom: 16 }}>
          <tbody>
            {[
              ['Status', cycleTime.status],
              ['Cutting Time', sec(cycleTime.cutting_time_s)],
              ['Total Estimated', sec(cycleTime.total_estimated_time_s)],
            ].map(([k, v]) => (
              <tr key={k} style={{ borderBottom: '1px solid #f1f5f9' }}>
                <td style={{ padding: '5px 8px', color: '#475569', width: 200 }}>{k}</td>
                <td style={{ padding: '5px 8px', fontWeight: 600 }}>{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : <div style={{ color: '#6b7280', fontSize: 12, marginBottom: 16 }}>NOT_PERFORMED</div>}

      <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>Cost Analysis</div>
      {cost ? (
        cost.status === 'NOT_PERFORMED' ? (
          <div style={{ color: '#6b7280', fontSize: 12 }}>
            NOT_PERFORMED — {cost.missing_rates.join(', ') || 'commercial_rates_not_provided'}
          </div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
            <tbody>
              {[
                ['Status', cost.status],
                ['Total Cost', cost.total_cost !== null ? String(cost.total_cost) : 'N/A'],
                ['Currency', cost.currency],
              ].map(([k, v]) => (
                <tr key={k} style={{ borderBottom: '1px solid #f1f5f9' }}>
                  <td style={{ padding: '5px 8px', color: '#475569', width: 200 }}>{k}</td>
                  <td style={{ padding: '5px 8px', fontWeight: 600 }}>{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )
      ) : <div style={{ color: '#6b7280', fontSize: 12 }}>NOT_PERFORMED</div>}
    </div>
  )
}

function ConfidenceTab({ confidence }: { confidence: EngineeringConfidence | null }) {
  if (!confidence) return <div style={{ color: '#6b7280', fontSize: 12 }}>No confidence data.</div>
  const dims = [
    ['Geometry', confidence.geometry_confidence],
    ['Feature', confidence.feature_confidence],
    ['Machine Selection', confidence.machine_selection_confidence],
    ['Tool Selection', confidence.tool_selection_confidence],
    ['Parameters', confidence.parameter_confidence],
    ['CAM', confidence.cam_confidence],
    ['NC', confidence.nc_confidence],
    ['Cost', confidence.cost_confidence ?? 'LOW'],
    ['Overall', confidence.overall_confidence],
  ]
  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, marginBottom: 12 }}>
        {dims.map(([k, v]) => (
          <div key={k} style={{
            background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 6,
            padding: '8px 12px', display: 'flex', justifyContent: 'space-between',
            alignItems: 'center',
          }}>
            <span style={{ fontSize: 12, color: '#475569' }}>{k}</span>
            {confChip(v)}
          </div>
        ))}
      </div>
      <div style={{
        fontSize: 11, color: '#6b7280', background: '#f8fafc',
        borderRadius: 4, padding: '6px 10px', border: '1px solid #e2e8f0',
      }}>
        ℹ {confidence.confidence_note}
      </div>
    </div>
  )
}

function QuestionsTab({
  questions, completeness,
}: {
  questions: EngineeringQuestion[]
  completeness: InputCompletenessResult | null
}) {
  return (
    <div>
      {completeness && (
        <div style={{ marginBottom: 16 }}>
          <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>Input Completeness</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 6 }}>
            {Object.entries(completeness)
              .filter(([k]) => !['can_proceed', 'missing_critical', 'missing_optional'].includes(k))
              .map(([k, v]) => (
                <div key={k} style={{
                  background: v === 'PROVIDED' ? '#f0fdf4' : '#fff7ed',
                  border: `1px solid ${v === 'PROVIDED' ? '#bbf7d0' : '#fed7aa'}`,
                  borderRadius: 4, padding: '5px 8px', fontSize: 11,
                }}>
                  <div style={{ fontWeight: 600 }}>{k.replace(/_/g, ' ')}</div>
                  <div style={{ color: '#475569' }}>{String(v)}</div>
                </div>
              ))}
          </div>
        </div>
      )}
      <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>
        Engineering Questions ({questions.length})
      </div>
      {questions.length === 0 ? (
        <div style={{ color: '#16a34a', fontSize: 12 }}>No outstanding questions.</div>
      ) : (
        questions.map(q => (
          <div key={q.question_id} style={{
            background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 6,
            padding: '10px 14px', marginBottom: 8,
          }}>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 4 }}>
              <span style={{
                background: q.priority === 'CRITICAL' ? '#dc2626'
                  : q.priority === 'HIGH' ? '#d97706'
                  : q.priority === 'MEDIUM' ? '#2563eb' : '#6b7280',
                color: '#fff', borderRadius: 3, padding: '1px 6px', fontSize: 10, fontWeight: 700,
              }}>
                {q.priority}
              </span>
              <span style={{ fontSize: 11, color: '#6b7280' }}>{q.question_id} · {q.field}</span>
            </div>
            <div style={{ fontSize: 12, fontWeight: 500, marginBottom: 4 }}>{q.question_text}</div>
            <div style={{ fontSize: 11, color: '#6b7280' }}>Impact: {q.impact}</div>
          </div>
        ))
      )}
    </div>
  )
}
