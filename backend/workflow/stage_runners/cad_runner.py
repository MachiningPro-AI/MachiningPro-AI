"""CAD Import + Geometry stage runner (stages 01+02).

Delegates to existing Level 1-3 interoperability adapters.
GEOMETRY is extracted in the same pass as CAD_IMPORT — both stages complete together.
"""
from __future__ import annotations

import os
from pathlib import Path

from ..enums import StageStatus, WorkflowStage
from ..models import EvidenceLabel, KnownUnknown, StageResult, WorkflowContext
from .base import StageRunner


class CadImportRunner(StageRunner):
    stage = WorkflowStage.CAD_IMPORT

    def run(self, ctx: WorkflowContext) -> StageResult:  # noqa: PLR0911
        file_ref = ctx.source_file_ref
        if not file_ref:
            return self._blocked(
                "No source file provided — cannot run CAD import",
                ctx,
                known_unknowns=[
                    KnownUnknown(
                        category="source_file",
                        description="Source CAD file reference is missing",
                        stage=WorkflowStage.CAD_IMPORT,
                    )
                ],
            )

        result = StageResult(
            stage=self.stage,
            status=StageStatus.RUNNING,
            input_refs={"source_file": file_ref, "workflow_id": ctx.workflow_id},
        )

        file_path = str(file_ref)
        # Resolve artifact ref → absolute path (Level-20 durable storage)
        if not os.path.exists(file_path):
            try:
                from backend.api.cad_upload import resolve_file_ref
                file_path = resolve_file_ref(file_path)
            except (ValueError, Exception):
                pass
        if not os.path.exists(file_path):
            result.status = StageStatus.BLOCKED
            result.blocking_reasons.append(f"File not found: {file_ref}")
            result.known_unknowns.append(
                KnownUnknown(
                    category="file_not_found",
                    description=f"CAD file does not exist at path: {file_ref}",
                    stage=WorkflowStage.CAD_IMPORT,
                )
            )
            result.finish()
            return result

        ext = os.path.splitext(file_path)[1].lower()
        try:
            geo_ref = self._parse_file(file_path, ext, ctx, result)
        except Exception as exc:
            result.status = StageStatus.FAILED
            result.errors.append(f"CAD parse error: {exc!r}")
            result.finish()
            return result

        if geo_ref is None:
            result.status = StageStatus.PARTIAL
            result.warnings.append(f"Unsupported or empty geometry for extension: {ext}")
        else:
            ctx.geometry_ref = geo_ref
            result.output_refs["geometry_ref"] = geo_ref
            result.provenance["cad_format"] = ext
            result.provenance["evidence"] = EvidenceLabel.CONFIRMED
            result.status = StageStatus.PASS

        result.finish()
        return result

    def _parse_file(
        self, file_path: str, ext: str, ctx: WorkflowContext, result: StageResult
    ) -> str | None:
        """Route to the appropriate interoperability adapter and return a geometry ref."""
        if ext == ".dxf":
            return self._parse_dxf(file_path, ctx, result)
        if ext in (".igs", ".iges"):
            return self._parse_iges(file_path, ctx, result)
        if ext in (".stp", ".step"):
            return self._parse_step(file_path, ctx, result)
        return None

    def _parse_dxf(self, path: str, ctx: WorkflowContext, result: StageResult) -> str | None:
        from backend.interoperability.adapters.dxf import DXF_DESCRIPTOR, DxfTokenAdapter
        from backend.interoperability.enums import NormalizationStatus
        from backend.interoperability.models import EngineeringSource

        source = EngineeringSource(
            source_id=f"WF_{ctx.workflow_id}_DXF",
            source_format_id=DXF_DESCRIPTOR.format_id,
            file_name=os.path.basename(path),
        )
        adapter = DxfTokenAdapter()
        doc = adapter.ingest_file(source, DXF_DESCRIPTOR, Path(path))
        _failed = {NormalizationStatus.FAILED, NormalizationStatus.INSUFFICIENT_DATA}
        if doc.normalization_status in _failed:
            result.warnings.append(f"DXF parse did not succeed: {doc.normalization_status}")
            return None
        geo_ref = f"GEO_DXF_{ctx.workflow_id}"
        ctx.cad_provenance = {"format": "DXF", "path": path, "ref": geo_ref}
        result.provenance["adapter"] = "DxfTokenAdapter"
        result.provenance["normalization_status"] = str(doc.normalization_status)
        return geo_ref

    def _parse_iges(self, path: str, ctx: WorkflowContext, result: StageResult) -> str | None:
        from backend.interoperability.adapters.iges import IGES_DESCRIPTOR, IgesTokenAdapter
        from backend.interoperability.enums import NormalizationStatus
        from backend.interoperability.models import EngineeringSource

        source = EngineeringSource(
            source_id=f"WF_{ctx.workflow_id}_IGES",
            source_format_id=IGES_DESCRIPTOR.format_id,
            file_name=os.path.basename(path),
        )
        adapter = IgesTokenAdapter()
        doc = adapter.ingest_file(source, IGES_DESCRIPTOR, Path(path))
        _failed = {NormalizationStatus.FAILED, NormalizationStatus.INSUFFICIENT_DATA}
        if doc.normalization_status in _failed:
            result.warnings.append(f"IGES parse did not succeed: {doc.normalization_status}")
            return None
        geo_ref = f"GEO_IGES_{ctx.workflow_id}"
        ctx.cad_provenance = {"format": "IGES", "path": path, "ref": geo_ref}
        result.provenance["adapter"] = "IgesTokenAdapter"
        result.provenance["normalization_status"] = str(doc.normalization_status)
        return geo_ref

    def _parse_step(self, path: str, ctx: WorkflowContext, result: StageResult) -> str | None:
        from backend.interoperability.adapters.step import STEP_GENERIC, StepTokenAdapter
        from backend.interoperability.enums import NormalizationStatus
        from backend.interoperability.models import EngineeringSource

        source = EngineeringSource(
            source_id=f"WF_{ctx.workflow_id}_STEP",
            source_format_id=STEP_GENERIC.format_id,
            file_name=os.path.basename(path),
        )
        adapter = StepTokenAdapter()
        doc = adapter.ingest_file(source, STEP_GENERIC, Path(path))
        _failed = {NormalizationStatus.FAILED, NormalizationStatus.INSUFFICIENT_DATA}
        if doc.normalization_status in _failed:
            result.warnings.append(f"STEP parse did not succeed: {doc.normalization_status}")
            return None
        geo_ref = f"GEO_STEP_{ctx.workflow_id}"
        ctx.cad_provenance = {"format": "STEP", "path": path, "ref": geo_ref}
        result.provenance["adapter"] = "StepTokenAdapter"
        result.provenance["normalization_status"] = str(doc.normalization_status)
        # Level 2: attempt B-Rep canonical geometry/topology extraction via gmsh+OCC
        self._try_build_canonical_step(path, ctx, result)
        return geo_ref

    def _try_build_canonical_step(
        self, path: str, ctx: WorkflowContext, result: StageResult
    ) -> None:
        """Extract CanonicalGeometry and CanonicalTopology from STEP via gmsh+OCC.

        Stores results in ctx.canonical_geometry and ctx.canonical_topology.
        Silently adds a warning if gmsh/OCC is unavailable or the parse fails.
        Never raises; never fabricates geometry.
        """
        try:
            from decimal import Decimal

            from backend.domain.units import Quantity, Unit
            from backend.interoperability.geometry import (
                BoundingBox3D,
                CanonicalGeometry,
                CanonicalPoint3D,
                CanonicalSurface,
                CanonicalSurfaceType,
            )
            from backend.step_brep.gmsh_step_parser import parse_step_file
            from backend.step_brep.topology_adapter import build_canonical_topology

            # --- gmsh B-Rep parse ---
            import_record = parse_step_file(path)
            if not import_record.is_qualified:
                result.warnings.append(
                    "STEP B-Rep kernel parse did not qualify: "
                    f"{import_record.failure_reason or 'unknown'}"
                )
                return

            # --- Build CanonicalGeometry from face summaries ---
            _SC_TO_SURF: dict[str, CanonicalSurfaceType] = {
                "PLANAR": CanonicalSurfaceType.PLANE,
                "CYLINDRICAL": CanonicalSurfaceType.CYLINDER,
                "UNKNOWN": CanonicalSurfaceType.UNKNOWN,
            }
            surfaces: list[CanonicalSurface] = []
            for face in import_record.faces:
                surf_type = _SC_TO_SURF.get(
                    str(getattr(face, "surface_class", "UNKNOWN")),
                    CanonicalSurfaceType.UNKNOWN,
                )
                surfaces.append(
                    CanonicalSurface(
                        surface_id=f"S-{face.tag}",
                        surface_type=surf_type,
                        source_entity_ref=f"gmsh:face:{face.tag}",
                    )
                )

            def _qty(v: float) -> Quantity:
                return Quantity(value=Decimal(str(round(v, 6))), unit=Unit.MM)

            bbox = None
            if import_record.bbox_min and import_record.bbox_max:
                b0, b1 = import_record.bbox_min, import_record.bbox_max
                bbox = BoundingBox3D(
                    min_point=CanonicalPoint3D(
                        x=_qty(b0[0]), y=_qty(b0[1]), z=_qty(b0[2])
                    ),
                    max_point=CanonicalPoint3D(
                        x=_qty(b1[0]), y=_qty(b1[1]), z=_qty(b1[2])
                    ),
                )

            geo = CanonicalGeometry(
                geometry_id=f"GEO_{ctx.workflow_id}",
                surfaces=tuple(surfaces),
                bounding_box=bbox,
                source_entity_ref=path,
            )

            # --- Build CanonicalTopology from the still-active gmsh model ---
            # parse_step_file() leaves the model loaded; build_canonical_topology()
            # reads from it without calling initialize/clear/finalize.
            topo = build_canonical_topology(
                topology_id=f"TOPO_{ctx.workflow_id}",
                step_path=path,
            )

            ctx.canonical_geometry = geo
            ctx.canonical_topology = topo
            result.provenance["canonical_surfaces"] = len(surfaces)
            result.provenance["canonical_topology_faces"] = (
                sum(len(b.shells) for b in topo.bodies) if topo.bodies else 0
            )
            result.provenance["brep_kernel"] = "gmsh-occ"

        except ImportError:
            result.warnings.append(
                "gmsh/OCC unavailable — canonical geometry not extracted; "
                "feature recognition will use 2D/NONE path"
            )
        except Exception as exc:
            result.warnings.append(
                f"Canonical geometry extraction failed (non-fatal): {exc!r}"
            )
