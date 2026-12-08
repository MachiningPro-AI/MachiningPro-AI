"""DWG import adapter — Phase K of BETA11 Part 1 (KL-59).

Architecture decision: DWG is OPTIONAL_DEPENDENCY.

DWG (AutoCAD binary drawing format) requires either:
  - ODA File Converter (commercial, requires license)
  - LibreDWG + dwg2dxf (GPL, not Python-native)
  - ezdxf recovery mode (DXF only — cannot read DWG)

Neither ODA nor LibreDWG is present in this deployment.

ezdxf 1.4.x reads DXF R12 through DXF 2018 but NOT binary DWG.

Therefore: DWG_MODE=OPTIONAL_DEPENDENCY
  - Import is not attempted without the conversion adapter.
  - Files are classified and reported with SKIP status.
  - UX message explains what is missing and what the user can do.

If ODA File Converter becomes available on PATH:
  - `is_conversion_available()` returns True
  - `convert_dwg_to_dxf()` runs the conversion
  - The DXF output is then parsed by the canonical DXF pipeline

HARD RULES
----------
- Never claim native DWG support when conversion is required.
- Conversion output is treated as CONVERTED (not native DXF).
- Conversion errors are surfaced; never silently produce empty geometry.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from enum import StrEnum, unique
from pathlib import Path

DWG_MODE = "OPTIONAL_DEPENDENCY"
DWG_DEPENDENCIES = ["ODA File Converter", "LibreDWG (dwg2dxf)"]


@unique
class DwgImportStatus(StrEnum):
    CONVERTED = "CONVERTED"
    SKIP_NO_ADAPTER = "SKIP_NO_ADAPTER"
    CONVERSION_ERROR = "CONVERSION_ERROR"
    UNSUPPORTED_VERSION = "UNSUPPORTED_VERSION"


@dataclass
class DwgHeaderInfo:
    """Metadata extracted from DWG binary header without full parsing."""

    file: str
    is_dwg: bool
    dwg_version_code: str
    dwg_version_name: str
    file_size_bytes: int


# DWG version code → human-readable AutoCAD version
_DWG_VERSION_MAP: dict[str, str] = {
    "AC1006": "AutoCAD R10",
    "AC1009": "AutoCAD R11/R12",
    "AC1012": "AutoCAD R13",
    "AC1014": "AutoCAD R14",
    "AC1015": "AutoCAD 2000",
    "AC1018": "AutoCAD 2004",
    "AC1021": "AutoCAD 2007",
    "AC1024": "AutoCAD 2010",
    "AC1027": "AutoCAD 2013",
    "AC1032": "AutoCAD 2018",
}


def read_dwg_header(path: Path | str) -> DwgHeaderInfo:
    """Read the DWG binary header without full parsing."""
    path = Path(path)
    try:
        raw = path.read_bytes().__class__(path.read_bytes()[:6])
        raw = path.read_bytes()[:6]
        is_dwg = raw[:2] == b"AC"
        ver_code = raw[:6].decode("ascii", errors="replace") if is_dwg else ""
        return DwgHeaderInfo(
            file=str(path),
            is_dwg=is_dwg,
            dwg_version_code=ver_code,
            dwg_version_name=_DWG_VERSION_MAP.get(ver_code, f"unknown ({ver_code})"),
            file_size_bytes=path.stat().st_size,
        )
    except OSError as exc:
        return DwgHeaderInfo(
            file=str(path),
            is_dwg=False,
            dwg_version_code="",
            dwg_version_name=f"error: {exc}",
            file_size_bytes=0,
        )


def is_conversion_available() -> bool:
    """Return True if any DWG→DXF conversion tool is on PATH."""
    return bool(
        shutil.which("ODAFileConverter")
        or shutil.which("dwg2dxf")
        or shutil.which("libredwg")
    )


def convert_dwg_to_dxf(dwg_path: Path | str, output_dir: Path | str | None = None) -> Path:
    """Convert a DWG file to DXF using the available adapter.

    Raises RuntimeError if no adapter is available.
    Raises subprocess.CalledProcessError on conversion failure.
    """
    dwg_path = Path(dwg_path)
    if not is_conversion_available():
        raise RuntimeError(
            "DWG conversion adapter not available. "
            "Install ODA File Converter or LibreDWG (dwg2dxf) to enable DWG import."
        )

    if output_dir is None:
        output_dir = Path(tempfile.mkdtemp())
    else:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

    dxf_out = output_dir / (dwg_path.stem + ".dxf")

    if shutil.which("ODAFileConverter"):
        subprocess.run(
            ["ODAFileConverter", str(dwg_path.parent), str(output_dir),
             "ACAD2018", "DXF", "1", "1"],
            check=True,
            capture_output=True,
        )
    elif shutil.which("dwg2dxf"):
        subprocess.run(
            ["dwg2dxf", str(dwg_path), "-o", str(dxf_out)],
            check=True,
            capture_output=True,
        )
    else:
        raise RuntimeError("DWG adapter found by shutil.which but cannot be called")

    if not dxf_out.exists():
        raise RuntimeError(f"Conversion completed but output not found: {dxf_out}")

    return dxf_out


def get_dwg_ux_message(header: DwgHeaderInfo) -> dict:
    """Return a user-facing UX message for a DWG file."""
    return {
        "what_was_read": f"DWG binary header ({header.dwg_version_name})",
        "what_was_not_read": "Drawing geometry, layers, entities",
        "why": (
            "DWG is a proprietary binary format (AutoCAD). "
            "No open-source Python DWG parser is bundled. "
            "An adapter (ODA File Converter or LibreDWG) is required."
        ),
        "capabilities_available": [
            "File identification",
            "DWG version detection",
            "File size reporting",
        ],
        "suggestion": (
            "Export the file to DXF from AutoCAD/FreeCAD/LibreCAD, "
            "or install ODA File Converter on the server for automatic conversion."
        ),
        "mode": DWG_MODE,
        "dependencies": DWG_DEPENDENCIES,
    }
