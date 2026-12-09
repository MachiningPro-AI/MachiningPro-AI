"""
CNC Controller Library — beta.11 Part 2

Controller records derived strictly from existing project evidence:
  - backend/nc/postprocessor.py profiles (GENERIC_ISO_TEST, FANUC_STYLE_3AXIS,
    HAAS_STYLE_3AXIS) are the only sources.
  - No arbitrary commercial specifications invented.
  - Supported G/M codes extracted from actual profile data.

FABRICATED_CONTROLLER_SPECS=NO
SOURCE_EVIDENCE=backend.nc.postprocessor
VALIDATION_STATUS=ENGINEERING_PREVIEW (matches postprocessor certification)
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ControllerRecord:
    controller_id: str
    manufacturer: str
    family: str
    nc_dialect: str
    axis_support: list[str]
    coordinate_systems: list[str]
    supported_motion_codes: dict[str, str]
    unit_commands: dict[str, str]
    spindle_commands: dict[str, str]
    coolant_commands: dict[str, str]
    work_offset_commands: dict[str, str]
    macro_support: bool
    postprocessor_relation: str
    validation_status: str
    source: str
    limitations: list[str]


def _build_controller_catalog() -> list[ControllerRecord]:
    """Build controller records from existing postprocessor profile evidence."""
    from backend.nc.postprocessor import (
        FANUC_STYLE_3AXIS,
        GENERIC_ISO_TEST,
        HAAS_STYLE_3AXIS,
    )

    records: list[ControllerRecord] = []

    # ── GENERIC ISO TEST ──────────────────────────────────────────────────────
    gi = GENERIC_ISO_TEST
    records.append(ControllerRecord(
        controller_id="GENERIC_ISO_TEST_v1",
        manufacturer="Generic",
        family="Generic ISO 6983",
        nc_dialect=gi.dialect,
        axis_support=["X", "Y", "Z"],
        coordinate_systems=list(gi.work_offset_commands.keys()),
        supported_motion_codes=gi.supported_motion_codes,
        unit_commands=gi.unit_commands,
        spindle_commands=gi.spindle_commands,
        coolant_commands=gi.coolant_commands,
        work_offset_commands=gi.work_offset_commands,
        macro_support=False,
        postprocessor_relation=gi.profile_id,
        validation_status=gi.certification_status.value,
        source=(
            "Derived from backend.nc.postprocessor.GENERIC_ISO_TEST — "
            "ISO 6983-style offline test profile"
        ),
        limitations=[
            "TEST_ONLY — not for real machine dispatch.",
            "Generic ISO 6983 approximation; real controllers vary.",
        ],
    ))

    # ── FANUC STYLE 3-AXIS ────────────────────────────────────────────────────
    fa = FANUC_STYLE_3AXIS
    records.append(ControllerRecord(
        controller_id="FANUC_STYLE_3AXIS_v1_PREVIEW",
        manufacturer="Generic (Fanuc-style approximation)",
        family="Fanuc-Style",
        nc_dialect=fa.dialect,
        axis_support=["X", "Y", "Z"],
        coordinate_systems=list(fa.work_offset_commands.keys()),
        supported_motion_codes=fa.supported_motion_codes,
        unit_commands=fa.unit_commands,
        spindle_commands=fa.spindle_commands,
        coolant_commands=fa.coolant_commands,
        work_offset_commands=fa.work_offset_commands,
        macro_support=False,
        postprocessor_relation=fa.profile_id,
        validation_status=fa.certification_status.value,
        source=(
            "Derived from backend.nc.postprocessor.FANUC_STYLE_3AXIS — "
            "engineering preview; not certified against real Fanuc hardware."
        ),
        limitations=[
            "ENGINEERING_PREVIEW — not certified for real Fanuc controllers.",
            "Not for machine dispatch. Real Fanuc controllers require OEM certification.",
        ],
    ))

    # ── HAAS STYLE 3-AXIS ────────────────────────────────────────────────────
    ha = HAAS_STYLE_3AXIS
    records.append(ControllerRecord(
        controller_id="HAAS_STYLE_3AXIS_v1_PREVIEW",
        manufacturer="Generic (Haas-style approximation)",
        family="Haas-Style",
        nc_dialect=ha.dialect,
        axis_support=["X", "Y", "Z"],
        coordinate_systems=list(ha.work_offset_commands.keys()),
        supported_motion_codes=ha.supported_motion_codes,
        unit_commands=ha.unit_commands,
        spindle_commands=ha.spindle_commands,
        coolant_commands=ha.coolant_commands,
        work_offset_commands=ha.work_offset_commands,
        macro_support=False,
        postprocessor_relation=ha.profile_id,
        validation_status=ha.certification_status.value,
        source=(
            "Derived from backend.nc.postprocessor.HAAS_STYLE_3AXIS — "
            "engineering preview; not certified against real Haas hardware."
        ),
        limitations=[
            "ENGINEERING_PREVIEW — not certified for real Haas controllers.",
            "Not for machine dispatch. Real Haas controllers require OEM certification.",
        ],
    ))

    return records


_CATALOG: list[ControllerRecord] | None = None


def get_controller_catalog() -> list[ControllerRecord]:
    global _CATALOG
    if _CATALOG is None:
        _CATALOG = _build_controller_catalog()
    return _CATALOG


def get_controller_by_id(controller_id: str) -> ControllerRecord | None:
    return next(
        (c for c in get_controller_catalog() if c.controller_id == controller_id),
        None,
    )


def select_controller_for_postprocessor(postprocessor_id: str) -> ControllerRecord | None:
    """Return the controller whose postprocessor_relation matches the given profile id."""
    return next(
        (
            c for c in get_controller_catalog()
            if c.postprocessor_relation == postprocessor_id
        ),
        None,
    )


def select_postprocessor_for_machine(
    *,
    axis_count: int,
    machine_type_code: str | None = None,
    preferred_dialect: str | None = None,
) -> str:
    """
    Select a postprocessor profile_id for NC generation.

    Strategy:
      1. Prefer preferred_dialect if given and matches a known controller.
      2. For 3-axis milling (axis_count <= 4): default GENERIC_ISO_TEST_v1.
      3. Fall back to GENERIC_ISO_TEST_v1 (TEST_ONLY, always safe).

    Returns profile_id string.
    POSTPROCESSOR_CERTIFIED_FOR_REAL_MACHINE=NO
    """
    catalog = get_controller_catalog()

    if preferred_dialect:
        match = next(
            (c for c in catalog if preferred_dialect.upper() in c.nc_dialect.upper()),
            None,
        )
        if match:
            return match.postprocessor_relation

    # Safe fallback — always GENERIC_ISO_TEST
    return "GENERIC_ISO_TEST_v1"
