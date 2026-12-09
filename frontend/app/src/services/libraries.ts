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
  const r = await api.get<LibraryHub>('/api/libraries/')
  return r.data
}

export async function fetchLibrarySummary(): Promise<LibrarySummary> {
  const r = await api.get<LibrarySummary>('/api/libraries/summary')
  return r.data
}

export async function fetchLibraryDetail(libraryType: string): Promise<LibraryRecord> {
  const r = await api.get<LibraryRecord>(`/api/libraries/${libraryType}`)
  return r.data
}
