# Engineering Question Engine

## Purpose

When critical manufacturing inputs are missing, the question engine generates structured questions derived from actual missing dependencies — not from heuristics.

## Questions

| ID | Field | Priority | Impact |
|----|-------|----------|--------|
| Q-MAT-01 | material_id | HIGH | Cutting parameters, strategy, cost |
| Q-QTY-01 | quantity | MEDIUM | Cost confidence |
| Q-FIX-01 | fixture_ref | MEDIUM | Fixture collision NOT_PERFORMED without it |
| Q-MCH-01 | machine_id | LOW | Machine selection uses catalog; engineer may specify |
| Q-COST-01 | commercial_rates | LOW | Cost analysis NOT_PERFORMED without rates |
| Q-TOL-01 | tolerance_requirements | LOW | Precision strategy selection |

## Rules

- Questions are only generated when the corresponding input is `NOT_PROVIDED`
- Material is **never** inferred from filename or geometry shape
- `FAKE_MATERIAL_INFERENCE=NO` — this is a hard invariant
- Questions carry `stage`, `priority`, `field`, `question_text`, `impact`, `answered`
