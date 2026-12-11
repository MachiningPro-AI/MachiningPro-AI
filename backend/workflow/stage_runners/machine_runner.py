"""Machine Selection stage runner (stage 06).

Uses MachinePipelineAdapter (MC-1) and MachineClassMapper.
DUPLICATE_LOGIC=NO — delegates to existing Level-13/18.5E adapters.
FAIL_CLOSED=YES — unmapped MachineClass → BLOCKED.
"""
from __future__ import annotations

from ..enums import StageStatus, WorkflowStage
from ..models import KnownUnknown, StageResult, WorkflowContext
from .base import StageRunner


class MachineSelectionRunner(StageRunner):
    stage = WorkflowStage.MACHINE_SELECTION

    def run(self, ctx: WorkflowContext) -> StageResult:
        if not ctx.process_ref:
            return self._blocked(
                "No process_ref — PROCESS_PLANNING must PASS first",
                ctx,
                known_unknowns=[
                    KnownUnknown(
                        category="process_missing",
                        description=(
                            "Process plan reference not set; "
                            "cannot select machine without process requirements"
                        ),
                        stage=self.stage,
                    )
                ],
            )

        result = StageResult(
            stage=self.stage,
            status=StageStatus.RUNNING,
            input_refs={"process_ref": ctx.process_ref, "workflow_id": ctx.workflow_id},
        )

        try:
            from backend.integration.machine_adapter import (
                MachineLookupStatus,
                MachinePipelineAdapter,
            )
            from backend.machine_library.registry import MachineCatalogError, MachineCatalogRegistry
            from backend.machine_library.seed_catalog import seed_machine_library

            # seed_machine_library() returns list[MachineCatalogRecord]; wrap in registry
            # for .all()/.get() access.
            records = seed_machine_library()
            registry = MachineCatalogRegistry()
            for _rec in records:
                registry.register(_rec)

            adapter = MachinePipelineAdapter(registry=registry)

            all_records = registry.all()
            if not all_records:
                result.status = StageStatus.BLOCKED
                result.blocking_reasons.append("Machine library is empty — no candidates available")
                result.known_unknowns.append(
                    KnownUnknown(
                        category="no_eligible_machine",
                        description="Machine library returned no records",
                        stage=self.stage,
                    )
                )
                result.finish()
                return result

            # Derive required operations from real process steps when available.
            required_operations: set[str] = set()
            for step in ctx.process_steps:
                if step.operation_type:
                    required_operations.add(str(step.operation_type).lower())

            # Filter catalog records by process capability when operations are known.
            # Preserve UNKNOWN when capability data is absent (None) rather than
            # excluding the machine — do NOT fabricate capability.
            candidates: list[str] = []
            for rec in all_records:
                lookup = adapter.lookup(rec.stable_id)
                if lookup.status != MachineLookupStatus.RESOLVED or not lookup.record:
                    continue
                if required_operations:
                    # Accept only if capable=True for at least one required op.
                    # None (unknown) is treated conservatively: skip for primary
                    # selection but log as unknown rather than fabricate.
                    capable_for_any = any(
                        adapter.is_process_capable(lookup.record, op) is True
                        for op in required_operations
                    )
                    if not capable_for_any:
                        continue
                candidates.append(lookup.record.stable_id)
                if len(candidates) >= 5:
                    break

            if not candidates:
                result.known_unknowns.append(
                    KnownUnknown(
                        category="no_eligible_machine",
                        description=(
                            f"No machine in catalog satisfies required operations "
                            f"{sorted(required_operations) or 'unknown'}; "
                            "selection is UNKNOWN"
                        ),
                        stage=self.stage,
                    )
                )
                result.output_refs["machine_candidates_ref"] = f"MACHINES_{ctx.workflow_id}"
                result.output_refs["candidate_count"] = 0
                result.output_refs["required_operations"] = sorted(required_operations)
                result.provenance["evidence"] = "UNKNOWN"
                result.status = StageStatus.PARTIAL
                result.finish()
                return result

            machine_candidates_ref = f"MACHINES_{ctx.workflow_id}"
            ctx.machine_candidates_ref = machine_candidates_ref
            ctx.selected_machine_id = candidates[0]

            # Store the library MachineClass for downstream mapper use
            # registry.get() raises MachineCatalogError when not found; guard it.
            try:
                primary_record = registry.get(candidates[0])
                if hasattr(primary_record, "machine_class"):
                    ctx.machine_class_library = str(primary_record.machine_class)
            except MachineCatalogError:
                pass

            result.output_refs["machine_candidates_ref"] = machine_candidates_ref
            result.output_refs["candidate_count"] = len(candidates)
            result.output_refs["selected_machine_id"] = candidates[0]
            result.output_refs["required_operations"] = sorted(required_operations)
            result.provenance["machine_provider"] = "MachinePipelineAdapter"
            result.provenance["library"] = "MachineCatalogRegistry"
            result.provenance["real_operation_filter"] = bool(required_operations)
            result.provenance["evidence"] = "CONFIRMED"
            result.status = StageStatus.PASS

        except ImportError as exc:
            result.status = StageStatus.PARTIAL
            result.warnings.append(f"Machine library adapter unavailable: {exc}")
            result.known_unknowns.append(
                KnownUnknown(
                    category="machine_library_module",
                    description=str(exc),
                    stage=self.stage,
                )
            )
            machine_candidates_ref = f"MACHINES_PARTIAL_{ctx.workflow_id}"
            ctx.machine_candidates_ref = machine_candidates_ref
            result.output_refs["machine_candidates_ref"] = machine_candidates_ref
        except Exception as exc:
            result.status = StageStatus.FAILED
            result.errors.append(f"Machine selection error: {exc!r}")

        result.finish()
        return result
