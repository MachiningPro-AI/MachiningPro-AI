"""Deterministic feature-type → operation-type mapping (Phase 4, R-2810).

Maps ManufacturingFeature objects to candidate OperationType values using
conservative, explicitly documented rules.  Nothing is inferred beyond what
the geometric/topological evidence already supports.

Design rules
------------
* Only map feature classes where the operation family is UNAMBIGUOUSLY
  supported by the shape evidence carried by ManufacturingFeatureType.
* Ambiguous or decorative features (CHAMFER, FILLET, UNKNOWN) remain
  operation_type=None.
* No sub-operations (TAPPING, REAMING, BORING) are assigned here; those
  require additional evidence (thread note, tolerance grade, depth ratio)
  that the basic feature recognition pass does not supply.
* The mapping is a dict literal so the full rule table is auditable.

FABRICATED_OPERATION=NO — only operations whose family is implied by the
geometric shape evidence are assigned.
"""

from __future__ import annotations

from backend.domain.enums import OperationType
from backend.interoperability.features import ManufacturingFeature, ManufacturingFeatureType

__all__ = ["map_feature_to_operation"]

# ---------------------------------------------------------------------------
# Conservative static mapping
# ---------------------------------------------------------------------------

# Maps ManufacturingFeatureType → candidate OperationType.
# None means "no defensible single operation at this stage".
_FEATURE_TO_OPERATION: dict[ManufacturingFeatureType, OperationType | None] = {
    # Cylindrical pocket shape → drilling is the primary machining family.
    # Tapping/reaming require additional evidence; not assigned here.
    ManufacturingFeatureType.HOLE: OperationType.DRILLING,

    # Closed or open volumetric removal → milling family.
    ManufacturingFeatureType.POCKET: OperationType.MILLING,

    # Slot → milling (slot milling).
    ManufacturingFeatureType.SLOT: OperationType.MILLING,

    # Planar step or shoulder → milling (face/shoulder mill).
    ManufacturingFeatureType.STEP: OperationType.MILLING,

    # Chamfer: could be a mill pass or a drill chamfer — insufficient evidence
    # to pick one; leave None so the engineer decides.
    ManufacturingFeatureType.CHAMFER: None,

    # Fillet: typically a by-product of the milling pass, not a standalone op.
    ManufacturingFeatureType.FILLET: None,

    # Unknown geometry: cannot assign.
    ManufacturingFeatureType.UNKNOWN: None,
}


def map_feature_to_operation(
    feature: ManufacturingFeature,
) -> OperationType | None:
    """Return the candidate OperationType for *feature*, or None if uncertain.

    Args:
        feature: A ManufacturingFeature from FeatureRecognitionResult.features.

    Returns:
        An OperationType when the shape evidence supports one unambiguous
        operation family, otherwise None.

    The caller must NOT promote None to any default operation.
    """
    return _FEATURE_TO_OPERATION.get(feature.feature_type)
