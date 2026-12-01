/**
 * Shared types for the CAD/CAM Workspace.
 *
 * Safety contract (enforced at component layer):
 *   is_dispatchable=false       — never set true
 *   production_released=false   — never set true
 *   verificationState=NOT_PERFORMED  — collision/gouge/fixture all NOT_PERFORMED
 *   simulationState=NOT_PERFORMED    — no fabricated sim results
 *   NO_MACHINE_WRITE=YES        — workspace has no machine write controls
 *   NO_DISPATCH=YES             — no CNC dispatch from this workspace
 *
 * Selection safety contract:
 *   SELECTION_ENGINEERING_STATE_CHANGED=NO — select/hover/measure/hide never
 *   alter feature confirmation, WCS, tool selection, CAM state, or production release.
 */

import type { PreviewMesh } from '../../services/engineeringImport'
import type { NcReconstructResponse, NcSegmentOut } from '../../services/nc_path'

// Re-export so consumers can import NC overlay types from one place
export type { NcSegmentOut, NcReconstructResponse }

// ---------------------------------------------------------------------------
// Selection
// ---------------------------------------------------------------------------

/** Active selection filter — controls which entity type a click selects. */
export type SelectionMode = 'BODY' | 'FACE' | 'EDGE' | 'FEATURE'

/**
 * Entity class — MUST 5, 9, 34:
 * Use CAD_FACE only when provenance is OCC_ENTITY_TAG.
 * Use MESH_FACE / MESH_EDGE when no canonical B-Rep mapping exists.
 */
export type EntityClass =
  | 'BODY'
  | 'CAD_FACE'    // entity_tag from OCC (STEP/IGES via gmsh)
  | 'MESH_FACE'   // triangle group without canonical B-Rep provenance
  | 'CAD_EDGE'    // future: OCC edge tag
  | 'MESH_EDGE'   // boundary edge derived from mesh
  | 'FEATURE'

export interface SelectedBody {
  kind: 'BODY'
  id: 'mesh_body_0'
  boundingBox: { min: [number,number,number]; max: [number,number,number] }
}

export interface SelectedFace {
  kind: 'FACE'
  entityClass: 'CAD_FACE' | 'MESH_FACE'
  /** OCC entity_tag for CAD_FACE; tri_start index for MESH_FACE. */
  faceId: number
  /** Label shown in UI — "Face <n>" or "Mesh Face <n>". */
  label: string
  /** Index of the first triangle that was hit by the raycast. */
  triIndex: number
  /** World-space hit point. */
  hitPoint: [number,number,number]
  /** Surface normal at hit point. */
  normal: [number,number,number]
  triStart: number
  triCount: number
  /** Approx area in model units² (sum of triangle areas). */
  estimatedAreaUnits2: number
}

export interface SelectedEdge {
  kind: 'EDGE'
  entityClass: EntityClass
  edgeId: string   // "mesh_edge_<hash>"
  label: string
  /** Polyline points [[x,y,z], ...] */
  points: [number,number,number][]
  /** Sum of segment lengths in model units. */
  lengthUnits: number
}

export type SelectedEntity = SelectedBody | SelectedFace | SelectedEdge

/** Measurement entry — session-only, never stored in engineering records. */
export type MeasurementType =
  | 'POINT_DISTANCE'
  | 'EDGE_LENGTH'
  | 'RADIUS'
  | 'DIAMETER'
  | 'ANGLE'

export interface MeasurementEntry {
  id: string
  type: MeasurementType
  label: string
  value: number
  unit: string
  /** Pretty-printed value with units. */
  display: string
  /** World-space anchor for annotation glyph. */
  anchorA: [number,number,number]
  anchorB?: [number,number,number]
  /** True while computing (future async support). */
  pending: boolean
  status: 'OK' | 'APPROXIMATE' | 'INSUFFICIENT_DATA'
}

/** Hover preview — lighter than a full selection. */
export interface HoverTarget {
  entityClass: EntityClass
  faceId?: number
  edgeId?: string
  triIndex?: number
  hitPoint?: [number,number,number]
  normal?: [number,number,number]
}

/** Entity visibility override — visualization state only, not engineering data. */
export interface VisibilityOverride {
  entityId: string    // body / face / edge id
  hidden: boolean
}

// ---------------------------------------------------------------------------
// Display & rendering
// ---------------------------------------------------------------------------

export type DisplayMode = 'shaded' | 'wireframe' | 'shaded_edges' | 'hidden_line' | 'points'

export type ViewPreset = 'iso' | 'top' | 'front' | 'right' | 'left' | 'back' | 'bottom'

export type MotionTypeColor =
  | 'RAPID'    // amber
  | 'FEED'     // cyan
  | 'PLUNGE'   // red-orange
  | 'RETRACT'  // orange
  | 'LINK'     // gray

// ---------------------------------------------------------------------------
// File
// ---------------------------------------------------------------------------

export type FileFormat =
  | 'STL' | 'OBJ' | '3MF'
  | 'STEP' | 'IGES'
  | 'DXF' | 'PDF'
  | 'IMAGE' | 'UNKNOWN'

export interface WorkspaceFile {
  file: File
  name: string
  format: FileFormat
  sizeBytes: number
  loadedAt: Date
}

export function detectFormat(filename: string): FileFormat {
  const ext = filename.split('.').pop()?.toLowerCase() ?? ''
  const map: Record<string, FileFormat> = {
    stl: 'STL', obj: 'OBJ', '3mf': '3MF',
    step: 'STEP', stp: 'STEP', iges: 'IGES', igs: 'IGES',
    dxf: 'DXF', pdf: 'PDF',
    png: 'IMAGE', jpg: 'IMAGE', jpeg: 'IMAGE', bmp: 'IMAGE',
  }
  return map[ext] ?? 'UNKNOWN'
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

// Local-rendered formats (no backend round-trip needed)
export const CLIENT_RENDER_FORMATS: FileFormat[] = ['STL', 'OBJ', '3MF']

// Formats needing backend tessellation
export const SERVER_RENDER_FORMATS: FileFormat[] = ['STEP', 'IGES']

// ---------------------------------------------------------------------------
// Model tree
// ---------------------------------------------------------------------------

export type TreeNodeType =
  | 'root' | 'body' | 'face' | 'edge'
  | 'feature' | 'hole' | 'pocket' | 'slot' | 'step' | 'shoulder'
  | 'setup' | 'operation' | 'toolpath'
  | 'wcs' | 'stock' | 'fixture'
  | 'constraint'

export interface TreeNode {
  id: string
  label: string
  type: TreeNodeType
  children: TreeNode[]
  data?: Record<string, unknown>
  visible: boolean
  expanded: boolean
  badge?: string
}

// ---------------------------------------------------------------------------
// Toolpath visualization (real data only — HARD RULE: no fabricated points)
// ---------------------------------------------------------------------------

export interface ToolpathLineGroup {
  motionType: MotionTypeColor
  points: number[]  // flat [x0,y0,z0, x1,y1,z1, ...] from API VisualizationData
  operationRef: string
}

// ---------------------------------------------------------------------------
// Safety invariants (typed constants — never reassigned)
// ---------------------------------------------------------------------------

export const SAFETY = {
  IS_DISPATCHABLE: false,
  PRODUCTION_RELEASED: false,
  AUTO_APPROVED: false,
  ENGINEERING_STATE_CHANGED: false,
  VERIFICATION_STATE: 'NOT_PERFORMED' as const,
  SIMULATION_STATE: 'NOT_PERFORMED' as const,
  COLLISION_CHECK: 'NOT_PERFORMED' as const,
  GOUGE_CHECK: 'NOT_PERFORMED' as const,
  FIXTURE_CHECK: 'NOT_PERFORMED' as const,
  MACHINE_ENVELOPE_CHECK: 'NOT_PERFORMED' as const,
  SIMULATION_REQUIRED: true,
  IS_VERIFIED: false,
} as const

// ---------------------------------------------------------------------------
// Mesh state from backend
// ---------------------------------------------------------------------------

export interface MeshState {
  mesh: PreviewMesh
  loadedAt: Date
}

// ---------------------------------------------------------------------------
// Operation summary (from manufacturing plan — real data only)
// ---------------------------------------------------------------------------

export interface OperationSummary {
  operationId: string
  name: string
  type: string
  setupRef: string | null
  toolRef: string | null
  sequenceNumber: number
  status: string
  // Extended CAM fields (optional — set when created via wizard or toolpath API)
  strategy?: string | null
  estimatedCutLengthMm?: number | null
  toolDiameterMm?: number | null
}

// ---------------------------------------------------------------------------
// Workflow connection state
// ---------------------------------------------------------------------------

export type WorkflowConnState = 'idle' | 'loading' | 'connected' | 'error'

export interface ConnectedWorkflow {
  workflowId: string
  partName: string | null
  drawingNumber: string | null
  operations: OperationSummary[]
  toolpathGroups: ToolpathLineGroup[]
  planStatus: string | null
}

// ---------------------------------------------------------------------------
// Tool pose for animation (real toolpath coordinates only)
// ---------------------------------------------------------------------------

export interface ToolPose {
  x: number
  y: number
  z: number
}

// ---------------------------------------------------------------------------
// Stock bounding box (real dimensions only)
// ---------------------------------------------------------------------------

export interface StockBbox {
  minX: number
  minY: number
  minZ: number
  maxX: number
  maxY: number
  maxZ: number
  confirmed: boolean  // USER_CONFIRMED vs SUGGESTED
}

// ---------------------------------------------------------------------------
// Simulation state (driven by /api/verification/simulate results only)
// ---------------------------------------------------------------------------

export type SimulationRunStatus = 'NOT_PERFORMED' | 'RUNNING' | 'COMPLETED' | 'FAILED'

export interface SimCheckResult {
  status: string         // PASS | FAIL | NOT_PERFORMED | INSUFFICIENT_DATA
  severity: string       // NONE | INFO | WARNING | ERROR | CRITICAL
  warnings: string[]
}

export interface SimulationState {
  runStatus: SimulationRunStatus
  toolpathId: string | null
  verificationState: string
  checks: Record<string, SimCheckResult>
  initialStockVolumeMm3: number | null
  remainingStockVolumeMm3: number | null
  removedVolumeMm3: number | null
  stockRemovalFidelity: string
  // Phase B: gouge semantics
  gougeExact: string
  gougeConservativeWarning: string
  // Phase C: stock volume label
  stockVolumeMethod: string
  approxRemainingVolumeMm3: number | null
  approxRemovedVolumeMm3: number | null
  // Phase D: missing geometry blockers
  holderGeometryRequired: boolean
  fixtureGeometryRequired: boolean
  collisionPoints: Array<[number, number, number]>
  gougePoints: Array<[number, number, number]>
  errorMessage: string | null
}

export const DEFAULT_SIMULATION_STATE: SimulationState = {
  runStatus: 'NOT_PERFORMED',
  toolpathId: null,
  verificationState: 'NOT_PERFORMED',
  checks: {},
  initialStockVolumeMm3: null,
  remainingStockVolumeMm3: null,
  removedVolumeMm3: null,
  stockRemovalFidelity: 'UNKNOWN',
  gougeExact: 'NOT_VERIFIABLE',
  gougeConservativeWarning: 'NOT_PERFORMED',
  stockVolumeMethod: 'NOT_VERIFIABLE',
  approxRemainingVolumeMm3: null,
  approxRemovedVolumeMm3: null,
  holderGeometryRequired: true,
  fixtureGeometryRequired: true,
  collisionPoints: [],
  gougePoints: [],
  errorMessage: null,
}

// ---------------------------------------------------------------------------
// Animation state (toolpath playback — real frames only)
// ---------------------------------------------------------------------------

export type AnimSpeed = 0.25 | 0.5 | 1 | 2 | 5 | 10
export const ANIM_SPEEDS: AnimSpeed[] = [0.25, 0.5, 1, 2, 5, 10]

export interface AnimationState {
  frames: Array<[number, number, number]>
  currentFrame: number
  playing: boolean
  speed: AnimSpeed
}

// ---------------------------------------------------------------------------
// Background presets (viewer appearance — NEVER stored in engineering data)
// HARD RULE 7: layout/appearance must remain separated from manufacturing records
// ---------------------------------------------------------------------------

export type BgPresetId =
  | 'dark_eng'
  | 'neutral_gray'
  | 'light_eng'
  | 'gradient_dark'
  | 'gradient_light'

export interface BackgroundPreset {
  id:            BgPresetId
  label:         string
  color:         number    // Three.js hex integer (scene.background)
  isDark:        boolean   // used to pick overlay contrast colours — MUST 18
  gridColor1:    number
  gridColor2:    number
  axisCanvasBg:  string    // CSS rgba for axis triad overlay
  axisTextColor: string    // CSS colour for axis triad labels
}

export const BACKGROUND_PRESETS: BackgroundPreset[] = [
  { id: 'dark_eng',       label: 'Dark Engineering',  color: 0x0d1117, isDark: true,  gridColor1: 0x1e2a38, gridColor2: 0x2a3a4a, axisCanvasBg: 'rgba(13,17,23,0.72)',   axisTextColor: '#e0e8f0' },
  { id: 'neutral_gray',   label: 'Neutral Gray',       color: 0x1a1f2e, isDark: true,  gridColor1: 0x252d3a, gridColor2: 0x303b4a, axisCanvasBg: 'rgba(26,31,46,0.72)',   axisTextColor: '#d0d8e8' },
  { id: 'light_eng',      label: 'Light Engineering',  color: 0xd8e0e8, isDark: false, gridColor1: 0xa8b4c0, gridColor2: 0xb8c4d0, axisCanvasBg: 'rgba(216,224,232,0.72)', axisTextColor: '#1a2030' },
  { id: 'gradient_dark',  label: 'Gradient Dark',      color: 0x111827, isDark: true,  gridColor1: 0x1f2b3a, gridColor2: 0x2a3848, axisCanvasBg: 'rgba(17,24,39,0.72)',   axisTextColor: '#dce8f4' },
  { id: 'gradient_light', label: 'Gradient Light',     color: 0xe8ecf2, isDark: false, gridColor1: 0xbcc4d0, gridColor2: 0xc8d0dc, axisCanvasBg: 'rgba(232,236,242,0.72)', axisTextColor: '#141e2e' },
]

export const DEFAULT_BG_PRESET: BackgroundPreset = BACKGROUND_PRESETS[0]!

// ---------------------------------------------------------------------------
// Part opacity (viewer — not engineering data)
// ---------------------------------------------------------------------------

export type PartOpacityPreset = 1 | 0.75 | 0.5 | 0.25
export const PART_OPACITY_PRESETS: PartOpacityPreset[] = [1, 0.75, 0.5, 0.25]

// ---------------------------------------------------------------------------
// Workspace layout
//
// UI preferences only — NEVER stored in manufacturing engineering records.
// HARD RULE 7: WorkspaceLayout must remain separated from engineering state.
// HARD RULE 8: use deterministic flex system, not arbitrary CSS positions.
// ---------------------------------------------------------------------------

export type LayoutPresetId =
  | 'MODEL' | 'DRAWING' | 'MANUFACTURING'
  | 'CAM'   | 'SIMULATION' | 'INSPECTION'

export interface WorkspaceLayout {
  leftWidth:        number          // px — Model Tree width
  rightWidth:       number          // px — Properties width
  bottomHeight:     number          // px — CAM panel height
  showModelTree:    boolean
  showProperties:   boolean
  showCamPanel:     boolean
  showStatusBar:    boolean
  collapsedLeft:    boolean
  collapsedRight:   boolean
  collapsedBottom:  boolean
  viewerMaximized:  boolean
  activePreset:     LayoutPresetId
  bgPresetId:       BgPresetId
  customBgColor:    string | null   // null = use bgPresetId
  partOpacity:      PartOpacityPreset
  savedVersion:     number
}

export const MIN_PANEL_WIDTH    = 160
export const MAX_PANEL_WIDTH    = 600
export const MIN_BOTTOM_HEIGHT  = 100
export const MAX_BOTTOM_HEIGHT  = 480
export const COLLAPSED_STRIP_W  = 32   // collapsed left/right strip width  (px)
export const COLLAPSED_STRIP_H  = 32   // collapsed bottom strip height (px)

export const DEFAULT_LAYOUT: WorkspaceLayout = {
  leftWidth:       260,
  rightWidth:      260,
  bottomHeight:    220,
  showModelTree:   true,
  showProperties:  true,
  showCamPanel:    true,
  showStatusBar:   true,
  collapsedLeft:   false,
  collapsedRight:  false,
  collapsedBottom: false,
  viewerMaximized: false,
  activePreset:    'MODEL',
  bgPresetId:      'dark_eng',
  customBgColor:   null,
  partOpacity:     1,
  savedVersion:    1,
}

// Layout presets — only affect panel visibility/size, never engineering data
export const LAYOUT_PRESETS: Record<LayoutPresetId, Partial<WorkspaceLayout>> = {
  MODEL: {
    showModelTree: true,  showProperties: true,  showCamPanel: false, showStatusBar: true,
    collapsedLeft: false, collapsedRight: false, collapsedBottom: false,
    leftWidth: 280, rightWidth: 260, bottomHeight: 220,
  },
  DRAWING: {
    showModelTree: true,  showProperties: true,  showCamPanel: false, showStatusBar: true,
    collapsedLeft: false, collapsedRight: false, collapsedBottom: false,
    leftWidth: 240, rightWidth: 240,
  },
  MANUFACTURING: {
    showModelTree: true,  showProperties: true,  showCamPanel: true,  showStatusBar: true,
    collapsedLeft: false, collapsedRight: false, collapsedBottom: false,
    leftWidth: 260, rightWidth: 260, bottomHeight: 280,
  },
  CAM: {
    showModelTree: true,  showProperties: false, showCamPanel: true,  showStatusBar: true,
    collapsedLeft: false, collapsedRight: true,  collapsedBottom: false,
    leftWidth: 260, bottomHeight: 320,
  },
  SIMULATION: {
    showModelTree: false, showProperties: true,  showCamPanel: true,  showStatusBar: true,
    collapsedLeft: true,  collapsedRight: false, collapsedBottom: false,
    rightWidth: 300, bottomHeight: 320,
  },
  INSPECTION: {
    showModelTree: true,  showProperties: true,  showCamPanel: true,  showStatusBar: true,
    collapsedLeft: false, collapsedRight: false, collapsedBottom: false,
    leftWidth: 240, rightWidth: 320, bottomHeight: 260,
  },
}

// ---------------------------------------------------------------------------
// Phase W — Layer visibility toggles
// ---------------------------------------------------------------------------

/** Canonical layer set for Phase W visibility panel. */
export type WorkspaceLayer =
  | 'PART'
  | 'TARGET'
  | 'STOCK'
  | 'MACHINED_RESULT'
  | 'TOOL'
  | 'HOLDER'
  | 'FIXTURE'
  | 'MACHINE'
  | 'TOOLPATH'
  | 'GOUGE'
  | 'REMAINING_MATERIAL'
  | 'COLLISION'

export const ALL_WORKSPACE_LAYERS: WorkspaceLayer[] = [
  'PART', 'TARGET', 'STOCK', 'MACHINED_RESULT',
  'TOOL', 'HOLDER', 'FIXTURE', 'MACHINE',
  'TOOLPATH', 'GOUGE', 'REMAINING_MATERIAL', 'COLLISION',
]

export type LayerVisibilityState = Record<WorkspaceLayer, boolean>

export const DEFAULT_LAYER_VISIBILITY: LayerVisibilityState = {
  PART: true,
  TARGET: true,
  STOCK: true,
  MACHINED_RESULT: true,
  TOOL: true,
  HOLDER: false,
  FIXTURE: true,
  MACHINE: false,
  TOOLPATH: true,
  GOUGE: true,
  REMAINING_MATERIAL: true,
  COLLISION: true,
}

// ---------------------------------------------------------------------------
// Phase U — Machine motion visualization fidelity
// ---------------------------------------------------------------------------

export type MachineMotionFidelity =
  | 'FULL_MACHINE_KINEMATICS'
  | 'PARTIAL_MACHINE_KINEMATICS'
  | 'TOOL_ONLY'
  | 'NOT_AVAILABLE'

export interface MachineDigitalTwinState {
  machineId: string | null
  architecture: string
  fidelity: MachineMotionFidelity
  currentAxisPositions: Record<string, number>  // keyed by axis label
  axisLimits: Record<string, [number, number]>  // keyed by axis label
  ready: boolean
}

export const DEFAULT_MACHINE_DIGITAL_TWIN: MachineDigitalTwinState = {
  machineId: null,
  architecture: 'UNKNOWN',
  fidelity: 'NOT_AVAILABLE',
  currentAxisPositions: {},
  axisLimits: {},
  ready: false,
}

// ---------------------------------------------------------------------------
// Phase Y — Quality mode
// ---------------------------------------------------------------------------

export type WorkspaceQualityMode = 'FAST' | 'BALANCED' | 'HIGH_FIDELITY'

const _LAYOUT_STORAGE_KEY = 'machiningpro-workspace-layout'

export function saveWorkspaceLayout(layout: WorkspaceLayout): void {
  try { localStorage.setItem(_LAYOUT_STORAGE_KEY, JSON.stringify(layout)) } catch { /* storage unavailable */ }
}

export function loadWorkspaceLayout(): WorkspaceLayout {
  try {
    const raw = localStorage.getItem(_LAYOUT_STORAGE_KEY)
    if (!raw) return { ...DEFAULT_LAYOUT }
    const p = JSON.parse(raw) as Partial<WorkspaceLayout>
    // Validate numeric fields — MUST 8: reject off-screen / invalid values
    const lw = typeof p.leftWidth    === 'number' && p.leftWidth    >= MIN_PANEL_WIDTH   && p.leftWidth    <= MAX_PANEL_WIDTH   ? p.leftWidth    : DEFAULT_LAYOUT.leftWidth
    const rw = typeof p.rightWidth   === 'number' && p.rightWidth   >= MIN_PANEL_WIDTH   && p.rightWidth   <= MAX_PANEL_WIDTH   ? p.rightWidth   : DEFAULT_LAYOUT.rightWidth
    const bh = typeof p.bottomHeight === 'number' && p.bottomHeight >= MIN_BOTTOM_HEIGHT && p.bottomHeight <= MAX_BOTTOM_HEIGHT ? p.bottomHeight : DEFAULT_LAYOUT.bottomHeight
    return { ...DEFAULT_LAYOUT, ...p, leftWidth: lw, rightWidth: rw, bottomHeight: bh }
  } catch {
    return { ...DEFAULT_LAYOUT }  // MUST 8: safe recovery from corrupt/incompatible storage
  }
}

// ---------------------------------------------------------------------------
// NC 3D Overlay state  (beta.8 Part 2)
//
// Safety:
//   NC_OVERLAY_IS_DISPATCHABLE=ALWAYS_FALSE
//   NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
//   NC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
// ---------------------------------------------------------------------------

export type NcOverlayModeUI = 'CAM_ONLY' | 'NC_ONLY' | 'CAM_VS_NC_OVERLAY' | 'DIFFERENCE_ONLY'

export type NcPlaybackSourceUI = 'CAM' | 'NC_RECONSTRUCTED'

export interface NcOverlayState {
  /** Loaded NC reconstruction result from API, or null if not run. */
  data: NcReconstructResponse | null
  /** Currently active visualization mode. */
  mode: NcOverlayModeUI
  /** Selected NC segment (1-based sequence), or null. */
  selectedSequence: number | null
  /** Highlighted NC line in text panel, or null. */
  highlightedNcLine: number | null
  /** True while API call is in progress. */
  loading: boolean
  /** Error message, or null. */
  error: string | null
  /** Playback source: CAM path or NC reconstructed path. */
  playbackSource: NcPlaybackSourceUI
  /** NC text to reconstruct (snapshot from workspace NC generation). */
  ncText: string | null
}

export const DEFAULT_NC_OVERLAY_STATE: NcOverlayState = {
  data: null,
  mode: 'CAM_VS_NC_OVERLAY',
  selectedSequence: null,
  highlightedNcLine: null,
  loading: false,
  error: null,
  playbackSource: 'CAM',
  ncText: null,
}

/** Safety: tool animation fidelity for NC overlay — always SIMPLIFIED in beta.8 */
export const NC_TOOL_ANIMATION_FIDELITY = 'SIMPLIFIED' as const

/** Build Three.js flat points array from NC segments for one line group. */
export function ncSegmentsToLinePoints(
  segments: NcSegmentOut[],
  filter?: (s: NcSegmentOut) => boolean,
): number[] {
  const pts: number[] = []
  for (const seg of segments) {
    if (filter && !filter(seg)) continue
    pts.push(
      seg.start[0], seg.start[1], seg.start[2],
      seg.end[0],   seg.end[1],   seg.end[2],
    )
  }
  return pts
}
