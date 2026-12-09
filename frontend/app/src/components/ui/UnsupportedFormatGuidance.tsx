/**
 * UnsupportedFormatGuidance — actionable offline conversion guidance for
 * DWG and CATIA V4 .model files that cannot be imported directly.
 *
 * Shows format-specific instructions when the import result is UNSUPPORTED.
 * No automatic processing — engineer must convert and re-import.
 */
import { useLocale } from '../../i18n'
import Panel from './Panel'

type UnsupportedFormat = 'DWG' | 'MODEL' | 'PARASOLID' | 'ACIS' | 'JT' | 'SOLIDWORKS' | 'SKETCHUP' | 'OTHER'

function detectUnsupportedFormat(errorMessage: string | undefined, formatId?: string): UnsupportedFormat {
  const fid = (formatId ?? '').toUpperCase()
  if (fid === 'DWG') return 'DWG'
  if (fid === 'CATIA_V4' || fid.includes('MODEL')) return 'MODEL'
  if (fid === 'PARASOLID-XT' || fid.startsWith('PARASOLID')) return 'PARASOLID'
  if (fid === 'ACIS-SAT' || fid.startsWith('ACIS')) return 'ACIS'
  if (fid === 'JT') return 'JT'
  if (fid === 'SOLIDWORKS' || fid === 'SLDPRT') return 'SOLIDWORKS'
  if (fid === 'SKETCHUP') return 'SKETCHUP'

  if (!errorMessage) return 'OTHER'
  const msg = errorMessage.toUpperCase()
  if (msg.includes('DWG')) return 'DWG'
  if (msg.includes('MODEL') || msg.includes('CATIA')) return 'MODEL'
  if (msg.includes('PARASOLID') || msg.includes('X_T') || msg.includes('X_B')) return 'PARASOLID'
  if (msg.includes('ACIS') || msg.includes('SAT')) return 'ACIS'
  if (msg.includes('JT ') || msg.includes(' JT')) return 'JT'
  if (msg.includes('SOLIDWORKS') || msg.includes('SLDPRT')) return 'SOLIDWORKS'
  if (msg.includes('SKETCHUP') || msg.includes('SKP')) return 'SKETCHUP'
  return 'OTHER'
}

/** Canonical conversion guidance per unsupported format (Phase AD). */
const FORMAT_GUIDANCE: Record<UnsupportedFormat, { title: string; body: string; steps: string[] } | null> = {
  DWG: null, // handled via i18n (existing)
  MODEL: null, // handled via i18n (existing)
  PARASOLID: {
    title: 'Parasolid (X_T / X_B) — Optional Dependency',
    body: 'Parasolid B-Rep geometry requires the Siemens Parasolid SDK (commercial). Header metadata was recognised but geometry was not imported.',
    steps: [
      'Export to STEP from NX, Solid Edge, or any Parasolid-based CAD application.',
      'Re-import the STEP file for full B-Rep manufacturing analysis.',
    ],
  },
  ACIS: {
    title: 'ACIS SAT — Optional Dependency',
    body: 'ACIS B-Rep geometry requires the Spatial 3D ACIS Modeler SDK (commercial). Header metadata was recognised but geometry was not imported.',
    steps: [
      'Export to STEP from CATIA, Autodesk Inventor, or any ACIS-based CAD application.',
      'Re-import the STEP file for full B-Rep manufacturing analysis.',
    ],
  },
  JT: {
    title: 'JT — Optional Dependency',
    body: 'JT tessellation requires the Siemens JT Open Toolkit (not installed). JT B-Rep requires the Parasolid kernel. Neither is integrated in this release.',
    steps: [
      'Export to STEP from NX or use CAD Exchanger to convert to STEP.',
      'Re-import the STEP file for full manufacturing analysis.',
    ],
  },
  SOLIDWORKS: {
    title: 'SolidWorks SLDPRT — Unsupported',
    body: 'Native SolidWorks import requires SolidWorks installed and licensed on this host. SLDPRT_IMPORT_MODE=UNSUPPORTED.',
    steps: [
      'In SolidWorks: File → Save As → STEP (*.step) for full B-Rep analysis.',
      'Or save as IGES (*.iges) as an alternative.',
      'Re-import the STEP file.',
    ],
  },
  SKETCHUP: {
    title: 'SketchUp SKP — Unsupported',
    body: 'SketchUp native format requires the SketchUp API, which is not integrated. Mesh extraction is unavailable.',
    steps: [
      'In SketchUp: File → Export → 3D Model → OBJ or STL.',
      'Re-import the OBJ or STL file for mesh visualization.',
      'Note: exported mesh is TESSELLATED_MESH — B-Rep analysis unavailable.',
    ],
  },
  OTHER: null,
}

interface Props {
  errorMessage?: string
  formatId?: string
}

export default function UnsupportedFormatGuidance({ errorMessage, formatId }: Props) {
  const { t } = useLocale()

  const format = detectUnsupportedFormat(errorMessage, formatId)

  // Legacy DWG path (via i18n)
  if (format === 'DWG') {
    return (
      <Panel title={t('p2Unsupported_dwgTitle')}>
        <p className="text-xs text-tp-text-2 mb-3">{t('p2Unsupported_dwgBody')}</p>
        <ol className="list-decimal list-inside space-y-1.5 text-xs text-tp-text">
          <li>{t('p2Unsupported_dwgStep1')}</li>
          <li>{t('p2Unsupported_dwgStep2')}</li>
        </ol>
        <p className="text-xs text-tp-text-3 mt-3 italic">
          {t('p2Unsupported_contactSupport')}
        </p>
      </Panel>
    )
  }

  // Legacy CATIA V4 .model path (via i18n)
  if (format === 'MODEL') {
    return (
      <Panel title={t('p2Unsupported_modelTitle')}>
        <p className="text-xs text-tp-text-2 mb-3">{t('p2Unsupported_modelBody')}</p>
        <p className="text-xs text-tp-text-3 mt-2 italic">
          {t('p2Unsupported_contactSupport')}
        </p>
      </Panel>
    )
  }

  // Phase AD — canonical guidance for new unsupported formats
  const guidance = FORMAT_GUIDANCE[format]
  if (guidance) {
    return (
      <Panel title={guidance.title}>
        <p className="text-xs text-tp-text-2 mb-3">{guidance.body}</p>
        <ol className="list-decimal list-inside space-y-1.5 text-xs text-tp-text">
          {guidance.steps.map((step, i) => <li key={i}>{step}</li>)}
        </ol>
      </Panel>
    )
  }

  return null
}
