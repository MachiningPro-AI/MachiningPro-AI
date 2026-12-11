"""Feature Recognition stage runner (stage 03).

Delegates to backend.interoperability.feature_recognition.
DUPLICATE_LOGIC=NO — calls existing Level-3 engine.

Also resolves ctx.material_ref → ctx.material_iso_group via the Material Library
so that downstream TOOL_SELECTION has the ISO group available.
"""
from __future__ import annotations

from ..enums import StageStatus, WorkflowStage
from ..models import KnownUnknown, StageResult, WorkflowContext
from .base import StageRunner


class FeatureRecognitionRunner(StageRunner):
    stage = WorkflowStage.FEATURE_RECOGNITION

    def run(self, ctx: WorkflowContext) -> StageResult:
        if not ctx.geometry_ref:
            return self._blocked(
                "No geometry_ref — CAD_IMPORT must PASS first",
                ctx,
                known_unknowns=[
                    KnownUnknown(
                        category="geometry_missing",
                        description=(
                            "Geometry reference not set; "
                            "CAD import did not produce usable geometry"
                        ),
                        stage=self.stage,
                    )
                ],
            )

        result = StageResult(
            stage=self.stage,
            status=StageStatus.RUNNING,
            input_refs={"geometry_ref": ctx.geometry_ref, "workflow_id": ctx.workflow_id},
        )

        # --- Material resolution (must precede TOOL_SELECTION) ---
        self._resolve_material_iso_group(ctx, result)

        try:
            from backend.interoperability.feature_recognition import recognize_features

            # Pass real canonical geometry/topology when available (STEP B-Rep).
            # ctx.canonical_geometry and ctx.canonical_topology are set by
            # CadImportRunner._try_build_canonical_step() when gmsh+OCC is present.
            # For DXF/IGES or when gmsh is unavailable both remain None, and
            # recognize_features() falls back to the 2D/NONE recognition path.
            recog_result = recognize_features(
                geometry=ctx.canonical_geometry,
                topology=ctx.canonical_topology,
            )
            features_ref = f"FEATURES_{ctx.workflow_id}"
            ctx.features_ref = features_ref
            # Store the real ManufacturingFeature objects so ProcessPlanningRunner
            # can build real steps from them without an opaque ref lookup.
            ctx.recognized_features = recog_result.features
            result.output_refs["features_ref"] = features_ref
            result.output_refs["feature_count"] = len(recog_result.features)
            result.output_refs["topology_available"] = recog_result.topology_available
            result.output_refs["adjacency_available"] = recog_result.adjacency_available
            result.output_refs["feature_types"] = sorted(
                {str(f.feature_type) for f in recog_result.features}
            )
            result.provenance["recognition_path"] = recog_result.recognition_basis
            result.provenance["feature_count"] = len(recog_result.features)
            result.provenance["real_geometry_used"] = ctx.canonical_geometry is not None
            result.provenance["real_topology_used"] = ctx.canonical_topology is not None
            result.provenance["evidence"] = "DERIVED"
            result.review_required = True
            result.status = StageStatus.PASS
        except ImportError as exc:
            result.status = StageStatus.PARTIAL
            result.warnings.append(f"Feature recognition module unavailable: {exc}")
            result.known_unknowns.append(
                KnownUnknown(
                    category="feature_recognition_module",
                    description=str(exc),
                    stage=self.stage,
                )
            )
            # Still set a ref so downstream can attempt to continue
            features_ref = f"FEATURES_PARTIAL_{ctx.workflow_id}"
            ctx.features_ref = features_ref
            result.output_refs["features_ref"] = features_ref
        except Exception as exc:
            result.status = StageStatus.FAILED
            result.errors.append(f"Feature recognition error: {exc!r}")

        result.finish()
        return result

    def _resolve_material_iso_group(
        self, ctx: WorkflowContext, result: StageResult
    ) -> None:
        """Resolve ctx.material_ref to ctx.material_iso_group via the Material Library.

        Uses MaterialPipelineAdapter (MC-2) so the mapping comes from the catalog,
        not hardcoded logic.  Sets ctx.material_iso_group only on RESOLVED.
        AMBIGUOUS or UNKNOWN results produce a known-unknown entry without blocking.
        """
        if not ctx.material_ref:
            result.known_unknowns.append(
                KnownUnknown(
                    category="material_unspecified",
                    description="No material_ref provided; material ISO group unknown",
                    stage=self.stage,
                )
            )
            return

        try:
            from backend.integration.material_adapter import (
                MaterialLookupStatus,
                MaterialPipelineAdapter,
            )

            adapter = MaterialPipelineAdapter()
            lookup = adapter.resolve(ctx.material_ref)

            if lookup.status == MaterialLookupStatus.RESOLVED and lookup.iso_group:
                ctx.material_iso_group = lookup.iso_group
                result.provenance["material_iso_group"] = lookup.iso_group
                result.provenance["material_stable_id"] = (
                    lookup.record.stable_id if lookup.record else None
                )
            elif lookup.status == MaterialLookupStatus.AMBIGUOUS:
                ids = [r.stable_id for r in lookup.ambiguous_records]
                result.known_unknowns.append(
                    KnownUnknown(
                        category="material_ambiguous",
                        description=(
                            f"Material '{ctx.material_ref}' matches multiple catalog records: "
                            f"{ids} — provide a more specific identifier"
                        ),
                        stage=self.stage,
                    )
                )
                result.warnings.append(
                    f"Material '{ctx.material_ref}' is ambiguous; "
                    "material_iso_group not set"
                )
            else:
                result.known_unknowns.append(
                    KnownUnknown(
                        category="material_unknown",
                        description=(
                            f"Material '{ctx.material_ref}' not found in catalog; "
                            "provide explicit ISO group or use a catalog identifier"
                        ),
                        stage=self.stage,
                    )
                )
                result.warnings.append(
                    f"Material '{ctx.material_ref}' not resolved; "
                    "material_iso_group not set"
                )

        except ImportError as exc:
            result.warnings.append(f"Material library adapter unavailable: {exc}")
        except Exception as exc:
            result.warnings.append(
                f"Material resolution failed (non-fatal): {exc!r}"
            )
