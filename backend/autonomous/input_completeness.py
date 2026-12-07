"""
Input Completeness Engine — determines what information is available, inferred,
missing-optional, or missing-critical at workflow start.

FILE_SPECIFIC_LOGIC_FOUND=NO
FAKE_MATERIAL_INFERENCE=NO (material never inferred from filename or shape)
INPUT_COMPLETENESS_ENGINE_READY=YES
"""

from __future__ import annotations

from .models import (
    AutonomousStage,
    AutonomousWorkflowRequest,
    EngineeringQuestion,
    InputCompletenessResult,
    InputStatus,
)


def check_input_completeness(req: AutonomousWorkflowRequest) -> InputCompletenessResult:
    """
    Evaluate what inputs are available for the given request.

    Rules:
    - material is NEVER inferred from filename or shape geometry.
    - fixture is NOT_REQUIRED when only 3-axis milling (determined later).
    - commercial_rates absence degrades cost confidence but does not block.
    """
    result = InputCompletenessResult()

    # CAD file — critical
    result.cad_file = InputStatus.PROVIDED if req.file_ref else InputStatus.NOT_PROVIDED

    # Material — optional but degrades cutting parameter confidence
    if req.material_id:
        result.material = InputStatus.PROVIDED
    else:
        result.material = InputStatus.NOT_PROVIDED
        result.missing_optional.append("material_id")

    # Quantity — optional; absence reduces cost confidence
    if req.quantity is not None and req.quantity > 0:
        result.quantity = InputStatus.PROVIDED
    else:
        result.quantity = InputStatus.NOT_PROVIDED
        result.missing_optional.append("quantity")

    # Stock — optional; can be inferred from geometry bounding box
    if req.stock_bbox:
        result.stock = InputStatus.PROVIDED
    else:
        result.stock = InputStatus.INFERRED_FROM_GEOMETRY
        # Not missing — will be auto-computed from part bounding box

    # Tolerance / surface requirements — not in request; always NOT_PROVIDED
    result.tolerance_requirements = InputStatus.NOT_PROVIDED
    result.surface_requirements = InputStatus.NOT_PROVIDED
    result.missing_optional.extend(["tolerance_requirements", "surface_requirements"])

    # Machine constraints
    if req.machine_id or (req.engineer_constraints and req.engineer_constraints.get("machine_id")):
        result.machine_constraints = InputStatus.PROVIDED
    else:
        result.machine_constraints = InputStatus.NOT_PROVIDED
        result.missing_optional.append("machine_constraints")

    # Tool constraints
    if req.engineer_constraints and req.engineer_constraints.get("tool_constraints"):
        result.tool_constraints = InputStatus.PROVIDED
    else:
        result.tool_constraints = InputStatus.NOT_PROVIDED
        # Not critical — selection engine will use catalog

    # Fixture
    if req.fixture_ref:
        result.fixture = InputStatus.PROVIDED
    else:
        result.fixture = InputStatus.NOT_PROVIDED
        # Not missing_critical — fixture absence → NOT_PERFORMED on fixture collision

    # Commercial rates
    if req.commercial_rates and len(req.commercial_rates) > 0:
        result.commercial_rates = InputStatus.PROVIDED
    else:
        result.commercial_rates = InputStatus.NOT_PROVIDED
        result.missing_optional.append("commercial_rates")

    # Critical check: only CAD file is truly critical
    if result.cad_file != InputStatus.PROVIDED:
        result.missing_critical.append("file_ref")
        result.can_proceed = False
    else:
        result.can_proceed = True

    return result


def generate_engineering_questions(
    req: AutonomousWorkflowRequest,
    completeness: InputCompletenessResult,
) -> list[EngineeringQuestion]:
    """
    Generate structured engineering questions for missing inputs.
    Questions are derived from actual missing dependencies — never fabricated.
    """
    questions: list[EngineeringQuestion] = []

    if completeness.material == InputStatus.NOT_PROVIDED:
        questions.append(EngineeringQuestion(
            question_id="Q-MAT-01",
            stage=AutonomousStage.S05_MATERIAL,
            priority="HIGH",
            field="material_id",
            question_text=(
                "What material is this part made from? "
                "(e.g. AlCuMg2 / 42CrMo4 / 316L / PA66)"
            ),
            impact=(
                "Without material: cutting parameters will be NOT_PROVIDED. "
                "Tool selection will use geometry-only rules. "
                "Cost estimation will be incomplete."
            ),
        ))

    if completeness.quantity == InputStatus.NOT_PROVIDED:
        questions.append(EngineeringQuestion(
            question_id="Q-QTY-01",
            stage=AutonomousStage.S19_COST,
            priority="MEDIUM",
            field="quantity",
            question_text="What is the production quantity (number of parts)?",
            impact=(
                "Without quantity: setup cost amortization cannot be calculated. "
                "Per-part cost confidence will be LOW."
            ),
        ))

    if completeness.fixture == InputStatus.NOT_PROVIDED:
        questions.append(EngineeringQuestion(
            question_id="Q-FIX-01",
            stage=AutonomousStage.S15_DIGITAL_TWIN,
            priority="MEDIUM",
            field="fixture_ref",
            question_text=(
                "Is a fixture used? If yes, please provide fixture geometry reference."
            ),
            impact=(
                "Without fixture geometry: fixture collision verification "
                "will be NOT_PERFORMED (never assumed PASS)."
            ),
        ))

    if completeness.machine_constraints == InputStatus.NOT_PROVIDED:
        questions.append(EngineeringQuestion(
            question_id="Q-MCH-01",
            stage=AutonomousStage.S08_MACHINE_SELECTION,
            priority="LOW",
            field="machine_id",
            question_text=(
                "Are there machine constraints? "
                "(e.g. specific machine required, axis count, travel limits)"
            ),
            impact=(
                "Without constraints: machine will be recommended from catalog. "
                "Recommendation may not match shop-floor availability."
            ),
        ))

    if completeness.commercial_rates == InputStatus.NOT_PROVIDED:
        questions.append(EngineeringQuestion(
            question_id="Q-COST-01",
            stage=AutonomousStage.S19_COST,
            priority="LOW",
            field="commercial_rates",
            question_text=(
                "Are commercial rates available? "
                "(machine hourly rate, labor rate, material cost/kg)"
            ),
            impact=(
                "Without rates: cost analysis will be NOT_PROVIDED. "
                "Cycle time will still be estimated."
            ),
        ))

    if completeness.tolerance_requirements == InputStatus.NOT_PROVIDED:
        questions.append(EngineeringQuestion(
            question_id="Q-TOL-01",
            stage=AutonomousStage.S07_PROCESS_STRATEGY,
            priority="LOW",
            field="tolerance_requirements",
            question_text=(
                "Are critical tolerance or surface finish requirements known? "
                "(e.g. Ra ≤ 1.6 µm, IT7 bore tolerance)"
            ),
            impact=(
                "Without tolerances: finish operations may be under- or over-specified."
            ),
        ))

    return questions
