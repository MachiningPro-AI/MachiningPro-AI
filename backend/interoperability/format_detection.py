"""Format detection — Phase D of BETA11 Part 1.

Detects file format from extension, file signature (magic bytes), and
content markers. Reports FORMAT_MISMATCH when the declared extension
does not match what the content actually is.

RULES
-----
- Extension alone is not authoritative.
- Signature match overrides extension claim.
- FORMAT_MISMATCH is surfaced to the caller — never silently reinterpreted.
- Binary CAD formats are detected by their documented magic bytes.
- Text CAD formats are detected by structured header markers.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum, unique
from pathlib import Path


@unique
class DetectedFormat(StrEnum):
    STEP = "STEP"
    IGES = "IGES"
    DXF = "DXF"
    DWG = "DWG"
    STL_ASCII = "STL_ASCII"
    STL_BINARY = "STL_BINARY"
    PLY = "PLY"
    PDF = "PDF"
    ZIP = "ZIP"
    RAR = "RAR"
    DOCX = "DOCX"
    XLSX = "XLSX"
    NC_GCODE = "NC_GCODE"
    JSON = "JSON"
    CSV = "CSV"
    PNG = "PNG"
    JPEG = "JPEG"
    SKETCHUP = "SKETCHUP"
    SOLIDWORKS = "SOLIDWORKS"
    CATIA_MODEL = "CATIA_MODEL"
    PARASOLID_X_T = "PARASOLID_X_T"
    JT = "JT"
    UNKNOWN = "UNKNOWN"


@unique
class DetectionStatus(StrEnum):
    DETECTED = "DETECTED"
    EXTENSION_ONLY = "EXTENSION_ONLY"
    FORMAT_MISMATCH = "FORMAT_MISMATCH"
    EMPTY_FILE = "EMPTY_FILE"
    BINARY_UNRECOGNISED = "BINARY_UNRECOGNISED"


@dataclass(frozen=True, slots=True)
class FormatDetectionResult:
    detected_format: DetectedFormat
    detection_status: DetectionStatus
    extension: str
    extension_format: DetectedFormat | None
    signature_format: DetectedFormat | None
    mismatch_detail: str = ""


# ---------------------------------------------------------------------------
# Extension map (canonical → DetectedFormat)
# ---------------------------------------------------------------------------

_EXT_MAP: dict[str, DetectedFormat] = {
    ".step": DetectedFormat.STEP,
    ".stp":  DetectedFormat.STEP,
    ".iges": DetectedFormat.IGES,
    ".igs":  DetectedFormat.IGES,
    ".dxf":  DetectedFormat.DXF,
    ".dwg":  DetectedFormat.DWG,
    ".stl":  DetectedFormat.STL_ASCII,
    ".ply":  DetectedFormat.PLY,
    ".pdf":  DetectedFormat.PDF,
    ".zip":  DetectedFormat.ZIP,
    ".rar":  DetectedFormat.RAR,
    ".docx": DetectedFormat.DOCX,
    ".xlsx": DetectedFormat.XLSX,
    ".nc":   DetectedFormat.NC_GCODE,
    ".gcode":DetectedFormat.NC_GCODE,
    ".cnc":  DetectedFormat.NC_GCODE,
    ".tap":  DetectedFormat.NC_GCODE,
    ".json": DetectedFormat.JSON,
    ".csv":  DetectedFormat.CSV,
    ".png":  DetectedFormat.PNG,
    ".jpg":  DetectedFormat.JPEG,
    ".jpeg": DetectedFormat.JPEG,
    ".skp":  DetectedFormat.SKETCHUP,
    ".sldprt": DetectedFormat.SOLIDWORKS,
    ".sldasm": DetectedFormat.SOLIDWORKS,
    ".model":  DetectedFormat.CATIA_MODEL,
    ".x_t":    DetectedFormat.PARASOLID_X_T,
    ".x_b":    DetectedFormat.PARASOLID_X_T,
    ".jt":     DetectedFormat.JT,
}

# ---------------------------------------------------------------------------
# Binary signature detection (magic bytes)
# ---------------------------------------------------------------------------

def _detect_by_signature(header: bytes) -> DetectedFormat | None:
    if len(header) < 4:
        return None

    # PDF
    if header[:4] == b"%PDF":
        return DetectedFormat.PDF

    # DWG: AutoCAD binary — starts with b'AC' + version
    if header[:2] == b"AC" and len(header) >= 6:
        try:
            ver = header[2:6].decode("ascii")
            if ver.isdigit():
                return DetectedFormat.DWG
        except ValueError:
            pass

    # ZIP / DOCX / XLSX (all share PK header)
    if header[:2] == b"PK":
        return DetectedFormat.ZIP  # caller disambiguates by extension

    # RAR
    if header[:7] == b"Rar!\x1a\x07\x00" or header[:8] == b"Rar!\x1a\x07\x01\x00":
        return DetectedFormat.RAR

    # PNG
    if header[:8] == b"\x89PNG\r\n\x1a\n":
        return DetectedFormat.PNG

    # JPEG
    if header[:2] == b"\xff\xd8":
        return DetectedFormat.JPEG

    # JT (older versions start with 'Version ')
    if header[:8].startswith(b"Version "):
        return DetectedFormat.JT

    # STL binary (not reliable from header alone — 80-byte header; use as fallback)
    # SKP (SketchUp) - starts with 0xFF 0xFE or specific magic
    return None


# ---------------------------------------------------------------------------
# Text format detection
# ---------------------------------------------------------------------------

_STEP_HEADER_RE = re.compile(rb"ISO-10303-21\s*;", re.IGNORECASE)
_IGES_SECTION_RE = re.compile(rb"[A-Z]\d{7}\s*$", re.MULTILINE)  # fixed-80-col records
_DXF_HEADER_RE = re.compile(rb"^\s*0\s*\r?\n\s*SECTION", re.IGNORECASE)
_PLY_HEADER_RE = re.compile(rb"^ply\r?\n", re.IGNORECASE)
_STL_ASCII_RE = re.compile(rb"^\s*solid\b", re.IGNORECASE)
_NC_HEADER_RE = re.compile(rb"^[%O]\d*|^;|^\(", re.MULTILINE)


def _detect_text_format(header: bytes) -> DetectedFormat | None:
    if _STEP_HEADER_RE.search(header):
        return DetectedFormat.STEP
    if _DXF_HEADER_RE.search(header):
        return DetectedFormat.DXF
    if _PLY_HEADER_RE.match(header):
        return DetectedFormat.PLY
    if _STL_ASCII_RE.match(header):
        return DetectedFormat.STL_ASCII
    if _NC_HEADER_RE.match(header):
        return DetectedFormat.NC_GCODE
    # IGES: fixed 80-column records with section letter at column 73
    # Simple check: last 8 chars of a line look like a section+sequence marker
    if header.startswith(b" ") or header.startswith(b"\r\n"):
        # Potential IGES (space-padded fixed-width)
        lines = header.split(b"\n")
        if lines:
            stripped = lines[0].rstrip(b"\r")
            if len(stripped) == 80 and stripped[72:73] in (b"S", b"G", b"D", b"P", b"T"):
                return DetectedFormat.IGES
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

_SAMPLE_BYTES = 4096


def detect_format(path: Path | str) -> FormatDetectionResult:
    """Detect the actual format of *path* using extension + content."""
    path = Path(path)
    ext = path.suffix.lower()
    ext_format = _EXT_MAP.get(ext)

    try:
        stat = path.stat()
    except OSError:
        return FormatDetectionResult(
            detected_format=DetectedFormat.UNKNOWN,
            detection_status=DetectionStatus.BINARY_UNRECOGNISED,
            extension=ext,
            extension_format=ext_format,
            signature_format=None,
            mismatch_detail="file not accessible",
        )

    if stat.st_size == 0:
        return FormatDetectionResult(
            detected_format=ext_format or DetectedFormat.UNKNOWN,
            detection_status=DetectionStatus.EMPTY_FILE,
            extension=ext,
            extension_format=ext_format,
            signature_format=None,
        )

    with open(path, "rb") as fh:
        header = fh.read(_SAMPLE_BYTES)

    sig_format = _detect_by_signature(header)
    if sig_format is None:
        sig_format = _detect_text_format(header)

    # Disambiguate ZIP vs DOCX/XLSX
    if sig_format == DetectedFormat.ZIP and ext in (".docx", ".xlsx"):
        sig_format = _EXT_MAP[ext]

    if sig_format is not None and ext_format is not None and sig_format != ext_format:
        # Allow STL_ASCII / STL_BINARY to match extension .stl
        is_stl_match = ext == ".stl" and sig_format in (
            DetectedFormat.STL_ASCII, DetectedFormat.STL_BINARY
        )
        if not is_stl_match:
            return FormatDetectionResult(
                detected_format=sig_format,
                detection_status=DetectionStatus.FORMAT_MISMATCH,
                extension=ext,
                extension_format=ext_format,
                signature_format=sig_format,
                mismatch_detail=(
                    f"extension claims {ext_format.value} "
                    f"but content is {sig_format.value}"
                ),
            )

    detected = sig_format or ext_format or DetectedFormat.UNKNOWN
    status = (
        DetectionStatus.DETECTED if sig_format is not None
        else (DetectionStatus.EXTENSION_ONLY if ext_format is not None
              else DetectionStatus.BINARY_UNRECOGNISED)
    )
    return FormatDetectionResult(
        detected_format=detected,
        detection_status=status,
        extension=ext,
        extension_format=ext_format,
        signature_format=sig_format,
    )
