import { useState } from 'react'

// ============================================================================
// Types
// ============================================================================

type StageStatusValue =
  | 'PENDING' | 'RUNNING' | 'PASS' | 'FAIL' | 'PARTIAL' | 'WARNING'
  | 'NOT_PROVIDED' | 'NOT_VERIFIABLE' | 'NOT_PERFORMED' | 'INSUFFICIENT_DATA'
  | 'NOT_IMPLEMENTED' | 'BLOCKED'

interface StageResult {
  stage: string
  status: StageStatusValue
  duration_ms: number
  outputs: Record<string, unknown>
  warnings: string[]
  errors: string[]
  missing_inputs: string[]
  blockers: string[]
  method: string
  provenance: string
}

interface FullAnalysisResult {
  request_id: string
  overall_status: string
  total_duration_ms: number
  nc_program_text: string | null
  nc_program_line_count: number
  roundtrip_status: string
  roundtrip_max_deviation_mm: number | null
  roundtrip_mean_deviation_mm: number | null
  roundtrip_rms_deviation_mm: number | null
  roundtrip_feed_mismatch_count: number
  roundtrip_tool_mismatch_count: number
  roundtrip_wcs_mismatch_count: number
  roundtrip_motion_type_mismatch_count: number
  roundtrip_arc_mismatch_count: number
  roundtrip_parser_status: string
  // NC Reconstruction (beta.8 Part 3)
  nc_reconstruction_status: string
  nc_overlay_status: string
  nc_position_status: string
  nc_feed_status: string
  nc_tool_status: string
  nc_wcs_status: string
  nc_modal_status: string
  nc_unit_status: string
  nc_arc_status: string
  nc_machine_limit_status: string
  nc_rapid_safety_status: string
  nc_overall_status: string
  nc_segment_count: number
  nc_cam_segment_count: number
  nc_matched_segment_count: number
  nc_max_position_deviation_mm: number | null
  nc_mean_position_deviation_mm: number | null
  nc_rms_position_deviation_mm: number | null
  nc_feed_mismatch_count: number
  nc_tool_mismatch_count: number
  nc_wcs_mismatch_count: number
  nc_arc_mismatch_count: number
  nc_rapid_count: number
  nc_machine_limit_violations: unknown[]
  blockers: string[]
  warnings: string[]
  stages: StageResult[]
  full_auto_analysis_can_approve_production: boolean
  full_auto_analysis_can_dispatch_cnc: boolean
  nc_program_can_dispatch_cnc: boolean
  is_engineering_preview: boolean
  // Multi-Axis Verification (beta.9 Part 3/4/5)
  mav_topology: string
  mav_machine_id: string
  mav_machine_geometry_fidelity: string
  mav_tool_geometry_fidelity: string
  mav_holder_geometry_fidelity: string
  mav_assembly_fidelity: string
  mav_segments_checked: number
  mav_motion_status: string
  mav_limit_violations: number
  mav_singularity_events: number
  mav_near_singularity_events: number
  mav_kinematic_continuity_status: string
  mav_rotary_jump_count: number
  mav_max_rotary_jump_deg: number
  mav_ik_branch_change_count: number
  mav_envelope_status: string
  mav_envelope_violation_count: number
  mav_collision_pair_count: number
  mav_collision_detected_count: number
  mav_not_performed_count: number
  mav_not_verifiable_count: number
  mav_fixture_collision_status: string
  mav_machine_component_collision_status: string
  mav_collision_pairs: Array<{pair_id: string; component_a: string; component_b: string; status: string; min_clearance_mm: number | null; collision_count: number; geometry_fidelity: string}>
  mav_overall_status: string
  mav_production_authority: string
  mav_three_plus_two_status: string
  mav_simultaneous_5axis_status: string
  real_machine_write_enabled: boolean
}

// ============================================================================
// Stage labels
// ============================================================================

const STAGE_LABELS: Record<string, string> = {
  S01_INPUT_RESOLUTION: 'S01 Input Resolution',
  S02_CAD_IMPORT: 'S02 CAD Import',
  S03_GEOMETRY_VALIDATION: 'S03 Geometry Validation',
  S04_FEATURE_RECOGNITION: 'S04 Feature Recognition',
  S05_MATERIAL_RESOLUTION: 'S05 Material Resolution',
  S06_STOCK_RESOLUTION: 'S06 Stock Resolution',
  S07_MACHINE_SELECTION: 'S07 Machine Selection',
  S08_TOOL_SELECTION: 'S08 Tool Selection',
  S09_HOLDER_SELECTION: 'S09 Holder Selection',
  S10_CUTTING_PARAMETERS: 'S10 Cutting Parameters',
  S11_OPERATION_PLANNING: 'S11 Operation Planning',
  S12_AUTO_CAM: 'S12 Auto CAM',
  S13_TOOLPATH_GENERATION: 'S13 Toolpath Generation',
  S14_STOCK_REMOVAL_SIMULATION: 'S14 Stock Removal Sim',
  S15_GOUGE_CHECK: 'S15 Gouge Check',
  S16_COLLISION_CHECK: 'S16 Collision Check',
  S17_KINEMATICS_VERIFICATION: 'S17 Kinematics Verification',
  S18_REMAINING_MATERIAL: 'S18 Remaining Material',
  S19_CYCLE_TIME_ESTIMATION: 'S19 Cycle Time Estimation',
  S20_COST_ESTIMATION: 'S20 Cost Estimation',
  S21_REPORT_GENERATION: 'S21 Report Generation',
  S22_NC_GENERATION: 'S22 NC Generation',
  S23_NC_VERIFICATION: 'S23 NC Verification',
  S24_NC_ROUNDTRIP: 'S24 NC Roundtrip',
  S25_ENGINEER_REVIEW_GATE: 'S25 Engineer Review Gate',
}

// ============================================================================
// Status badge
// ============================================================================

function statusBadgeClass(status: StageStatusValue): string {
  switch (status) {
    case 'PASS': return 'bg-green-100 text-green-800 border border-green-300'
    case 'FAIL': return 'bg-red-100 text-red-800 border border-red-300'
    case 'BLOCKED': return 'bg-red-100 text-red-900 border border-red-400 font-bold'
    case 'PARTIAL': return 'bg-orange-100 text-orange-800 border border-orange-300'
    case 'WARNING': return 'bg-yellow-100 text-yellow-800 border border-yellow-300'
    case 'RUNNING': return 'bg-blue-100 text-blue-800 border border-blue-300'
    default: return 'bg-gray-100 text-gray-600 border border-gray-300'
  }
}

function StatusBadge({ status }: { status: StageStatusValue }) {
  return (
    <span className={`inline-block px-2 py-0.5 rounded text-xs font-mono ${statusBadgeClass(status)}`}>
      {status}
    </span>
  )
}

// ============================================================================
// Main page
// ============================================================================

function NcStatusBadge({ status }: { status: string }) {
  const cls =
    status === 'PASS' ? 'text-green-700 font-semibold' :
    status === 'FAIL' ? 'text-red-700 font-semibold' :
    status === 'PARTIAL' ? 'text-orange-700' :
    status === 'NOT_PERFORMED' || status === 'NOT_VERIFIABLE' ? 'text-gray-400' :
    status.includes('ERROR') ? 'text-red-600 font-semibold' :
    'text-gray-600'
  return <span className={`font-mono text-xs ${cls}`}>{status}</span>
}

export default function FullAutoAnalysisPage() {
  const [fileRef, setFileRef] = useState('')
  const [materialId, setMaterialId] = useState('')
  const [machineId, setMachineId] = useState('')
  const [qualityMode, setQualityMode] = useState('BALANCED')
  const [postProfile, setPostProfile] = useState('GENERIC_ISO_TEST_v1')
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<FullAnalysisResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function handleRun() {
    if (!fileRef.trim()) {
      setError('File reference is required / Dosya referansı gereklidir')
      return
    }
    setRunning(true)
    setError(null)
    setResult(null)
    try {
      const res = await fetch('/api/full-analysis/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_ref: fileRef.trim(),
          material_id: materialId.trim() || null,
          machine_id: machineId.trim() || null,
          quality_mode: qualityMode,
          post_profile_id: postProfile,
          features: [],
        }),
      })
      if (!res.ok) {
        const text = await res.text()
        setError(`API error ${res.status}: ${text}`)
        return
      }
      const data: FullAnalysisResult = await res.json()
      setResult(data)
    } catch (e) {
      setError(String(e))
    } finally {
      setRunning(false)
    }
  }

  function handleNcDownload() {
    if (!result?.nc_program_text) return
    const safetyHeader = [
      '( ENGINEERING PREVIEW ONLY )',
      '( NC_PROGRAM_CAN_DISPATCH_CNC=NO )',
      '( FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO )',
      '( MACHINE_REVIEW_REQUIRED_BEFORE_USE )',
      '( DO NOT RUN ON MACHINE WITHOUT QUALIFIED ENGINEER REVIEW )',
      '',
    ].join('\n')
    const text = safetyHeader + result.nc_program_text
    const blob = new Blob([text], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'engineering_preview.nc'
    a.click()
    URL.revokeObjectURL(url)
  }

  const overallStatusColor = !result
    ? 'text-gray-500'
    : result.overall_status === 'COMPLETE' ? 'text-green-700'
    : result.overall_status === 'BLOCKED' ? 'text-red-700'
    : 'text-orange-700'

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      {/* ------------------------------------------------------------------ */}
      {/* Header */}
      {/* ------------------------------------------------------------------ */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          TAM OTOMATİK ANALİZ / FULL AUTOMATIC ANALYSIS
        </h1>
        <p className="text-sm text-gray-500 mt-1">
          25-stage one-command manufacturing analysis — beta.8
        </p>
      </div>

      {/* ------------------------------------------------------------------ */}
      {/* Engineer Review Gate — always visible */}
      {/* ------------------------------------------------------------------ */}
      <div className="bg-yellow-50 border border-yellow-400 rounded p-3 text-sm font-medium text-yellow-900">
        ⚠ TAM OTOMATİK ANALİZ ÜRETİM ONAYLANAMAZ / FULL AUTO ANALYSIS CANNOT APPROVE PRODUCTION
        <span className="ml-2 text-yellow-700 font-normal">
          — Engineer review required before any production use.
          FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO · NC_PROGRAM_CAN_DISPATCH_CNC=NO
        </span>
      </div>

      {/* ------------------------------------------------------------------ */}
      {/* Input form */}
      {/* ------------------------------------------------------------------ */}
      <div className="bg-white border border-gray-200 rounded-lg p-5 space-y-4">
        <h2 className="text-base font-semibold">Analysis Inputs</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              File Reference <span className="text-red-500">*</span>
            </label>
            <input
              className="w-full border border-gray-300 rounded px-3 py-1.5 text-sm font-mono"
              placeholder="e.g. upload/my_part.step"
              value={fileRef}
              onChange={e => setFileRef(e.target.value)}
              disabled={running}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              Material ID (optional)
            </label>
            <input
              className="w-full border border-gray-300 rounded px-3 py-1.5 text-sm"
              placeholder="e.g. AISI_1045"
              value={materialId}
              onChange={e => setMaterialId(e.target.value)}
              disabled={running}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              Machine ID (optional)
            </label>
            <input
              className="w-full border border-gray-300 rounded px-3 py-1.5 text-sm"
              placeholder="e.g. 3AXIS_VMC"
              value={machineId}
              onChange={e => setMachineId(e.target.value)}
              disabled={running}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              Quality Mode
            </label>
            <select
              className="w-full border border-gray-300 rounded px-3 py-1.5 text-sm"
              value={qualityMode}
              onChange={e => setQualityMode(e.target.value)}
              disabled={running}
            >
              <option value="FAST">FAST</option>
              <option value="BALANCED">BALANCED</option>
              <option value="HIGH_FIDELITY">HIGH_FIDELITY</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              Post Processor Profile
            </label>
            <select
              className="w-full border border-gray-300 rounded px-3 py-1.5 text-sm"
              value={postProfile}
              onChange={e => setPostProfile(e.target.value)}
              disabled={running}
            >
              <option value="GENERIC_ISO_TEST_v1">GENERIC_ISO_TEST (Test Only)</option>
              <option value="FANUC_STYLE_3AXIS_v1_PREVIEW">FANUC Style 3-Axis (Engineering Preview)</option>
              <option value="HAAS_STYLE_3AXIS_v1_PREVIEW">Haas Style 3-Axis (Engineering Preview)</option>
            </select>
          </div>
        </div>

        <button
          className="mt-2 px-5 py-2 bg-blue-600 text-white rounded text-sm font-semibold hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          onClick={handleRun}
          disabled={running || !fileRef.trim()}
        >
          {running ? 'Çalışıyor… / Running…' : 'Tam Analizi Çalıştır / Run Full Analysis'}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-300 rounded p-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* ------------------------------------------------------------------ */}
      {/* Results */}
      {/* ------------------------------------------------------------------ */}
      {result && (
        <div className="space-y-5">
          {/* Overall status */}
          <div className="bg-white border border-gray-200 rounded-lg p-4 flex items-center gap-4 flex-wrap">
            <div>
              <span className="text-xs text-gray-500 uppercase tracking-wide">Overall Status</span>
              <div className={`text-lg font-bold font-mono ${overallStatusColor}`}>
                {result.overall_status}
              </div>
            </div>
            <div>
              <span className="text-xs text-gray-500 uppercase tracking-wide">Duration</span>
              <div className="text-sm font-mono">{result.total_duration_ms.toFixed(0)} ms</div>
            </div>
            <div>
              <span className="text-xs text-gray-500 uppercase tracking-wide">Request ID</span>
              <div className="text-xs font-mono text-gray-700">{result.request_id}</div>
            </div>
            <div>
              <span className="text-xs text-gray-500 uppercase tracking-wide">NC Roundtrip</span>
              <div className="text-sm font-mono">{result.roundtrip_status}</div>
            </div>
            {result.roundtrip_max_deviation_mm !== null && (
              <div>
                <span className="text-xs text-gray-500 uppercase tracking-wide">Max Deviation</span>
                <div className="text-sm font-mono">{result.roundtrip_max_deviation_mm.toFixed(4)} mm</div>
              </div>
            )}
          </div>

          {/* Blockers */}
          {result.blockers.length > 0 && (
            <div className="bg-red-50 border border-red-300 rounded-lg p-4">
              <h3 className="text-sm font-semibold text-red-900 mb-2">Blockers</h3>
              <ul className="text-xs text-red-800 space-y-1">
                {result.blockers.map((b, i) => <li key={i}>• {b}</li>)}
              </ul>
            </div>
          )}

          {/* Stage tracker */}
          <div className="bg-white border border-gray-200 rounded-lg overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-100">
              <h3 className="text-sm font-semibold">25-Stage Tracker</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="bg-gray-50 text-gray-500 text-left">
                    <th className="px-3 py-2 font-medium">Stage</th>
                    <th className="px-3 py-2 font-medium">Status</th>
                    <th className="px-3 py-2 font-medium">Duration</th>
                    <th className="px-3 py-2 font-medium">Method</th>
                    <th className="px-3 py-2 font-medium">Blockers / Warnings</th>
                  </tr>
                </thead>
                <tbody>
                  {result.stages.map((s, i) => (
                    <tr key={i} className={i % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="px-3 py-1.5 font-mono font-medium">
                        {STAGE_LABELS[s.stage] ?? s.stage}
                      </td>
                      <td className="px-3 py-1.5">
                        <StatusBadge status={s.status as StageStatusValue} />
                      </td>
                      <td className="px-3 py-1.5 font-mono text-gray-500">
                        {s.duration_ms > 0 ? `${s.duration_ms.toFixed(0)}ms` : '—'}
                      </td>
                      <td className="px-3 py-1.5 text-gray-500 max-w-24 truncate">
                        {s.method || '—'}
                      </td>
                      <td className="px-3 py-1.5 text-gray-600 max-w-xs">
                        {s.blockers.length > 0 && (
                          <span className="text-red-700">{s.blockers[0]}</span>
                        )}
                        {s.blockers.length === 0 && s.warnings.length > 0 && (
                          <span className="text-yellow-700">{s.warnings[0]}</span>
                        )}
                        {s.missing_inputs.length > 0 && (
                          <span className="text-gray-500 ml-1">missing: {s.missing_inputs.join(', ')}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* NC preview + download */}
          {result.nc_program_text && (
            <div className="bg-white border border-gray-200 rounded-lg p-4">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-semibold">
                  NC Program Preview — ENGINEERING_PREVIEW ({result.nc_program_line_count} lines)
                </h3>
                <div className="flex gap-2">
                  <button
                    className="px-3 py-1 bg-blue-700 text-white rounded text-xs font-semibold hover:bg-blue-800"
                    onClick={() => {
                      try {
                        sessionStorage.setItem('fa_nc_text', result.nc_program_text ?? '')
                        sessionStorage.setItem('fa_nc_request_id', result.request_id)
                      } catch { /* storage unavailable */ }
                      window.location.href = '/workspace-cam?nc_from_full_auto=1'
                    }}
                  >
                    NC Doğrulamaya Aç / Open in NC Verification
                  </button>
                  <button
                    className="px-3 py-1 bg-gray-800 text-white rounded text-xs font-semibold hover:bg-gray-700"
                    onClick={handleNcDownload}
                  >
                    NC İndir / Download NC
                  </button>
                </div>
              </div>
              <div className="bg-yellow-50 border border-yellow-200 rounded p-2 text-xs text-yellow-800 mb-2">
                NC_PROGRAM_CAN_DISPATCH_CNC=NO · ENGINEERING_PREVIEW only · Engineer review required
              </div>
              <pre className="bg-gray-900 text-green-300 rounded p-3 text-xs overflow-x-auto max-h-48">
                {result.nc_program_text.split('\n').slice(0, 20).join('\n')}
                {result.nc_program_text.split('\n').length > 20 && '\n( ... )'}
              </pre>
            </div>
          )}


          {/* Machine Digital Twin Verification (beta.9 Part 5) — Phase K */}
          {result.mav_overall_status && result.mav_overall_status !== 'NOT_PERFORMED' && (
            <div className="bg-white border border-gray-200 rounded-lg p-4">
              <h3 className="text-sm font-semibold mb-1">
                Machine Verification — beta.9
                <span className="ml-2 text-xs font-normal text-gray-400">
                  MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO · PRODUCTION_AUTHORITY=NONE
                </span>
              </h3>
              <div className="mb-3 flex flex-wrap gap-2 text-xs">
                <span className="bg-gray-100 border border-gray-300 rounded px-2 py-0.5 font-mono">
                  {result.mav_machine_id || '—'}
                </span>
                <span className="bg-gray-100 border border-gray-300 rounded px-2 py-0.5">
                  {result.mav_topology}
                </span>
                <span className="bg-gray-100 border border-gray-300 rounded px-2 py-0.5">
                  MACHINE_FIDELITY: {result.mav_machine_geometry_fidelity}
                </span>
                <span className="bg-gray-100 border border-gray-300 rounded px-2 py-0.5">
                  TOOL_FIDELITY: {result.mav_tool_geometry_fidelity}
                </span>
                <span className="bg-gray-100 border border-gray-300 rounded px-2 py-0.5">
                  HOLDER_FIDELITY: {result.mav_holder_geometry_fidelity}
                </span>
                <span className="bg-gray-100 border border-gray-300 rounded px-2 py-0.5">
                  ASSEMBLY: {result.mav_assembly_fidelity}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-x-6 gap-y-1 text-xs sm:grid-cols-3 mb-3">
                {([
                  ['Overall', result.mav_overall_status],
                  ['Motion', result.mav_motion_status],
                  ['Envelope', result.mav_envelope_status],
                  ['Continuity', result.mav_kinematic_continuity_status],
                  ['Fixture Collision', result.mav_fixture_collision_status],
                  ['Machine Collision', result.mav_machine_component_collision_status],
                  ['3+2', result.mav_three_plus_two_status],
                  ['Simultaneous 5-Axis', result.mav_simultaneous_5axis_status],
                ] as [string, string][]).map(([label, val]) => (
                  <div key={label} className="flex justify-between border-b border-gray-100 py-0.5">
                    <span className="text-gray-500">{label}</span>
                    <NcStatusBadge status={val ?? 'NOT_PERFORMED'} />
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-2 gap-x-6 gap-y-1 text-xs sm:grid-cols-4 mb-3">
                <div className="flex justify-between">
                  <span className="text-gray-500">Segments</span>
                  <span className="font-mono">{result.mav_segments_checked}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Limit Violations</span>
                  <span className={"font-mono " + (result.mav_limit_violations > 0 ? 'text-red-700' : '')}>{result.mav_limit_violations}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Singularity Events</span>
                  <span className={"font-mono " + (result.mav_singularity_events > 0 ? 'text-orange-700' : '')}>{result.mav_singularity_events}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Rotary Jumps</span>
                  <span className={"font-mono " + (result.mav_rotary_jump_count > 0 ? 'text-orange-700' : '')}>{result.mav_rotary_jump_count}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Collision Pairs</span>
                  <span className="font-mono">{result.mav_collision_pair_count}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Collisions</span>
                  <span className={"font-mono " + (result.mav_collision_detected_count > 0 ? 'text-red-700' : '')}>{result.mav_collision_detected_count}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Not Performed</span>
                  <span className="font-mono text-gray-400">{result.mav_not_performed_count}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Not Verifiable</span>
                  <span className="font-mono text-gray-400">{result.mav_not_verifiable_count}</span>
                </div>
                {result.mav_envelope_violation_count > 0 && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Envelope Violations</span>
                    <span className="font-mono text-red-700">{result.mav_envelope_violation_count}</span>
                  </div>
                )}
                {result.mav_max_rotary_jump_deg > 0 && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Max Rotary Jump</span>
                    <span className="font-mono">{result.mav_max_rotary_jump_deg.toFixed(1)}°</span>
                  </div>
                )}
              </div>

              {result.mav_collision_pairs && result.mav_collision_pairs.length > 0 && (
                <div>
                  <div className="text-xs font-medium text-gray-600 mb-1">Collision Pair Matrix</div>
                  <div className="grid grid-cols-2 gap-x-4 gap-y-0.5 text-xs sm:grid-cols-3">
                    {result.mav_collision_pairs.map(pair => (
                      <div key={pair.pair_id} className="flex justify-between border-b border-gray-100 py-0.5">
                        <span className="text-gray-500 font-mono text-[10px]">{pair.pair_id}</span>
                        <span className={
                          pair.status === 'COLLISION' || pair.status === 'PARTIAL' ? 'text-red-700 font-semibold text-[10px]' :
                          pair.status === 'PASS' ? 'text-green-700 text-[10px]' :
                          'text-gray-400 text-[10px]'
                        }>{pair.status}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="mt-2 text-[10px] text-gray-400">
                FULL_5AXIS_PRODUCTION_VERIFICATION=NO · REAL_MACHINE_WRITE_ENABLED={String(result.real_machine_write_enabled ?? false).toUpperCase()}
              </div>
            </div>
          )}
          {/* NC Verification status (beta.8 Part 3) */}
          {result.nc_overall_status && result.nc_overall_status !== 'NOT_PERFORMED' && (
            <div className="bg-white border border-gray-200 rounded-lg p-4">
              <h3 className="text-sm font-semibold mb-3">
                NC Verification — beta.8
                <span className="ml-2 text-xs font-normal text-gray-400">
                  NC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
                </span>
              </h3>
              <div className="grid grid-cols-2 gap-x-6 gap-y-1 text-xs sm:grid-cols-3">
                {([
                  ['Overall', result.nc_overall_status],
                  ['Reconstruction', result.nc_reconstruction_status],
                  ['Overlay', result.nc_overlay_status],
                  ['Position', result.nc_position_status],
                  ['Feed', result.nc_feed_status],
                  ['Tool', result.nc_tool_status],
                  ['WCS', result.nc_wcs_status],
                  ['Arc', result.nc_arc_status],
                  ['Modal', result.nc_modal_status],
                  ['Units', result.nc_unit_status],
                  ['Machine Limits', result.nc_machine_limit_status],
                  ['Rapid Safety', result.nc_rapid_safety_status],
                ] as [string, string][]).map(([label, val]) => (
                  <div key={label} className="flex justify-between border-b border-gray-100 py-0.5">
                    <span className="text-gray-500">{label}</span>
                    <NcStatusBadge status={val ?? 'NOT_PERFORMED'} />
                  </div>
                ))}
              </div>
              <div className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1 text-xs sm:grid-cols-4">
                <div className="flex justify-between">
                  <span className="text-gray-500">NC Segments</span>
                  <span className="font-mono">{result.nc_segment_count}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">CAM Segments</span>
                  <span className="font-mono">{result.nc_cam_segment_count}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Matched</span>
                  <span className="font-mono">{result.nc_matched_segment_count}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Rapid Moves</span>
                  <span className="font-mono">{result.nc_rapid_count}</span>
                </div>
                {result.nc_max_position_deviation_mm !== null && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Max Deviation</span>
                    <span className="font-mono">{result.nc_max_position_deviation_mm?.toFixed(4)} mm</span>
                  </div>
                )}
                {result.nc_feed_mismatch_count > 0 && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Feed Mismatches</span>
                    <span className="font-mono text-orange-700">{result.nc_feed_mismatch_count}</span>
                  </div>
                )}
                {result.nc_tool_mismatch_count > 0 && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Tool Mismatches</span>
                    <span className="font-mono text-orange-700">{result.nc_tool_mismatch_count}</span>
                  </div>
                )}
                {(result.nc_machine_limit_violations?.length ?? 0) > 0 && (
                  <div className="flex justify-between col-span-2">
                    <span className="text-gray-500">Limit Violations</span>
                    <span className="font-mono text-red-700">{result.nc_machine_limit_violations.length}</span>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
