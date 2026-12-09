"""Optional-adapter architecture for proprietary / commercial CAD formats.

This module defines STUB adapters for vendor-native and commercial formats.
Each stub:

1. Declares full AdapterMetadata so the registry knows the format exists.
2. Implements can_handle() from extension only (content sniffing impossible
   without the vendor SDK).
3. ingest() returns LEVEL_0_RECOGNIZED (plain) or LEVEL_1_PARSED (when a
   text-based header can be read) with an UNSUPPORTED fidelity event
   explaining the missing geometry dependency.
4. The adapter_license signals the commercial/vendor requirement clearly.

Supported formats:
  DWG      — Autodesk DWG (requires ODA File Converter, LibreCAD, ezdxf-pro, or Teigha)
  X_T/X_B  — Parasolid XT (Siemens Parasolid SDK; header metadata parseable)
  SAT/SAB  — ACIS SAT/SAB (Spatial 3D ACIS or Autodesk Platform SDK; header parseable)
  JT       — JT Open (Siemens JT Open Toolkit; version header recognisable)
  SLDPRT   — SolidWorks (requires SolidWorks API or eDrawings SDK)
  CATPART  — CATIA V5/V6 (requires CATIA CAA or Datakit CrossManager)
  CATIA_V4 — CATIA V4 .model binary (requires CATIA V4/V5 or CAD Exchanger)
  SKP      — SketchUp (requires SketchUp API or Ruby SDK)
  PRT_NX   — Siemens NX (requires NX Open API or Datakit)
  PRT_CREO — Creo / Pro/ENGINEER (requires PTC Creo API)

These stubs are registered in the optional registry; they are NOT included
in ``build_default_adapter_registry()`` and the MachineryPro core starts
without them.  Deployments with vendor SDKs replace each stub with a
fully-implemented subclass.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from backend.interoperability.adapter import FormatAdapter

if TYPE_CHECKING:
    from backend.interoperability.registry import AdapterRegistry
from backend.interoperability.adapters._base import AdapterSession, make_uid
from backend.interoperability.enums import (
    AdapterCapability,
    AdapterLicense,
    CapabilityLevel,
    FidelityReportCompleteness,
    FormatFamily,
)
from backend.interoperability.models import (
    AdapterMetadata,
    CanonicalDocument,
    CanonicalEntityRef,
    EngineeringSource,
    FormatDescriptor,
)

__all__ = [
    "DWG_DESCRIPTOR",
    "PARASOLID_DESCRIPTOR",
    "ACIS_DESCRIPTOR",
    "JT_DESCRIPTOR",
    "SOLIDWORKS_DESCRIPTOR",
    "CATIA_DESCRIPTOR",
    "CATIA_V4_DESCRIPTOR",
    "SKETCHUP_DESCRIPTOR",
    "NX_DESCRIPTOR",
    "CREO_DESCRIPTOR",
    "DwgAdapterStub",
    "ParasolidAdapterStub",
    "AcisAdapterStub",
    "JtAdapterStub",
    "SolidWorksAdapterStub",
    "CatiaAdapterStub",
    "CatiaV4AdapterStub",
    "SketchUpAdapterStub",
    "NxAdapterStub",
    "CreoAdapterStub",
    "build_optional_adapter_registry",
    # Header parse helpers (also used in tests)
    "parse_x_t_header",
    "parse_sat_header",
    "parse_jt_header",
]


# ---------------------------------------------------------------------------
# Header parse helpers — Phases Q, R, S
# ---------------------------------------------------------------------------

def parse_x_t_header(data: bytes) -> dict[str, Any]:
    """Parse Parasolid X_T text header metadata.

    The X_T format starts with a text header delimited by **PART sections.
    Returns a dict with keys: valid, appl, file, date, key, format, guise.
    """
    result: dict[str, Any] = {
        "valid": False,
        "appl": "",
        "file": "",
        "date": "",
        "key": "",
        "format": "",
        "guise": "",
        "schema": "",
        "has_parasolid_marker": False,
    }
    try:
        # Try UTF-8 / ASCII first; X_T headers are plain ASCII
        header_bytes = data[:4096]
        try:
            text = header_bytes.decode("ascii", errors="replace")
        except Exception:
            return result

        # Quick recognition: must contain **PARASOLID marker
        if "**PARASOLID" not in text:
            return result

        result["valid"] = True
        result["has_parasolid_marker"] = True

        for line in text.splitlines():
            line = line.strip().rstrip(";")
            if "=" in line:
                k, _, v = line.partition("=")
                k = k.strip().upper()
                v = v.strip()
                if k == "APPL":
                    result["appl"] = v
                elif k == "FILE":
                    result["file"] = v
                elif k == "DATE":
                    result["date"] = v
                elif k == "KEY":
                    result["key"] = v
                elif k == "FORMAT":
                    result["format"] = v
                elif k == "GUISE":
                    result["guise"] = v
                elif k == "SCH":
                    result["schema"] = v
    except Exception:
        pass
    return result


def parse_sat_header(data: bytes) -> dict[str, Any]:
    """Parse ACIS SAT ASCII header metadata.

    The SAT header is typically the first 1-3 lines:
      Line 0: '<entity_count> <edge_count?> <vertex_count?> <flags?>'
      Line 1: '<product_id> <ACIS_version> <platform> <timestamp>'
      Line 2: '<units> <tolerance1> <tolerance2>'

    Returns a dict with keys: valid, entity_count, product_id, acis_version,
    timestamp, units.
    """
    result: dict[str, Any] = {
        "valid": False,
        "entity_count": 0,
        "product_id": "",
        "acis_version": "",
        "timestamp": "",
        "units": "",
        "has_body_entities": False,
    }
    try:
        header_bytes = data[:4096]
        try:
            text = header_bytes.decode("ascii", errors="replace")
        except Exception:
            return result

        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            return result

        # Line 0: entity count header
        parts0 = lines[0].split()
        if parts0 and parts0[0].lstrip("-").isdigit():
            result["valid"] = True
            result["entity_count"] = int(parts0[0])

            # Line 1: product, ACIS version, platform, timestamp
            if len(lines) > 1:
                # Typical: "19 TransMagic R7 sp0.0 14 ACIS 16.0.7 NT 24 Tue Mar 20 ..."
                m = re.search(r"ACIS\s+([\d.]+)", lines[1])
                if m:
                    result["acis_version"] = m.group(1)
                # Try to extract product id (first integer = string length, then product)
                prod_pat = r"\d+\s+([^\d][^\t\n]*?)(?:\s+\d+\s+ACIS|\s+\d+\s+\d+)"
                prod_m = re.search(prod_pat, lines[1])
                if prod_m:
                    result["product_id"] = prod_m.group(1).strip()
                result["timestamp"] = lines[1][:120]

            # Line 2: units and tolerances
            if len(lines) > 2:
                parts2 = lines[2].split()
                if parts2:
                    result["units"] = parts2[0]

            # Check for body/lump entities
            if "body" in text[:2048].lower():
                result["has_body_entities"] = True
    except Exception:
        pass
    return result


def parse_jt_header(data: bytes) -> dict[str, Any]:
    """Parse JT file version header.

    JT files start with ASCII: 'Version X.Y  ' (padded to 80 bytes).
    Returns a dict with keys: valid, version, version_major, version_minor.
    """
    result: dict[str, Any] = {
        "valid": False,
        "version": "",
        "version_major": 0,
        "version_minor": 0,
    }
    try:
        header_bytes = data[:80]
        text = header_bytes.decode("ascii", errors="replace").strip()
        m = re.match(r"Version\s+((\d+)\.(\d+))", text)
        if m:
            result["valid"] = True
            result["version"] = m.group(1)
            result["version_major"] = int(m.group(2))
            result["version_minor"] = int(m.group(3))
    except Exception:
        pass
    return result


# ---------------------------------------------------------------------------
# Format descriptors
# ---------------------------------------------------------------------------

DWG_DESCRIPTOR = FormatDescriptor(
    format_id="DWG",
    canonical_name="AutoCAD DWG",
    family=FormatFamily.DRAWING,
    extensions=("dwg",),
    media_types=("image/vnd.dwg",),
    vendor="Autodesk",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.COMMERCIAL_SDK,
    notes=(
        "AutoCAD DWG binary format. Requires ODA File Converter (free), "
        "ezdxf DWG reader (commercial), or Teigha/Open Design SDK."
    ),
)

PARASOLID_DESCRIPTOR = FormatDescriptor(
    format_id="PARASOLID-XT",
    canonical_name="Parasolid XT",
    family=FormatFamily.CAD,
    extensions=("x_t", "x_b", "xmt_txt", "xmt_bin"),
    media_types=(),
    vendor="Siemens",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.COMMERCIAL_SDK,
    notes="Siemens Parasolid kernel geometry format. Requires Parasolid SDK.",
)

ACIS_DESCRIPTOR = FormatDescriptor(
    format_id="ACIS-SAT",
    canonical_name="ACIS SAT/SAB",
    family=FormatFamily.CAD,
    extensions=("sat", "sab"),
    media_types=(),
    vendor="Spatial",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.COMMERCIAL_SDK,
    notes="ACIS solid model format (SAT = ASCII, SAB = binary). Requires Spatial 3D ACIS SDK.",
)

JT_DESCRIPTOR = FormatDescriptor(
    format_id="JT",
    canonical_name="JT Open",
    family=FormatFamily.CAD,
    extensions=("jt",),
    media_types=("model/jt",),
    vendor="Siemens",
    is_open=True,
    is_proprietary=False,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.COMMERCIAL_SDK,
    notes=(
        "ISO 14306:2012 JT. Free spec; practical read requires JT Open Toolkit "
        "or Datakit CrossManager."
    ),
)

SOLIDWORKS_DESCRIPTOR = FormatDescriptor(
    format_id="SLDPRT",
    canonical_name="SolidWorks Part",
    family=FormatFamily.NATIVE_CAD,
    extensions=("sldprt", "sldasm", "slddrw"),
    media_types=(),
    vendor="Dassault Systèmes",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.VENDOR_API,
    notes=(
        "SolidWorks native format (.sldprt/.sldasm/.slddrw). "
        "Requires SolidWorks API (SOLIDWORKS installed) or eDrawings SDK."
    ),
)

CATIA_DESCRIPTOR = FormatDescriptor(
    format_id="CATPART",
    canonical_name="CATIA V5/V6",
    family=FormatFamily.NATIVE_CAD,
    extensions=("catpart", "catproduct", "catdrawing"),
    media_types=(),
    vendor="Dassault Systèmes",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.VENDOR_API,
    notes=(
        "CATIA V5/V6 native format. Requires CATIA CAA V5 API or "
        "Datakit CrossManager."
    ),
)

NX_DESCRIPTOR = FormatDescriptor(
    format_id="PRT-NX",
    canonical_name="Siemens NX Part",
    family=FormatFamily.NATIVE_CAD,
    extensions=("prt",),
    media_types=(),
    vendor="Siemens",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.VENDOR_API,
    notes=(
        "Siemens NX/Unigraphics .prt format. Requires NX Open API "
        "or Datakit CrossManager."
    ),
)

CREO_DESCRIPTOR = FormatDescriptor(
    format_id="PRT-CREO",
    canonical_name="Creo / Pro/ENGINEER Part",
    family=FormatFamily.NATIVE_CAD,
    extensions=("prt", "asm", "drw"),
    media_types=(),
    vendor="PTC",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.VENDOR_API,
    notes=(
        "PTC Creo / Pro/ENGINEER native format. "
        "Requires Creo Parametric API or Datakit CrossManager."
    ),
)

CATIA_V4_DESCRIPTOR = FormatDescriptor(
    format_id="CATIA-V4",
    canonical_name="CATIA V4 Model",
    family=FormatFamily.NATIVE_CAD,
    extensions=("model", "exp", "session"),
    media_types=(),
    vendor="Dassault Systèmes",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.VENDOR_API,
    notes=(
        "CATIA V4 binary model format (.model, .exp, .session). "
        "Stored in EBCDIC encoding. "
        "Requires CATIA V4/V5 or CAD Exchanger (commercial)."
    ),
)

SKETCHUP_DESCRIPTOR = FormatDescriptor(
    format_id="SKETCHUP",
    canonical_name="SketchUp Model",
    family=FormatFamily.NATIVE_CAD,
    extensions=("skp",),
    media_types=("application/vnd.sketchup.skp",),
    vendor="Trimble",
    is_open=False,
    is_proprietary=True,
    requires_commercial_sdk=True,
    adapter_license=AdapterLicense.VENDOR_API,
    notes=(
        "SketchUp native model format (.skp). "
        "Requires SketchUp API (Ruby SDK) or SketchUp SDK for mesh extraction. "
        "Mesh visualization possible; B-Rep is NOT available."
    ),
)


# ---------------------------------------------------------------------------
# Stub base class
# ---------------------------------------------------------------------------

class _OptionalAdapterStub(FormatAdapter):
    """Base for optional commercial/vendor adapter stubs.

    Returns LEVEL_0_RECOGNIZED with an explicit UNSUPPORTED fidelity event
    so downstream code has a documented, traceable failure record.

    Subclasses override _ADAPTER_ID, _ADAPTER_NAME, _FORMAT_IDS,
    _DESCRIPTOR, _EXTENSIONS, _INSTALL_HINT, and _LICENSE.
    """

    _ADAPTER_ID: str
    _ADAPTER_NAME: str
    _ADAPTER_VERSION: str = "1.0.0"
    _FORMAT_IDS: tuple[str, ...]
    _DESCRIPTOR: FormatDescriptor
    _EXTENSIONS: frozenset[str]
    _INSTALL_HINT: str
    _LICENSE: AdapterLicense

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id=self._ADAPTER_ID,
            adapter_name=self._ADAPTER_NAME,
            adapter_version=self._ADAPTER_VERSION,
            format_ids=self._FORMAT_IDS,
            capabilities=(AdapterCapability.RECOGNIZE,),
            max_capability_level=CapabilityLevel.LEVEL_0_RECOGNIZED,
            adapter_license=self._LICENSE,
            requires_external_dependency=True,
            external_dependency_name=self._INSTALL_HINT,
            notes=(
                f"Stub adapter — {self._INSTALL_HINT} required for full ingestion. "
                "Returns UNSUPPORTED until replaced with a vendor-SDK implementation."
            ),
        )

    def can_handle(
        self,
        source: EngineeringSource,
        format_descriptor: FormatDescriptor | None = None,
    ) -> bool:
        if source.source_format_id in self._FORMAT_IDS:
            return True
        if format_descriptor and format_descriptor.format_id in self._FORMAT_IDS:
            return True
        if source.file_name:
            ext = source.file_name.rsplit(".", 1)[-1].lower() if "." in source.file_name else ""
            if ext in self._EXTENSIONS:
                return True
        return False

    def ingest(
        self,
        source: EngineeringSource,
        format_descriptor: FormatDescriptor,
    ) -> CanonicalDocument:
        return self._ingest_stub(source, format_descriptor, content_path=None)

    def ingest_file(
        self,
        source: EngineeringSource,
        format_descriptor: FormatDescriptor,
        content_path: Path,
    ) -> CanonicalDocument:
        return self._ingest_stub(source, format_descriptor, content_path=content_path)

    def _ingest_stub(
        self,
        source: EngineeringSource,
        format_descriptor: FormatDescriptor,
        content_path: Path | None = None,
    ) -> CanonicalDocument:
        session = AdapterSession(source, format_descriptor, self.metadata())

        # Try to extract header metadata when a content path is available
        header_meta: dict[str, Any] = {}
        if content_path is not None:
            header_meta = self._try_parse_header(content_path)

        if header_meta.get("valid"):
            # Header was parsed — LEVEL_1_PARSED with metadata
            session.mark_parsed()
            session.set_fidelity_completeness(FidelityReportCompleteness.PARTIAL)
        else:
            session.mark_unsupported()
            session.set_fidelity_completeness(FidelityReportCompleteness.UNKNOWN)

        session.record_unsupported(
            f"{format_descriptor.canonical_name} geometry ingestion requires "
            f"{self._INSTALL_HINT}. "
            f"Install the SDK and replace this stub with a full adapter. "
            f"Adapter ID: {self._ADAPTER_ID}"
        )

        ref_meta: dict[str, Any] = {
            "format_id": format_descriptor.format_id,
            "stub_adapter_id": self._ADAPTER_ID,
            "install_hint": self._INSTALL_HINT,
            "geometry_import_mode": "OPTIONAL_DEPENDENCY",
        }
        if header_meta:
            ref_meta.update(header_meta)

        ref = CanonicalEntityRef(
            entity_id=make_uid("STUB-"),
            entity_kind="UnsupportedFormatPlaceholder",
            metadata=ref_meta,
        )
        session.add_entity_ref(ref)
        return session.build()

    def _try_parse_header(self, content_path: Path) -> dict[str, Any]:
        """Try to parse a text header; return empty dict on failure."""
        return {}


# ---------------------------------------------------------------------------
# Concrete stub adapters
# ---------------------------------------------------------------------------

class DwgAdapterStub(_OptionalAdapterStub):
    _ADAPTER_ID = "machinerypro-dwg-stub-v1"
    _ADAPTER_NAME = "MachineryPro DWG Adapter (Stub)"
    _FORMAT_IDS = ("DWG",)
    _DESCRIPTOR = DWG_DESCRIPTOR
    _EXTENSIONS = frozenset(("dwg",))
    _INSTALL_HINT = "ODA File Converter or ezdxf commercial DWG reader"
    _LICENSE = AdapterLicense.COMMERCIAL_SDK


class ParasolidAdapterStub(_OptionalAdapterStub):
    """Phase Q — Parasolid X_T / X_B.

    PARASOLID_IMPORT_MODE=OPTIONAL_DEPENDENCY
    Header metadata parseable from X_T text header (ASCII).
    Full B-Rep geometry requires Siemens Parasolid SDK.
    """

    _ADAPTER_ID = "machinerypro-parasolid-stub-v1"
    _ADAPTER_NAME = "MachineryPro Parasolid XT Adapter (Stub)"
    _FORMAT_IDS = ("PARASOLID-XT",)
    _DESCRIPTOR = PARASOLID_DESCRIPTOR
    _EXTENSIONS = frozenset(("x_t", "x_b", "xmt_txt", "xmt_bin"))
    _INSTALL_HINT = "Siemens Parasolid SDK"
    _LICENSE = AdapterLicense.COMMERCIAL_SDK

    def _try_parse_header(self, content_path: Path) -> dict[str, Any]:
        try:
            data = content_path.read_bytes()
            return parse_x_t_header(data)
        except Exception:
            return {}


class AcisAdapterStub(_OptionalAdapterStub):
    """Phase R — ACIS SAT / SAB.

    ACIS_IMPORT_MODE=OPTIONAL_DEPENDENCY
    Header metadata parseable from SAT ASCII header.
    Full B-Rep geometry requires Spatial 3D ACIS SDK.
    """

    _ADAPTER_ID = "machinerypro-acis-stub-v1"
    _ADAPTER_NAME = "MachineryPro ACIS SAT/SAB Adapter (Stub)"
    _FORMAT_IDS = ("ACIS-SAT",)
    _DESCRIPTOR = ACIS_DESCRIPTOR
    _EXTENSIONS = frozenset(("sat", "sab"))
    _INSTALL_HINT = "Spatial 3D ACIS Modeler SDK or Autodesk Platform SDK"
    _LICENSE = AdapterLicense.COMMERCIAL_SDK

    def _try_parse_header(self, content_path: Path) -> dict[str, Any]:
        try:
            data = content_path.read_bytes()
            return parse_sat_header(data)
        except Exception:
            return {}


class JtAdapterStub(_OptionalAdapterStub):
    """Phase S — JT Open.

    JT_IMPORT_MODE=OPTIONAL_DEPENDENCY
    Version header recognisable (e.g. 'Version 8.0').
    Tessellation requires open-jt library (not installed).
    B-Rep requires Parasolid (XTB extraction).
    """

    _ADAPTER_ID = "machinerypro-jt-stub-v1"
    _ADAPTER_NAME = "MachineryPro JT Adapter (Stub)"
    _FORMAT_IDS = ("JT",)
    _DESCRIPTOR = JT_DESCRIPTOR
    _EXTENSIONS = frozenset(("jt",))
    _INSTALL_HINT = "Siemens JT Open Toolkit or Datakit CrossManager"
    _LICENSE = AdapterLicense.COMMERCIAL_SDK

    def _try_parse_header(self, content_path: Path) -> dict[str, Any]:
        try:
            data = content_path.read_bytes()
            return parse_jt_header(data)
        except Exception:
            return {}


class SolidWorksAdapterStub(_OptionalAdapterStub):
    """Phase T — SolidWorks SLDPRT.

    SLDPRT_IMPORT_MODE=UNSUPPORTED (OLE/COM binary; no open parser)
    Recommended neutral export: STEP or IGES from SolidWorks.
    """

    _ADAPTER_ID = "machinerypro-solidworks-stub-v1"
    _ADAPTER_NAME = "MachineryPro SolidWorks Adapter (Stub)"
    _FORMAT_IDS = ("SLDPRT",)
    _DESCRIPTOR = SOLIDWORKS_DESCRIPTOR
    _EXTENSIONS = frozenset(("sldprt", "sldasm", "slddrw"))
    _INSTALL_HINT = "SolidWorks API (SOLIDWORKS installed) or eDrawings SDK"
    _LICENSE = AdapterLicense.VENDOR_API


class CatiaAdapterStub(_OptionalAdapterStub):
    """CATIA V5/V6 CATpart/CATproduct adapter stub."""

    _ADAPTER_ID = "machinerypro-catia-stub-v1"
    _ADAPTER_NAME = "MachineryPro CATIA V5/V6 Adapter (Stub)"
    _FORMAT_IDS = ("CATPART",)
    _DESCRIPTOR = CATIA_DESCRIPTOR
    _EXTENSIONS = frozenset(("catpart", "catproduct", "catdrawing"))
    _INSTALL_HINT = "CATIA CAA V5 API or Datakit CrossManager"
    _LICENSE = AdapterLicense.VENDOR_API


class CatiaV4AdapterStub(_OptionalAdapterStub):
    """Phase U — CATIA V4 .model binary.

    CATIA_MODEL_IMPORT_MODE=UNSUPPORTED
    EBCDIC-encoded binary; no open-source adapter.
    Recommended: open in CATIA V4/V5 and export to STEP or IGES.
    """

    _ADAPTER_ID = "machinerypro-catia-v4-stub-v1"
    _ADAPTER_NAME = "MachineryPro CATIA V4 Model Adapter (Stub)"
    _FORMAT_IDS = ("CATIA-V4",)
    _DESCRIPTOR = CATIA_V4_DESCRIPTOR
    _EXTENSIONS = frozenset(("model", "exp", "session"))
    _INSTALL_HINT = "CATIA V4/V5 or CAD Exchanger (commercial)"
    _LICENSE = AdapterLicense.VENDOR_API


class SketchUpAdapterStub(_OptionalAdapterStub):
    """Phase V — SketchUp .skp.

    SKP_IMPORT_MODE=UNSUPPORTED
    Proprietary binary (UTF-16 header + Ruby-based data store).
    Mesh extraction requires SketchUp API.
    Recommended: File → Export → 3D Model → OBJ/STL from SketchUp.
    """

    _ADAPTER_ID = "machinerypro-sketchup-stub-v1"
    _ADAPTER_NAME = "MachineryPro SketchUp Adapter (Stub)"
    _FORMAT_IDS = ("SKETCHUP",)
    _DESCRIPTOR = SKETCHUP_DESCRIPTOR
    _EXTENSIONS = frozenset(("skp",))
    _INSTALL_HINT = "SketchUp API (Ruby SDK) or SketchUp C API"
    _LICENSE = AdapterLicense.VENDOR_API


class NxAdapterStub(_OptionalAdapterStub):
    _ADAPTER_ID = "machinerypro-nx-stub-v1"
    _ADAPTER_NAME = "MachineryPro Siemens NX Adapter (Stub)"
    _FORMAT_IDS = ("PRT-NX",)
    _DESCRIPTOR = NX_DESCRIPTOR
    _EXTENSIONS = frozenset(("prt",))
    _INSTALL_HINT = "Siemens NX Open API or Datakit CrossManager"
    _LICENSE = AdapterLicense.VENDOR_API


class CreoAdapterStub(_OptionalAdapterStub):
    _ADAPTER_ID = "machinerypro-creo-stub-v1"
    _ADAPTER_NAME = "MachineryPro Creo/Pro-E Adapter (Stub)"
    _FORMAT_IDS = ("PRT-CREO",)
    _DESCRIPTOR = CREO_DESCRIPTOR
    _EXTENSIONS = frozenset(("prt", "asm", "drw"))
    _INSTALL_HINT = "PTC Creo Parametric API or Datakit CrossManager"
    _LICENSE = AdapterLicense.VENDOR_API


# ---------------------------------------------------------------------------
# Optional registry factory
# ---------------------------------------------------------------------------

def build_optional_adapter_registry() -> AdapterRegistry:
    """Create an AdapterRegistry with all optional commercial/vendor stubs.

    Returns a registry separate from the default one.  Deployments that
    install vendor SDKs replace stubs with full adapter implementations.
    """
    from backend.interoperability.registry import AdapterRegistry

    registry = AdapterRegistry()
    for stub_cls in (
        DwgAdapterStub,
        ParasolidAdapterStub,
        AcisAdapterStub,
        JtAdapterStub,
        SolidWorksAdapterStub,
        CatiaAdapterStub,
        CatiaV4AdapterStub,
        SketchUpAdapterStub,
        NxAdapterStub,
        CreoAdapterStub,
    ):
        registry.register(stub_cls())
    return registry
