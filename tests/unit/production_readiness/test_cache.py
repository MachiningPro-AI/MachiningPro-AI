"""Tests for the production readiness gate cache (Phase A/B/K — Beta.9 Part 2).

Verifies:
  - Cache hit / miss semantics
  - TTL expiry
  - force_refresh bypasses cache
  - invalidate_gate_cache() resets the cache
  - Cache never changes hard policy constants
"""
from __future__ import annotations

from backend.production_readiness.gate import (
    GATE_CACHE_TTL_SECONDS,
    get_cache_age_seconds,
    invalidate_gate_cache,
    run_production_readiness_gate,
)


class TestCacheTTL:
    def setup_method(self):
        invalidate_gate_cache()

    def test_cache_ttl_constant_is_60(self):
        assert GATE_CACHE_TTL_SECONDS == 60

    def test_cache_age_none_when_empty(self):
        assert get_cache_age_seconds() is None

    def test_cache_populated_after_first_call(self):
        run_production_readiness_gate(force_refresh=True)
        age = get_cache_age_seconds()
        assert age is not None
        assert age < 5.0  # just ran, should be very recent

    def test_second_call_returns_same_object(self):
        """Cache hit: second call without force_refresh returns the same report object."""
        report1 = run_production_readiness_gate(force_refresh=True)
        report2 = run_production_readiness_gate(force_refresh=False)
        # Same object from cache
        assert report1 is report2

    def test_force_refresh_returns_new_object(self):
        """force_refresh=True bypasses cache and returns a new report."""
        report1 = run_production_readiness_gate(force_refresh=True)
        report2 = run_production_readiness_gate(force_refresh=True)
        # Different objects — fresh evaluation each time
        assert report1 is not report2

    def test_force_refresh_updates_cache(self):
        """After force_refresh, the cache is populated with the new (recent) result."""
        run_production_readiness_gate(force_refresh=True)
        # Second force_refresh must populate cache; age must be < 10s (just finished)
        run_production_readiness_gate(force_refresh=True)
        age_after = get_cache_age_seconds()
        assert age_after is not None
        # The new cache entry must be very recent (populated moments ago)
        assert age_after < 10.0, f"Cache age {age_after}s after force_refresh is too old"

    def test_invalidate_clears_cache(self):
        run_production_readiness_gate(force_refresh=True)
        assert get_cache_age_seconds() is not None
        invalidate_gate_cache()
        assert get_cache_age_seconds() is None

    def test_after_invalidate_next_call_is_fresh(self):
        run_production_readiness_gate(force_refresh=True)
        invalidate_gate_cache()
        report = run_production_readiness_gate()
        # Should have populated the cache again
        assert get_cache_age_seconds() is not None
        assert report is not None


class TestCacheSafety:
    """Cache must never change hard policy constants."""

    def setup_method(self):
        invalidate_gate_cache()

    def test_cache_hit_production_ready_still_false(self):
        run_production_readiness_gate(force_refresh=True)
        cached = run_production_readiness_gate(force_refresh=False)
        assert cached.production_ready is False

    def test_cache_hit_nc_dispatch_still_false(self):
        run_production_readiness_gate(force_refresh=True)
        cached = run_production_readiness_gate(force_refresh=False)
        assert cached.nc_program_can_dispatch_cnc is False

    def test_cache_hit_machine_write_still_false(self):
        run_production_readiness_gate(force_refresh=True)
        cached = run_production_readiness_gate(force_refresh=False)
        assert cached.real_machine_write_enabled is False

    def test_cache_hit_is_dispatchable_still_false(self):
        run_production_readiness_gate(force_refresh=True)
        cached = run_production_readiness_gate(force_refresh=False)
        assert cached.is_dispatchable is False

    def test_cache_hit_readiness_cannot_approve_still_false(self):
        run_production_readiness_gate(force_refresh=True)
        cached = run_production_readiness_gate(force_refresh=False)
        assert cached.production_readiness_can_approve_production is False

    def test_cache_hit_software_cert_still_false(self):
        run_production_readiness_gate(force_refresh=True)
        cached = run_production_readiness_gate(force_refresh=False)
        assert cached.software_validation_can_set_production_certified is False


class TestCacheInvalidation:
    """Phase B: Cache invalidation on dependency change."""

    def setup_method(self):
        invalidate_gate_cache()

    def test_explicit_invalidation_clears_cache(self):
        run_production_readiness_gate(force_refresh=True)
        assert get_cache_age_seconds() is not None

        # Simulate a dependency change (e.g., machine selection)
        invalidate_gate_cache()
        assert get_cache_age_seconds() is None

    def test_after_dependency_change_next_call_re_evaluates(self):
        """DEPENDENCY_CHANGE → CACHE_INVALIDATED=YES → next GET is fresh."""
        run_production_readiness_gate(force_refresh=True)
        report1 = run_production_readiness_gate(force_refresh=False)

        # Simulate a dependency change
        invalidate_gate_cache()

        # Next call must be a fresh evaluation (not cache hit)
        report2 = run_production_readiness_gate()
        # Both are valid reports; fresh evaluation = new object
        assert report2 is not report1

    def test_multiple_invalidations_safe(self):
        """Calling invalidate_gate_cache() multiple times is safe."""
        for _ in range(5):
            invalidate_gate_cache()
        assert get_cache_age_seconds() is None
