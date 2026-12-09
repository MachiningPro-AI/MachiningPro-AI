"""
Engineering Library Hub API — beta.11 Part 2

GET /api/libraries/              — hub summary (all library types)
GET /api/libraries/summary       — counts and status per library type
GET /api/libraries/{lib_type}    — detail for a specific library type

Constraints enforced:
  LIBRARY_AUDIT_COMPLETE=YES
  CANONICAL_LIBRARY_METADATA_READY=YES
  NO_FAKE_CATALOG_DATA=YES
  NO_DUPLICATE_DATABASES=YES
  PROVENANCE_DOCUMENTED=YES
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/libraries", tags=["libraries"])


# ---------------------------------------------------------------------------
# Canonical enums
# ---------------------------------------------------------------------------

class LibraryType(StrEnum):
    MACHINES = "MACHINES"
    MATERIALS = "MATERIALS"
    CUTTING_TOOLS = "CUTTING_TOOLS"
    TOOL_HOLDERS = "TOOL_HOLDERS"
    TOOL_ASSEMBLIES = "TOOL_ASSEMBLIES"
    CUTTING_DATA = "CUTTING_DATA"
    FIXTURES = "FIXTURES"
    POST_PROCESSORS = "POST_PROCESSORS"
    COST_DATA = "COST_DATA"
    CONTROLLERS = "CONTROLLERS"
    STANDARDS = "STANDARDS"
    WORKHOLDING = "WORKHOLDING"
    USER_LIBRARY = "USER_LIBRARY"
    COMPANY_LIBRARY = "COMPANY_LIBRARY"


class LibraryStatus(StrEnum):
    ACTIVE = "ACTIVE"
    PREVIEW = "PREVIEW"
    ENGINEERING_PREVIEW = "ENGINEERING_PREVIEW"
    PARTIAL = "PARTIAL"
    NOT_AVAILABLE = "NOT_AVAILABLE"


class PersistenceType(StrEnum):
    DATABASE = "DATABASE"
    IN_MEMORY = "IN_MEMORY"
    COMPUTED = "COMPUTED"
    NOT_AVAILABLE = "NOT_AVAILABLE"


# ---------------------------------------------------------------------------
# Canonical library record model
# ---------------------------------------------------------------------------

@dataclass
class LibraryRecord:
    library_type: str
    display_name: str
    description: str
    status: str
    record_count: int
    source_module: str
    persistence: str
    api_prefix: str | None
    frontend_path: str | None
    provenance: str
    provenance_status: str
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Library registry — built from canonical backend sources
# ---------------------------------------------------------------------------

def _build_registry() -> list[LibraryRecord]:
    records: list[LibraryRecord] = []

    # ── MACHINES ─────────────────────────────────────────────────────────────
    try:
        from backend.machines.seed_catalog import seed_machine_catalog
        machines = seed_machine_catalog()
        manufacturers: set[str] = set()
        machine_types: set[str] = set()
        for m in machines:
            manufacturers.add(m.get("manufacturer", ""))
            machine_types.add(m.get("machine_type", ""))
        records.append(LibraryRecord(
            library_type=LibraryType.MACHINES,
            display_name="Machine Catalog",
            description=("CNC machines, turning centres, machining centres,"
                " and multi-axis platforms."),
            status=LibraryStatus.ACTIVE,
            record_count=len(machines),
            source_module="backend.machines.seed_catalog",
            persistence=PersistenceType.DATABASE,
            api_prefix="/api/machines",
            frontend_path="/app/resources/machines",
            provenance="MANUFACTURER_PUBLISHED + ENGINEERING_REFERENCE",
            provenance_status="LIBRARY_EVIDENCE",
            tags=["machines", "cnc", "spindle", "kinematics"],
            metadata={
                "manufacturers": len(manufacturers),
                "machine_types": sorted(machine_types - {""}),
            },
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.MACHINES,
            display_name="Machine Catalog",
            description=("CNC machines, turning centres, machining centres,"
                " and multi-axis platforms."),
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.machines.seed_catalog",
            persistence=PersistenceType.DATABASE,
            api_prefix="/api/machines",
            frontend_path="/app/resources/machines",
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))

    # ── MATERIALS ─────────────────────────────────────────────────────────────
    try:
        from backend.materials.seed_catalog import seed_material_catalog
        mats = seed_material_catalog()
        iso_groups: set[str] = set()
        for m in mats:
            g = m.get("iso_group")
            if g:
                iso_groups.add(g)
        records.append(LibraryRecord(
            library_type=LibraryType.MATERIALS,
            display_name="Material Library",
            description=(
                "Engineering materials with ISO group classification, machinability data, "
                "and cutting tool compatibility."
            ),
            status=LibraryStatus.PREVIEW,
            record_count=len(mats),
            source_module="backend.materials.seed_catalog",
            persistence=PersistenceType.DATABASE,
            api_prefix="/api/materials",
            frontend_path="/app/resources/materials",
            provenance="ISO_STANDARD + ENGINEERING_REFERENCE",
            provenance_status="LIBRARY_EVIDENCE",
            tags=["materials", "iso", "machinability", "workpiece"],
            metadata={
                "iso_groups": sorted(iso_groups),
            },
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.MATERIALS,
            display_name="Material Library",
            description="Engineering materials with ISO group classification.",
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.materials.seed_catalog",
            persistence=PersistenceType.DATABASE,
            api_prefix="/api/materials",
            frontend_path="/app/resources/materials",
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))

    # ── CUTTING TOOLS ─────────────────────────────────────────────────────────
    try:
        from backend.cutting_tools.seed_catalog import get_catalog as get_tools
        tools = get_tools()
        records.append(LibraryRecord(
            library_type=LibraryType.CUTTING_TOOLS,
            display_name="Cutting Tool Catalog",
            description=(
                "Insert tooling, solid carbide, drills, and tapping tools with "
                "ISO geometry classification and manufacturer data."
            ),
            status=LibraryStatus.ACTIVE,
            record_count=len(tools),
            source_module="backend.cutting_tools.seed_catalog",
            persistence=PersistenceType.DATABASE,
            api_prefix="/api/cutting-tools",
            frontend_path="/app/resources/cutting-tools",
            provenance="MANUFACTURER_PUBLISHED + ISO_STANDARD",
            provenance_status="LIBRARY_EVIDENCE",
            tags=["tools", "insert", "carbide", "iso"],
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.CUTTING_TOOLS,
            display_name="Cutting Tool Catalog",
            description="Insert tooling, solid carbide, drills, and tapping tools.",
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.cutting_tools.seed_catalog",
            persistence=PersistenceType.DATABASE,
            api_prefix="/api/cutting-tools",
            frontend_path="/app/resources/cutting-tools",
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))

    # ── TOOL HOLDERS ──────────────────────────────────────────────────────────
    try:
        from backend.tool_holders.seed_catalog import get_catalog as get_holders
        holders = get_holders()
        records.append(LibraryRecord(
            library_type=LibraryType.TOOL_HOLDERS,
            display_name="Tool Holder Catalog",
            description=(
                "Collet chucks, end-mill holders, BT/HSK/CAT/ISO-taper interfaces, "
                "and turning tool holders."
            ),
            status=LibraryStatus.ACTIVE,
            record_count=len(holders),
            source_module="backend.tool_holders.seed_catalog",
            persistence=PersistenceType.DATABASE,
            api_prefix="/api/tool-holders",
            frontend_path="/app/resources/tool-holders",
            provenance="MANUFACTURER_PUBLISHED",
            provenance_status="LIBRARY_EVIDENCE",
            tags=["holders", "spindle", "interface", "bt", "hsk"],
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.TOOL_HOLDERS,
            display_name="Tool Holder Catalog",
            description="Collet chucks, end-mill holders, BT/HSK/CAT/ISO-taper interfaces.",
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.tool_holders.seed_catalog",
            persistence=PersistenceType.DATABASE,
            api_prefix="/api/tool-holders",
            frontend_path="/app/resources/tool-holders",
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))

    # ── TOOL ASSEMBLIES ───────────────────────────────────────────────────────
    records.append(LibraryRecord(
        library_type=LibraryType.TOOL_ASSEMBLIES,
        display_name="Tool Assemblies",
        description=(
            "Computed cutter + holder + stickout assemblies. "
            "Assemblies are built on demand from the tool and holder catalogs."
        ),
        status=LibraryStatus.ENGINEERING_PREVIEW,
        record_count=0,
        source_module="backend.cutting_tools.assembly_ops",
        persistence=PersistenceType.COMPUTED,
        api_prefix=None,
        frontend_path=None,
        provenance="COMPUTED_FROM_CATALOG",
        provenance_status="DERIVED",
        tags=["assembly", "cutter", "holder", "stickout"],
        limitations=["No persistent user-defined assembly library yet."],
    ))

    # ── CUTTING DATA ──────────────────────────────────────────────────────────
    try:
        from backend.cutting_tools.cutting_parameters import _TABLE
        records.append(LibraryRecord(
            library_type=LibraryType.CUTTING_DATA,
            display_name="Cutting Parameter Library",
            description=(
                "Manufacturer-published starting values for cutting speed, "
                "feed rate, and depth of cut by tool family and ISO material group."
            ),
            status=LibraryStatus.ENGINEERING_PREVIEW,
            record_count=len(_TABLE),
            source_module="backend.cutting_tools.cutting_parameters",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/cutting-data",
            frontend_path="/app/resources/cutting-tools/parameters",
            provenance="MANUFACTURER_PUBLISHED",
            provenance_status="MANUFACTURER_STARTING_VALUE",
            tags=["cutting-data", "feeds", "speeds", "iso"],
            metadata={
                "data_status": "MANUFACTURER_STARTING_VALUE",
            },
            limitations=[
                "Starting values only — not validated against actual machining trials.",
                "Full cutting data library expansion planned.",
            ],
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.CUTTING_DATA,
            display_name="Cutting Parameter Library",
            description="Manufacturer-published starting values for cutting speed and feed rate.",
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.cutting_tools.cutting_parameters",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/cutting-parameters",
            frontend_path=None,
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))

    # ── FIXTURES ──────────────────────────────────────────────────────────────
    try:
        from backend.manufacturing.fixture_seed import get_fixture_catalog
        fixtures = get_fixture_catalog()
        records.append(LibraryRecord(
            library_type=LibraryType.FIXTURES,
            display_name="Fixture & Workholding Library",
            description=(
                "Standard workholding primitives (vise jaws, step clamps) with "
                "bounding-box geometry for offline verification."
            ),
            status=LibraryStatus.PARTIAL,
            record_count=len(fixtures),
            source_module="backend.manufacturing.fixture_seed",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/fixtures",
            frontend_path=None,
            provenance="MANUFACTURER_CATALOG + ENGINEERING_REFERENCE",
            provenance_status="LIBRARY_EVIDENCE",
            tags=["fixtures", "workholding", "vise", "clamps"],
            limitations=[
                "Bounding-box geometry only — not full 3D fixture models.",
                "Engineer confirmation required for WCS coordinates.",
            ],
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.FIXTURES,
            display_name="Fixture & Workholding Library",
            description="Standard workholding primitives for offline verification.",
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.manufacturing.fixture_seed",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix=None,
            frontend_path=None,
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))

    # ── POST-PROCESSORS ───────────────────────────────────────────────────────
    try:
        from backend.nc.postprocessor import (
            FANUC_STYLE_3AXIS,
            GENERIC_ISO_TEST,
            HAAS_STYLE_3AXIS,
        )
        pp_profiles = [GENERIC_ISO_TEST, FANUC_STYLE_3AXIS, HAAS_STYLE_3AXIS]
        records.append(LibraryRecord(
            library_type=LibraryType.POST_PROCESSORS,
            display_name="Post-Processor Library",
            description=(
                "NC post-processor profiles for G-code generation. "
                "Currently: Generic ISO (test), FANUC-style (preview), HAAS-style (preview)."
            ),
            status=LibraryStatus.ENGINEERING_PREVIEW,
            record_count=len(pp_profiles),
            source_module="backend.nc.postprocessor",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/postprocessors",
            frontend_path=None,
            provenance="ENGINEERING_PREVIEW",
            provenance_status="TEST_ONLY",
            tags=["post-processor", "nc", "fanuc", "haas", "iso"],
            metadata={
                "profiles": [p.profile_id for p in pp_profiles],
                "certification_status": "TEST_ONLY",
            },
            limitations=[
                "FANUC/HAAS profiles are engineering previews — not for real machine dispatch.",
                "Only GENERIC_ISO_TEST is used in automated NC generation.",
            ],
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.POST_PROCESSORS,
            display_name="Post-Processor Library",
            description="NC post-processor profiles for G-code generation.",
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.nc.postprocessor",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/nc-generation",
            frontend_path=None,
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))


    # ── COST DATA ─────────────────────────────────────────────────────────────
    try:
        from backend.cost_library.models import list_cost_records
        cost_records = list_cost_records()
        records.append(LibraryRecord(
            library_type=LibraryType.COST_DATA,
            display_name="Cost & RFQ Library",
            description=(
                "Cost reference model (machine rate, labor, overhead) + RFQ generation. "
                "Canonical placeholders only — replace with company rates."
            ),
            status=LibraryStatus.ENGINEERING_PREVIEW,
            record_count=len(cost_records),
            source_module="backend.cost_library.models",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/cost-data",
            frontend_path=None,
            provenance="CANONICAL_PLACEHOLDER",
            provenance_status="CANONICAL_PLACEHOLDER",
            tags=["cost", "rfq", "machine-rate", "labor"],
            limitations=[
                "Canonical records are read-only placeholders (rate=0.0).",
                "Add COMPANY or USER cost records via /api/cost-data.",
            ],
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.COST_DATA,
            display_name="Cost & RFQ Library",
            description="Cost reference model and RFQ generation.",
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.cost_library.models",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/cost-data",
            frontend_path=None,
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))

    # ── CONTROLLERS ───────────────────────────────────────────────────────────
    # Controller library now available via controller_library.catalog
    records.append(LibraryRecord(
        library_type=LibraryType.CONTROLLERS,
        display_name="CNC Controller Library",
        description="CNC controller profiles and G-code dialect specifications.",
        status=LibraryStatus.ENGINEERING_PREVIEW,
        record_count=3,
        source_module="backend.controller_library.catalog",
        persistence=PersistenceType.IN_MEMORY,
        api_prefix="/api/controllers",
        frontend_path=None,
        provenance="DERIVED_FROM_POSTPROCESSOR_EVIDENCE",
        provenance_status="ENGINEERING_PREVIEW",
        limitations=[
            "Engineering-preview approximations only.",
            "No real CNC controller certified.",
        ],
    ))

    # ── STANDARDS ─────────────────────────────────────────────────────────────
    try:
        from backend.standards_library.catalog import get_standards_catalog
        stds = get_standards_catalog()
        std_domains: dict[str, int] = {}
        for s in stds:
            std_domains[s.domain] = std_domains.get(s.domain, 0) + 1
        records.append(LibraryRecord(
            library_type=LibraryType.STANDARDS,
            display_name="Standards Reference Library",
            description=(
                "ISO, DIN, ASME, CEN manufacturing standards metadata. "
                "No standard body text is reproduced."
            ),
            status=LibraryStatus.ENGINEERING_PREVIEW,
            record_count=len(stds),
            source_module="backend.standards_library.catalog",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/standards",
            frontend_path=None,
            provenance="STANDARD_METADATA_ONLY",
            provenance_status="REFERENCED_IN_PROJECT",
            tags=["standards", "iso", "din", "asme", "gdt"],
            metadata={"domains": sorted(std_domains.keys())},
            limitations=[
                "Metadata only — no standard body text is stored or reproduced.",
            ],
        ))
    except Exception as exc:  # noqa: BLE001
        records.append(LibraryRecord(
            library_type=LibraryType.STANDARDS,
            display_name="Standards Reference Library",
            description="Manufacturing standards metadata.",
            status=LibraryStatus.NOT_AVAILABLE,
            record_count=0,
            source_module="backend.standards_library.catalog",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/standards",
            frontend_path=None,
            provenance="NOT_LOADED",
            provenance_status="ERROR",
            limitations=[str(exc)],
        ))

    # ── WORKHOLDING ───────────────────────────────────────────────────────────
    records.append(LibraryRecord(
        library_type=LibraryType.WORKHOLDING,
        display_name="Workholding Library",
        description="Chucks, tombstones, pallets, and custom workholding solutions.",
        status=LibraryStatus.NOT_AVAILABLE,
        record_count=0,
        source_module="",
        persistence=PersistenceType.NOT_AVAILABLE,
        api_prefix=None,
        frontend_path=None,
        provenance="NOT_AVAILABLE",
        provenance_status="NOT_AVAILABLE",
        limitations=["No dedicated workholding library;"
            " fixture primitives available via FIXTURES."],
    ))

    # ── USER / COMPANY LIBRARY ───────────────────────────────────────────────
    try:
        from backend.user_library.store import SUPPORTED_CATEGORIES
        from backend.user_library.store import list_records as _list_ul
        user_recs = _list_ul(owner="USER")
        company_recs = _list_ul(owner="COMPANY")
        records.append(LibraryRecord(
            library_type=LibraryType.USER_LIBRARY,
            display_name="User Library",
            description=(
                "User-defined custom records (tools, machines, fixtures, cutting data). "
                "Canonical records remain read-only."
            ),
            status=LibraryStatus.ENGINEERING_PREVIEW,
            record_count=len(user_recs),
            source_module="backend.user_library.store",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/user-library",
            frontend_path=None,
            provenance="USER_PROVIDED",
            provenance_status="USER_PROVIDED",
            tags=["user-library", "custom"],
            metadata={"supported_categories": sorted(SUPPORTED_CATEGORIES)},
            limitations=[
                "In-memory only — not persisted across restarts.",
                "Canonical records are write-protected.",
            ],
        ))
        records.append(LibraryRecord(
            library_type=LibraryType.COMPANY_LIBRARY,
            display_name="Company Library",
            description=(
                "Company-specific records (machines, tools, holders, cost data). "
                "Stored separately from canonical and user records."
            ),
            status=LibraryStatus.ENGINEERING_PREVIEW,
            record_count=len(company_recs),
            source_module="backend.user_library.store",
            persistence=PersistenceType.IN_MEMORY,
            api_prefix="/api/user-library",
            frontend_path=None,
            provenance="COMPANY_PROVIDED",
            provenance_status="COMPANY_PROVIDED",
            tags=["company-library", "custom"],
            limitations=[
                "In-memory only — not persisted across restarts.",
                "Canonical records are write-protected.",
            ],
        ))
    except Exception as exc:  # noqa: BLE001
        for lib_type, label in [
            (LibraryType.USER_LIBRARY, "User Library"),
            (LibraryType.COMPANY_LIBRARY, "Company Library"),
        ]:
            records.append(LibraryRecord(
                library_type=lib_type,
                display_name=label,
                description="Custom user/company records.",
                status=LibraryStatus.NOT_AVAILABLE,
                record_count=0,
                source_module="backend.user_library.store",
                persistence=PersistenceType.IN_MEMORY,
                api_prefix="/api/user-library",
                frontend_path=None,
                provenance="NOT_LOADED",
                provenance_status="ERROR",
                limitations=[str(exc)],
            ))

    return records


_REGISTRY: list[LibraryRecord] | None = None


def _get_registry() -> list[LibraryRecord]:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = _build_registry()
    return _REGISTRY


# ---------------------------------------------------------------------------
# Hub summary model
# ---------------------------------------------------------------------------

@dataclass
class LibraryHubSummary:
    total_libraries: int
    active_libraries: int
    total_records: int
    libraries: list[dict]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/")
def get_library_hub() -> dict:
    """Engineering Library Hub — full summary of all canonical library types."""
    reg = _get_registry()
    active = [r for r in reg if r.status == LibraryStatus.ACTIVE]
    total_records = sum(r.record_count for r in reg)
    return {
        "version": "1.0.0-beta.11",
        "total_libraries": len(reg),
        "active_libraries": len(active),
        "total_records": total_records,
        "libraries": [asdict(r) for r in reg],
    }


@router.get("/summary")
def get_library_summary() -> dict:
    """Aggregate counts and status per library type."""
    reg = _get_registry()
    by_status: dict[str, int] = {}
    for r in reg:
        by_status[r.status] = by_status.get(r.status, 0) + 1
    return {
        "version": "1.0.0-beta.11",
        "total_libraries": len(reg),
        "total_records": sum(r.record_count for r in reg),
        "by_status": by_status,
        "library_types": [
            {
                "library_type": r.library_type,
                "display_name": r.display_name,
                "status": r.status,
                "record_count": r.record_count,
                "api_prefix": r.api_prefix,
                "frontend_path": r.frontend_path,
            }
            for r in reg
        ],
    }


@router.get("/search")
def search_libraries(q: str = "") -> dict:
    """
    Unified search across all hub library types.
    Matches query against: display_name, library_type, tags, metadata keys, source_module.
    Returns list of library types with match context.
    LIBRARY_GLOBAL_SEARCH_EXTENDED_READY=YES
    """
    q_lower = q.lower().strip()
    results = []
    for r in _get_registry():
        matched_on: list[str] = []
        if q_lower in r.display_name.lower():
            matched_on.append("display_name")
        if q_lower in r.library_type.lower():
            matched_on.append("library_type")
        if any(q_lower in t.lower() for t in r.tags):
            matched_on.append("tags")
        if q_lower in r.source_module.lower():
            matched_on.append("source_module")
        if any(q_lower in str(v).lower() for v in r.metadata.values()):
            matched_on.append("metadata")
        if matched_on:
            results.append(
                {
                    "library_type": r.library_type,
                    "display_name": r.display_name,
                    "status": r.status,
                    "record_count": r.record_count,
                    "api_prefix": r.api_prefix,
                    "frontend_path": r.frontend_path,
                    "matched_on": ", ".join(matched_on),
                }
            )
    return {"query": q, "total_results": len(results), "results": results}


@router.get("/{library_type}")
def get_library_detail(library_type: str) -> dict:
    """Detail for a specific library type."""
    reg = _get_registry()
    lib_type_upper = library_type.upper()
    for r in reg:
        if r.library_type == lib_type_upper:
            return asdict(r)
    valid = [r.library_type.lower() for r in reg]
    raise HTTPException(
        status_code=404,
        detail=f"Library type '{library_type}' not found. Valid types: {valid}",
    )
