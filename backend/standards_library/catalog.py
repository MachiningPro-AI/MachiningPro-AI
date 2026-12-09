"""
Standards Library catalog — metadata only, no copyrighted text.

STANDARDS_LIBRARY_READY=YES
STANDARDS_RELATIONSHIPS_READY=YES

Each record stores:
  STANDARD_ID, ORGANIZATION, STANDARD_NUMBER, TITLE, EDITION, YEAR,
  DOMAIN, SCOPE_SUMMARY, RELATED_MODULES, SOURCE_REFERENCE, VALIDATION_STATUS

No standard body text is stored.  Relationships are only created where
actual project evidence (seed data, feature code, drawing intelligence)
references a specific standard.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StandardRecord:
    standard_id: str
    organization: str
    standard_number: str
    title: str
    edition: str
    year: int
    domain: str
    scope_summary: str
    related_modules: list[str]
    source_reference: str
    validation_status: str  # "REFERENCED_IN_PROJECT" | "KNOWN_RELEVANT" | "INFORMATIONAL"
    limitations: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Canonical standard records — metadata only, no body text
# ---------------------------------------------------------------------------
# Only standards with direct evidence in MachiningPro AI project modules
# are listed as REFERENCED_IN_PROJECT.  Others are KNOWN_RELEVANT (widely
# used in manufacturing software) or INFORMATIONAL (domain awareness).
# ---------------------------------------------------------------------------

_CATALOG: list[StandardRecord] = [

    # ── ISO Material groups ─────────────────────────────────────────────────
    StandardRecord(
        standard_id="ISO-513",
        organization="ISO",
        standard_number="ISO 513",
        title="Classification and application of hard cutting materials for metal removal"
              " with defined cutting edges — Designation of the main groups and groups"
              " of application",
        edition="4",
        year=2012,
        domain="CUTTING_TOOLS",
        scope_summary=(
            "Defines ISO material group codes P, M, K, N, S, H used to classify"
            " workpiece materials for cutting tool selection."
        ),
        related_modules=[
            "backend.cutting_tools.cutting_parameters",
            "backend.materials.seed_catalog",
        ],
        source_reference="ISO 513:2012(E)",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    # ── Tool interfaces ─────────────────────────────────────────────────────
    StandardRecord(
        standard_id="ISO-26623-1",
        organization="ISO",
        standard_number="ISO 26623-1",
        title="Polygonal taper interface with flange contact surface for tools"
              " — Part 1: Dimensions and designation of shanks",
        edition="2",
        year=2014,
        domain="TOOL_HOLDERS",
        scope_summary=(
            "Defines the PSC (Polygon Shank Capto) interface geometry used in"
            " turning and milling tool holders."
        ),
        related_modules=["backend.tool_holders.seed_catalog"],
        source_reference="ISO 26623-1:2014(E)",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    StandardRecord(
        standard_id="ISO-7388-1",
        organization="ISO",
        standard_number="ISO 7388-1",
        title="Tool shanks with 7/24 taper for automatic tool changers — Part 1:"
              " Dimensions and designation of shanks of forms A, AD, B, BD, E and ED",
        edition="4",
        year=2007,
        domain="TOOL_HOLDERS",
        scope_summary=(
            "Defines CAT/BT/ISO taper shank geometry for machining centre"
            " tool holders."
        ),
        related_modules=["backend.tool_holders.seed_catalog"],
        source_reference="ISO 7388-1:2007(E)",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    StandardRecord(
        standard_id="DIN-69871",
        organization="DIN",
        standard_number="DIN 69871",
        title="Werkzeugaufnahmen für automatischen Werkzeugwechsel — Steilkegelschaft",
        edition="1",
        year=1995,
        domain="TOOL_HOLDERS",
        scope_summary=(
            "German standard defining SK (steep-taper) tool shank interfaces"
            " referenced in holder catalog entries."
        ),
        related_modules=["backend.tool_holders.seed_catalog"],
        source_reference="DIN 69871:1995",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    # ── Drawing / GD&T ──────────────────────────────────────────────────────
    StandardRecord(
        standard_id="ISO-1101",
        organization="ISO",
        standard_number="ISO 1101",
        title="Geometrical product specifications (GPS) — Geometrical tolerancing"
              " — Tolerances of form, orientation, location and run-out",
        edition="3",
        year=2017,
        domain="DRAWING_GDT",
        scope_summary=(
            "Defines GD&T symbols, tolerance frames, and datum references used in"
            " the drawing intelligence module."
        ),
        related_modules=[
            "backend.drawing_intelligence",
            "backend.gdt",
        ],
        source_reference="ISO 1101:2017(E)",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    StandardRecord(
        standard_id="ASME-Y14-5",
        organization="ASME",
        standard_number="ASME Y14.5",
        title="Dimensioning and Tolerancing",
        edition="2018",
        year=2018,
        domain="DRAWING_GDT",
        scope_summary=(
            "US GD&T standard widely used alongside ISO 1101; tolerancing symbols"
            " parsed in drawing analysis."
        ),
        related_modules=["backend.drawing_intelligence"],
        source_reference="ASME Y14.5-2018",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    # ── Machining / surface finish ───────────────────────────────────────────
    StandardRecord(
        standard_id="ISO-4287",
        organization="ISO",
        standard_number="ISO 4287",
        title="Geometrical Product Specifications (GPS) — Surface texture: Profile method"
              " — Terms, definitions and surface texture parameters",
        edition="1",
        year=1997,
        domain="SURFACE_FINISH",
        scope_summary=(
            "Defines Ra, Rz, and other surface roughness parameters referenced"
            " in process planning and feature recognition."
        ),
        related_modules=[
            "backend.process_planning",
            "backend.full_analysis",
        ],
        source_reference="ISO 4287:1997(E)",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    # ── NC / G-code ─────────────────────────────────────────────────────────
    StandardRecord(
        standard_id="ISO-6983-1",
        organization="ISO",
        standard_number="ISO 6983-1",
        title="Automation systems and integration — Numerical control of machines"
              " — Program format and definitions of address words"
              " — Part 1: Data format for positioning, line motion and contouring control systems",
        edition="2",
        year=2009,
        domain="NC_GCODE",
        scope_summary=(
            "Defines the G-code / M-code address word format used by the"
            " postprocessors and NC generation modules."
        ),
        related_modules=[
            "backend.nc",
            "backend.controller_library.catalog",
        ],
        source_reference="ISO 6983-1:2009(E)",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    # ── Material / engineering ───────────────────────────────────────────────
    StandardRecord(
        standard_id="ISO-4957",
        organization="ISO",
        standard_number="ISO 4957",
        title="Tool steels",
        edition="3",
        year=2018,
        domain="MATERIALS",
        scope_summary=(
            "Classification of tool steels; relevant to tool and workpiece"
            " material coding in the materials library."
        ),
        related_modules=["backend.materials.seed_catalog"],
        source_reference="ISO 4957:2018(E)",
        validation_status="KNOWN_RELEVANT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    StandardRecord(
        standard_id="EN-10027-1",
        organization="CEN",
        standard_number="EN 10027-1",
        title="Designation systems for steels — Part 1: Steel names",
        edition="2",
        year=2016,
        domain="MATERIALS",
        scope_summary=(
            "European system for steel name designations (e.g. S355, C45)"
            " used in the materials library."
        ),
        related_modules=["backend.materials.seed_catalog"],
        source_reference="EN 10027-1:2016",
        validation_status="REFERENCED_IN_PROJECT",
        limitations=["Standard text not reproduced; metadata only."],
    ),

    # ── Safety ──────────────────────────────────────────────────────────────
    StandardRecord(
        standard_id="ISO-16090-1",
        organization="ISO",
        standard_number="ISO 16090-1",
        title="Machine tools safety — Machining centres, milling machines,"
              " transfer machines — Part 1: Safety requirements",
        edition="1",
        year=2017,
        domain="MACHINE_SAFETY",
        scope_summary=(
            "Safety requirements for machining centres; informational reference"
            " for machine capability and operation limits."
        ),
        related_modules=["backend.machines.seed_catalog"],
        source_reference="ISO 16090-1:2017(E)",
        validation_status="INFORMATIONAL",
        limitations=["Standard text not reproduced; metadata only."],
    ),
]

# ---------------------------------------------------------------------------
# Standard relationships — domain → module links
# ---------------------------------------------------------------------------

_RELATIONSHIPS: dict[str, list[str]] = {
    "MATERIAL_TO_STANDARD": ["ISO-513", "EN-10027-1", "ISO-4957"],
    "TOOL_INTERFACE_TO_STANDARD": ["ISO-26623-1", "ISO-7388-1", "DIN-69871"],
    "DRAWING_GDT_TO_STANDARD": ["ISO-1101", "ASME-Y14-5"],
    "MACHINING_PROCESS_TO_STANDARD": ["ISO-4287", "ISO-513"],
    "NC_GCODE_TO_STANDARD": ["ISO-6983-1"],
    "MACHINE_SAFETY_TO_STANDARD": ["ISO-16090-1"],
}


# ---------------------------------------------------------------------------
# Public accessors
# ---------------------------------------------------------------------------

def get_standards_catalog() -> list[StandardRecord]:
    return list(_CATALOG)


def get_standard_by_id(standard_id: str) -> StandardRecord | None:
    for s in _CATALOG:
        if s.standard_id == standard_id:
            return s
    return None


def get_standards_by_domain(domain: str) -> list[StandardRecord]:
    return [s for s in _CATALOG if s.domain == domain.upper()]


def get_standards_for_module(module: str) -> list[StandardRecord]:
    return [s for s in _CATALOG if module in s.related_modules]


def get_relationships() -> dict[str, list[str]]:
    return dict(_RELATIONSHIPS)


def get_standards_for_relationship(relation_key: str) -> list[StandardRecord]:
    ids = _RELATIONSHIPS.get(relation_key.upper(), [])
    return [s for s in _CATALOG if s.standard_id in ids]
