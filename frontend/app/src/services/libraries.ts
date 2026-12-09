import api from './apiClient'

export interface LibraryRecord {
  library_type: string
  display_name: string
  description: string
  status: string
  record_count: number
  source_module: string
  persistence: string
  api_prefix: string | null
  frontend_path: string | null
  provenance: string
  provenance_status: string
  tags: string[]
  metadata: Record<string, unknown>
  limitations: string[]
}

export interface LibraryHub {
  version: string
  total_libraries: number
  active_libraries: number
  total_records: number
  libraries: LibraryRecord[]
}

export interface LibrarySummary {
  version: string
  total_libraries: number
  total_records: number
  by_status: Record<string, number>
  library_types: Array<{
    library_type: string
    display_name: string
    status: string
    record_count: number
    api_prefix: string | null
    frontend_path: string | null
  }>
}

export async function fetchLibraryHub(): Promise<LibraryHub> {
  return await api<LibraryHub>('/libraries/')
}

export async function fetchLibrarySummary(): Promise<LibrarySummary> {
  return await api<LibrarySummary>('/libraries/summary')
}

export async function fetchLibraryDetail(libraryType: string): Promise<LibraryRecord> {
  return await api<LibraryRecord>(`/libraries/${libraryType}`)
}

// Extended library services -- Part 2 Phases W-AL

export interface StandardRecord {
  standard_id: string
  organization: string
  standard_number: string
  title: string
  edition: string
  year: number
  domain: string
  scope_summary: string
  related_modules: string[]
  source_reference: string
  validation_status: string
  limitations: string[]
  note: string
}

export interface CostRecord {
  cost_record_id: string
  cost_type: string
  scope: string
  provenance: string
  rate: number
  unit: string
  currency: string
  machine_id: string | null
  material_id: string | null
  tool_id: string | null
  labor_category: string | null
  valid_from: string | null
  valid_to: string | null
  source: string
  note: string
  created_at: string
  updated_at: string
  active: boolean
}

export interface RfqRecord {
  rfq_id: string
  part_id: string | null
  drawing_id: string | null
  quantity: number | null
  material: string | null
  process: string | null
  machine: string | null
  setup_time_h: number | string
  cycle_time_min: number | string
  material_cost: number | string
  machine_cost: number | string
  labor_cost: number | string
  tooling_cost: number | string
  quality_cost: number | string
  other_cost: number | string
  overhead_pct: number | string
  margin_pct: number | string
  total_cost: number | string
  quote_price: number | string
  currency: string
  assumptions: string[]
  validity_days: number | null
  note: string
}

export interface UserLibraryRecord {
  record_id: string
  owner: string
  kind: string
  category: string
  name: string
  data: Record<string, unknown>
  source_canonical_id: string | null
  provenance: string
  validation_status: string
  validation_errors: string[]
  created_at: string
  updated_at: string
  active: boolean
}

export interface ImportResult {
  total_rows: number
  valid_rows: number
  invalid_rows: number
  parse_error: string | null
  rows: Array<{ row_index: number; valid: boolean; errors: string[]; name: string }>
  committed: boolean
  committed_ids: string[]
}

// Standards

export async function fetchStandards(): Promise<{ total: number; standards: StandardRecord[]; note: string }> {
  return await api<{ total: number; standards: StandardRecord[]; note: string }>('/standards/')
}

export async function fetchStandardsSummary(): Promise<{
  total: number
  by_domain: Record<string, number>
  by_validation_status: Record<string, number>
  domains: string[]
}> {
  return await api<{ total: number; by_domain: Record<string, number>; by_validation_status: Record<string, number>; domains: string[] }>('/standards/summary')
}

export async function fetchStandardRelationships(): Promise<{
  relationship_count: number
  relationships: Record<string, StandardRecord[]>
  note: string
}> {
  return await api<{ relationship_count: number; relationships: Record<string, StandardRecord[]>; note: string }>('/standards/relationships')
}

// Cost data

export async function fetchCostData(scope?: string): Promise<{ total: number; records: CostRecord[]; note: string }> {
  const params = scope ? { scope } : {}
  const qs = params ? '?' + new URLSearchParams(params as Record<string,string>).toString() : ''
  return await api<{ total: number; records: CostRecord[]; note: string }>(`/cost-data/${qs}`)
}

export async function fetchCostSummary(): Promise<{
  total: number; by_scope: Record<string, number>; by_cost_type: Record<string, number>; canonical_records_read_only: boolean
}> {
  return await api<{ total: number; by_scope: Record<string, number>; by_cost_type: Record<string, number>; canonical_records_read_only: boolean }>('/cost-data/summary')
}

export async function createCostRecord(body: {
  scope: string; cost_type: string; rate: number; unit: string; currency: string
  machine_id?: string; note?: string; source?: string
}): Promise<CostRecord> {
  return await api<CostRecord>('/cost-data/', { method: 'POST', body: JSON.stringify(body) })
}

export async function deleteCostRecord(id: string): Promise<void> {
  await api<void>(`/cost-data/${id}`, { method: 'DELETE' })
}

// RFQ

export async function fetchRfqs(): Promise<{ total: number; rfqs: RfqRecord[] }> {
  return await api<{ total: number; rfqs: RfqRecord[] }>('/rfq/')
}

export async function createRfq(body: Partial<RfqRecord>): Promise<RfqRecord> {
  return await api<RfqRecord>('/rfq/', { method: 'POST', body: JSON.stringify(body) })
}

export async function deleteRfq(rfq_id: string): Promise<void> {
  await api<void>(`/rfq/${rfq_id}`, { method: 'DELETE' })
}

// User / Company library

export async function fetchUserLibraryRecords(params?: {
  owner?: string; category?: string
}): Promise<{ total: number; records: UserLibraryRecord[]; supported_categories: string[] }> {
  const qs2 = params ? '?' + new URLSearchParams(params as Record<string,string>).toString() : ''
  return await api<{ total: number; records: UserLibraryRecord[]; supported_categories: string[] }>(`/user-library/${qs2}`)
}

export async function createUserLibraryRecord(body: {
  owner: string; category: string; name: string; data: Record<string, unknown>
  kind?: string; source_canonical_id?: string
}): Promise<UserLibraryRecord> {
  return await api<UserLibraryRecord>('/user-library/', { method: 'POST', body: JSON.stringify(body) })
}

export async function updateUserLibraryRecord(
  id: string,
  body: { name?: string; data?: Record<string, unknown>; active?: boolean }
): Promise<UserLibraryRecord> {
  return await api<UserLibraryRecord>(`/user-library/${id}`, { method: 'PUT', body: JSON.stringify(body) })
}

export async function deleteUserLibraryRecord(id: string): Promise<void> {
  await api<void>(`/user-library/${id}`, { method: 'DELETE' })
}

export async function importUserLibraryRecords(body: {
  content: string; fmt: string; category: string; owner: string; commit: boolean
}): Promise<ImportResult> {
  return await api<ImportResult>('/user-library/import', { method: 'POST', body: JSON.stringify(body) })
}

export function exportUserLibraryUrl(params: {
  fmt: string; owner?: string; category?: string; only_valid?: boolean
}): string {
  const qs = new URLSearchParams()
  qs.set('fmt', params.fmt)
  if (params.owner) qs.set('owner', params.owner)
  if (params.category) qs.set('category', params.category)
  if (params.only_valid !== undefined) qs.set('only_valid', String(params.only_valid))
  return `/api/user-library/export?${qs.toString()}`
}
