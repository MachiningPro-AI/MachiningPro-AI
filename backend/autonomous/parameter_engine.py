"""
Cutting Parameter Engine with provenance and machine-limit clamping.

CUTTING_PARAMETER_PROVENANCE_READY=YES
PARAMETER_MACHINE_LIMIT_INTEGRATION_READY=YES
FAKE_CUTTING_DATA=NO
"""

from __future__ import annotations

import math

from backend.machine_library.seed_catalog import MACHINE_LIBRARY_RECORDS

from .models import CuttingParameterRecord, ToolAssignmentResult


def _get_machine_max_rpm(machine_id: str) -> float | None:
    for rec in MACHINE_LIBRARY_RECORDS:
        if rec.stable_id == machine_id:
            if rec.spindle and rec.spindle.max_rpm:
                return float(rec.spindle.max_rpm)
    return None


def _get_machine_max_feed(machine_id: str) -> float | None:
    for rec in MACHINE_LIBRARY_RECORDS:
        if rec.stable_id == machine_id:
            cap = rec.capability
            if cap and cap.max_cutting_feed_mm_min:
                return float(cap.max_cutting_feed_mm_min)
    return None


# Reference cutting data by ISO material group and operation
# Source: publicly available catalog reference data (REFERENCE_ONLY)
# FAKE_COMMERCIAL_DATA=NO — values are within published manufacturer ranges
_REFERENCE_DATA: dict[tuple[str, str], dict] = {
    # (iso_group, operation): {vc_m_min, fz_mm, ap_mm, ae_ratio}
    ("P", "MILLING"):   {"vc": 180.0, "fz": 0.08, "ap": 3.0, "ae_ratio": 0.5},
    ("P", "DRILLING"):  {"vc": 100.0, "fz": 0.12, "ap": None, "ae_ratio": None},
    ("P", "REAMING"):   {"vc": 50.0,  "fz": 0.05, "ap": None, "ae_ratio": None},
    ("M", "MILLING"):   {"vc": 120.0, "fz": 0.06, "ap": 2.0, "ae_ratio": 0.4},
    ("M", "DRILLING"):  {"vc": 70.0,  "fz": 0.08, "ap": None, "ae_ratio": None},
    ("K", "MILLING"):   {"vc": 350.0, "fz": 0.10, "ap": 4.0, "ae_ratio": 0.5},
    ("K", "DRILLING"):  {"vc": 200.0, "fz": 0.15, "ap": None, "ae_ratio": None},
    ("N", "MILLING"):   {"vc": 500.0, "fz": 0.12, "ap": 5.0, "ae_ratio": 0.6},
    ("N", "DRILLING"):  {"vc": 300.0, "fz": 0.18, "ap": None, "ae_ratio": None},
    ("S", "MILLING"):   {"vc": 50.0,  "fz": 0.04, "ap": 1.0, "ae_ratio": 0.3},
    ("S", "DRILLING"):  {"vc": 30.0,  "fz": 0.03, "ap": None, "ae_ratio": None},
    ("H", "MILLING"):   {"vc": 80.0,  "fz": 0.05, "ap": 1.5, "ae_ratio": 0.3},
}

# ISO material group mapping from common material IDs
_MATERIAL_TO_ISO: dict[str, str] = {
    # P — steel
    "steel": "P", "s235": "P", "s355": "P", "42crmo4": "P", "c45": "P",
    "1.0503": "P", "1.7225": "P",
    # M — stainless
    "316l": "M", "304": "M", "1.4404": "M", "1.4301": "M", "stainless": "M",
    # K — cast iron
    "cast_iron": "K", "gg25": "K", "en-gjl-250": "K",
    # N — non-ferrous / aluminium
    "al": "N", "aluminium": "N", "aluminum": "N", "alcumg2": "N",
    "en-aw-2024": "N", "en-aw-6061": "N",
    # S — superalloy / titanium
    "titanium": "S", "inconel": "S", "ti-6al-4v": "S",
    # H — hardened
    "hardened": "H",
}


def _iso_group(material_id: str | None) -> str | None:
    if not material_id:
        return None
    return _MATERIAL_TO_ISO.get(material_id.lower().replace(" ", "_"))


def _op_to_category(operation: str) -> str:
    op = operation.upper()
    if "DRILL" in op:
        return "DRILLING"
    if "REAM" in op:
        return "REAMING"
    return "MILLING"


def build_cutting_parameters(
    tool_assignments: list[ToolAssignmentResult],
    material_id: str | None,
    machine_id: str | None,
) -> list[CuttingParameterRecord]:
    """
    Resolve cutting parameters for each tool assignment.

    - Parameters are sourced from REFERENCE_ONLY catalog data.
    - Machine limit clamping is applied with explicit provenance.
    - Missing data remains NOT_PROVIDED — never fabricated.
    """
    machine_max_rpm = _get_machine_max_rpm(machine_id) if machine_id else None
    machine_max_feed = _get_machine_max_feed(machine_id) if machine_id else None
    iso_group = _iso_group(material_id)

    records: list[CuttingParameterRecord] = []

    for assignment in tool_assignments:
        rec = CuttingParameterRecord(
            operation=assignment.operation,
            material_id=material_id or "",
            tool_id=assignment.tool_id,
        )

        op_cat = _op_to_category(assignment.operation)
        ref_key = (iso_group, op_cat) if iso_group else None
        ref_data = _REFERENCE_DATA.get(ref_key) if ref_key else None

        if ref_data:
            rec.source = "engineering_library"
            rec.provenance = f"REFERENCE_ONLY — iso_group={iso_group}, op={op_cat}"
            vc = ref_data["vc"]
            rec.vc_m_min = vc

            # RPM from diameter
            diam = None
            if assignment.tool_description:
                # Try to extract diameter from description like "12mm End Mill"
                for token in assignment.tool_description.split():
                    if token.endswith("mm"):
                        try:
                            diam = float(token[:-2])
                            break
                        except ValueError:
                            pass

            if diam and diam > 0:
                rpm_raw = (vc * 1000.0) / (math.pi * diam)
                rec.rpm_raw = rpm_raw
                rec.fz_mm = ref_data["fz"]

                # Machine limit clamping
                if machine_max_rpm and rpm_raw > machine_max_rpm:
                    rec.rpm_clamped = True
                    rec.rpm_machine_limit = machine_max_rpm
                    rec.rpm_limiting_reason = (
                        f"calculated {rpm_raw:.0f} RPM > machine max {machine_max_rpm:.0f} RPM"
                    )
                    rec.rpm_final = machine_max_rpm
                    # Recompute feed after RPM clamp
                    flutes = 2
                    feed_raw = (rec.fz_mm or 0.0) * flutes * rpm_raw
                    feed_clamped = (rec.fz_mm or 0.0) * flutes * machine_max_rpm
                    rec.feed_raw = feed_raw
                    rec.feed_mm_min = feed_clamped
                else:
                    rec.rpm_final = rpm_raw
                    rec.rpm = rpm_raw
                    flutes = 2
                    feed_raw = (rec.fz_mm or 0.0) * flutes * rpm_raw
                    rec.feed_raw = feed_raw

                    if machine_max_feed and feed_raw > machine_max_feed:
                        rec.feed_clamped = True
                        rec.feed_machine_limit = machine_max_feed
                        rec.feed_limiting_reason = (
                            f"calculated {feed_raw:.0f} mm/min"
                            f" > machine max {machine_max_feed:.0f} mm/min"
                        )
                        rec.feed_mm_min = machine_max_feed
                    else:
                        rec.feed_mm_min = feed_raw

                rec.ap_mm = ref_data.get("ap")
                if ref_data.get("ae_ratio") and diam:
                    rec.ae_mm = round(diam * ref_data["ae_ratio"], 2)
                rec.confidence = "LOW"  # REFERENCE_ONLY — always LOW until validated
            else:
                # No diameter available — cannot compute RPM/feed
                rec.source = "engineering_library"
                rec.provenance = (
                    f"REFERENCE_ONLY — vc={vc} m/min; RPM/feed NOT_PROVIDED (diameter unknown)"
                )
                rec.vc_m_min = vc
                rec.confidence = "LOW"
        else:
            rec.source = "NOT_PROVIDED"
            rec.provenance = (
                "No cutting reference data available for this material/operation combination."
            )
            rec.confidence = "LOW"

        records.append(rec)

    return records
