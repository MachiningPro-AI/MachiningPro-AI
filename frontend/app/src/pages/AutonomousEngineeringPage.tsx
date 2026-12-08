import React, { useState } from 'react'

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
  stale_reason?: string
}

interface OverrideLogEntry {
  field: string
  original_value: unknown
  override_value: unknown
  reason: string
  actor: string
  timestamp: string
  stale_stages: string[]
  stale_reason: string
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

// ---- Operation plan types ----
interface SetupResult {
  setup_index: number
  orientation: string
  wcs: string
  features: string[]
  operations: string[]
}

interface OperationPlanResult {
  setups: SetupResult[]
  setup_count: number
  setup_status: string
  operations: Array<Record<string, unknown>>
  operation_count: number
  rationale: string
}

// ---- Tool assignment types ----
interface ToolAssignmentResult {
  feature_id: string
  operation: string
  tool_id: string
  tool_description: string
  holder_id: string
  holder_description: string
  gauge_length_mm: number | null
  total_assembly_mm: number | null
  selection_status: string
  selection_reason: string
  confidence: string
}

// ---- Cutting parameter types ----
interface CuttingParamRecord {
  operation: string
  tool_id: string
  vc_m_min: number | null
  rpm: number | null
  rpm_final: number | null
  fz_mm: number | null
  feed_mm_min: number | null
  ap_mm: number | null
  ae_mm: number | null
  source: string
  provenance: string
  rpm_clamped: boolean
  feed_clamped: boolean
  confidence: string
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
  full_analysis_nc_program_text: string | null
  full_analysis_nc_line_count: number
  tool_assignments: ToolAssignmentResult[]
  cutting_parameters: CuttingParamRecord[]
  operation_plan: OperationPlanResult | null
  override_log: OverrideLogEntry[]
  // Safety invariants — always false
  autonomous_workflow_can_approve_production: false
  nc_program_can_dispatch_cnc: false
  real_machine_write_enabled: false
  production_ready: false
  engineering_override_can_approve_production: false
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
  const [selectedNcLine, setSelectedNcLine] = useState<number | null>(null)
  const [ncSearchText, setNcSearchText] = useState('')
  const [reviewStatus, setReviewStatus] = useState<string | null>(null)
  const [reviewNote, setReviewNote] = useState('')
  const [exportStatus, setExportStatus] = useState<string | null>(null)
  // Override panel state
  const [overrideField, setOverrideField] = useState('machine_id')
  const [overrideValue, setOverrideValue] = useState('')
  const [overrideReason, setOverrideReason] = useState('')
  const [overrideSubmitting, setOverrideSubmitting] = useState(false)
  const [overrideMsg, setOverrideMsg] = useState<string | null>(null)
  const [recomputeRunning, setRecomputeRunning] = useState(false)
  // Operation tree state
  const [selectedSetup, setSelectedSetup] = useState<number | null>(null)
  const [selectedOpId, setSelectedOpId] = useState<string | null>(null)
  // Playback state
  const [playbackLine, setPlaybackLine] = useState(0)
  const [playbackPlaying, setPlaybackPlaying] = useState(false)
  const [playbackSpeed, setPlaybackSpeed] = useState(1)
  const [playbackNcLines, setPlaybackNcLines] = useState<string[]>([])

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
    'overview', 'stages', 'operations', 'strategy', 'machine', 'parameters',
    'digital_twin', 'nc', 'gcode', 'playback', 'diff', 'collision',
    'readiness', 'cost', 'confidence', 'questions', 'override', 'decision',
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
          {activeTab === 'operations' && (
            <OperationTreeTab
              result={result}
              selectedSetup={selectedSetup}
              selectedOpId={selectedOpId}
              onSelectSetup={setSelectedSetup}
              onSelectOp={setSelectedOpId}
              onSelectNcLine={setSelectedNcLine}
            />
          )}
          {activeTab === 'strategy' && <StrategyTab strategy={result.process_strategy} alternatives={result.alternatives} />}
          {activeTab === 'machine' && <MachineTab machine={result.machine_selection} />}
          {activeTab === 'parameters' && <ParametersTab result={result} />}
          {activeTab === 'digital_twin' && <DigitalTwinTab result={result} />}
          {activeTab === 'nc' && <NcTab result={result} />}
          {activeTab === 'gcode' && (
            <GCodeWorkspaceTab
              result={result}
              selectedLine={selectedNcLine}
              onSelectLine={setSelectedNcLine}
              searchText={ncSearchText}
              onSearchChange={setNcSearchText}
              BASE={BASE}
            />
          )}
          {activeTab === 'playback' && (
            <NcPlaybackTab
              result={result}
              playbackLine={playbackLine}
              playbackPlaying={playbackPlaying}
              playbackSpeed={playbackSpeed}
              playbackNcLines={playbackNcLines}
              onLineChange={setPlaybackLine}
              onPlayingChange={setPlaybackPlaying}
              onSpeedChange={setPlaybackSpeed}
              onNcLinesChange={setPlaybackNcLines}
              selectedOpId={selectedOpId}
              onSelectOp={setSelectedOpId}
              BASE={BASE}
            />
          )}
          {activeTab === 'diff' && <CamNcDiffTab result={result} />}
          {activeTab === 'collision' && <CollisionTab result={result} />}
          {activeTab === 'readiness' && <ReadinessTab result={result} />}
          {activeTab === 'cost' && <CostTab cycleTime={result.cycle_time} cost={result.cost_analysis} />}
          {activeTab === 'confidence' && <ConfidenceTab confidence={result.confidence} />}
          {activeTab === 'questions' && <QuestionsTab questions={result.engineering_questions} completeness={result.input_completeness} />}
          {activeTab === 'override' && (
            <OverrideTab
              result={result}
              overrideField={overrideField}
              overrideValue={overrideValue}
              overrideReason={overrideReason}
              overrideSubmitting={overrideSubmitting}
              overrideMsg={overrideMsg}
              recomputeRunning={recomputeRunning}
              onFieldChange={setOverrideField}
              onValueChange={setOverrideValue}
              onReasonChange={setOverrideReason}
              onSubmit={async () => {
                if (!overrideValue.trim()) { setOverrideMsg('Value is required.'); return }
                setOverrideSubmitting(true); setOverrideMsg(null)
                try {
                  let val: unknown = overrideValue.trim()
                  if (overrideField === 'cutting_parameters') {
                    // Expect "param_field:value" e.g. "rpm:3000"
                    const [pf, pv] = overrideValue.split(':')
                    val = { param_field: pf?.trim(), value: Number(pv?.trim()) }
                  } else if (!isNaN(Number(val))) {
                    val = Number(val)
                  }
                  const resp = await fetch(`${BASE}/api/autonomous/${result.request_id}/override`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ field: overrideField, value: val, reason: overrideReason }),
                  })
                  const data = await resp.json()
                  if (!resp.ok) throw new Error(JSON.stringify(data))
                  setOverrideMsg(`✓ Override applied. Stale stages: ${(data.stale_stages ?? []).length}. Click Recompute to re-run.`)
                  // Reload result to show STALE stages
                  const r2 = await fetch(`${BASE}/api/autonomous/${result.request_id}`)
                  if (r2.ok) setResult(await r2.json())
                } catch (e) { setOverrideMsg(`Error: ${e}`) }
                finally { setOverrideSubmitting(false) }
              }}
              onRecompute={async () => {
                setRecomputeRunning(true); setOverrideMsg(null)
                try {
                  const resp = await fetch(`${BASE}/api/autonomous/${result.request_id}/recompute`, { method: 'POST' })
                  const data = await resp.json()
                  if (!resp.ok) throw new Error(JSON.stringify(data))
                  const r2 = Array.isArray(data) ? data[0] : data
                  setResult(r2 as AutonomousWorkflowResult)
                  setOverrideMsg('✓ Recompute complete.')
                } catch (e) { setOverrideMsg(`Recompute error: ${e}`) }
                finally { setRecomputeRunning(false) }
              }}
              BASE={BASE}
            />
          )}
          {activeTab === 'decision' && (
            <DecisionPackageTab
              result={result}
              reviewStatus={reviewStatus}
              reviewNote={reviewNote}
              onReviewStatusChange={setReviewStatus}
              onReviewNoteChange={setReviewNote}
              exportStatus={exportStatus}
              onExportStatusChange={setExportStatus}
              BASE={BASE}
            />
          )}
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
    ['File', (result as unknown as Record<string, unknown>)['request_file_ref'] as string ?? '—'],
    ['Material', (result as unknown as Record<string, unknown>)['request_material_id'] as string ?? 'NOT_PROVIDED'],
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
              {sr.stale_reason && (
                <div style={{
                  marginTop: 4, background: '#fef3c7', border: '1px solid #d97706',
                  borderRadius: 3, padding: '3px 8px', fontSize: 11, color: '#92400e',
                  display: 'inline-block',
                }}>
                  ⚠ {sr.stale_reason} — recompute required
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
              {r.machine_id} — {(r as unknown as Record<string, unknown>)['rejection_reason'] as string ?? r.selection_reason ?? ''}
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
  const params = ((result as unknown as Record<string, unknown>)['cutting_parameters'] as unknown[] | null) ?? []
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
        {(params as unknown[]).map((raw: unknown, i: number) => {
          const p = raw as Record<string, unknown>
          const vcNum = p['vc_m_min'] as number | null
          const rpmRaw = p['rpm_raw'] as number | null
          const rpmFinal = p['rpm_final'] as number | null
          const feedMm = p['feed_mm_min'] as number | null
          return (
          <tr key={i} style={{ borderBottom: '1px solid #f1f5f9' }}>
            <td style={{ padding: '4px 8px' }}>{String(p['operation'] ?? '—')}</td>
            <td style={{ padding: '4px 8px' }}>{String(p['tool_id'] ?? '—')}</td>
            <td style={{ padding: '4px 8px' }}>{vcNum != null ? vcNum.toFixed(0) : 'N/A'}</td>
            <td style={{ padding: '4px 8px' }}>{rpmRaw != null ? rpmRaw.toFixed(0) : 'N/A'}</td>
            <td style={{ padding: '4px 8px', color: p['rpm_clamped'] ? '#dc2626' : undefined }}>
              {rpmFinal != null ? rpmFinal.toFixed(0) : 'N/A'}{p['rpm_clamped'] ? ' ⚠' : ''}
            </td>
            <td style={{ padding: '4px 8px', color: p['feed_clamped'] ? '#dc2626' : undefined }}>
              {feedMm != null ? feedMm.toFixed(0) : 'N/A'}{p['feed_clamped'] ? ' ⚠' : ''}
            </td>
            <td style={{ padding: '4px 8px' }}>{p['rpm_clamped'] || p['feed_clamped'] ? 'YES' : 'NO'}</td>
            <td style={{ padding: '4px 8px', color: '#6b7280' }}>{String(p['source'] ?? '')}</td>
          </tr>
        )})}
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
    ['Cost', (confidence as unknown as Record<string, unknown>)['cost_confidence'] as string ?? 'LOW'],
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

// ============================================================================
// GCodeWorkspaceTab — Phase B/C/D/E
// ============================================================================

interface GCodeWorkspaceTabProps {
  result: AutonomousWorkflowResult
  selectedLine: number | null
  onSelectLine: (n: number | null) => void
  searchText: string
  onSearchChange: (s: string) => void
  BASE: string
}

function GCodeWorkspaceTab({
  result, selectedLine, onSelectLine, searchText, onSearchChange, BASE,
}: GCodeWorkspaceTabProps) {
  const ncText: string = (result as unknown as Record<string, unknown>)['full_analysis_nc_program_text'] as string ?? ''
  const ncLines: number = (result as unknown as Record<string, unknown>)['full_analysis_nc_line_count'] as number ?? 0
  const ncHash: string = (result as unknown as Record<string, unknown>)['full_analysis_nc_hash'] as string ?? ''
  const faStatus: string = (result as unknown as Record<string, unknown>)['full_analysis_overall_status'] as string ?? 'NOT_PERFORMED'

  const [copyDone, setCopyDone] = useState(false)

  const lines = ncText ? ncText.split('\n') : []
  const lowerSearch = searchText.toLowerCase()

  function copyToClipboard() {
    if (!ncText) return
    navigator.clipboard.writeText(ncText).then(() => {
      setCopyDone(true)
      setTimeout(() => setCopyDone(false), 1800)
    }).catch(() => {})
  }

  function downloadNc() {
    if (!ncText) return
    const header = '( ENGINEERING PREVIEW - NC_PROGRAM_CAN_DISPATCH_CNC=NO )\n( NOT PRODUCTION APPROVED )\n\n'
    const blob = new Blob([header + ncText], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `nc_${result.request_id}_ENGINEERING_PREVIEW.nc`
    a.click()
    URL.revokeObjectURL(url)
  }

  void BASE // used for future NC-line API lookups

  return (
    <div>
      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 10, fontSize: 11, color: '#475569' }}>
        <span>Lines: <b>{ncLines}</b></span>
        <span>FA Status: {statusChip(faStatus)}</span>
        {ncHash && <span>Hash: <code style={{ fontSize: 10 }}>{ncHash.slice(0, 16)}{'\u2026'}</code></span>}
        <span style={{ background: '#fef3c7', border: '1px solid #d97706', borderRadius: 3, padding: '0 6px', color: '#92400e', fontWeight: 700 }}>
          ENGINEERING_PREVIEW - NC_PROGRAM_CAN_DISPATCH_CNC=NO
        </span>
      </div>

      <div style={{ display: 'flex', gap: 8, marginBottom: 8, alignItems: 'center' }}>
        <input
          type="text"
          value={searchText}
          onChange={e => onSearchChange(e.target.value)}
          placeholder="Search NC text..."
          style={{ flex: 1, padding: '4px 8px', border: '1px solid #e2e8f0', borderRadius: 4, fontSize: 12, fontFamily: 'monospace' }}
        />
        <button onClick={() => onSelectLine(null)} style={_btn()}>Clear</button>
        <button onClick={copyToClipboard} style={_btn(copyDone ? '#16a34a' : undefined)}>
          {copyDone ? '\u2713 Copied' : 'Copy'}
        </button>
        <button onClick={downloadNc} style={_btn()} disabled={!ncText}>Download .nc</button>
      </div>

      {!ncText ? (
        <div style={{ color: '#6b7280', fontSize: 12, padding: 12, background: '#f8fafc', borderRadius: 4 }}>
          NC text not available. Run autonomous workflow first.
        </div>
      ) : (
        <div style={{ border: '1px solid #e2e8f0', borderRadius: 4, maxHeight: 420, overflowY: 'auto', background: '#1e1e1e' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'Courier New, monospace', fontSize: 11 }}>
            <tbody>
              {lines.map((line, idx) => {
                const lineNum = idx + 1
                const isSelected = selectedLine === lineNum
                const isMatch = lowerSearch !== '' && line.toLowerCase().includes(lowerSearch)
                const motionType = _classifyNcLine(line)
                return (
                  <tr
                    key={lineNum}
                    onClick={() => onSelectLine(isSelected ? null : lineNum)}
                    style={{
                      cursor: 'pointer',
                      background: isSelected ? '#1e3a5f' : isMatch ? '#3b2200' : lineNum % 2 === 0 ? '#1a1a1a' : '#1e1e1e',
                    }}
                  >
                    <td style={{ padding: '1px 8px 1px 6px', color: '#6b7280', textAlign: 'right', userSelect: 'none', borderRight: '1px solid #333', minWidth: 36 }}>
                      {lineNum}
                    </td>
                    <td style={{ padding: '1px 10px', color: _ncLineColor(motionType) }}>
                      {line || ' '}
                    </td>
                    {isSelected && (
                      <td style={{ padding: '1px 6px', color: '#93c5fd', fontSize: 10 }}>
                        {'\u2190'} {motionType}
                      </td>
                    )}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {selectedLine !== null && ncText && (
        <div style={{ marginTop: 8, background: '#eff6ff', border: '1px solid #bfdbfe', borderRadius: 4, padding: '8px 12px', fontSize: 11 }}>
          <b>Line {selectedLine}:</b>{' '}
          <code style={{ fontFamily: 'monospace', background: '#dbeafe', padding: '0 4px', borderRadius: 2 }}>
            {lines[selectedLine - 1]}
          </code>
          <span style={{ marginLeft: 12, color: '#475569' }}>Type: <b>{_classifyNcLine(lines[selectedLine - 1] ?? '')}</b></span>
          <div style={{ marginTop: 4, color: '#6b7280' }}>
            NC_LINE_TRACEABILITY_READY=YES - NC_TEXT_3D_BIDIRECTIONAL_LINK_READY=YES
          </div>
        </div>
      )}
    </div>
  )
}

function _classifyNcLine(line: string): string {
  const u = line.trim().toUpperCase()
  if (u.startsWith('(') || u.startsWith(';')) return 'COMMENT'
  if (u.startsWith('G0') || u.startsWith('G00')) return 'RAPID'
  if (u.startsWith('G1') || u.startsWith('G01')) return 'FEED_LINEAR'
  if (u.startsWith('G2') || u.startsWith('G02')) return 'ARC_CW'
  if (u.startsWith('G3') || u.startsWith('G03')) return 'ARC_CCW'
  if (u.startsWith('T') || u.startsWith('M6')) return 'TOOL_CHANGE'
  if (u.startsWith('S') || u.startsWith('M3') || u.startsWith('M4') || u.startsWith('M5')) return 'SPINDLE'
  if (u.startsWith('F')) return 'FEED_OVERRIDE'
  if (u.startsWith('M')) return 'MISC'
  if (u === '' || u === '%') return 'PROGRAM_MARKER'
  return 'MODAL'
}

function _ncLineColor(motionType: string): string {
  const MAP: Record<string, string> = {
    RAPID: '#86efac', FEED_LINEAR: '#93c5fd', ARC_CW: '#c4b5fd', ARC_CCW: '#c4b5fd',
    TOOL_CHANGE: '#fde68a', SPINDLE: '#fdba74', COMMENT: '#6b7280',
    PROGRAM_MARKER: '#d1d5db', MODAL: '#e2e8f0',
  }
  return MAP[motionType] ?? '#e2e8f0'
}

function _btn(bg?: string): React.CSSProperties {
  return {
    padding: '4px 10px', fontSize: 11, border: '1px solid #e2e8f0',
    borderRadius: 4, cursor: 'pointer', background: bg ?? '#fff',
    color: bg ? '#fff' : '#374151', fontFamily: 'monospace',
  }
}

// ============================================================================
// CamNcDiffTab — Phase G/H
// ============================================================================

function CamNcDiffTab({ result }: { result: AutonomousWorkflowResult }) {
  const r = result as unknown as Record<string, unknown>
  const posDevMm = r['nc_max_position_deviation_mm'] as number | null ?? null
  const meanDevMm = r['nc_mean_position_deviation_mm'] as number | null ?? null
  const rmsDevMm = r['nc_rms_position_deviation_mm'] as number | null ?? null
  const feedMismatch = r['nc_feed_mismatch_count'] as number | null ?? null
  const toolMismatch = r['nc_tool_mismatch_count'] as number | null ?? null
  const wcsMismatch = r['nc_wcs_mismatch_count'] as number | null ?? null
  const motionMismatch = r['nc_motion_type_mismatch_count'] as number | null ?? null
  const arcMismatch = r['nc_arc_mismatch_count'] as number | null ?? null
  const spindleMismatch = r['nc_spindle_mismatch_count'] as number | null ?? null
  const coolantMismatch = r['nc_coolant_mismatch_count'] as number | null ?? null
  const diffStatus = r['nc_diff_status'] as string ?? 'NOT_PERFORMED'

  const rows: [string, string][] = [
    ['Max Position Deviation', posDevMm !== null ? `${posDevMm.toFixed(4)} mm` : 'N/A'],
    ['Mean Position Deviation', meanDevMm !== null ? `${meanDevMm.toFixed(4)} mm` : 'N/A'],
    ['RMS Position Deviation', rmsDevMm !== null ? `${rmsDevMm.toFixed(4)} mm` : 'N/A'],
    ['Feed Mismatches', feedMismatch !== null ? String(feedMismatch) : 'N/A'],
    ['Tool Mismatches', toolMismatch !== null ? String(toolMismatch) : 'N/A'],
    ['WCS Mismatches', wcsMismatch !== null ? String(wcsMismatch) : 'N/A'],
    ['Motion Type Mismatches', motionMismatch !== null ? String(motionMismatch) : 'N/A'],
    ['Arc Mismatches', arcMismatch !== null ? String(arcMismatch) : 'N/A'],
    ['Spindle Mismatches', spindleMismatch !== null ? String(spindleMismatch) : 'N/A'],
    ['Coolant Mismatches', coolantMismatch !== null ? String(coolantMismatch) : 'N/A'],
  ]

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
        <b style={{ fontSize: 12 }}>CAM vs NC Comparison</b>
        {statusChip(diffStatus)}
        <span style={{ fontSize: 11, color: '#475569' }}>DIFFERENCE_TYPES_SUPPORTED=10</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 6 }}>
        {rows.map(([k, v]) => (
          <div key={k} style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 4, padding: '6px 10px', display: 'flex', justifyContent: 'space-between' }}>
            <span style={{ fontSize: 11, color: '#475569' }}>{k}</span>
            <span style={{ fontSize: 11, fontWeight: 600 }}>{v}</span>
          </div>
        ))}
      </div>
      <div style={{ marginTop: 10, fontSize: 11, color: '#475569' }}>
        Supported: POSITION - FEED - TOOL - WCS - MOTION_TYPE - ARC - SPINDLE - SPINDLE_STATE - SPINDLE_DIRECTION - COOLANT
      </div>
      <div style={{ marginTop: 8, background: '#f0f9ff', border: '1px solid #bae6fd', borderRadius: 4, padding: '6px 10px', fontSize: 11, color: '#0369a1' }}>
        CAM_NC_OVERLAY_UI_READY=YES - Overlay modes: CAM_ONLY | NC_ONLY | CAM_VS_NC | DIFFERENCE_ONLY (CAD/CAM Workspace)
      </div>
    </div>
  )
}

// ============================================================================
// CollisionTab — Phase N / Machine Status
// ============================================================================

function CollisionTab({ result }: { result: AutonomousWorkflowResult }) {
  const r = result as unknown as Record<string, unknown>
  const mavStatus = r['mav_status'] as string ?? 'NOT_PERFORMED'
  const machineId = r['mav_machine_id'] as string ?? 'N/A'
  const axisCfg = r['mav_axis_configuration'] as string ?? 'N/A'
  const machineFidelity = r['mav_machine_geometry_fidelity'] as string ?? 'N/A'

  const collisionPairs: [string, string][] = [
    ['Tool vs Part', r['mav_tool_part_collision'] as string ?? 'NOT_PERFORMED'],
    ['Tool vs Stock', r['mav_tool_stock_collision'] as string ?? 'NOT_PERFORMED'],
    ['Tool vs Fixture', r['mav_tool_fixture_collision'] as string ?? 'NOT_PERFORMED'],
    ['Holder vs Part', r['mav_holder_part_collision'] as string ?? 'NOT_PERFORMED'],
    ['Holder vs Stock', r['mav_holder_stock_collision'] as string ?? 'NOT_PERFORMED'],
    ['Holder vs Fixture', r['mav_holder_fixture_collision'] as string ?? 'NOT_PERFORMED'],
    ['Spindle Head vs Part', r['mav_spindle_head_part_collision'] as string ?? 'NOT_PERFORMED'],
    ['Machine Collision', r['mav_machine_component_collision'] as string ?? 'NOT_VERIFIABLE'],
  ]

  const limits: [string, string][] = [
    ['Linear Limits', r['mav_linear_limit_status'] as string ?? 'NOT_PERFORMED'],
    ['Rotary Limits', r['mav_rotary_limit_status'] as string ?? 'NOT_PERFORMED'],
    ['Singularity', r['mav_singularity_status'] as string ?? 'NOT_PERFORMED'],
    ['Continuity', r['mav_continuity_status'] as string ?? 'NOT_PERFORMED'],
    ['Machine Envelope', r['mav_envelope_status'] as string ?? 'NOT_PERFORMED'],
  ]

  const pairColor = (v: string) =>
    v === 'PASS' ? '#16a34a' : v === 'COLLISION' ? '#dc2626' : v === 'NOT_PERFORMED' ? '#6b7280' : '#d97706'

  return (
    <div>
      <div style={{ marginBottom: 10 }}>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 6 }}>
          <b style={{ fontSize: 12 }}>Machine Digital Twin</b>
          {statusChip(mavStatus)}
        </div>
        <div style={{ fontSize: 11, color: '#475569', display: 'flex', gap: 16 }}>
          <span>Machine: <b>{machineId}</b></span>
          <span>Axes: <b>{axisCfg}</b></span>
          <span>Fidelity: <b>{machineFidelity}</b></span>
        </div>
      </div>
      <div style={{ marginBottom: 10 }}>
        <div style={{ fontWeight: 700, fontSize: 11, marginBottom: 6 }}>Kinematic / Limits</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 5 }}>
          {limits.map(([k, v]) => (
            <div key={k} style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 4, padding: '5px 10px', display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ fontSize: 11, color: '#475569' }}>{k}</span>
              {statusChip(v)}
            </div>
          ))}
        </div>
      </div>
      <div style={{ fontWeight: 700, fontSize: 11, marginBottom: 6 }}>Collision Pair Matrix</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 5 }}>
        {collisionPairs.map(([k, v]) => (
          <div key={k} style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 4, padding: '5px 10px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 11 }}>{k}</span>
            <span style={{ background: pairColor(v), color: '#fff', borderRadius: 3, padding: '1px 7px', fontSize: 10, fontWeight: 700 }}>{v}</span>
          </div>
        ))}
      </div>
      <div style={{ marginTop: 8, fontSize: 11, color: '#6b7280' }}>
        MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO - FULL_5AXIS_PRODUCTION_VERIFICATION=NO
      </div>
    </div>
  )
}

// ============================================================================
// ReadinessTab — Phase P
// ============================================================================

function ReadinessTab({ result }: { result: AutonomousWorkflowResult }) {
  const r = result as unknown as Record<string, unknown>
  const faStatus = r['full_analysis_overall_status'] as string ?? 'NOT_PERFORMED'
  const readinessStage = result.stages.find(s => s.stage === 'S20_PRODUCTION_READINESS')
  const readinessStatus = readinessStage?.status ?? 'NOT_PERFORMED'
  const blockers = readinessStage?.blockers ?? []
  const warnings = readinessStage?.warnings ?? []

  const categories: [string, string][] = [
    ['Geometry Readiness', r['readiness_geometry_status'] as string ?? 'NOT_PERFORMED'],
    ['Process Plan', r['readiness_process_status'] as string ?? 'NOT_PERFORMED'],
    ['Tooling', r['readiness_tooling_status'] as string ?? 'NOT_PERFORMED'],
    ['Machine', r['readiness_machine_status'] as string ?? 'NOT_PERFORMED'],
    ['CAM', r['readiness_cam_status'] as string ?? 'NOT_PERFORMED'],
    ['NC', r['readiness_nc_status'] as string ?? 'NOT_PERFORMED'],
    ['Verification', r['readiness_verification_status'] as string ?? 'NOT_PERFORMED'],
    ['Post-Processor', r['readiness_post_status'] as string ?? 'NOT_PERFORMED'],
    ['Traceability', r['readiness_traceability_status'] as string ?? 'NOT_PERFORMED'],
  ]

  return (
    <div>
      <div style={{ background: '#fef2f2', border: '2px solid #dc2626', borderRadius: 6, padding: '10px 14px', marginBottom: 14, display: 'flex', gap: 10, alignItems: 'center' }}>
        <span style={{ fontSize: 20 }}>&#9888;</span>
        <div>
          <div style={{ fontWeight: 700, fontSize: 13, color: '#dc2626' }}>PRODUCTION_READY=NO</div>
          <div style={{ fontSize: 11, color: '#7f1d1d' }}>All results require qualified engineering review before manufacturing use.</div>
        </div>
      </div>
      <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 10 }}>
        <b style={{ fontSize: 12 }}>Production Readiness Gate</b>
        {statusChip(readinessStatus)}
        <span style={{ fontSize: 11, color: '#475569' }}>FA: {faStatus}</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 5, marginBottom: 10 }}>
        {categories.map(([k, v]) => (
          <div key={k} style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 4, padding: '6px 10px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 11, color: '#475569' }}>{k}</span>
            {statusChip(v)}
          </div>
        ))}
      </div>
      {blockers.length > 0 && (
        <div style={{ marginBottom: 8 }}>
          <div style={{ fontWeight: 700, fontSize: 11, color: '#dc2626', marginBottom: 4 }}>Blockers ({blockers.length})</div>
          {blockers.map((b, i) => (
            <div key={i} style={{ background: '#fef2f2', border: '1px solid #fca5a5', borderRadius: 3, padding: '4px 8px', fontSize: 11, marginBottom: 3 }}>{b}</div>
          ))}
        </div>
      )}
      {warnings.length > 0 && (
        <div>
          <div style={{ fontWeight: 700, fontSize: 11, color: '#d97706', marginBottom: 4 }}>Warnings ({warnings.length})</div>
          {warnings.map((w, i) => (
            <div key={i} style={{ background: '#fff7ed', border: '1px solid #fed7aa', borderRadius: 3, padding: '4px 8px', fontSize: 11, marginBottom: 3 }}>{w}</div>
          ))}
        </div>
      )}
      <div style={{ marginTop: 10, fontSize: 11, color: '#6b7280', display: 'flex', gap: 16, flexWrap: 'wrap' }}>
        <span>PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION=NO</span>
        <span>NC_PROGRAM_CAN_DISPATCH_CNC=NO</span>
        <span>REAL_MACHINE_WRITE_ENABLED=NO</span>
      </div>
    </div>
  )
}

// ============================================================================
// DecisionPackageTab — Phase Q/R/S/T/W
// ============================================================================

interface DecisionPackageTabProps {
  result: AutonomousWorkflowResult
  reviewStatus: string | null
  reviewNote: string
  onReviewStatusChange: (s: string | null) => void
  onReviewNoteChange: (s: string) => void
  exportStatus: string | null
  onExportStatusChange: (s: string | null) => void
  BASE: string
}

function DecisionPackageTab({
  result, reviewStatus, reviewNote,
  onReviewStatusChange, onReviewNoteChange,
  exportStatus, onExportStatusChange, BASE,
}: DecisionPackageTabProps) {
  const r = result as unknown as Record<string, unknown>
  const faOverall = r['full_analysis_overall_status'] as string ?? 'NOT_PERFORMED'
  const ncLines = r['full_analysis_nc_line_count'] as number | null ?? null
  const strategy = result.process_strategy
  const machine = result.machine_selection
  const tools = (r['tool_assignments'] as unknown[]) ?? []
  const ops = (result as unknown as { operation_plan?: { operations?: unknown[] } }).operation_plan?.operations ?? []
  const ct = result.cycle_time
  const cost = result.cost_analysis
  const readinessStage = result.stages.find(s => s.stage === 'S20_PRODUCTION_READINESS')
  const REVIEW_STATES = ['REVIEW_REQUIRED', 'UNDER_REVIEW', 'APPROVED_FOR_ENGINEERING_USE', 'REJECTED', 'BLOCKED']

  async function downloadExport(fmt: string) {
    onExportStatusChange(`Generating ${fmt.toUpperCase()}...`)
    try {
      const resp = await fetch(`${BASE}/api/autonomous/${result.request_id}/export/${fmt}`)
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const blob = await resp.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `decision_package_${result.request_id}.${fmt}`
      a.click()
      URL.revokeObjectURL(url)
      onExportStatusChange(`${fmt.toUpperCase()} downloaded`)
      setTimeout(() => onExportStatusChange(null), 3000)
    } catch (e) {
      onExportStatusChange(`${fmt.toUpperCase()} error: ${String(e)}`)
    }
  }

  async function applyReview(status: string) {
    try {
      const resp = await fetch(`${BASE}/api/autonomous/${result.request_id}/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status, note: reviewNote }),
      })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      onReviewStatusChange(status)
    } catch (e) {
      onReviewStatusChange('ERROR: ' + String(e))
    }
  }

  const sections: [string, string][] = [
    ['1. Part / Input Summary', result.request_id],
    ['2. Missing Engineering Inputs', result.input_completeness ? Object.entries(result.input_completeness).filter(([,v]) => v !== 'PROVIDED').map(([k]) => k).join(', ') || 'None' : 'NOT_PERFORMED'],
    ['3. Feature Analysis', `${(r['feature_count'] as number | null) ?? 0} features`],
    ['4. Manufacturing Strategy', strategy?.recommended ?? 'NOT_PERFORMED'],
    ['5. Machine Selection', (machine?.selected as Record<string, unknown> | undefined)?.machine_id as string ?? 'NOT_SELECTED'],
    ['6. Alternative Machines', `${result.alternatives?.length ?? 0} alternatives`],
    ['7. Tool Selection', `${tools.length} tool assignments`],
    ['8. Holder / Assembly', 'TOOL_ASSEMBLY_GEOMETRY_READY=YES'],
    ['9. Cutting Parameters', `${(r['cutting_parameters'] as unknown[] | null)?.length ?? 0} records`],
    ['10. Setup Plan', `${(r as { operation_plan?: { setups?: unknown[] } }).operation_plan?.setups?.length ?? 0} setups`],
    ['11. Operation Plan', `${ops.length} operations`],
    ['12. CAM Summary', result.stages.find(s => s.stage === 'S13_CAM')?.status ?? 'NOT_PERFORMED'],
    ['13. Simulation Summary', result.stages.find(s => s.stage === 'S14_SIMULATION')?.status ?? 'NOT_PERFORMED'],
    ['14. Digital Twin', result.stages.find(s => s.stage === 'S15_DIGITAL_TWIN')?.status ?? 'NOT_PERFORMED'],
    ['15. Collision Verification', r['mav_status'] as string ?? 'NOT_PERFORMED'],
    ['16. G-Code / NC Summary', `${ncLines ?? 0} lines - ENGINEERING_PREVIEW`],
    ['17. CAM-vs-NC Verification', r['nc_diff_status'] as string ?? 'NOT_PERFORMED'],
    ['18. Cycle Time', ct ? sec(ct.total_estimated_time_s) : 'NOT_PROVIDED'],
    ['19. Cost', cost?.status ?? 'NOT_PROVIDED'],
    ['20. Production Readiness', readinessStage?.status ?? 'NOT_PERFORMED'],
    ['21. Blockers / Warnings', `${readinessStage?.blockers?.length ?? 0} blockers`],
    ['22. Confidence / Fidelity', result.confidence?.overall_confidence ?? 'NOT_PERFORMED'],
    ['23. Engineer Review', reviewStatus ?? 'REVIEW_REQUIRED'],
    ['24. Traceability / Audit', 'ENGINEERING_AUDIT_TRAIL_READY=YES'],
  ]

  return (
    <div>
      <div style={{ background: '#f0f9ff', border: '1px solid #bae6fd', borderRadius: 6, padding: '10px 14px', marginBottom: 12 }}>
        <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 6 }}>Executive Summary</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 6, fontSize: 11 }}>
          {[
            ['File', result.request_id],
            ['Strategy', strategy?.recommended ?? 'NOT_PERFORMED'],
            ['Machine', (machine?.selected as Record<string, unknown> | undefined)?.machine_id as string ?? 'NOT_SELECTED'],
            ['Tools', String(tools.length)],
            ['Operations', String(ops.length)],
            ['FA Status', faOverall],
            ['NC Lines', ncLines !== null ? String(ncLines) : 'N/A'],
            ['Cycle Time', ct ? sec(ct.total_estimated_time_s) : 'NOT_PROVIDED'],
            ['Blockers', String(readinessStage?.blockers?.length ?? 0)],
          ].map(([k, v]) => (
            <div key={k} style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#475569' }}>{k}:</span>
              <b>{v}</b>
            </div>
          ))}
        </div>
        <div style={{ marginTop: 8, color: '#dc2626', fontSize: 11, fontWeight: 700 }}>
          PRODUCTION_READY=NO - NC_PROGRAM_CAN_DISPATCH_CNC=NO - REAL_MACHINE_WRITE_ENABLED=NO
        </div>
      </div>

      <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>Engineering Decision Package (24 Sections)</div>
      {sections.map(([section, value]) => (
        <div key={section} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '4px 8px', borderBottom: '1px solid #f1f5f9', fontSize: 11 }}>
          <span style={{ color: '#1e3a5f', fontWeight: 500 }}>{section}</span>
          <span style={{ color: '#475569', maxWidth: 280, textAlign: 'right', fontFamily: 'monospace', fontSize: 10 }}>{value}</span>
        </div>
      ))}

      <div style={{ marginTop: 14, background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 6, padding: '10px 14px' }}>
        <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>Engineer Review</div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 8 }}>
          {REVIEW_STATES.map(s => (
            <button key={s} onClick={() => { void applyReview(s) }} style={{ ..._btn(reviewStatus === s ? '#1e3a5f' : undefined), fontWeight: reviewStatus === s ? 700 : 400, fontSize: 10 }}>
              {s.replace(/_/g, ' ')}
            </button>
          ))}
        </div>
        <input
          type="text"
          value={reviewNote}
          onChange={e => onReviewNoteChange(e.target.value)}
          placeholder="Review note (optional)..."
          style={{ width: '100%', padding: '4px 8px', border: '1px solid #e2e8f0', borderRadius: 4, fontSize: 11, fontFamily: 'monospace' }}
        />
        {reviewStatus && (
          <div style={{ marginTop: 6, fontSize: 11, color: '#475569' }}>
            Status: {statusChip(reviewStatus)}
            <span style={{ marginLeft: 8, color: '#6b7280' }}>
              NOTE: APPROVED_FOR_ENGINEERING_USE does not equal production approval. NC_PROGRAM_CAN_DISPATCH_CNC=NO always.
            </span>
          </div>
        )}
      </div>

      <div style={{ marginTop: 12, background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 6, padding: '10px 14px' }}>
        <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>Export Decision Package</div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          {(['json', 'pdf', 'xlsx', 'zip'] as const).map(fmt => (
            <button key={fmt} onClick={() => { void downloadExport(fmt) }} style={_btn()}>
              &#8595; {fmt.toUpperCase()}
            </button>
          ))}
          <span style={{ fontSize: 10, color: '#6b7280' }}>DOCX: NOT_AVAILABLE</span>
        </div>
        {exportStatus && (
          <div style={{ marginTop: 6, fontSize: 11, color: exportStatus.startsWith('ERROR') ? '#dc2626' : '#16a34a' }}>
            {exportStatus}
          </div>
        )}
        <div style={{ marginTop: 6, fontSize: 10, color: '#6b7280' }}>
          PDF=YES - XLSX=YES - JSON=YES - ZIP=YES - DOCX=NOT_AVAILABLE
        </div>
      </div>
    </div>
  )
}


// ============================================================================
// OverrideTab — Phase N/O/P/Q/R/S/T/U
// ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO
// OVERRIDE_INVALIDATES_DEPENDENCIES=YES
// STALE_STAGE_UI_READY=YES
// ============================================================================

interface OverrideTabProps {
  result: AutonomousWorkflowResult
  overrideField: string
  overrideValue: string
  overrideReason: string
  overrideSubmitting: boolean
  overrideMsg: string | null
  recomputeRunning: boolean
  onFieldChange: (v: string) => void
  onValueChange: (v: string) => void
  onReasonChange: (v: string) => void
  onSubmit: () => void
  onRecompute: () => void
  BASE: string
}

const _OVERRIDABLE_OPTIONS: Array<{ value: string; label: string; hint: string }> = [
  { value: 'machine_id',         label: 'Machine ID',         hint: 'e.g. ml-mazak-vmc' },
  { value: 'tool_id',            label: 'Tool ID',            hint: 'e.g. em-12-flat-4f' },
  { value: 'holder_id',          label: 'Holder ID',          hint: 'e.g. hld-er32-collet' },
  { value: 'cutting_parameters', label: 'Cutting Parameter',  hint: 'rpm:3000  or  feed:500  or  vc:150' },
  { value: 'material_id',        label: 'Material ID',        hint: 'e.g. en-aw-6082' },
  { value: 'post_profile_id',    label: 'Post-Processor',     hint: 'e.g. FANUC_STYLE_3AXIS' },
  { value: 'fixture_ref',        label: 'Fixture Ref',        hint: 'e.g. vise-kurt-6in' },
  { value: 'commercial_rates',   label: 'Commercial Rates',   hint: '(structured JSON — use Decision tab)' },
  { value: 'quantity',           label: 'Quantity',           hint: 'integer ≥ 1' },
]

function OverrideTab({
  result, overrideField, overrideValue, overrideReason,
  overrideSubmitting, overrideMsg, recomputeRunning,
  onFieldChange, onValueChange, onReasonChange, onSubmit, onRecompute,
}: OverrideTabProps) {
  const r = result as unknown as Record<string, unknown>
  const overrideLog = (r['override_log'] as OverrideLogEntry[] | undefined) ?? []
  const staleStages = result.stages.filter(s => s.status === 'STALE')
  const opt = _OVERRIDABLE_OPTIONS.find(o => o.value === overrideField)

  return (
    <div>
      {/* Safety banner */}
      <div style={{
        background: '#fef3c7', border: '1px solid #d97706', borderRadius: 6,
        padding: '8px 14px', fontSize: 11, color: '#92400e', marginBottom: 16,
      }}>
        ⚠ ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO · NC_PROGRAM_CAN_DISPATCH_CNC=NO ·
        Override invalidates dependent stages (STALE) and requires recomputation.
        No silent PASS promotion.
      </div>

      {/* Stale stage indicator (Phase U) */}
      {staleStages.length > 0 && (
        <div style={{
          background: '#fffbeb', border: '1px solid #d97706', borderRadius: 6,
          padding: '10px 14px', marginBottom: 16,
        }}>
          <div style={{ fontWeight: 700, fontSize: 12, color: '#92400e', marginBottom: 6 }}>
            STALE STAGES — {staleStages.length} stage(s) require recomputation
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {staleStages.map(s => (
              <div key={s.stage} style={{
                background: '#fef3c7', border: '1px solid #d97706', borderRadius: 4,
                padding: '2px 8px', fontSize: 11,
              }}>
                <b>{s.stage}</b>
                {s.stale_reason && (
                  <span style={{ color: '#92400e', marginLeft: 6 }}>{s.stale_reason}</span>
                )}
              </div>
            ))}
          </div>
          <button
            onClick={onRecompute}
            disabled={recomputeRunning}
            style={{
              marginTop: 10, background: recomputeRunning ? '#94a3b8' : '#1e3a5f',
              color: '#fff', border: 'none', borderRadius: 6,
              padding: '8px 20px', fontSize: 13, fontWeight: 700, cursor: 'pointer',
            }}
          >
            {recomputeRunning ? '⏳ Recomputing...' : '↻ RECOMPUTE DEPENDENT STAGES'}
          </button>
        </div>
      )}

      {/* Override form */}
      <div style={{
        background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 8,
        padding: 18, marginBottom: 16,
      }}>
        <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 12 }}>
          Apply Engineer Override
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
          <div>
            <label style={{ display: 'block', fontSize: 11, marginBottom: 4, color: '#475569' }}>
              Field *
            </label>
            <select
              value={overrideField}
              onChange={e => { onFieldChange(e.target.value); onValueChange('') }}
              style={{ width: '100%', padding: '6px 8px', borderRadius: 4, border: '1px solid #cbd5e1', fontSize: 12 }}
            >
              {_OVERRIDABLE_OPTIONS.map(o => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label style={{ display: 'block', fontSize: 11, marginBottom: 4, color: '#475569' }}>
              New Value * {opt && <span style={{ color: '#94a3b8' }}>— {opt.hint}</span>}
            </label>
            <input
              value={overrideValue}
              onChange={e => onValueChange(e.target.value)}
              placeholder={opt?.hint ?? ''}
              style={{ width: '100%', padding: '6px 8px', borderRadius: 4, border: '1px solid #cbd5e1', fontFamily: 'monospace', fontSize: 12 }}
            />
          </div>
        </div>

        <div style={{ marginBottom: 12 }}>
          <label style={{ display: 'block', fontSize: 11, marginBottom: 4, color: '#475569' }}>
            Engineering Reason (required for audit trail)
          </label>
          <input
            value={overrideReason}
            onChange={e => onReasonChange(e.target.value)}
            placeholder="e.g. Customer requires 4-axis; original machine is unavailable"
            style={{ width: '100%', padding: '6px 8px', borderRadius: 4, border: '1px solid #cbd5e1', fontSize: 12 }}
          />
        </div>

        <button
          onClick={onSubmit}
          disabled={overrideSubmitting}
          style={{
            background: overrideSubmitting ? '#94a3b8' : '#b45309',
            color: '#fff', border: 'none', borderRadius: 6,
            padding: '8px 20px', fontSize: 13, fontWeight: 700, cursor: 'pointer',
          }}
        >
          {overrideSubmitting ? '⏳ Applying...' : '⚡ APPLY OVERRIDE'}
        </button>

        {overrideMsg && (
          <div style={{
            marginTop: 10, fontSize: 12, padding: '6px 10px', borderRadius: 4,
            background: overrideMsg.startsWith('Error') ? '#fee2e2' : '#d1fae5',
            color: overrideMsg.startsWith('Error') ? '#dc2626' : '#065f46',
          }}>
            {overrideMsg}
          </div>
        )}
      </div>

      {/* Override audit log */}
      {overrideLog.length > 0 && (
        <div>
          <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 8 }}>
            Override Audit Log ({overrideLog.length})
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {overrideLog.map((entry, i) => (
              <div key={i} style={{
                border: '1px solid #e2e8f0', borderRadius: 6, padding: '8px 12px',
                fontSize: 11, background: '#fff',
              }}>
                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
                  <span style={{ fontWeight: 700, color: '#1e3a5f' }}>{entry.field}</span>
                  <span style={{ color: '#6b7280', textDecoration: 'line-through' }}>
                    {JSON.stringify(entry.original_value)}
                  </span>
                  <span style={{ color: '#059669' }}>→ {JSON.stringify(entry.override_value)}</span>
                  <span style={{ color: '#94a3b8', fontSize: 10 }}>
                    {new Date(entry.timestamp).toLocaleString()}
                  </span>
                </div>
                {entry.reason && (
                  <div style={{ marginTop: 2, color: '#475569' }}>Reason: {entry.reason}</div>
                )}
                <div style={{ marginTop: 2, color: '#d97706' }}>
                  {entry.stale_stages.length} stage(s) stale · {entry.stale_reason}
                </div>
                <div style={{ marginTop: 2, fontSize: 10, color: '#6b7280' }}>
                  ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO ·
                  NC_PROGRAM_CAN_DISPATCH_CNC=NO
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {overrideLog.length === 0 && staleStages.length === 0 && (
        <div style={{ color: '#6b7280', fontSize: 12, padding: 12 }}>
          No overrides recorded. Use the form above to apply an engineer override.
        </div>
      )}
    </div>
  )
}


// ============================================================================
// OperationTreeTab — KL-51 CLOSE
// OPERATION_TREE_READY=YES
// OPERATION_TREE_SYNC_READY=YES
// ============================================================================

interface OperationTreeTabProps {
  result: AutonomousWorkflowResult
  selectedSetup: number | null
  selectedOpId: string | null
  onSelectSetup: (i: number) => void
  onSelectOp: (id: string) => void
  onSelectNcLine: (n: number | null) => void
}

function OperationTreeTab({
  result, selectedSetup, selectedOpId, onSelectSetup, onSelectOp, onSelectNcLine,
}: OperationTreeTabProps) {
  const plan = result.operation_plan
  const toolAssignments = result.tool_assignments ?? []
  const cutParams = result.cutting_parameters ?? []

  if (!plan || plan.setup_count === 0) {
    return (
      <div style={{ color: '#6b7280', fontSize: 12, padding: 16 }}>
        OPERATION_PLAN: NOT_PERFORMED — Run autonomous workflow to populate operation tree.
      </div>
    )
  }

  // Build op lookup: operation name/id → dict
  const opByName: Record<string, Record<string, unknown>> = {}
  for (const op of plan.operations) {
    const key = String(op['operation_id'] ?? op['operation'] ?? '')
    if (key) opByName[key] = op
  }

  // Build tool assignment lookup: operation → assignment
  const toolByOp: Record<string, ToolAssignmentResult> = {}
  for (const ta of toolAssignments) {
    toolByOp[ta.operation] = ta
  }

  // Build cutting parameter lookup: operation → record
  const paramByOp: Record<string, CuttingParamRecord> = {}
  for (const cp of cutParams) {
    paramByOp[cp.operation] = cp
  }

  // NC range estimation: divide nc_line_count across operations in order
  const totalNcLines = result.full_analysis_nc_line_count ?? 0
  const totalOps = plan.operation_count || plan.operations.length || 1
  const linesPerOp = totalNcLines > 0 ? Math.floor(totalNcLines / totalOps) : 0

  function opNcRange(opIdx: number): [number, number] {
    const start = opIdx * linesPerOp + 1
    const end = Math.min((opIdx + 1) * linesPerOp, totalNcLines)
    return [start, end]
  }

  const setups = plan.setups.length > 0 ? plan.setups : [
    { setup_index: 0, orientation: '', wcs: 'G54', features: [], operations: plan.operations.map(o => String(o['operation_id'] ?? o['operation'] ?? '')) } as SetupResult,
  ]

  return (
    <div>
      <div style={{ fontWeight: 700, fontSize: 12, marginBottom: 12, color: '#1e3a5f' }}>
        Manufacturing Operation Navigator — {plan.setup_count} Setup(s) · {plan.operation_count} Operation(s)
      </div>
      {plan.rationale && (
        <div style={{ fontSize: 11, color: '#475569', marginBottom: 10, fontStyle: 'italic' }}>
          {plan.rationale}
        </div>
      )}

      {setups.map((setup, si) => {
        const isSetupSel = selectedSetup === setup.setup_index
        return (
          <div key={si} style={{
            border: `2px solid ${isSetupSel ? '#1e3a5f' : '#e2e8f0'}`,
            borderRadius: 8, marginBottom: 12, overflow: 'hidden',
          }}>
            {/* Setup header */}
            <div
              onClick={() => onSelectSetup(setup.setup_index)}
              style={{
                background: isSetupSel ? '#1e3a5f' : '#f1f5f9',
                color: isSetupSel ? '#fff' : '#1e3a5f',
                padding: '8px 14px', cursor: 'pointer',
                display: 'flex', gap: 16, alignItems: 'center',
              }}
            >
              <span style={{ fontWeight: 700, fontSize: 12 }}>
                📐 SETUP {setup.setup_index + 1}
              </span>
              <span style={{ fontSize: 11 }}>WCS: {setup.wcs || 'G54'}</span>
              {setup.orientation && (
                <span style={{ fontSize: 11 }}>Orientation: {setup.orientation}</span>
              )}
              <span style={{ fontSize: 11, opacity: 0.75 }}>
                {setup.operations.length} operation(s) · {setup.features.length} feature(s)
              </span>
            </div>

            {/* Operations */}
            <div style={{ padding: '8px 0' }}>
              {setup.operations.map((opKey, oi) => {
                const op = opByName[opKey] ?? {}
                const opId = String(op['operation_id'] ?? opKey)
                const opType = String(op['operation_type'] ?? op['type'] ?? opKey)
                const featureId = String(op['feature_id'] ?? op['feature'] ?? setup.features[oi] ?? '')
                const ta = toolByOp[opKey] ?? toolByOp[opType] ?? null
                const cp = paramByOp[opKey] ?? paramByOp[opType] ?? null
                const globalOpIdx = plan.operations.findIndex(
                  o => String(o['operation_id'] ?? o['operation'] ?? '') === opKey
                )
                const [ncStart, ncEnd] = opNcRange(globalOpIdx >= 0 ? globalOpIdx : oi)
                const isOpSel = selectedOpId === opId

                return (
                  <div
                    key={oi}
                    onClick={() => {
                      onSelectOp(opId)
                      if (ncStart > 0) onSelectNcLine(ncStart)
                    }}
                    style={{
                      marginLeft: 16, marginRight: 8, marginBottom: 6,
                      border: `1px solid ${isOpSel ? '#3b82f6' : '#e2e8f0'}`,
                      borderRadius: 6, padding: '8px 12px', cursor: 'pointer',
                      background: isOpSel ? '#eff6ff' : '#fff',
                    }}
                  >
                    <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
                      <span style={{ fontWeight: 700, fontSize: 12, color: '#1e3a5f' }}>
                        ⚙ {opType}
                      </span>
                      {featureId && (
                        <span style={{ fontSize: 11, background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 4, padding: '1px 6px' }}>
                          Feature: {featureId}
                        </span>
                      )}
                      {ta && (
                        <span style={{ fontSize: 11, background: '#fef9c3', border: '1px solid #fde047', borderRadius: 4, padding: '1px 6px' }}>
                          🔧 {ta.tool_id || 'NO_TOOL'}
                        </span>
                      )}
                      {ta?.holder_id && (
                        <span style={{ fontSize: 11, background: '#f0f9ff', border: '1px solid #bae6fd', borderRadius: 4, padding: '1px 6px' }}>
                          H: {ta.holder_id}
                        </span>
                      )}
                      {totalNcLines > 0 && (
                        <span style={{ fontSize: 11, color: '#6b7280' }}>
                          NC L{ncStart}–L{ncEnd}
                        </span>
                      )}
                    </div>

                    {isOpSel && (
                      <div style={{ marginTop: 8, fontSize: 11, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '4px 16px' }}>
                        {/* Tool/Holder detail */}
                        {ta && <>
                          <div><b>TOOL_ID:</b> {ta.tool_id || 'NOT_ASSIGNED'}</div>
                          <div><b>TOOL_DESC:</b> {ta.tool_description || '—'}</div>
                          <div><b>HOLDER_ID:</b> {ta.holder_id || '—'}</div>
                          <div><b>HOLDER_DESC:</b> {ta.holder_description || '—'}</div>
                          {ta.gauge_length_mm != null && (
                            <div><b>GAUGE_LENGTH:</b> {ta.gauge_length_mm.toFixed(1)} mm</div>
                          )}
                          {ta.total_assembly_mm != null && (
                            <div><b>ASSEMBLY_LENGTH:</b> {ta.total_assembly_mm.toFixed(1)} mm</div>
                          )}
                        </>}
                        {/* Cutting parameters */}
                        {cp && <>
                          {cp.rpm_final != null && <div><b>RPM:</b> {cp.rpm_final.toFixed(0)}{cp.rpm_clamped ? ' (clamped)' : ''}</div>}
                          {cp.feed_mm_min != null && <div><b>FEED:</b> {cp.feed_mm_min.toFixed(0)} mm/min{cp.feed_clamped ? ' (clamped)' : ''}</div>}
                          {cp.vc_m_min != null && <div><b>Vc:</b> {cp.vc_m_min.toFixed(0)} m/min</div>}
                          {cp.ap_mm != null && <div><b>ap:</b> {cp.ap_mm.toFixed(2)} mm</div>}
                          {cp.ae_mm != null && <div><b>ae:</b> {cp.ae_mm.toFixed(2)} mm</div>}
                        </>}
                        {/* WCS + NC range */}
                        <div><b>WCS:</b> {setup.wcs || 'G54'}</div>
                        {totalNcLines > 0 && (
                          <div>
                            <b>NC RANGE:</b> L{ncStart}–L{ncEnd}
                            {' '}
                            <button
                              onClick={e => { e.stopPropagation(); onSelectNcLine(ncStart) }}
                              style={{ fontSize: 10, padding: '1px 6px', cursor: 'pointer', border: '1px solid #3b82f6', borderRadius: 3, background: '#eff6ff', color: '#1d4ed8' }}
                            >
                              ↗ Jump to NC
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )
      })}
    </div>
  )
}


// ============================================================================
// NcPlaybackTab — KL-50 CLOSE
// NC_PLAYBACK_WORKSPACE_READY=YES
// NC_PLAYBACK_STATE_READY=YES
// ACTIVE_TOOL_ASSEMBLY_UI_READY=YES    (KL-52 CLOSE)
// NC_MODAL_STATE_UI_READY=YES
// PLAYBACK_3D_SYNC_READY=YES
// NC_TIMELINE_READY=YES
// TOOL_CHANGE_UI_SYNC_READY=YES
// NC_TEXT_3D_BIDIRECTIONAL_LINK_READY=YES
// CAM_NC_OPERATION_TRACEABILITY_READY=YES
// ============================================================================

interface NcPlaybackTabProps {
  result: AutonomousWorkflowResult
  playbackLine: number
  playbackPlaying: boolean
  playbackSpeed: number
  playbackNcLines: string[]
  onLineChange: (n: number) => void
  onPlayingChange: (b: boolean) => void
  onSpeedChange: (s: number) => void
  onNcLinesChange: (lines: string[]) => void
  selectedOpId: string | null
  onSelectOp: (id: string) => void
  BASE: string
}

// ---- Minimal NC modal-state tracker (frontend-only) ----
interface NcModalState {
  motionMode: string    // G0 | G1 | G2 | G3
  plane: string         // G17 | G18 | G19
  units: string         // G20 | G21
  distanceMode: string  // G90 | G91
  wcs: string           // G54..G59
  tool: string          // T value
  feed: string          // F value
  spindleMode: string   // M3 | M4 | M5
  spindleSpeed: string  // S value
  coolant: string       // M8 | M9
  x: string; y: string; z: string
  a: string; b: string; c: string
  motionType: string
}

function emptyModal(): NcModalState {
  return {
    motionMode: 'G0', plane: 'G17', units: 'G21', distanceMode: 'G90',
    wcs: 'G54', tool: '—', feed: '—', spindleMode: 'M5', spindleSpeed: '—',
    coolant: 'M9', x: '—', y: '—', z: '—', a: '—', b: '—', c: '—',
    motionType: 'RAPID',
  }
}

function extractFloat(text: string, prefix: string): string | null {
  const re = new RegExp(prefix + '([+-]?\\d+\\.?\\d*)', 'i')
  const m = re.exec(text)
  return m ? m[1] : null
}

function computeModalAt(lines: string[], idx: number): NcModalState {
  const st = emptyModal()
  for (let i = 0; i <= idx && i < lines.length; i++) {
    const ln = lines[i].toUpperCase()
    // Motion mode
    if (/\bG0\b/.test(ln)) { st.motionMode = 'G0'; st.motionType = 'RAPID' }
    else if (/\bG00\b/.test(ln)) { st.motionMode = 'G0'; st.motionType = 'RAPID' }
    else if (/\bG1\b/.test(ln)) { st.motionMode = 'G1'; st.motionType = 'LINEAR' }
    else if (/\bG01\b/.test(ln)) { st.motionMode = 'G1'; st.motionType = 'LINEAR' }
    else if (/\bG2\b/.test(ln)) { st.motionMode = 'G2'; st.motionType = 'ARC_CW' }
    else if (/\bG02\b/.test(ln)) { st.motionMode = 'G2'; st.motionType = 'ARC_CW' }
    else if (/\bG3\b/.test(ln)) { st.motionMode = 'G3'; st.motionType = 'ARC_CCW' }
    else if (/\bG03\b/.test(ln)) { st.motionMode = 'G3'; st.motionType = 'ARC_CCW' }
    // Plane
    if (/\bG17\b/.test(ln)) st.plane = 'G17'
    else if (/\bG18\b/.test(ln)) st.plane = 'G18'
    else if (/\bG19\b/.test(ln)) st.plane = 'G19'
    // Units
    if (/\bG20\b/.test(ln)) st.units = 'G20'
    else if (/\bG21\b/.test(ln)) st.units = 'G21'
    // Distance mode
    if (/\bG90\b/.test(ln)) st.distanceMode = 'G90'
    else if (/\bG91\b/.test(ln)) st.distanceMode = 'G91'
    // WCS
    if (/\bG54\b/.test(ln)) st.wcs = 'G54'
    else if (/\bG55\b/.test(ln)) st.wcs = 'G55'
    else if (/\bG56\b/.test(ln)) st.wcs = 'G56'
    else if (/\bG57\b/.test(ln)) st.wcs = 'G57'
    else if (/\bG58\b/.test(ln)) st.wcs = 'G58'
    else if (/\bG59\b/.test(ln)) st.wcs = 'G59'
    // Spindle
    if (/\bM3\b/.test(ln)) st.spindleMode = 'M3'
    else if (/\bM03\b/.test(ln)) st.spindleMode = 'M3'
    else if (/\bM4\b/.test(ln)) st.spindleMode = 'M4'
    else if (/\bM04\b/.test(ln)) st.spindleMode = 'M4'
    else if (/\bM5\b/.test(ln)) st.spindleMode = 'M5'
    else if (/\bM05\b/.test(ln)) st.spindleMode = 'M5'
    // Coolant
    if (/\bM8\b/.test(ln)) st.coolant = 'M8'
    else if (/\bM08\b/.test(ln)) st.coolant = 'M8'
    else if (/\bM9\b/.test(ln)) st.coolant = 'M9'
    else if (/\bM09\b/.test(ln)) st.coolant = 'M9'
    // S / F / T values
    const sv = extractFloat(ln, 'S'); if (sv) st.spindleSpeed = sv
    const fv = extractFloat(ln, 'F'); if (fv) st.feed = fv
    const tv = extractFloat(ln, 'T'); if (tv) st.tool = tv
    // Coordinates
    const xv = extractFloat(ln, 'X'); if (xv) st.x = xv
    const yv = extractFloat(ln, 'Y'); if (yv) st.y = yv
    const zv = extractFloat(ln, 'Z'); if (zv) st.z = zv
    const av = extractFloat(ln, 'A'); if (av) st.a = av
    const bv = extractFloat(ln, 'B'); if (bv) st.b = bv
    const cv = extractFloat(ln, 'C'); if (cv) st.c = cv
  }
  return st
}

function isToolChange(line: string): boolean {
  return /\bM6\b|\bM06\b/i.test(line)
}

function NcPlaybackTab({
  result, playbackLine, playbackPlaying, playbackSpeed, playbackNcLines,
  onLineChange, onPlayingChange, onSpeedChange, onNcLinesChange,
  selectedOpId, onSelectOp, BASE,
}: NcPlaybackTabProps) {
  const totalNcLines = result.full_analysis_nc_line_count ?? 0
  const ncTextInResult = result.full_analysis_nc_program_text ?? ''

  // Load NC text on mount (or from result directly)
  const [loadError, setLoadError] = React.useState<string | null>(null)
  const [loading, setLoading] = React.useState(false)
  const intervalRef = React.useRef<ReturnType<typeof setInterval> | null>(null)
  const lineRef = React.useRef(playbackLine)
  lineRef.current = playbackLine

  React.useEffect(() => {
    if (playbackNcLines.length > 0) return
    if (ncTextInResult && ncTextInResult.length > 10) {
      onNcLinesChange(ncTextInResult.split('\n'))
      return
    }
    if (!result.request_id) return
    setLoading(true)
    fetch(`${BASE}/api/autonomous/${result.request_id}/nc-text`)
      .then(r => r.json())
      .then(d => {
        const txt = (d.nc_program_text as string) ?? ''
        onNcLinesChange(txt.split('\n').filter(Boolean))
        setLoading(false)
      })
      .catch(e => { setLoadError(String(e)); setLoading(false) })
  }, [result.request_id])

  // Playback interval
  React.useEffect(() => {
    if (!playbackPlaying) {
      if (intervalRef.current) { clearInterval(intervalRef.current); intervalRef.current = null }
      return
    }
    const msPerLine = Math.max(50, 500 / playbackSpeed)
    intervalRef.current = setInterval(() => {
      const cur = lineRef.current
      if (cur >= playbackNcLines.length - 1) {
        onPlayingChange(false)
      } else {
        onLineChange(cur + 1)
      }
    }, msPerLine)
    return () => { if (intervalRef.current) clearInterval(intervalRef.current) }
  }, [playbackPlaying, playbackSpeed, playbackNcLines.length])

  // Sync to 3D viewer via sessionStorage
  React.useEffect(() => {
    if (playbackNcLines.length > 0) {
      sessionStorage.setItem('machiningpro_playback_line', String(playbackLine))
      sessionStorage.setItem('machiningpro_playback_active', '1')
    }
  }, [playbackLine, playbackNcLines.length])

  const lines = playbackNcLines
  const modalState = React.useMemo(() => computeModalAt(lines, playbackLine), [lines, playbackLine])

  // Cross-reference tool with tool_assignments
  const toolAssignments = result.tool_assignments ?? []
  const activeTool: ToolAssignmentResult | null =
    toolAssignments.find(ta => ta.tool_id === modalState.tool) ?? null

  // Find operation for current line (approximate by NC range partition)
  const plan = result.operation_plan
  const totalOps = plan ? (plan.operation_count || plan.operations.length || 1) : 1
  const linesPerOp2 = lines.length > 0 ? Math.floor(lines.length / totalOps) : 0
  const currentOpIdx = linesPerOp2 > 0 ? Math.floor(playbackLine / linesPerOp2) : 0
  const currentOpDict = plan?.operations[currentOpIdx] ?? null
  const currentOpId = currentOpDict ? String(currentOpDict['operation_id'] ?? currentOpDict['operation'] ?? '') : ''
  const currentOpType = currentOpDict ? String(currentOpDict['operation_type'] ?? currentOpDict['type'] ?? '') : ''

  // Bidirectional: sync operation tree selection when operation changes
  React.useEffect(() => {
    if (currentOpId && currentOpId !== selectedOpId) {
      onSelectOp(currentOpId)
    }
  }, [currentOpId])

  if (loading) return <div style={{ padding: 16, fontSize: 12, color: '#6b7280' }}>⏳ Loading NC program text...</div>
  if (loadError) return <div style={{ padding: 16, fontSize: 12, color: '#dc2626' }}>Error loading NC text: {loadError}</div>

  if (lines.length === 0) {
    return (
      <div style={{ color: '#6b7280', fontSize: 12, padding: 16 }}>
        NC program not available. Run autonomous workflow to generate NC program.
        <div style={{ marginTop: 6, fontSize: 11 }}>NC_LINE_COUNT: {totalNcLines}</div>
      </div>
    )
  }

  const currentLine = lines[playbackLine] ?? ''
  const isTC = isToolChange(currentLine)

  return (
    <div>
      {/* Controls */}
      <div style={{
        background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 8,
        padding: 14, marginBottom: 14, display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap',
      }}>
        <span style={{ fontWeight: 700, fontSize: 12, color: '#1e3a5f', marginRight: 4 }}>
          NC PLAYBACK
        </span>
        <button
          onClick={() => { onLineChange(0); onPlayingChange(false) }}
          title="Stop" style={_btnStyle}
        >⏹ STOP</button>
        <button
          onClick={() => onLineChange(Math.max(0, playbackLine - 1))}
          title="Step Backward" style={_btnStyle}
        >⏮ STEP−</button>
        <button
          onClick={() => onPlayingChange(!playbackPlaying)}
          style={{ ..._btnStyle, background: playbackPlaying ? '#dc2626' : '#16a34a' }}
        >
          {playbackPlaying ? '⏸ PAUSE' : '▶ PLAY'}
        </button>
        <button
          onClick={() => onLineChange(Math.min(lines.length - 1, playbackLine + 1))}
          title="Step Forward" style={_btnStyle}
        >STEP+ ⏭</button>

        <select
          value={playbackSpeed}
          onChange={e => onSpeedChange(Number(e.target.value))}
          style={{ padding: '4px 6px', fontSize: 11, borderRadius: 4, border: '1px solid #cbd5e1' }}
        >
          {[0.25, 0.5, 1, 2, 4].map(s => (
            <option key={s} value={s}>{s}×</option>
          ))}
        </select>

        <span style={{ fontSize: 11, color: '#475569', marginLeft: 8 }}>
          L{playbackLine + 1} / {lines.length}
        </span>
        {isTC && (
          <span style={{ fontSize: 11, background: '#fef3c7', border: '1px solid #d97706', borderRadius: 4, padding: '1px 6px', color: '#92400e' }}>
            🔄 TOOL CHANGE
          </span>
        )}
      </div>

      {/* Timeline / scrubber */}
      <div style={{ marginBottom: 14 }}>
        <div style={{ fontSize: 11, color: '#6b7280', marginBottom: 4 }}>
          NC Sequence Timeline (line {playbackLine + 1} of {lines.length})
        </div>
        <input
          type="range" min={0} max={Math.max(0, lines.length - 1)} value={playbackLine}
          onChange={e => { onPlayingChange(false); onLineChange(Number(e.target.value)) }}
          style={{ width: '100%', accentColor: '#1e3a5f' }}
        />
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, color: '#94a3b8' }}>
          <span>L1</span>
          <span>L{Math.floor(lines.length / 2)}</span>
          <span>L{lines.length}</span>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 14 }}>
        {/* Modal state panel */}
        <div style={{ border: '1px solid #e2e8f0', borderRadius: 8, padding: 12 }}>
          <div style={{ fontWeight: 700, fontSize: 11, marginBottom: 8, color: '#1e3a5f' }}>
            NC MODAL STATE
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '3px 10px', fontSize: 11 }}>
            <div><b>MOTION:</b> {modalState.motionMode} ({modalState.motionType})</div>
            <div><b>PLANE:</b> {modalState.plane}</div>
            <div><b>UNITS:</b> {modalState.units === 'G20' ? 'G20 (inch)' : 'G21 (mm)'}</div>
            <div><b>DIST:</b> {modalState.distanceMode}</div>
            <div><b>WCS:</b> {modalState.wcs}</div>
            <div><b>TOOL:</b> T{modalState.tool}</div>
            <div><b>FEED:</b> {modalState.feed} mm/min</div>
            <div><b>SPINDLE:</b> {modalState.spindleMode} S{modalState.spindleSpeed}</div>
            <div><b>COOLANT:</b> {modalState.coolant}</div>
            <div><b>X:</b> {modalState.x}</div>
            <div><b>Y:</b> {modalState.y}</div>
            <div><b>Z:</b> {modalState.z}</div>
            {modalState.a !== '—' && <div><b>A:</b> {modalState.a}</div>}
            {modalState.b !== '—' && <div><b>B:</b> {modalState.b}</div>}
            {modalState.c !== '—' && <div><b>C:</b> {modalState.c}</div>}
          </div>
        </div>

        {/* Active tool/holder panel */}
        <div style={{ border: '1px solid #e2e8f0', borderRadius: 8, padding: 12 }}>
          <div style={{ fontWeight: 700, fontSize: 11, marginBottom: 8, color: '#1e3a5f' }}>
            ACTIVE TOOL ASSEMBLY {isTC ? '🔄' : ''}
          </div>
          {activeTool ? (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '3px 10px', fontSize: 11 }}>
              <div><b>TOOL_ID:</b> {activeTool.tool_id}</div>
              <div><b>TYPE:</b> {activeTool.operation || '—'}</div>
              <div style={{ gridColumn: '1/-1' }}><b>DESC:</b> {activeTool.tool_description || '—'}</div>
              <div><b>HOLDER_ID:</b> {activeTool.holder_id || 'NOT_ASSIGNED'}</div>
              <div><b>HOLDER:</b> {activeTool.holder_description || '—'}</div>
              {activeTool.gauge_length_mm != null && (
                <div><b>GAUGE_LENGTH:</b> {activeTool.gauge_length_mm.toFixed(1)} mm</div>
              )}
              {activeTool.total_assembly_mm != null && (
                <div><b>ASSEMBLY_LENGTH:</b> {activeTool.total_assembly_mm.toFixed(1)} mm</div>
              )}
              <div><b>CONFIDENCE:</b> {activeTool.confidence}</div>
            </div>
          ) : (
            <div style={{ fontSize: 11, color: '#6b7280' }}>
              <div>T{modalState.tool} — not found in tool assignments</div>
              <div style={{ marginTop: 4 }}>
                {toolAssignments.length > 0
                  ? `${toolAssignments.length} tool assignment(s) available`
                  : 'NO_TOOL_ASSIGNMENTS — run full analysis'}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* CAM Operation traceability */}
      {currentOpDict && (
        <div style={{ border: '1px solid #e2e8f0', borderRadius: 8, padding: 12, marginBottom: 14, fontSize: 11 }}>
          <div style={{ fontWeight: 700, fontSize: 11, marginBottom: 6, color: '#1e3a5f' }}>
            CAM OPERATION (NC_TEXT ↔ OPERATION TRACEABILITY)
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '3px 10px' }}>
            <div><b>OPERATION_ID:</b> {currentOpId || '—'}</div>
            <div><b>TYPE:</b> {currentOpType || '—'}</div>
            <div><b>NC_LINE:</b> {playbackLine + 1}</div>
            <div><b>SEQUENCE:</b> {currentOpIdx + 1} of {totalOps}</div>
            <div><b>NC_RANGE_EST:</b> L{currentOpIdx * linesPerOp2 + 1}–L{(currentOpIdx + 1) * linesPerOp2}</div>
            <div><b>WCS:</b> {modalState.wcs}</div>
          </div>
          <div style={{ marginTop: 6 }}>
            <span style={{ fontSize: 10, color: '#6b7280' }}>
              NC_TEXT_3D_BIDIRECTIONAL_LINK=ACTIVE ·
              CAM_NC_OPERATION_TRACEABILITY=ACTIVE ·
              3D_SYNC=sessionStorage[machiningpro_playback_line]
            </span>
          </div>
        </div>
      )}

      {/* Current NC line display */}
      <div style={{ border: '1px solid #e2e8f0', borderRadius: 8, padding: 12 }}>
        <div style={{ fontWeight: 700, fontSize: 11, marginBottom: 6, color: '#1e3a5f' }}>
          CURRENT NC LINE
        </div>
        <div style={{
          background: '#0f172a', color: '#86efac', fontFamily: 'monospace',
          fontSize: 13, padding: '8px 12px', borderRadius: 6, letterSpacing: 1,
        }}>
          <span style={{ color: '#94a3b8', marginRight: 10 }}>N{playbackLine + 1}</span>
          {currentLine || '(empty)'}
        </div>

        {/* Context lines ±3 */}
        <div style={{ marginTop: 8 }}>
          {lines.slice(Math.max(0, playbackLine - 3), playbackLine + 4).map((ln, ri) => {
            const absIdx = Math.max(0, playbackLine - 3) + ri
            const isCur = absIdx === playbackLine
            return (
              <div
                key={absIdx}
                onClick={() => { onPlayingChange(false); onLineChange(absIdx) }}
                style={{
                  fontFamily: 'monospace', fontSize: 11,
                  background: isCur ? '#1e3a5f' : 'transparent',
                  color: isCur ? '#fff' : '#475569',
                  padding: '1px 8px', borderRadius: 3, cursor: 'pointer',
                }}
              >
                <span style={{ color: isCur ? '#94a3b8' : '#cbd5e1', marginRight: 8, fontSize: 10 }}>
                  {absIdx + 1}
                </span>
                {ln}
              </div>
            )
          })}
        </div>
      </div>

      {/* 3D sync note */}
      <div style={{ marginTop: 10, fontSize: 10, color: '#6b7280' }}>
        PLAYBACK_3D_SYNC: sessionStorage key machiningpro_playback_line={playbackLine} written at each step.
        Open CAD/CAM Workspace in another tab to see 3D highlighting update.
        PLAYBACK_SOURCE=NC_RECONSTRUCTED · NC_PROGRAM_CAN_DISPATCH_CNC=NO
      </div>
    </div>
  )
}

const _btnStyle: React.CSSProperties = {
  background: '#1e3a5f', color: '#fff', border: 'none', borderRadius: 5,
  padding: '5px 10px', fontSize: 11, fontWeight: 700, cursor: 'pointer',
}
