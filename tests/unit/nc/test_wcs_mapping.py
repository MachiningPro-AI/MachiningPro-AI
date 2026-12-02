"""
WCS mapping regression tests — Phase 6 of KL-34 closure.

Verifies canonical WCS reference mapping:
  - WORK_OFFSET_1-6 pass-through
  - G54-G59 → WORK_OFFSET_1-6
  - WCS_1-6 → WORK_OFFSET_1-6
  - WCS_PART_ORIGIN → WORK_OFFSET_1 (single-setup default)
  - Unknown/None → UNKNOWN (fail-closed)

WCS_MAPPING_SOURCE=CANONICAL_ADAPTER
UNKNOWN_WCS_DOES_NOT_MAP_TO_WORK_OFFSET_1=YES
"""


from backend.nc.enums import WorkOffsetRef
from backend.nc.wcs import map_wcs_ref


class TestCanonicalWcsMapping:
    # --- WORK_OFFSET_N pass-through ---

    def test_work_offset_1_maps_correctly(self):
        assert map_wcs_ref("WORK_OFFSET_1") == WorkOffsetRef.WORK_OFFSET_1

    def test_work_offset_2_maps_correctly(self):
        assert map_wcs_ref("WORK_OFFSET_2") == WorkOffsetRef.WORK_OFFSET_2

    def test_work_offset_3_maps_correctly(self):
        assert map_wcs_ref("WORK_OFFSET_3") == WorkOffsetRef.WORK_OFFSET_3

    def test_work_offset_4_maps_correctly(self):
        assert map_wcs_ref("WORK_OFFSET_4") == WorkOffsetRef.WORK_OFFSET_4

    def test_work_offset_5_maps_correctly(self):
        assert map_wcs_ref("WORK_OFFSET_5") == WorkOffsetRef.WORK_OFFSET_5

    def test_work_offset_6_maps_correctly(self):
        assert map_wcs_ref("WORK_OFFSET_6") == WorkOffsetRef.WORK_OFFSET_6

    # --- G-code form G54-G59 ---

    def test_g54_maps_to_work_offset_1(self):
        assert map_wcs_ref("G54") == WorkOffsetRef.WORK_OFFSET_1

    def test_g55_maps_to_work_offset_2(self):
        assert map_wcs_ref("G55") == WorkOffsetRef.WORK_OFFSET_2

    def test_g56_maps_to_work_offset_3(self):
        assert map_wcs_ref("G56") == WorkOffsetRef.WORK_OFFSET_3

    def test_g57_maps_to_work_offset_4(self):
        assert map_wcs_ref("G57") == WorkOffsetRef.WORK_OFFSET_4

    def test_g58_maps_to_work_offset_5(self):
        assert map_wcs_ref("G58") == WorkOffsetRef.WORK_OFFSET_5

    def test_g59_maps_to_work_offset_6(self):
        assert map_wcs_ref("G59") == WorkOffsetRef.WORK_OFFSET_6

    # --- WCS_N short engineering aliases ---

    def test_wcs_1_maps_to_work_offset_1(self):
        assert map_wcs_ref("WCS_1") == WorkOffsetRef.WORK_OFFSET_1

    def test_wcs_2_maps_to_work_offset_2(self):
        assert map_wcs_ref("WCS_2") == WorkOffsetRef.WORK_OFFSET_2

    def test_wcs_3_maps_to_work_offset_3(self):
        assert map_wcs_ref("WCS_3") == WorkOffsetRef.WORK_OFFSET_3

    def test_wcs_6_maps_to_work_offset_6(self):
        assert map_wcs_ref("WCS_6") == WorkOffsetRef.WORK_OFFSET_6

    # --- Single-setup engineering default ---

    def test_wcs_part_origin_maps_to_work_offset_1(self):
        assert map_wcs_ref("WCS_PART_ORIGIN") == WorkOffsetRef.WORK_OFFSET_1

    # --- Case insensitivity ---

    def test_lowercase_g54_maps_correctly(self):
        assert map_wcs_ref("g54") == WorkOffsetRef.WORK_OFFSET_1

    def test_mixed_case_wcs_1_maps_correctly(self):
        assert map_wcs_ref("wcs_1") == WorkOffsetRef.WORK_OFFSET_1

    def test_mixed_case_work_offset_2(self):
        assert map_wcs_ref("work_offset_2") == WorkOffsetRef.WORK_OFFSET_2

    # --- Whitespace stripping ---

    def test_whitespace_padded_g54_maps_correctly(self):
        assert map_wcs_ref("  G54  ") == WorkOffsetRef.WORK_OFFSET_1

    # --- Fail-closed: unknown/None → UNKNOWN ---

    def test_none_maps_to_unknown(self):
        """UNKNOWN_WCS_DOES_NOT_MAP_TO_WORK_OFFSET_1=YES"""
        assert map_wcs_ref(None) == WorkOffsetRef.UNKNOWN

    def test_empty_string_maps_to_unknown(self):
        assert map_wcs_ref("") == WorkOffsetRef.UNKNOWN

    def test_unknown_string_maps_to_unknown(self):
        assert map_wcs_ref("MYSTERY_WCS") == WorkOffsetRef.UNKNOWN

    def test_g60_maps_to_unknown(self):
        assert map_wcs_ref("G60") == WorkOffsetRef.UNKNOWN

    def test_wcs_7_maps_to_unknown(self):
        assert map_wcs_ref("WCS_7") == WorkOffsetRef.UNKNOWN

    def test_work_offset_0_maps_to_unknown(self):
        assert map_wcs_ref("WORK_OFFSET_0") == WorkOffsetRef.UNKNOWN

    # --- Fail-closed: unknown MUST NOT silently become WORK_OFFSET_1 ---

    def test_unknown_wcs_does_not_produce_work_offset_1(self):
        """
        KL-34 regression: before the fix, any non-None string returned WORK_OFFSET_1.
        After the fix, only recognised strings map to WORK_OFFSET_1.
        Unknown strings must return UNKNOWN, never WORK_OFFSET_1.
        """
        for bad_ref in ["UNKNOWN_REF", "G53", "WCS_0", "FIXTURE_A", "SETUP_02"]:
            result = map_wcs_ref(bad_ref)
            assert result == WorkOffsetRef.UNKNOWN, (
                f"map_wcs_ref({bad_ref!r}) returned {result!r}; "
                f"expected UNKNOWN — UNKNOWN_WCS_DOES_NOT_MAP_TO_WORK_OFFSET_1=YES"
            )


class TestAdapterMapWcsRef:
    """Verify that the manufacturing adapter delegates to the canonical module."""

    def test_adapter_map_wcs_ref_uses_canonical(self):
        from backend.manufacturing.nc_generation_adapter import _map_wcs_ref

        assert _map_wcs_ref("G54") == WorkOffsetRef.WORK_OFFSET_1
        assert _map_wcs_ref("G55") == WorkOffsetRef.WORK_OFFSET_2
        assert _map_wcs_ref("G59") == WorkOffsetRef.WORK_OFFSET_6
        assert _map_wcs_ref(None) == WorkOffsetRef.UNKNOWN
        assert _map_wcs_ref("MYSTERY") == WorkOffsetRef.UNKNOWN


class TestFullAutoWcsPropagation:
    """Phase 6 Case E: Full Auto WCS propagation end-to-end.

    FULL_AUTO_USES_PLAN_WCS=YES
    """

    def test_full_analysis_request_has_wcs_ref_field(self):
        from backend.full_analysis.models import FullAnalysisRequest

        req = FullAnalysisRequest(file_ref="test/part.step")
        assert hasattr(req, "wcs_ref")
        assert req.wcs_ref == "WCS_PART_ORIGIN"

    def test_full_analysis_request_wcs_ref_passthrough(self):
        from backend.full_analysis.models import FullAnalysisRequest

        req = FullAnalysisRequest(file_ref="test/part.step", wcs_ref="G55")
        assert req.wcs_ref == "G55"

    def test_full_analysis_request_wcs_ref_g59(self):
        from backend.full_analysis.models import FullAnalysisRequest

        req = FullAnalysisRequest(file_ref="test/part.step", wcs_ref="G59")
        assert req.wcs_ref == "G59"
        mapped = map_wcs_ref(req.wcs_ref)
        assert mapped == WorkOffsetRef.WORK_OFFSET_6
