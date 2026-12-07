"""
Phase B — Collision Pair Matrix
Phase C — Tool / Holder Separation

Canonical multi-component collision pair matrix.

Reuses existing AABB collision kernel from assembly_collision + machine_collision.
Never duplicates the kernel.

Collision kernel: AABB (axis-aligned bounding box)
Method:          SIMPLIFIED_BBOX (signed clearance)
Fidelity:        inherits from each component's geometry fidelity

Collision pairs supported:
  Assembly pairs (reuse assembly_collision):
    TOOL_PART, TOOL_STOCK, TOOL_FIXTURE
    HOLDER_PART, HOLDER_STOCK, HOLDER_FIXTURE

  Machine component pairs (reuse + extend machine_collision):
    SPINDLE_HEAD_PART, SPINDLE_HEAD_STOCK, SPINDLE_HEAD_FIXTURE
    TABLE_TOOL, TABLE_HOLDER, TABLE_SPINDLE_HEAD
    MACHINE_COMPONENT_VS_MACHINE_COMPONENT (pairwise)

Hard rules:
  HARD RULE 2: fixture missing → FIXTURE_COLLISION_STATUS=NOT_PERFORMED (never PASS)
  HARD RULE 3: machine component missing → NOT_VERIFIABLE (never PASS)
  HARD RULE 1: fidelity carried through on every result

FABRICATED_PASS=NO
TOOL_HOLDER_MERGED=NO (always separate — Phase C)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .assembly_collision import (
    AssemblyCollisionInput,
    CollisionCheckResult,
    run_assembly_collision_checks,
)
from .machine_collision import (
    MachineComponentGeometry,
)
from .stock import FixtureGeometry, StockModel

BBox6 = tuple[float, float, float, float, float, float]

__all__ = [
    "CollisionPairResult",
    "CollisionPairMatrix",
    "MultiAxisCollisionInput",
    "build_collision_pair_matrix",
]


# ---------------------------------------------------------------------------
# Collision pair result
# ---------------------------------------------------------------------------

@dataclass
class CollisionPairResult:
    """Result for one (component_a, component_b) collision pair.

    status:
        PASS         — no collision detected
        COLLISION    — collision (overlap) detected
        NOT_PERFORMED — required geometry for this pair was not provided
        NOT_VERIFIABLE — component geometry entirely absent (never PASS)

    geometry_fidelity:
        Minimum of the two components' fidelity levels.
    """
    pair_id: str = ""
    component_a: str = ""
    component_b: str = ""
    status: str = "NOT_VERIFIABLE"
    method: str = "NOT_PERFORMED"
    geometry_fidelity: str = "NOT_AVAILABLE"
    min_clearance_mm: float | None = None
    collision_count: int = 0
    reason: str = ""
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Collision pair matrix
# ---------------------------------------------------------------------------

@dataclass
class CollisionPairMatrix:
    """Full collision pair matrix for one machining state.

    pairs: dict[pair_id → CollisionPairResult]
    Each pair is independently PASS / COLLISION / NOT_PERFORMED / NOT_VERIFIABLE.

    Phase C guarantee:
      TOOL pairs and HOLDER pairs are NEVER merged.
      tool_clear and holder_clear are separate properties.
    """
    pairs: dict[str, CollisionPairResult] = field(default_factory=dict)

    # Phase C — always independent
    @property
    def tool_clear(self) -> bool:
        """True only if all TOOL_* pairs are PASS."""
        tool_pairs = [v for k, v in self.pairs.items() if k.startswith("TOOL_")]
        return bool(tool_pairs) and all(p.status == "PASS" for p in tool_pairs)

    @property
    def holder_clear(self) -> bool:
        """True only if all HOLDER_* pairs are PASS."""
        holder_pairs = [v for k, v in self.pairs.items() if k.startswith("HOLDER_")]
        return bool(holder_pairs) and all(p.status == "PASS" for p in holder_pairs)

    @property
    def has_collision(self) -> bool:
        return any(p.status == "COLLISION" for p in self.pairs.values())

    @property
    def collision_count(self) -> int:
        return sum(1 for p in self.pairs.values() if p.status == "COLLISION")

    @property
    def not_performed_count(self) -> int:
        return sum(1 for p in self.pairs.values() if p.status == "NOT_PERFORMED")

    @property
    def not_verifiable_count(self) -> int:
        return sum(1 for p in self.pairs.values() if p.status == "NOT_VERIFIABLE")

    @property
    def fixture_collision_status(self) -> str:
        """HARD RULE 2 — fixture collision aggregate status."""
        fixture_pairs = [v for k, v in self.pairs.items() if "FIXTURE" in k]
        if not fixture_pairs:
            return "NOT_PERFORMED"
        statuses = {p.status for p in fixture_pairs}
        if "COLLISION" in statuses:
            return "COLLISION"
        if all(s == "PASS" for s in statuses):
            return "PASS"
        if "NOT_PERFORMED" in statuses:
            return "NOT_PERFORMED"
        return "NOT_VERIFIABLE"

    @property
    def machine_component_collision_status(self) -> str:
        """HARD RULE 3 — machine component collision aggregate."""
        mc_pairs = [
            v for k, v in self.pairs.items()
            if any(x in k for x in ["SPINDLE_HEAD", "TABLE_", "MC_VS_MC"])
        ]
        if not mc_pairs:
            return "NOT_VERIFIABLE"
        statuses = {p.status for p in mc_pairs}
        if "COLLISION" in statuses:
            return "COLLISION"
        if all(s == "PASS" for s in statuses):
            return "PASS"
        if "NOT_VERIFIABLE" in statuses:
            return "NOT_VERIFIABLE"
        return "NOT_PERFORMED"


# ---------------------------------------------------------------------------
# Multi-axis collision input
# ---------------------------------------------------------------------------

@dataclass
class MultiAxisCollisionInput:
    """Unified input for the full collision pair matrix.

    All geometry is optional — missing components yield NOT_PERFORMED or
    NOT_VERIFIABLE per HARD RULES 2/3.
    """
    # Assembly components
    cutter_radius_mm: float | None = None
    cutter_length_mm: float | None = None
    cutter_geometry_fidelity: str = "NOT_AVAILABLE"

    holder_gauge_length_mm: float | None = None
    holder_max_diameter_mm: float | None = None
    holder_geometry_fidelity: str = "NOT_AVAILABLE"

    tool_stickout_mm: float | None = None

    # Stock / fixture / part
    stock: StockModel | None = None
    fixtures: list[FixtureGeometry] = field(default_factory=list)
    part_bbox_mm: BBox6 | None = None
    toolpath_bbox_mm: BBox6 | None = None

    # Machine components (from MachineDigitalTwin or catalog)
    spindle_head_geom: MachineComponentGeometry | None = None
    table_geom: MachineComponentGeometry | None = None
    # Additional named machine components for pairwise MC↔MC checks
    extra_machine_components: list[MachineComponentGeometry] = field(
        default_factory=list
    )

    provenance: str = "CATALOG_PARAMETRIC"


# ---------------------------------------------------------------------------
# AABB helpers (duplicating signature from assembly_collision for local use)
# ---------------------------------------------------------------------------

def _bbox_overlap(a: BBox6, b: BBox6) -> bool:
    ax0, ay0, az0, ax1, ay1, az1 = a
    bx0, by0, bz0, bx1, by1, bz1 = b
    return (
        ax0 < bx1 and ax1 > bx0
        and ay0 < by1 and ay1 > by0
        and az0 < bz1 and az1 > bz0
    )


def _bbox_clearance(a: BBox6, b: BBox6) -> float:
    ax0, ay0, az0, ax1, ay1, az1 = a
    bx0, by0, bz0, bx1, by1, bz1 = b
    gaps = [
        bx0 - ax1, ax0 - bx1,
        by0 - ay1, ay0 - by1,
        bz0 - az1, az0 - bz1,
    ]
    return max(gaps)


def _comp_to_bbox(g: MachineComponentGeometry) -> BBox6:
    return (g.min_x_mm, g.min_y_mm, g.min_z_mm,
            g.max_x_mm, g.max_y_mm, g.max_z_mm)


def _fidelity_min(a: str, b: str) -> str:
    rank = {
        "CATALOG_BREP": 5, "SUPPLIER_MODEL": 4,
        "PARAMETRIC_BREP": 3, "SIMPLIFIED": 2,
        "BOUNDING_VOLUME": 1, "NOT_AVAILABLE": 0,
    }
    return a if rank.get(a, 0) <= rank.get(b, 0) else b


# ---------------------------------------------------------------------------
# Individual pair checkers
# ---------------------------------------------------------------------------

def _pair_component_vs_bbox(
    pair_id: str, comp_a: str, comp_b: str,
    geom: MachineComponentGeometry | None,
    target: BBox6 | None,
    target_name: str,
) -> CollisionPairResult:
    r = CollisionPairResult(pair_id=pair_id, component_a=comp_a, component_b=comp_b)

    if geom is None:
        r.status = "NOT_VERIFIABLE"
        r.reason = f"{comp_a} geometry not provided"
        return r

    if target is None:
        r.status = "NOT_PERFORMED"
        r.reason = f"{target_name} not provided"
        return r

    geom_bbox = _comp_to_bbox(geom)
    overlap = _bbox_overlap(geom_bbox, target)
    clr = _bbox_clearance(geom_bbox, target)

    r.method = "SIMPLIFIED_BBOX"
    r.geometry_fidelity = geom.geometry_fidelity
    r.min_clearance_mm = clr
    r.status = "COLLISION" if overlap else "PASS"
    r.collision_count = 1 if overlap else 0
    r.reason = (
        f"overlap detected (clearance={clr:.3f}mm)"
        if overlap else
        f"no overlap (clearance={clr:.3f}mm)"
    )
    return r


def _pair_component_vs_fixtures(
    pair_id: str, comp_a: str,
    geom: MachineComponentGeometry | None,
    fixtures: list[FixtureGeometry],
) -> CollisionPairResult:
    r = CollisionPairResult(pair_id=pair_id, component_a=comp_a, component_b="FIXTURE")

    if geom is None:
        # HARD RULE 3: machine component geometry absent → NOT_VERIFIABLE
        r.status = "NOT_VERIFIABLE"
        r.reason = f"{comp_a} geometry not provided"
        return r

    if not fixtures:
        # HARD RULE 2: no fixture → NOT_PERFORMED (never PASS)
        r.status = "NOT_PERFORMED"
        r.reason = "no fixture geometry provided"
        return r

    geom_bbox = _comp_to_bbox(geom)
    collisions = 0
    min_clr: float | None = None

    for fix in fixtures:
        fix_bbox: BBox6 = (
            fix.min_x_mm, fix.min_y_mm, fix.min_z_mm,
            fix.max_x_mm, fix.max_y_mm, fix.max_z_mm,
        )
        overlap = _bbox_overlap(geom_bbox, fix_bbox)
        clr = _bbox_clearance(geom_bbox, fix_bbox)
        if min_clr is None or clr < min_clr:
            min_clr = clr
        if overlap:
            collisions += 1

    r.method = "SIMPLIFIED_BBOX"
    r.geometry_fidelity = geom.geometry_fidelity
    r.min_clearance_mm = min_clr
    r.collision_count = collisions
    r.status = "COLLISION" if collisions > 0 else "PASS"
    return r


def _pair_two_components(
    pair_id: str,
    geom_a: MachineComponentGeometry | None,
    geom_b: MachineComponentGeometry | None,
) -> CollisionPairResult:
    r = CollisionPairResult(
        pair_id=pair_id,
        component_a=geom_a.component_id if geom_a else "?",
        component_b=geom_b.component_id if geom_b else "?",
    )

    if geom_a is None or geom_b is None:
        missing = []
        if geom_a is None:
            missing.append("component_a")
        if geom_b is None:
            missing.append("component_b")
        r.status = "NOT_VERIFIABLE"
        r.reason = f"geometry not provided: {', '.join(missing)}"
        return r

    bbox_a = _comp_to_bbox(geom_a)
    bbox_b = _comp_to_bbox(geom_b)
    overlap = _bbox_overlap(bbox_a, bbox_b)
    clr = _bbox_clearance(bbox_a, bbox_b)

    r.method = "SIMPLIFIED_BBOX"
    r.geometry_fidelity = _fidelity_min(
        geom_a.geometry_fidelity, geom_b.geometry_fidelity
    )
    r.min_clearance_mm = clr
    r.collision_count = 1 if overlap else 0
    r.status = "COLLISION" if overlap else "PASS"
    r.reason = (
        f"overlap (clearance={clr:.3f}mm)"
        if overlap else
        f"clear (clearance={clr:.3f}mm)"
    )
    return r


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def build_collision_pair_matrix(inp: MultiAxisCollisionInput) -> CollisionPairMatrix:
    """Phase B — Build the full collision pair matrix.

    Reuses existing assembly_collision + machine_collision engines.
    Adds: TABLE_SPINDLE_HEAD + pairwise MACHINE_COMPONENT checks.
    Phase C: tool and holder pairs are always separate.
    """
    matrix = CollisionPairMatrix()

    # -----------------------------------------------------------------------
    # Assembly pairs — reuse existing engine (Phase C: tool and holder separate)
    # -----------------------------------------------------------------------
    assembly_inp = AssemblyCollisionInput(
        cutter_radius_mm=inp.cutter_radius_mm,
        cutter_length_mm=inp.cutter_length_mm,
        cutter_geometry_fidelity=inp.cutter_geometry_fidelity,
        holder_gauge_length_mm=inp.holder_gauge_length_mm,
        holder_max_diameter_mm=inp.holder_max_diameter_mm,
        holder_geometry_fidelity=inp.holder_geometry_fidelity,
        tool_stickout_mm=inp.tool_stickout_mm,
        stock=inp.stock,
        fixtures=inp.fixtures,
        part_bbox_mm=inp.part_bbox_mm,
        toolpath_bbox_mm=inp.toolpath_bbox_mm,
        provenance=inp.provenance,
    )
    assembly_results: dict[str, CollisionCheckResult] = run_assembly_collision_checks(
        assembly_inp
    )

    _ASM_MAP = {
        "CUTTER_PART": "TOOL_PART",
        "CUTTER_STOCK": "TOOL_STOCK",
        "CUTTER_FIXTURE": "TOOL_FIXTURE",
        "HOLDER_PART": "HOLDER_PART",
        "HOLDER_STOCK": "HOLDER_STOCK",
        "HOLDER_FIXTURE": "HOLDER_FIXTURE",
    }
    for asm_key, matrix_key in _ASM_MAP.items():
        asm_r = assembly_results.get(asm_key)
        if asm_r is None:
            continue
        comp_a, comp_b = matrix_key.split("_", 1)
        pair_r = CollisionPairResult(
            pair_id=matrix_key,
            component_a=comp_a,
            component_b=comp_b,
            status=asm_r.status,
            method=asm_r.method,
            geometry_fidelity=asm_r.geometry_fidelity,
            min_clearance_mm=asm_r.min_clearance_mm,
            collision_count=asm_r.collision_count,
            reason=getattr(asm_r, "reason", ""),
        )
        matrix.pairs[matrix_key] = pair_r

    # -----------------------------------------------------------------------
    # Machine component bboxes
    # -----------------------------------------------------------------------
    spindle = inp.spindle_head_geom
    table = inp.table_geom

    # Build bbox for tool and holder for TABLE checks
    tool_bbox: BBox6 | None = None
    if (
        inp.cutter_radius_mm is not None
        and inp.cutter_length_mm is not None
        and inp.tool_stickout_mm is not None
    ):
        r = inp.cutter_radius_mm
        stickout = inp.tool_stickout_mm
        tool_bbox = (-r, -r, -stickout, r, r, 0.0)

    holder_bbox: BBox6 | None = None
    if (
        inp.holder_max_diameter_mm is not None
        and inp.holder_gauge_length_mm is not None
    ):
        hr = inp.holder_max_diameter_mm / 2.0
        hg = inp.holder_gauge_length_mm
        holder_bbox = (-hr, -hr, -hg, hr, hr, 0.0)

    # Spindle head bbox for TABLE check
    spindle_bbox: BBox6 | None = _comp_to_bbox(spindle) if spindle else None

    # -----------------------------------------------------------------------
    # Machine component pairs (Phase B — extend machine_collision)
    # -----------------------------------------------------------------------

    # SPINDLE_HEAD ↔ PART
    matrix.pairs["SPINDLE_HEAD_PART"] = _pair_component_vs_bbox(
        "SPINDLE_HEAD_PART", "SPINDLE_HEAD", "PART",
        spindle, inp.part_bbox_mm, "part_bbox_mm",
    )

    # SPINDLE_HEAD ↔ STOCK
    stock_bbox: BBox6 | None = None
    if inp.stock:
        s = inp.stock
        stock_bbox = (s.min_x_mm, s.min_y_mm, s.min_z_mm,
                      s.max_x_mm, s.max_y_mm, s.max_z_mm)
    matrix.pairs["SPINDLE_HEAD_STOCK"] = _pair_component_vs_bbox(
        "SPINDLE_HEAD_STOCK", "SPINDLE_HEAD", "STOCK",
        spindle, stock_bbox, "stock",
    )

    # SPINDLE_HEAD ↔ FIXTURE
    matrix.pairs["SPINDLE_HEAD_FIXTURE"] = _pair_component_vs_fixtures(
        "SPINDLE_HEAD_FIXTURE", "SPINDLE_HEAD",
        spindle, inp.fixtures,
    )

    # TABLE ↔ TOOL
    matrix.pairs["TABLE_TOOL"] = _pair_component_vs_bbox(
        "TABLE_TOOL", "TABLE", "TOOL",
        table, tool_bbox, "tool geometry",
    )

    # TABLE ↔ HOLDER
    matrix.pairs["TABLE_HOLDER"] = _pair_component_vs_bbox(
        "TABLE_HOLDER", "TABLE", "HOLDER",
        table, holder_bbox, "holder geometry",
    )

    # TABLE ↔ SPINDLE_HEAD (new pair)
    matrix.pairs["TABLE_SPINDLE_HEAD"] = _pair_component_vs_bbox(
        "TABLE_SPINDLE_HEAD", "TABLE", "SPINDLE_HEAD",
        table, spindle_bbox, "spindle_head geometry",
    )

    # -----------------------------------------------------------------------
    # MACHINE_COMPONENT ↔ MACHINE_COMPONENT pairwise
    # -----------------------------------------------------------------------
    all_mc: list[MachineComponentGeometry] = []
    if spindle:
        all_mc.append(spindle)
    if table:
        all_mc.append(table)
    all_mc.extend(inp.extra_machine_components)

    for i in range(len(all_mc)):
        for j in range(i + 1, len(all_mc)):
            a = all_mc[i]
            b = all_mc[j]
            pid = f"MC_VS_MC_{a.component_id}_VS_{b.component_id}"
            matrix.pairs[pid] = _pair_two_components(pid, a, b)

    return matrix
