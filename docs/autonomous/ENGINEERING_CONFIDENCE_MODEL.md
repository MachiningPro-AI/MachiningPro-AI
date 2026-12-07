# Engineering Confidence Model

## Purpose

Each major result dimension carries an explicit confidence classification. Confidence is **heuristic** and is never presented as a statistical probability.

## Dimensions

| Dimension | Basis |
|-----------|-------|
| geometry_confidence | CAD import and geometry analysis status |
| feature_confidence | Feature recognition quality |
| machine_selection_confidence | HIGH when explicitly specified; MEDIUM for catalog auto-selection |
| tool_selection_confidence | Based on tool assignment completeness |
| parameter_confidence | Always LOW for REFERENCE_ONLY data |
| cam_confidence | Based on CAM stage result |
| nc_confidence | Based on NC generation and verification |
| cost_confidence | LOW when commercial_rates not provided |
| overall_confidence | Minimum of all dimensions |

## Rules

- Reference-only cutting parameter data always yields `confidence=LOW`
- Explicitly specified machine_id yields `confidence=HIGH` for machine dimension
- Overall confidence = minimum of all dimensions (most conservative)
- Confidence note is always included to explain the classification basis
- Heuristic confidence is never labeled as probability or statistical certainty
