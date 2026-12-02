"""
Canonical WCS reference mapping — shared by all production code paths.

WCS_MAPPING_SOURCE=CANONICAL_ADAPTER
UNKNOWN_WCS_DOES_NOT_MAP_TO_WORK_OFFSET_1=YES

Supported input forms (case-insensitive):
  WORK_OFFSET_1 … WORK_OFFSET_6   canonical enum names
  G54 … G59                       ISO 6983 G-code WCS selectors
  WCS_1 … WCS_6                   short engineering aliases
  WCS_PART_ORIGIN                  single-setup engineering default → WORK_OFFSET_1

Anything else → UNKNOWN (fail-closed; NC engine will block).
"""

from __future__ import annotations

from .enums import WorkOffsetRef

__all__ = ["map_wcs_ref"]

# ---------------------------------------------------------------------------
# Canonical lookup table — extend here when new aliases are added
# ---------------------------------------------------------------------------

_WCS_ALIAS_TO_REF: dict[str, WorkOffsetRef] = {
    # Canonical enum names
    "WORK_OFFSET_1": WorkOffsetRef.WORK_OFFSET_1,
    "WORK_OFFSET_2": WorkOffsetRef.WORK_OFFSET_2,
    "WORK_OFFSET_3": WorkOffsetRef.WORK_OFFSET_3,
    "WORK_OFFSET_4": WorkOffsetRef.WORK_OFFSET_4,
    "WORK_OFFSET_5": WorkOffsetRef.WORK_OFFSET_5,
    "WORK_OFFSET_6": WorkOffsetRef.WORK_OFFSET_6,
    # ISO G-code WCS selectors
    "G54": WorkOffsetRef.WORK_OFFSET_1,
    "G55": WorkOffsetRef.WORK_OFFSET_2,
    "G56": WorkOffsetRef.WORK_OFFSET_3,
    "G57": WorkOffsetRef.WORK_OFFSET_4,
    "G58": WorkOffsetRef.WORK_OFFSET_5,
    "G59": WorkOffsetRef.WORK_OFFSET_6,
    # Short engineering aliases
    "WCS_1": WorkOffsetRef.WORK_OFFSET_1,
    "WCS_2": WorkOffsetRef.WORK_OFFSET_2,
    "WCS_3": WorkOffsetRef.WORK_OFFSET_3,
    "WCS_4": WorkOffsetRef.WORK_OFFSET_4,
    "WCS_5": WorkOffsetRef.WORK_OFFSET_5,
    "WCS_6": WorkOffsetRef.WORK_OFFSET_6,
    # Single-setup engineering default
    "WCS_PART_ORIGIN": WorkOffsetRef.WORK_OFFSET_1,
}


def map_wcs_ref(wcs_ref: str | None) -> WorkOffsetRef:
    """Map a WCS reference string to a canonical WorkOffsetRef enum value.

    Returns WorkOffsetRef.UNKNOWN for None, empty, or unrecognised strings —
    fail-closed: the NC engine will block UNKNOWN_WORK_OFFSET.

    WCS_MAPPING_SOURCE=CANONICAL_ADAPTER
    UNKNOWN_WCS_DOES_NOT_MAP_TO_WORK_OFFSET_1=YES
    """
    if not wcs_ref:
        return WorkOffsetRef.UNKNOWN
    mapped = _WCS_ALIAS_TO_REF.get(wcs_ref.strip().upper())
    if mapped is None:
        return WorkOffsetRef.UNKNOWN
    return mapped
