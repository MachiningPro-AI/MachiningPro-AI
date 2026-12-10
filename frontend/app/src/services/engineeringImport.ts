/**
 * API client for the /api/import universal engineering import endpoint.
 *
 * Sends any supported engineering file to the backend for format detection
 * and Level 0–1 parsing using the universal adapter registry.
 *
 * Used for non-PDF files; PDF files continue through drawingAnalysisApi.
 * All calls are authenticated with the stored bearer token.
 */

import { getStoredAuth } from './apiClient'

const BASE = '/api/import'

function authHeaders(): Record<string, string> {
  const token = getStoredAuth().token
  return token ? { Authorization: `Bearer ${token}` } : {}
}

/** OCC B-Rep entity tag → triangle range in the flat indices array. */
export interface MeshFaceGroup {
  entity_tag: number   // real OCC 2-D entity tag (provenance: OCC_ENTITY_TAG)
  tri_start: number    // first triangle index (0-based) in the indices array
  tri_count: number    // number of consecutive triangles
}

/** Browser-safe tessellated mesh from backend STEP/IGES processing */
export interface PreviewMesh {
  positions: number[]
  indices: number[]
  bounding_box: {
    min: [number, number, number]
    max: [number, number, number]
  }
  vertex_count: number
  triangle_count: number
  /** OCC entity-to-triangle groups (present for STEP/IGES via gmsh OCC). */
  face_groups?: MeshFaceGroup[]
}

/** CAD bounding box */
export interface CadBounds {
  xmin: number
  xmax: number
  ymin: number
  ymax: number
  zmin: number
  zmax: number
}

/** Geometry summary populated at CAD_IMPORT_LEVEL_2_GEOMETRY and above */
export interface GeometrySummary {
  parsed_geometry_count: number
  partial_geometry_count: number
  unsupported_geometry_count: number
  points: number
  lines: number
  arcs: number
  circles: number
  ellipses: number
  polylines: number
  bspline_curves: number
  planes: number
  surfaces: number
  bounds_status: 'COMPLETE' | 'PARTIAL' | 'UNAVAILABLE'
  dimensionality: '2D' | '3D'
  geometry_parse_ratio: number
}

/** Structured response from POST /api/import */
export interface ImportResult {
  // Legacy fields
  file_name: string
  format_id: string
  format_family: string
  format_family_label: string
  import_status:
    | 'SUCCESS'
    | 'PARTIAL_SUCCESS'
    | 'RECOGNIZED_ONLY'
    | 'FAILED'
    | 'UNSUPPORTED'
    | 'UNRECOGNIZED'
    | 'PARSE_ERROR'
    | 'UNKNOWN'
  capability_level: string
  entity_count: number
  has_renderable_geometry: boolean
  preview_mesh?: PreviewMesh | null
  metadata: Record<string, string | number | boolean | null>
  fidelity_events?: Array<{ class: string; description: string }>
  adapter_id?: string
  iges_diagnostics?: {
    renderable_geometry: boolean
    iges_import_status: 'COMPLETE' | 'PARTIAL' | 'NO_RENDERABLE_GEOMETRY'
    skipped_presentation_count: number
    skipped_annotation_count: number
    skipped_metadata_count: number
    unsupported_geometric_count: number
    total_skipped_non_geometric: number
    parser_status?: 'SUCCESS' | 'PARTIAL'
    cyclic_reference_count?: number
    cyclic_reference_des?: number[]
    tessellation_status?: 'SUCCESS' | 'FAILED' | 'NOT_ATTEMPTED' | 'NOT_VERIFIABLE'
    vertex_count?: number
    triangle_count?: number
  } | null
  // CAD Import Level-1 common fields
  status?: string
  format?: string
  source_file_name?: string
  file_size_bytes?: number
  units?: string | null
  bounds?: CadBounds | null
  entity_types?: Record<string, number>
  geometry_summary?: GeometrySummary | Record<string, unknown>
  unsupported_entities?: string[]
  warnings?: string[]
  errors?: string[]
}

export class ImportApiError extends Error {
  readonly status: number
  readonly code: string
  constructor(status: number, code: string) {
    super(`ImportApiError ${status}: ${code}`)
    this.status = status
    this.code = code
  }
}

/**
 * Upload a file to /api/import and return the structured ImportResult.
 * Throws ImportApiError on HTTP error responses.
 */
export async function detectAndImport(file: File): Promise<ImportResult> {
  const form = new FormData()
  form.append('file', file, file.name)

  const response = await fetch(BASE, {
    method: 'POST',
    headers: authHeaders(),
    body: form,
  })

  if (!response.ok) {
    let code = 'REQUEST_FAILED'
    try {
      const data = await response.json()
      const detail = data?.detail
      if (detail && typeof detail === 'object' && typeof detail.error_code === 'string') {
        code = detail.error_code
      }
    } catch {
      /* non-JSON error body */
    }
    throw new ImportApiError(response.status, code)
  }

  return (await response.json()) as ImportResult
}

/**
 * Render a DXF file to a PNG raster and wrap it in a single-page PDF via the
 * backend /api/import/dxf-as-pdf endpoint.  Returns a Blob (application/pdf)
 * ready to upload directly to the drawing-analysis pipeline (POST /api/drawings).
 *
 * LOCAL_ONLY — the backend uses Pillow only, no cloud, no paid API.
 * Throws ImportApiError on HTTP error responses (e.g. RENDER_FAILED if the DXF
 * contains no renderable LINE/CIRCLE/ARC/LWPOLYLINE geometry).
 */
export async function fetchDxfAsPdf(file: File): Promise<Blob> {
  const form = new FormData()
  form.append('file', file, file.name)
  const response = await fetch(`${BASE}/dxf-as-pdf`, {
    method: 'POST',
    headers: authHeaders(),
    body: form,
  })
  if (!response.ok) {
    let code = 'RENDER_FAILED'
    try {
      const data = await response.json()
      const detail = data?.detail
      if (detail && typeof detail === 'object' && typeof detail.error_code === 'string') {
        code = detail.error_code
      }
    } catch { /* non-JSON error body */ }
    throw new ImportApiError(response.status, code)
  }
  return response.blob()
}
