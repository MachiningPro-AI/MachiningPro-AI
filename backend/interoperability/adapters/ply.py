"""PLY (Polygon File Format) mesh adapter — Phase W.

PLY is an ASCII-header mesh format developed at Stanford.
The header is always ASCII; data may be ASCII or binary.

Capability:
    Pure-Python header parse → LEVEL_1_PARSED.
    Geometry fidelity: TESSELLATED_MESH.
    B-Rep: NOT available (HARD RULE — mesh ≠ B-Rep).
    Manufacturing CAM analysis: NOT eligible from mesh alone.

HARD RULES:
    PLY_VIEW_READY=YES (after header parse + mesh load)
    PLY_BREP_READY=NO
    FEATURE_RECOGNITION_STATUS=NOT_VERIFIABLE
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.interoperability.adapter import FormatAdapter
from backend.interoperability.adapters._base import AdapterSession, make_uid
from backend.interoperability.enums import (
    AdapterCapability,
    AdapterLicense,
    CapabilityLevel,
    FidelityClass,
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
    "PLY_DESCRIPTOR",
    "PlyAdapter",
]

PLY_DESCRIPTOR = FormatDescriptor(
    format_id="PLY",
    canonical_name="PLY (Polygon File Format)",
    family=FormatFamily.MESH,
    extensions=("ply",),
    media_types=("model/x-ply",),
    vendor="Stanford University",
    is_open=True,
    is_proprietary=False,
    adapter_license=AdapterLicense.INTERNAL_PARSER,
    notes=(
        "Stanford PLY mesh format. ASCII header always present; "
        "data body may be ASCII, binary little-endian, or binary big-endian. "
        "Geometry fidelity: TESSELLATED_MESH. B-Rep: NOT available."
    ),
)

_END_HEADER = b"end_header"


def _parse_ply_header(data: bytes) -> dict[str, Any]:
    """Parse PLY ASCII header; return structured metadata."""
    result: dict[str, Any] = {
        "valid": False,
        "ply_format": "unknown",
        "ply_version": "unknown",
        "vertex_count": 0,
        "face_count": 0,
        "edge_count": 0,
        "elements": [],
        "properties": {},
        "comments": [],
        "header_lines": 0,
    }

    # Find end_header boundary (ASCII line)
    try:
        # Scan up to 8 KiB for the header
        header_bytes = data[:8192]
        lines_raw: list[bytes] = []
        for lb in header_bytes.split(b"\n"):
            lines_raw.append(lb.rstrip(b"\r"))
            if lb.rstrip(b"\r").lower().startswith(_END_HEADER):
                break
    except Exception:
        return result

    if not lines_raw:
        return result

    # Must start with "ply"
    first = lines_raw[0].strip().lower()
    if first != b"ply":
        return result

    result["valid"] = True
    result["header_lines"] = len(lines_raw)

    current_element: str | None = None

    for line in lines_raw[1:]:
        text = line.strip().decode("ascii", errors="replace")
        if not text or text.startswith("end_header"):
            break
        parts = text.split()
        if not parts:
            continue
        kw = parts[0].lower()

        if kw == "format" and len(parts) >= 3:
            result["ply_format"] = parts[1]
            result["ply_version"] = parts[2]

        elif kw == "element" and len(parts) >= 3:
            current_element = parts[1]
            count = int(parts[2]) if parts[2].isdigit() else 0
            result["elements"].append({"name": current_element, "count": count})
            result["properties"][current_element] = []
            if current_element == "vertex":
                result["vertex_count"] = count
            elif current_element == "face":
                result["face_count"] = count
            elif current_element == "edge":
                result["edge_count"] = count

        elif kw == "property" and current_element:
            result["properties"][current_element].append(text)

        elif kw == "comment":
            result["comments"].append(" ".join(parts[1:]))

    return result


class PlyAdapter(FormatAdapter):
    """Level 0–1 PLY mesh adapter (pure Python header parse)."""

    _ADAPTER_ID = "machinerypro-ply-v1"
    _ADAPTER_VERSION = "1.0.0"

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id=self._ADAPTER_ID,
            adapter_name="MachineryPro PLY Mesh Adapter",
            adapter_version=self._ADAPTER_VERSION,
            format_ids=("PLY",),
            capabilities=(
                AdapterCapability.RECOGNIZE,
                AdapterCapability.PARSE,
                AdapterCapability.NORMALIZE,
            ),
            max_capability_level=CapabilityLevel.LEVEL_1_PARSED,
            adapter_license=AdapterLicense.INTERNAL_PARSER,
            requires_external_dependency=False,
            notes=(
                "Pure-Python PLY adapter. Parses ASCII header: vertex/face count, "
                "format variant (ASCII/binary), properties. "
                "Geometry fidelity: TESSELLATED_MESH. B-Rep: NOT available."
            ),
        )

    def can_handle(
        self,
        source: EngineeringSource,
        format_descriptor: FormatDescriptor | None = None,
    ) -> bool:
        if source.source_format_id == "PLY":
            return True
        if format_descriptor and format_descriptor.format_id == "PLY":
            return True
        if source.file_name and source.file_name.lower().endswith(".ply"):
            return True
        return False

    def ingest(
        self,
        source: EngineeringSource,
        format_descriptor: FormatDescriptor,
    ) -> CanonicalDocument:
        data = _bytes_from_source(source)
        return self._ingest_bytes(source, format_descriptor, data)

    def ingest_file(
        self,
        source: EngineeringSource,
        format_descriptor: FormatDescriptor,
        content_path: Path,
    ) -> CanonicalDocument:
        return self._ingest_bytes(source, format_descriptor, content_path.read_bytes())

    def _ingest_bytes(
        self,
        source: EngineeringSource,
        format_descriptor: FormatDescriptor,
        data: bytes | None,
    ) -> CanonicalDocument:
        session = AdapterSession(source, format_descriptor, self.metadata())

        if not data:
            session.mark_failed()
            session.record(FidelityClass.LOST, "PLY content not available")
            session.set_fidelity_completeness(FidelityReportCompleteness.UNKNOWN)
            return session.build()

        # Quick magic check — header must start with "ply"
        if not data[:3].lower().startswith(b"ply"):
            session.mark_failed()
            session.record(FidelityClass.LOST, "Not a valid PLY file (missing 'ply' header)")
            session.set_fidelity_completeness(FidelityReportCompleteness.UNKNOWN)
            return session.build()

        try:
            info = _parse_ply_header(data)
        except Exception as exc:  # noqa: BLE001
            session.mark_failed()
            session.record(FidelityClass.LOST, f"PLY header parse error: {exc}")
            session.set_fidelity_completeness(FidelityReportCompleteness.UNKNOWN)
            return session.build()

        if not info["valid"]:
            session.mark_failed()
            session.record(FidelityClass.LOST, "PLY header is not valid or could not be parsed")
            session.set_fidelity_completeness(FidelityReportCompleteness.UNKNOWN)
            return session.build()

        session.mark_parsed()
        session.set_source_entity_count(info["face_count"] or info["vertex_count"])

        # Record TESSELLATED_MESH limitation explicitly
        session.record(
            FidelityClass.DOWNGRADED,
            (
                "PLY loaded as tessellated mesh. "
                "Manufacturing B-Rep analysis is unavailable. "
                "Feature recognition: NOT_VERIFIABLE. "
                "PLY_BREP_READY=NO."
            ),
        )

        ref = CanonicalEntityRef(
            entity_id=make_uid("PLY-MESH-"),
            entity_kind="PlyMesh",
            metadata={
                "ply_format": info["ply_format"],
                "ply_version": info["ply_version"],
                "vertex_count": info["vertex_count"],
                "face_count": info["face_count"],
                "edge_count": info["edge_count"],
                "elements": info["elements"],
                "comments": info["comments"],
                "geometry_fidelity": "TESSELLATED_MESH",
                "brep_ready": False,
                "feature_recognition_status": "NOT_VERIFIABLE",
                "manufacturing_analysis_eligible": False,
            },
        )
        session.add_entity_ref(ref)
        session.set_fidelity_completeness(FidelityReportCompleteness.COMPLETE)
        return session.build()


def _bytes_from_source(source: EngineeringSource) -> bytes | None:
    """Extract raw bytes from source.notes (test pathway)."""
    if source.notes:
        return source.notes.encode("latin-1", errors="replace")
    return None
