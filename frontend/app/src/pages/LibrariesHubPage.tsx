import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useLocale } from '../i18n/index'
import api from '../services/apiClient'

// ── Types ─────────────────────────────────────────────────────────────────────

interface LibraryRecord {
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

interface LibraryHub {
  version: string
  total_libraries: number
  active_libraries: number
  total_records: number
  libraries: LibraryRecord[]
}

// ── Status helpers ────────────────────────────────────────────────────────────

type StatusVariant = 'active' | 'preview' | 'engineering' | 'partial' | 'unavailable'

function statusVariant(status: string): StatusVariant {
  switch (status) {
    case 'ACTIVE': return 'active'
    case 'PREVIEW': return 'preview'
    case 'ENGINEERING_PREVIEW': return 'engineering'
    case 'PARTIAL': return 'partial'
    default: return 'unavailable'
  }
}

const STATUS_LABEL: Record<StatusVariant, string> = {
  active: 'Active',
  preview: 'Preview',
  engineering: 'Engineering Preview',
  partial: 'Partial',
  unavailable: 'Not Available',
}

const STATUS_CLASSES: Record<StatusVariant, string> = {
  active:
    'bg-green-900/30 text-green-300 border border-green-800/50',
  preview:
    'bg-blue-900/30 text-blue-300 border border-blue-800/50',
  engineering:
    'bg-yellow-900/30 text-yellow-300 border border-yellow-800/50',
  partial:
    'bg-orange-900/30 text-orange-300 border border-orange-800/50',
  unavailable:
    'bg-[var(--tp-surface-3)] text-[var(--tp-text-3)] border border-[var(--tp-border)]',
}

// ── Shared primitives ─────────────────────────────────────────────────────────

function StatusBadge({ status }: { status: string }) {
  const v = statusVariant(status)
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wide ${STATUS_CLASSES[v]}`}>
      {STATUS_LABEL[v]}
    </span>
  )
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <div className="text-[10px] font-semibold uppercase tracking-widest text-[var(--tp-text-3)] mb-3">
      {children}
    </div>
  )
}

function StatTile({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-[var(--tp-surface)] border border-[var(--tp-border)] rounded-lg px-4 py-3 flex flex-col gap-1 min-w-0">
      <div className="text-2xl font-semibold text-[var(--tp-text)] tabular-nums">{value}</div>
      <div className="text-[11px] text-[var(--tp-text-2)] uppercase tracking-wide">{label}</div>
    </div>
  )
}

// ── Library card ──────────────────────────────────────────────────────────────

function LibraryCard({
  lib,
  onNavigate,
}: {
  lib: LibraryRecord
  onNavigate: (path: string) => void
}) {
  const v = statusVariant(lib.status)
  const isNavigable = lib.frontend_path !== null && v !== 'unavailable'
  const isActive = v === 'active' || v === 'preview' || v === 'partial' || v === 'engineering'

  return (
    <div
      className={`bg-[var(--tp-surface)] border rounded-lg p-4 flex flex-col gap-3 transition-colors
        ${isNavigable ? 'border-[var(--tp-border)] hover:border-[var(--tp-accent-light)] cursor-pointer' : 'border-[var(--tp-border)] opacity-70'}
      `}
      onClick={() => {
        if (isNavigable && lib.frontend_path) onNavigate(lib.frontend_path)
      }}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-sm font-semibold text-[var(--tp-text)] truncate">
            {lib.display_name}
          </div>
          <div className="text-xs text-[var(--tp-text-2)] mt-0.5 line-clamp-2">
            {lib.description}
          </div>
        </div>
        <StatusBadge status={lib.status} />
      </div>

      {/* Stats row */}
      {isActive && (
        <div className="flex gap-3 text-xs">
          {lib.record_count > 0 ? (
            <div className="flex flex-col">
              <span className="text-base font-semibold text-[var(--tp-text)] tabular-nums">
                {lib.record_count}
              </span>
              <span className="text-[var(--tp-text-3)] uppercase tracking-wide text-[10px]">
                records
              </span>
            </div>
          ) : (
            <div className="flex flex-col">
              <span className="text-base font-semibold text-[var(--tp-text-3)] tabular-nums">—</span>
              <span className="text-[var(--tp-text-3)] uppercase tracking-wide text-[10px]">
                {lib.persistence === 'COMPUTED' ? 'computed' : 'records'}
              </span>
            </div>
          )}

          {/* ISO groups if present */}
          {lib.metadata?.iso_groups && Array.isArray(lib.metadata.iso_groups) && (
            <div className="flex items-center gap-1 ml-2">
              {(lib.metadata.iso_groups as string[]).map((g) => (
                <span key={g} className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-[var(--tp-surface-3)] text-[var(--tp-text-2)]">
                  ISO {g}
                </span>
              ))}
            </div>
          )}

          {/* Manufacturer count if present */}
          {typeof lib.metadata?.manufacturers === 'number' && lib.metadata.manufacturers > 0 && (
            <div className="flex flex-col ml-auto">
              <span className="text-base font-semibold text-[var(--tp-text)] tabular-nums">
                {lib.metadata.manufacturers as number}
              </span>
              <span className="text-[var(--tp-text-3)] uppercase tracking-wide text-[10px]">
                mfr.
              </span>
            </div>
          )}
        </div>
      )}

      {/* Provenance */}
      <div className="text-[10px] text-[var(--tp-text-3)] uppercase tracking-wide font-medium">
        {lib.provenance_status.replace(/_/g, ' ')}
      </div>

      {/* Limitations (first one only) */}
      {lib.limitations.length > 0 && (
        <div className="text-[10px] text-[var(--tp-warn)] bg-[var(--tp-warn-muted)] border border-[var(--tp-warn)]/30 rounded px-2 py-1 line-clamp-2">
          {lib.limitations[0]}
        </div>
      )}

      {/* Navigate CTA */}
      {isNavigable && (
        <div className="text-[10px] text-[var(--tp-accent-light)] mt-auto">
          Open catalog →
        </div>
      )}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function LibrariesHubPage() {
  const { t } = useLocale()
  const navigate = useNavigate()
  const [hub, setHub] = useState<LibraryHub | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [activeFilter, setActiveFilter] = useState<string>('ALL')

  useEffect(() => {
    setLoading(true)
    setError(null)
    api
      .get<LibraryHub>('/api/libraries/')
      .then((r) => {
        setHub(r.data)
      })
      .catch((e) => {
        setError(e?.message ?? 'Failed to load library hub')
      })
      .finally(() => setLoading(false))
  }, [])

  const statusFilters = ['ALL', 'ACTIVE', 'PREVIEW', 'ENGINEERING_PREVIEW', 'PARTIAL', 'NOT_AVAILABLE']

  const filtered = hub?.libraries.filter((l) =>
    activeFilter === 'ALL' ? true : l.status === activeFilter
  ) ?? []

  if (loading) {
    return (
      <div className="h-full overflow-y-auto p-6">
        <div className="text-sm text-[var(--tp-text-2)]">Loading library hub…</div>
      </div>
    )
  }

  if (error || !hub) {
    return (
      <div className="h-full overflow-y-auto p-6">
        <div className="text-sm text-[var(--tp-warn)]">
          {error ?? 'Library hub unavailable'}
        </div>
      </div>
    )
  }

  const activeCatalogLibs = hub.libraries.filter(
    (l) => l.status === 'ACTIVE' || l.status === 'PREVIEW'
  )
  const previewLibs = hub.libraries.filter(
    (l) => l.status === 'ENGINEERING_PREVIEW' || l.status === 'PARTIAL'
  )
  const unavailableLibs = hub.libraries.filter((l) => l.status === 'NOT_AVAILABLE')

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="max-w-5xl">
        {/* Page header */}
        <div className="mb-6">
          <div className="text-[10px] font-semibold uppercase tracking-widest text-[var(--tp-accent-light)] mb-1">
            {t('nav_libraries')}
          </div>
          <h1 className="text-xl font-semibold text-[var(--tp-text)] mb-1">
            Engineering Library Hub
          </h1>
          <p className="text-sm text-[var(--tp-text-2)]">
            Canonical manufacturing data sources connected to the MachiningPro AI workflow.
          </p>
        </div>

        {/* Summary tiles */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
          <StatTile label="Total libraries" value={hub.total_libraries} />
          <StatTile label="Active catalogs" value={hub.active_libraries} />
          <StatTile label="Total records" value={hub.total_records.toLocaleString()} />
          <StatTile label="Version" value={hub.version} />
        </div>

        {/* Filter bar */}
        <div className="flex flex-wrap gap-2 mb-5">
          {statusFilters.map((f) => {
            const count =
              f === 'ALL'
                ? hub.libraries.length
                : hub.libraries.filter((l) => l.status === f).length
            if (count === 0 && f !== 'ALL') return null
            return (
              <button
                key={f}
                onClick={() => setActiveFilter(f)}
                className={`px-3 py-1 rounded text-xs font-medium transition-colors
                  ${activeFilter === f
                    ? 'bg-[var(--tp-accent-light)] text-[var(--tp-bg)] font-semibold'
                    : 'bg-[var(--tp-surface)] border border-[var(--tp-border)] text-[var(--tp-text-2)] hover:border-[var(--tp-accent-light)]'
                  }`}
              >
                {f === 'ALL' ? 'All' : STATUS_LABEL[statusVariant(f)]}
                <span className="ml-1.5 tabular-nums opacity-70">{count}</span>
              </button>
            )
          })}
        </div>

        {activeFilter === 'ALL' ? (
          <>
            {/* Active / Preview catalogs */}
            {activeCatalogLibs.length > 0 && (
              <div className="mb-6">
                <SectionLabel>Active Catalogs</SectionLabel>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {activeCatalogLibs.map((lib) => (
                    <LibraryCard key={lib.library_type} lib={lib} onNavigate={navigate} />
                  ))}
                </div>
              </div>
            )}

            {/* Engineering Preview */}
            {previewLibs.length > 0 && (
              <div className="mb-6">
                <SectionLabel>Engineering Preview</SectionLabel>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {previewLibs.map((lib) => (
                    <LibraryCard key={lib.library_type} lib={lib} onNavigate={navigate} />
                  ))}
                </div>
              </div>
            )}

            {/* Not Available */}
            {unavailableLibs.length > 0 && (
              <div className="mb-6">
                <SectionLabel>Planned — Not Yet Available</SectionLabel>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {unavailableLibs.map((lib) => (
                    <LibraryCard key={lib.library_type} lib={lib} onNavigate={navigate} />
                  ))}
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {filtered.map((lib) => (
              <LibraryCard key={lib.library_type} lib={lib} onNavigate={navigate} />
            ))}
          </div>
        )}

        {/* Footer note */}
        <div className="mt-6 text-[10px] text-[var(--tp-text-3)] border-t border-[var(--tp-border)] pt-4">
          All library data is sourced from canonical MachiningPro AI manufacturing databases.
          No fabricated specifications. Provenance documented per record.
          Version {hub.version}.
        </div>
      </div>
    </div>
  )
}
