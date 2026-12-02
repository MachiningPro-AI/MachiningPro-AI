/**
 * WorkspaceNcVerificationPanel — NC 3D reconstruction verification panel.
 *
 * Covers Phases K, N, O of beta.8 Part 2:
 *   Phase K: NC Text ↔ 3D Linking (segment/line selection)
 *   Phase N: NC Properties Panel (selected segment details)
 *   Phase O: WCS Verification (WCS change tracking)
 *
 * Safety contract:
 *   IS_DISPATCHABLE=ALWAYS_FALSE
 *   NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
 *   NC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
 *   NC_FILE_EXECUTED=NO
 */

import React, { useState, useMemo } from 'react'
import { AlertTriangle, Info, CheckCircle2, XCircle, ChevronDown, ChevronRight } from 'lucide-react'
import { useLocale } from '../../i18n'
import type { NcOverlayState, NcOverlayModeUI } from './WorkspaceTypes'
import type { NcSegmentOut } from '../../services/nc_path'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function fmt3(v: [number, number, number]): string {
  return `(${v[0].toFixed(3)}, ${v[1].toFixed(3)}, ${v[2].toFixed(3)})`
}

function fmtMm(v: number | null): string {
  return v === null ? '—' : `${v.toFixed(4)} mm`
}

function fmtFeed(v: number | null): string {
  return v === null ? '—' : `${v.toFixed(1)} mm/min`
}

function mismatchColor(hasMismatch: boolean, v: boolean): string {
  if (!hasMismatch) return 'text-tp-text-3'
  return v ? 'text-red-400' : 'text-green-500'
}

function statusChip(status: string): React.JSX.Element {
  const colors: Record<string, string> = {
    PASS:    'bg-green-900/40 text-green-400 border-green-700/40',
    FAIL:    'bg-red-900/40 text-red-400 border-red-700/40',
    PARTIAL: 'bg-amber-900/40 text-amber-400 border-amber-700/40',
    COMPLETE: 'bg-sky-900/40 text-sky-400 border-sky-700/40',
    NOT_PERFORMED: 'bg-tp-surface-3 text-tp-text-3 border-tp-border',
  }
  const cls = colors[status] ?? 'bg-tp-surface-3 text-tp-text-3 border-tp-border'
  return (
    <span className={`inline-block px-1.5 py-0.5 rounded text-[9px] font-mono border ${cls}`}>
      {status}
    </span>
  )
}

// ---------------------------------------------------------------------------
// Stat row
// ---------------------------------------------------------------------------

function StatRow({ label, value, alert }: { label: string; value: string | number; alert?: boolean }) {
  return (
    <div className={`flex items-center justify-between py-0.5 ${alert ? 'text-red-400' : ''}`}>
      <span className="text-[10px] text-tp-text-3 truncate">{label}</span>
      <span className="text-[10px] font-mono text-tp-text ml-2 shrink-0">{value}</span>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Collapsible section
// ---------------------------------------------------------------------------

function Section({ title, children, defaultOpen = true }: { title: string; children: React.ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="border-b border-tp-border">
      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center gap-1.5 px-3 py-1.5 text-left
                   text-[10px] font-semibold uppercase tracking-widest text-tp-text-3
                   hover:text-tp-text hover:bg-tp-surface-3"
      >
        {open ? <ChevronDown size={10} /> : <ChevronRight size={10} />}
        {title}
      </button>
      {open && <div className="px-3 pb-2">{children}</div>}
    </div>
  )
}

// ---------------------------------------------------------------------------
// NC Properties panel (Phase N)
// Shows full segment properties when a segment is selected.
// ---------------------------------------------------------------------------

function NcSegmentProperties({ seg }: { seg: NcSegmentOut }) {
  const { t } = useLocale()
  const hasAnyMismatch = seg.feed_mismatch || seg.tool_mismatch ||
    seg.wcs_mismatch || seg.motion_type_mismatch || seg.arc_mismatch ||
    (seg.within_tolerance === false)

  return (
    <div className="space-y-1">
      {/* Identity */}
      <StatRow label={t('ws_ncLine')} value={seg.nc_line} />
      <StatRow label={t('ws_ncSequence')} value={seg.sequence} />
      <StatRow label={t('ws_ncMotionCode')} value={seg.motion_code} />
      <StatRow label={t('ws_ncSourceText')} value={seg.source_text} />

      {/* Geometry */}
      <div className="mt-1 pt-1 border-t border-tp-border/50">
        <StatRow label={t('ws_ncStart')} value={fmt3(seg.start)} />
        <StatRow label={t('ws_ncEnd')} value={fmt3(seg.end)} />
      </div>

      {/* Arc geometry */}
      {seg.is_arc && (
        <div className="mt-1 pt-1 border-t border-tp-border/50">
          <StatRow label={t('ws_ncArcCenter')} value={seg.arc_center ? fmt3(seg.arc_center) : '—'} />
          <StatRow label={t('ws_ncArcRadius')} value={seg.arc_radius !== null ? `${seg.arc_radius.toFixed(4)} mm` : '—'} />
          <StatRow label={t('ws_ncArcPlane')} value={seg.arc_plane ?? '—'} />
          <StatRow label="Arc Fidelity" value={seg.arc_fidelity ?? '—'} />
        </div>
      )}

      {/* Modal state */}
      <div className="mt-1 pt-1 border-t border-tp-border/50">
        <StatRow label={t('ws_ncFeed')} value={fmtFeed(seg.feed_mmpm)} />
        <StatRow label={t('ws_ncTool')} value={seg.tool_id_raw ?? '—'} />
        <StatRow label={t('ws_ncWcs')} value={seg.wcs ?? '—'} />
      </div>

      {/* Deviation */}
      {seg.position_deviation_mm !== null && (
        <div className="mt-1 pt-1 border-t border-tp-border/50">
          <StatRow
            label={t('ws_ncPositionDev')}
            value={fmtMm(seg.position_deviation_mm)}
            alert={seg.within_tolerance === false}
          />

          {hasAnyMismatch && (
            <div className="mt-1 space-y-0.5">
              <span className="text-[9px] text-tp-text-3 uppercase tracking-wider">
                {t('ws_ncMismatchState')}
              </span>
              <div className="grid grid-cols-2 gap-x-2">
                {[
                  { key: 'ws_ncMismatch_pos',        v: seg.within_tolerance === false },
                  { key: 'ws_ncMismatch_feed',        v: seg.feed_mismatch },
                  { key: 'ws_ncMismatch_tool',        v: seg.tool_mismatch },
                  { key: 'ws_ncMismatch_wcs',         v: seg.wcs_mismatch },
                  { key: 'ws_ncMismatch_motionType',  v: seg.motion_type_mismatch },
                  { key: 'ws_ncMismatch_arc',         v: seg.arc_mismatch },
                ].map(({ key, v }) => (
                  <div key={key} className="flex items-center gap-1">
                    {v
                      ? <XCircle size={8} className="text-red-400 shrink-0" aria-hidden="true" />
                      : <CheckCircle2 size={8} className="text-green-500/50 shrink-0" aria-hidden="true" />
                    }
                    <span className={`text-[9px] ${mismatchColor(true, v)}`}>{t(key as Parameters<typeof t>[0])}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      <div className="mt-1 pt-1 border-t border-tp-border/50">
        <StatRow label="Provenance" value={seg.provenance} />
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Segment list row
// ---------------------------------------------------------------------------

function SegmentRow({
  seg,
  isSelected,
  onClick,
}: {
  seg: NcSegmentOut
  isSelected: boolean
  onClick: () => void
}) {
  const hasDeviation = seg.position_deviation_mm !== null && seg.within_tolerance === false
  const hasOtherMismatch = seg.feed_mismatch || seg.tool_mismatch || seg.wcs_mismatch ||
    seg.motion_type_mismatch || seg.arc_mismatch

  let rowBg = isSelected ? 'bg-tp-accent/10' : 'hover:bg-tp-surface-3'
  let textColor = seg.is_rapid ? 'text-amber-400' : 'text-sky-400'
  if (hasDeviation || hasOtherMismatch) textColor = 'text-red-400'

  // Icon badge for mismatch type (not color-only — uses icon + text)
  const badges: string[] = []
  if (hasDeviation) badges.push('POS')
  if (seg.feed_mismatch) badges.push('FD')
  if (seg.tool_mismatch) badges.push('TL')
  if (seg.wcs_mismatch) badges.push('WCS')
  if (seg.motion_type_mismatch) badges.push('MT')
  if (seg.arc_mismatch) badges.push('ARC')

  return (
    <button
      type="button"
      onClick={onClick}
      className={`w-full flex items-center gap-1.5 px-2 py-0.5 text-left ${rowBg}`}
      aria-pressed={isSelected}
    >
      {/* Mismatch indicator icon */}
      {badges.length > 0
        ? <XCircle size={9} className="text-red-400 shrink-0" aria-label="Mismatch" />
        : <span className="w-[9px] shrink-0" aria-hidden="true" />
      }
      <span className={`text-[9px] font-mono w-7 shrink-0 ${textColor}`}>{seg.motion_code}</span>
      <span className="text-[9px] text-tp-text-3 w-10 shrink-0">L{seg.nc_line}</span>
      <span className="text-[9px] text-tp-text-2 truncate flex-1 font-mono">
        {seg.end[0].toFixed(2)},{seg.end[1].toFixed(2)},{seg.end[2].toFixed(2)}
      </span>
      {badges.length > 0 && (
        <span className="text-[8px] text-red-400 shrink-0 font-mono">{badges.join(' ')}</span>
      )}
    </button>
  )
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

export interface WorkspaceNcVerificationPanelProps {
  ncOverlay: NcOverlayState
  overlayMode: NcOverlayModeUI
  onOverlayModeChange: (mode: NcOverlayModeUI) => void
  onSelectSequence: (seq: number | null) => void
  onRunReconstruct: () => void
  ncTextAvailable: boolean
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function WorkspaceNcVerificationPanel({
  ncOverlay,
  overlayMode,
  onOverlayModeChange,
  onSelectSequence,
  onRunReconstruct,
  ncTextAvailable,
}: WorkspaceNcVerificationPanelProps) {
  const { t } = useLocale()
  const { data, loading, error, selectedSequence } = ncOverlay

  const selectedSeg = useMemo(() => {
    if (!data || selectedSequence === null) return null
    return data.nc_segments.find(s => s.sequence === selectedSequence) ?? null
  }, [data, selectedSequence])

  // Overlay mode options
  const modes: Array<{ value: NcOverlayModeUI; labelKey: Parameters<typeof t>[0] }> = [
    { value: 'CAM_ONLY',          labelKey: 'ws_ncOverlayModeCAM' },
    { value: 'NC_ONLY',           labelKey: 'ws_ncOverlayModeNC' },
    { value: 'CAM_VS_NC_OVERLAY', labelKey: 'ws_ncOverlayModeBoth' },
    { value: 'DIFFERENCE_ONLY',   labelKey: 'ws_ncOverlayModeDiff' },
  ]

  return (
    <div className="flex flex-col h-full overflow-hidden text-[11px]">

      {/* Safety banner */}
      <div className="shrink-0 flex items-start gap-1.5 px-3 py-2
                      bg-amber-950/30 border-b border-amber-700/30 text-amber-400">
        <AlertTriangle size={10} className="mt-0.5 shrink-0" aria-hidden="true" />
        <span className="text-[9px] leading-tight">{t('ws_ncSafetyNote')}</span>
      </div>

      {/* Overlay mode selector (Phase I) */}
      <div className="shrink-0 px-3 py-2 border-b border-tp-border">
        <div className="text-[9px] text-tp-text-3 uppercase tracking-wider mb-1.5">
          {t('ws_ncOverlayMode')}
        </div>
        <div className="grid grid-cols-2 gap-1">
          {modes.map(m => (
            <button
              key={m.value}
              type="button"
              onClick={() => onOverlayModeChange(m.value)}
              className={`text-[9px] px-2 py-1 rounded border text-left transition-colors
                ${overlayMode === m.value
                  ? 'bg-tp-accent/15 border-tp-accent/40 text-tp-accent-light'
                  : 'border-tp-border text-tp-text-3 hover:border-tp-accent/30 hover:text-tp-text'
                }`}
            >
              {t(m.labelKey)}
            </button>
          ))}
        </div>
      </div>

      {/* Run button */}
      <div className="shrink-0 px-3 py-2 border-b border-tp-border flex items-center gap-2">
        <button
          type="button"
          onClick={onRunReconstruct}
          disabled={loading || !ncTextAvailable}
          className="flex-1 text-[10px] px-3 py-1.5 rounded bg-tp-accent/15 border border-tp-accent/30
                     text-tp-accent-light hover:bg-tp-accent/25 disabled:opacity-40
                     disabled:cursor-not-allowed transition-colors"
        >
          {loading ? t('ws_ncReconstructing') : t('ws_ncRunReconstruct')}
        </button>
        {data && statusChip(data.parser_status)}
      </div>

      {/* Error */}
      {error && (
        <div className="shrink-0 px-3 py-2 bg-red-950/30 border-b border-red-700/30">
          <div className="flex items-start gap-1.5">
            <XCircle size={10} className="text-red-400 mt-0.5 shrink-0" aria-hidden="true" />
            <span className="text-[9px] text-red-400">{t('ws_ncReconstructError')}: {error}</span>
          </div>
        </div>
      )}

      {/* Not run yet */}
      {!data && !loading && !error && (
        <div className="flex-1 flex items-center justify-center px-4">
          <div className="text-center space-y-2">
            <Info size={20} className="text-tp-text-3 mx-auto" aria-hidden="true" />
            <p className="text-[10px] text-tp-text-3">{t('ws_ncNotPerformed')}</p>
          </div>
        </div>
      )}

      {/* Results */}
      {data && (
        <div className="flex-1 overflow-y-auto">

          {/* Diff summary (Phase G) */}
          {data.diff ? (
            <Section title={t('ws_ncDiffSummary')}>
              <StatRow label={t('ws_ncMaxDev')} value={fmtMm(data.diff.max_position_deviation_mm)} alert={data.diff.position_mismatch_count > 0} />
              <StatRow label={t('ws_ncMeanDev')} value={fmtMm(data.diff.mean_position_deviation_mm)} />
              <StatRow label={t('ws_ncRmsDev')} value={fmtMm(data.diff.rms_position_deviation_mm)} />
              <StatRow label={t('ws_ncFeedMismatch')} value={data.diff.feed_mismatch_count} alert={data.diff.feed_mismatch_count > 0} />
              <StatRow label={t('ws_ncToolMismatch')} value={data.diff.tool_mismatch_count} alert={data.diff.tool_mismatch_count > 0} />
              <StatRow label={t('ws_ncWcsMismatch')} value={data.diff.wcs_mismatch_count} alert={data.diff.wcs_mismatch_count > 0} />
              <StatRow label={t('ws_ncMotionMismatch')} value={data.diff.motion_type_mismatch_count} alert={data.diff.motion_type_mismatch_count > 0} />
              <StatRow label={t('ws_ncArcMismatch')} value={data.diff.arc_mismatch_count} alert={data.diff.arc_mismatch_count > 0} />
              <div className="mt-1 flex items-center gap-1.5">
                <span className="text-[9px] text-tp-text-3">Status:</span>
                {statusChip(data.diff.status)}
              </div>
            </Section>
          ) : (
            <div className="px-3 py-2 border-b border-tp-border">
              <div className="flex items-start gap-1.5">
                <Info size={9} className="text-tp-text-3 mt-0.5 shrink-0" aria-hidden="true" />
                <span className="text-[9px] text-tp-text-3">{t('ws_ncDiffNotAvail')}</span>
              </div>
            </div>
          )}

          {/* WCS changes (Phase O) */}
          <Section title={`${t('ws_ncWcsChanges')} (${data.wcs_change_count})`} defaultOpen={data.wcs_change_count > 0}>
            {data.wcs_changes.length === 0 ? (
              <span className="text-[9px] text-tp-text-3">No WCS changes detected</span>
            ) : (
              <div className="space-y-0.5">
                {data.wcs_changes.map(c => (
                  <div key={c.sequence} className="flex items-center gap-1.5 text-[9px]">
                    <span className="font-mono text-tp-text-3 w-14 shrink-0">L{c.nc_line}</span>
                    <span className="text-tp-text-3">{c.from_wcs ?? 'none'}</span>
                    <span className="text-tp-text-3">→</span>
                    <span className="font-mono text-sky-400">{c.to_wcs}</span>
                  </div>
                ))}
              </div>
            )}
          </Section>

          {/* Limitations */}
          {data.limitations.length > 0 && (
            <Section title="Limitations" defaultOpen={false}>
              <div className="space-y-0.5">
                {data.limitations.map((lim, i) => (
                  <div key={i} className="flex items-start gap-1">
                    <span className="text-tp-text-3 mt-0.5">•</span>
                    <span className="text-[9px] text-tp-text-3">{lim}</span>
                  </div>
                ))}
              </div>
            </Section>
          )}

          {/* NC Segment list (Phase K) */}
          <Section title={`${t('ws_ncSegments')} (${data.total_segment_count})`}>
            <div className="space-y-0 -mx-3">
              {data.nc_segments.map(seg => (
                <SegmentRow
                  key={seg.sequence}
                  seg={seg}
                  isSelected={seg.sequence === selectedSequence}
                  onClick={() => onSelectSequence(
                    seg.sequence === selectedSequence ? null : seg.sequence
                  )}
                />
              ))}
            </div>
          </Section>

          {/* NC Segment properties (Phase N) */}
          {selectedSeg && (
            <Section title={t('ws_ncSelectedSegment')}>
              <NcSegmentProperties seg={selectedSeg} />
            </Section>
          )}

        </div>
      )}
    </div>
  )
}
