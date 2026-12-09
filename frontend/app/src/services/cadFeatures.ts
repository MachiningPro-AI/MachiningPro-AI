import api from './apiClient'

// ---------------------------------------------------------------------------
// Request / Response types
// ---------------------------------------------------------------------------

export interface AnalyzeCadRequest {
  file_name: string
  content_b64: string
  source_id?: string
  drawing_session_id?: string
}

export interface AnalyzeCadResponse {
  session_id: string
  source_id: string
  status: string
  format_id?: string
  face_count: number
  body_count: number
  feature_count: number
  pattern_count: number
  warnings: string[]
  entity_counts?: Record<string, number>
  geometry_entity_count?: number
  annotation_entity_count?: number
  block_insert_support?: string
}

export interface ManufacturingFeatureOut {
  feature_id: string
  feature_type: string
  confidence: string
  recognition_method: string    // backend field name
  method?: string               // alias kept for backward compat
  diameter_mm: number | null
  radius_mm: number | null
  depth_mm: number | null
  surface_type: string | null
  source_face_ids: string[]
  axis_count: string | null
  warnings?: string[]
  requires_review?: boolean
}

export interface FeaturesResponse {
  session_id: string
  total: number
  features: ManufacturingFeatureOut[]
}

export interface PatternOut {
  pattern_id: string
  pattern_type: string
  feature_ids: string[]
  count: number
  description: string
}

export interface PatternsResponse {
  session_id: string
  total: number
  patterns: PatternOut[]
}

export interface FusionStatusResponse {
  session_id: string
  fusion_available: boolean
  message: string
  fusion_id?: string
  completeness?: string
  cad_only_count?: number
  drawing_only_count?: number
  unresolved_count?: number
  auto_matched_count?: number
}

export interface ConfirmFeatureResponse {
  session_id: string
  feature_id: string
  status: string
  message: string
}

export interface ConfirmWithDimensionRequest {
  user_id?: string
  feature_type_override?: string | null
  depth_mm?: number | null
  width_mm?: number | null
  review_notes?: string | null
}

export interface ConfirmWithDimensionResponse {
  session_id: string
  feature_id: string
  status: string
  user_id: string
  confidence: string
  feature_type: string
  depth_mm: number | null
  width_mm: number | null
  type_changed: boolean
  depth_supplied: boolean
  width_supplied: boolean
  dimension_provenance: string
  review_notes: string | null
  feature: ManufacturingFeatureOut
}

export interface RejectFeatureResponse {
  session_id: string
  feature_id: string
  status: string
  message: string
}

// ---------------------------------------------------------------------------
// API functions
// ---------------------------------------------------------------------------

export async function analyzeCad(req: AnalyzeCadRequest): Promise<AnalyzeCadResponse> {
  return api<AnalyzeCadResponse>('/cad-features/analyze', {
    method: 'POST',
    body: JSON.stringify(req),
  })
}

export async function getCadSession(sessionId: string): Promise<AnalyzeCadResponse> {
  return api<AnalyzeCadResponse>(`/cad-features/${encodeURIComponent(sessionId)}`)
}

export async function getCadFeatures(sessionId: string): Promise<FeaturesResponse> {
  return api<FeaturesResponse>(`/cad-features/${encodeURIComponent(sessionId)}/features`)
}

export async function getCadPatterns(sessionId: string): Promise<PatternsResponse> {
  return api<PatternsResponse>(`/cad-features/${encodeURIComponent(sessionId)}/patterns`)
}

export async function getFusionStatus(sessionId: string): Promise<FusionStatusResponse> {
  return api<FusionStatusResponse>(`/cad-features/${encodeURIComponent(sessionId)}/fusion`)
}

export async function confirmFeature(
  sessionId: string,
  featureId: string,
  userId: string,
): Promise<ConfirmFeatureResponse> {
  return api<ConfirmFeatureResponse>(
    `/cad-features/${encodeURIComponent(sessionId)}/features/${encodeURIComponent(featureId)}/confirm`,
    {
      method: 'POST',
      body: JSON.stringify({ user_id: userId }),
    },
  )
}

export async function rejectFeature(
  sessionId: string,
  featureId: string,
): Promise<RejectFeatureResponse> {
  return api<RejectFeatureResponse>(
    `/cad-features/${encodeURIComponent(sessionId)}/features/${encodeURIComponent(featureId)}/reject`,
    { method: 'POST', body: JSON.stringify({}) },
  )
}

export async function confirmFeatureWithDimension(
  sessionId: string,
  featureId: string,
  req: ConfirmWithDimensionRequest,
): Promise<ConfirmWithDimensionResponse> {
  return api<ConfirmWithDimensionResponse>(
    `/cad-features/${encodeURIComponent(sessionId)}/features/${encodeURIComponent(featureId)}/confirm-with-dimension`,
    { method: 'POST', body: JSON.stringify({ user_id: 'engineer', ...req }) },
  )
}

// Phase J: viewer geometry data
export async function getViewerData(sessionId: string): Promise<ViewerData> {
  return api<ViewerData>(
    `/cad-features/${encodeURIComponent(sessionId)}/viewer-data`,
  )
}

export interface ViewerData {
  viewer_ready: boolean
  format: string
  body_count: number
  surface_count: number
  edge_count: number
  bbox_min: [number, number, number] | null
  bbox_max: [number, number, number] | null
  faces: Array<{
    tag: number
    surface_class: string
    bbox_min: [number, number, number]
    bbox_max: [number, number, number]
    normal: [number, number, number]
    has_circular_boundary: boolean
  }>
  note: string
}
