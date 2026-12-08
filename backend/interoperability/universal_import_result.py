"""Universal import result — Phase E of BETA11 Part 1.

Every CAD/NC import returns one common result model regardless of format.
This allows the pipeline, API, and frontend to handle all file types
without format-specific branching at the caller level.

STATUS VALUES
-------------
PASS    — fully successful
PARTIAL — imported with limitations (see warnings/limitations)
FAIL    — import failed; geometry may be absent or unusable
SKIP    — format not supported; no import attempted
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum, unique
from pathlib import Path

from backend.interoperability.geometry_fidelity import GeometryFidelity


@unique
class ImportStatus(StrEnum):
    PASS = "PASS"
    PARTIAL = "PARTIAL"
    FAIL = "FAIL"
    SKIP = "SKIP"


@unique
class AssemblyStatus(StrEnum):
    SINGLE_BODY = "SINGLE_BODY"
    MULTI_BODY = "MULTI_BODY"
    ASSEMBLY = "ASSEMBLY"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_DETECTED = "NOT_DETECTED"


@unique
class PMIStatus(StrEnum):
    PRESENT = "PRESENT"
    NOT_PRESENT = "NOT_PRESENT"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_VERIFIABLE = "NOT_VERIFIABLE"


@dataclass
class UniversalImportResult:
    """Common import result for any supported file format."""

    # --- Identification ---
    source_file: str
    source_format: str

    # --- Import ---
    import_mode: str
    import_status: ImportStatus

    # --- Geometry ---
    geometry_fidelity: GeometryFidelity = GeometryFidelity.NOT_VERIFIABLE
    body_count: int = 0
    face_count: int = 0
    edge_count: int = 0
    mesh_count: int = 0

    # --- Drawing ---
    drawing_entity_count: int = 0

    # --- Assembly / PMI ---
    assembly_status: AssemblyStatus = AssemblyStatus.NOT_APPLICABLE
    pmi_status: PMIStatus = PMIStatus.NOT_APPLICABLE

    # --- View ---
    view_ready: bool = False

    # --- Pipeline eligibility ---
    feature_recognition_status: str = "NOT_APPLICABLE"
    manufacturing_analysis_status: str = "NOT_APPLICABLE"
    cam_status: str = "NOT_APPLICABLE"

    # --- Diagnostics ---
    warnings: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    error_detail: str = ""

    # --- Computed ---

    @property
    def is_view_capable(self) -> bool:
        return self.view_ready

    @property
    def has_geometry(self) -> bool:
        return self.body_count > 0 or self.face_count > 0 or self.mesh_count > 0

    def to_dict(self) -> dict:
        return {
            "source_file": self.source_file,
            "source_format": self.source_format,
            "import_mode": self.import_mode,
            "import_status": self.import_status.value,
            "geometry_fidelity": self.geometry_fidelity.value,
            "body_count": self.body_count,
            "face_count": self.face_count,
            "edge_count": self.edge_count,
            "mesh_count": self.mesh_count,
            "drawing_entity_count": self.drawing_entity_count,
            "assembly_status": self.assembly_status.value,
            "pmi_status": self.pmi_status.value,
            "view_ready": self.view_ready,
            "feature_recognition_status": self.feature_recognition_status,
            "manufacturing_analysis_status": self.manufacturing_analysis_status,
            "cam_status": self.cam_status,
            "warnings": self.warnings,
            "limitations": self.limitations,
            "error_detail": self.error_detail,
        }

    @classmethod
    def skip(cls, path: str | Path, fmt: str, reason: str) -> UniversalImportResult:
        return cls(
            source_file=str(path),
            source_format=fmt,
            import_mode="UNSUPPORTED",
            import_status=ImportStatus.SKIP,
            limitations=[reason],
        )

    @classmethod
    def fail(
        cls,
        path: str | Path,
        fmt: str,
        mode: str,
        error: str,
        limitations: list[str] | None = None,
    ) -> UniversalImportResult:
        return cls(
            source_file=str(path),
            source_format=fmt,
            import_mode=mode,
            import_status=ImportStatus.FAIL,
            error_detail=error,
            limitations=limitations or [],
        )
