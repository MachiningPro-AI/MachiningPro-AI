"""Tests for Process Strategy Engine — Phase H."""
import pytest
from backend.autonomous.models import ProcessStrategy
from backend.autonomous.strategy import select_process_strategy


class TestProcessStrategy:
    def test_no_features_unknown(self):
        result = select_process_strategy([])
        assert result.recommended == ProcessStrategy.UNKNOWN
        assert result.confidence == "LOW"

    def test_milling_features_3axis(self):
        result = select_process_strategy(["POCKET", "PLANAR_FACE", "SHOULDER"])
        assert result.recommended == ProcessStrategy.THREE_AXIS_MILLING
        assert result.confidence in ("HIGH", "MEDIUM")

    def test_drilling_only(self):
        result = select_process_strategy(["HOLE", "BLIND_HOLE", "COUNTERBORE"])
        assert result.recommended == ProcessStrategy.DRILLING

    def test_mixed_milling_drilling(self):
        result = select_process_strategy(["POCKET", "HOLE", "PLANAR_FACE"])
        assert result.recommended == ProcessStrategy.THREE_AXIS_MILLING

    def test_turning_features(self):
        result = select_process_strategy(["TURNED_DIAMETER", "GROOVE"])
        assert result.recommended == ProcessStrategy.TURNING

    def test_mill_turn_mixed(self):
        result = select_process_strategy(["TURNED_DIAMETER", "POCKET"])
        assert result.recommended == ProcessStrategy.MILL_TURN

    def test_inclined_hole_three_plus_two(self):
        result = select_process_strategy(["INCLINED_HOLE", "POCKET"])
        assert result.recommended == ProcessStrategy.THREE_PLUS_TWO

    def test_radial_hole_four_axis(self):
        result = select_process_strategy(["RADIAL_HOLE", "PLANAR_FACE"])
        assert result.recommended == ProcessStrategy.FOUR_AXIS_INDEXED

    def test_machine_constraint_3axis_downgrades(self):
        # With axis_count=3, strategy must not recommend 4-axis or 3+2
        result = select_process_strategy(
            ["INCLINED_HOLE"],
            machine_constraints={"axis_count": 3},
        )
        assert result.recommended not in (
            ProcessStrategy.FOUR_AXIS_INDEXED,
            ProcessStrategy.THREE_PLUS_TWO,
        )

    def test_machine_constraint_3axis_explicit_downgrade_message(self):
        # When recommended was 4-axis+ BEFORE constraint, limitation must be recorded
        result = select_process_strategy(
            ["RADIAL_HOLE"],  # → 4-axis without constraint
            machine_constraints={"axis_count": 3},
        )
        assert result.recommended == ProcessStrategy.THREE_AXIS_MILLING
        assert any("machine_constraint" in lim or "axis_count" in lim for lim in result.limitations)

    def test_alternatives_populated(self):
        result = select_process_strategy(["INCLINED_HOLE", "POCKET"])
        # THREE_PLUS_TWO should have THREE_AXIS_MILLING as alternative
        assert ProcessStrategy.THREE_AXIS_MILLING in result.alternatives

    def test_rationale_not_empty(self):
        result = select_process_strategy(["POCKET"])
        assert result.rationale

    def test_confidence_values(self):
        result = select_process_strategy(["POCKET"])
        assert result.confidence in ("HIGH", "MEDIUM", "LOW")
