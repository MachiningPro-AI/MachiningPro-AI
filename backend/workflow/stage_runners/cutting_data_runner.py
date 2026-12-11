"""Cutting Data stage runner (stage 08).

Delegates to backend.interoperability.cutting_data_engine (Level-6).
DUPLICATE_LOGIC=NO — calls existing engine without reimplementing cutting math.

KL-CUTDATA-01 fix:
- Removed hardcoded operation_type="MILLING" and MachineToolIntelligenceResult.empty() stub.
- Now builds real MachineToolIntelligenceResult from ctx.selected_tool_ids and
  ctx.selected_machine_id via cutting_data_bridge.
- Derives MaterialRecord from ctx.material_iso_group (not hardcoded).
- Preserves per-step traceability for all process steps.
"""
from __future__ import annotations

from ..enums import StageStatus, WorkflowStage
from ..models import KnownUnknown, StageResult, WorkflowContext
from .base import StageRunner


class CuttingDataRunner(StageRunner):
    stage = WorkflowStage.CUTTING_DATA

    def run(self, ctx: WorkflowContext) -> StageResult:
        missing: list[str] = []
        unknowns: list[KnownUnknown] = []

        if not ctx.tool_candidates_ref:
            missing.append("tool_candidates_ref")
            unknowns.append(
                KnownUnknown(
                    category="tool_availability",
                    description="Tool candidates not available; tool selection must complete first",
                    stage=self.stage,
                )
            )
        if not ctx.material_ref:
            missing.append("material_ref")
            unknowns.append(
                KnownUnknown(
                    category="material_unknown",
                    description=(
                        "Material reference is missing; "
                        "cutting data requires material identity"
                    ),
                    stage=self.stage,
                )
            )

        if missing:
            return self._blocked(
                f"Missing required inputs: {', '.join(missing)}",
                ctx,
                known_unknowns=unknowns,
            )

        result = StageResult(
            stage=self.stage,
            status=StageStatus.RUNNING,
            input_refs={
                "tool_candidates_ref": ctx.tool_candidates_ref,
                "material_ref": ctx.material_ref,
                "process_step_count": len(ctx.process_steps),
                "workflow_id": ctx.workflow_id,
            },
        )

        try:
            from backend.interoperability.cutting_data_engine import (
                derive_cutting_data_intelligence,
            )
            from backend.interoperability.cutting_data_intelligence import (
                CuttingDataPlanStatus,
            )
            from backend.workflow.stage_runners.cutting_data_bridge import (
                build_material_record,
                build_mti_from_workflow_context,
            )

            # Build real Level-5 input from actual workflow context.
            # Uses selected tool catalog records and selected machine — no empty stub.
            mti_result = build_mti_from_workflow_context(ctx)
            mat_record = build_material_record(ctx)

            cd_result = derive_cutting_data_intelligence(
                mti_result=mti_result,
                geometry=getattr(ctx, "canonical_geometry", None),
                material=mat_record,
            )

            # Per-step traceability: record which steps were evaluated and their
            # operations, so downstream stages can correlate step_id → cutting data.
            step_operations = [
                str(s.operation_type) for s in ctx.process_steps if s.operation_type
            ]
            evaluated_step_count = len(ctx.process_steps)

            cutting_data_ref = f"CUTTING_DATA_{ctx.workflow_id}"
            ctx.cutting_data_ref = cutting_data_ref

            candidate_count = len(cd_result.cutting_data_candidates)
            result.output_refs["cutting_data_ref"] = cutting_data_ref
            result.output_refs["plan_status"] = str(cd_result.status)
            result.output_refs["candidate_count"] = candidate_count
            result.output_refs["process_step_count"] = evaluated_step_count
            result.output_refs["step_operations"] = step_operations
            result.output_refs["material_group"] = mat_record.material_group
            result.output_refs["material_iso_group"] = getattr(ctx, "material_iso_group", None)
            result.output_refs["machine_id"] = ctx.selected_machine_id
            result.output_refs["tool_ids"] = list(ctx.selected_tool_ids or [])
            result.provenance["cutting_data_engine"] = "Level6_CuttingDataIntelligenceEngine"
            result.provenance["mti_basis"] = "WORKFLOW_CONTEXT"
            result.provenance["tool_candidate_count"] = len(mti_result.tool_candidates)
            result.provenance["machine_candidate_count"] = len(mti_result.machine_candidates)
            result.provenance["evidence"] = "DERIVED"
            result.review_required = True

            if cd_result.status == CuttingDataPlanStatus.CANDIDATE_PLAN:
                result.status = StageStatus.PASS
            elif cd_result.status == CuttingDataPlanStatus.PARTIAL:
                result.status = StageStatus.PARTIAL
                result.warnings.append(
                    f"Cutting data plan is PARTIAL: {cd_result.status}; "
                    "some operations lack sufficient input data."
                )
            else:
                # INSUFFICIENT_DATA — not enough info, but not a hard failure
                result.status = StageStatus.PARTIAL
                result.warnings.append(
                    f"Cutting data plan status is {cd_result.status}; "
                    "insufficient process/tool/material data for full derivation."
                )
                for w in cd_result.warnings:
                    result.warnings.append(str(w))
                result.known_unknowns.append(
                    KnownUnknown(
                        category="cutting_data_insufficient",
                        description=str(cd_result.status),
                        stage=self.stage,
                    )
                )

        except ImportError as exc:
            result.status = StageStatus.PARTIAL
            result.warnings.append(f"Cutting data engine unavailable: {exc}")
            result.known_unknowns.append(
                KnownUnknown(
                    category="cutting_data_module",
                    description=str(exc),
                    stage=self.stage,
                )
            )
            cutting_data_ref = f"CUTTING_DATA_PARTIAL_{ctx.workflow_id}"
            ctx.cutting_data_ref = cutting_data_ref
            result.output_refs["cutting_data_ref"] = cutting_data_ref
        except Exception as exc:
            result.status = StageStatus.PARTIAL
            result.warnings.append(f"Cutting data partially resolved: {exc!r}")
            cutting_data_ref = f"CUTTING_DATA_PARTIAL_{ctx.workflow_id}"
            ctx.cutting_data_ref = cutting_data_ref
            result.output_refs["cutting_data_ref"] = cutting_data_ref

        result.finish()
        return result
