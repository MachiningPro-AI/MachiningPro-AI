"""Universal Viewer Routing — Phases Z and AA of BETA11 Part 2.

Routes imported engineering data to the correct viewer based on actual
geometry representation — never based on file extension alone.

VIEWER TYPES:
  VIEWER_3D_BREP  — 3D shaded + edges + selection (B-Rep or Surface B-Rep)
  VIEWER_MESH     — mesh viewer (tessellated mesh)
  VIEWER_2D       — 2D drawing viewer (DXF / 2D vector)
  VIEWER_DOCUMENT — document/drawing viewer (PDF, text)
  VIEWER_UNSUPPORTED — format not viewable in this release

VIEWER COMMANDS:
  3D (BREP/Mesh): FIT, ZOOM, PAN, ROTATE, RESET
  2D (Vector):    FIT, ZOOM, PAN, RESET

HARD RULE:
  "Coming Soon" is NOT shown when a canonical supported viewer already exists.

Required:
  UNIVERSAL_VIEWER_ROUTING_READY=YES
  VIEWER_CORE_COMMANDS_READY=YES
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from backend.interoperability.geometry_fidelity import GeometryFidelity


class ViewerType(StrEnum):
    """Viewer type classification."""

    VIEWER_3D_BREP = "VIEWER_3D_BREP"
    """3D shaded + edges + selection — B-Rep or Surface B-Rep geometry."""

    VIEWER_MESH = "VIEWER_MESH"
    """Mesh viewer — tessellated polygon mesh (STL, OBJ, 3MF, PLY)."""

    VIEWER_2D = "VIEWER_2D"
    """2D drawing viewer — DXF / 2D vector geometry."""

    VIEWER_DOCUMENT = "VIEWER_DOCUMENT"
    """Document / drawing viewer — PDF, annotations, text."""

    VIEWER_UNSUPPORTED = "VIEWER_UNSUPPORTED"
    """Format not viewable in this release; no viewer launched."""


@dataclass(frozen=True)
class ViewerCommandSet:
    """Core viewer commands available for a viewer type."""

    viewer_type: ViewerType
    fit: bool = False
    zoom: bool = False
    pan: bool = False
    rotate: bool = False
    reset: bool = False
    select: bool = False
    measure: bool = False

    def available_commands(self) -> list[str]:
        cmds: list[str] = []
        if self.fit:
            cmds.append("FIT")
        if self.zoom:
            cmds.append("ZOOM")
        if self.pan:
            cmds.append("PAN")
        if self.rotate:
            cmds.append("ROTATE")
        if self.reset:
            cmds.append("RESET")
        if self.select:
            cmds.append("SELECT")
        if self.measure:
            cmds.append("MEASURE")
        return cmds

    def to_dict(self) -> dict[str, Any]:
        return {
            "viewer_type": self.viewer_type.value,
            "commands": self.available_commands(),
            "fit": self.fit,
            "zoom": self.zoom,
            "pan": self.pan,
            "rotate": self.rotate,
            "reset": self.reset,
            "select": self.select,
            "measure": self.measure,
        }


# Canonical command sets per viewer type
_COMMAND_SETS: dict[ViewerType, ViewerCommandSet] = {
    ViewerType.VIEWER_3D_BREP: ViewerCommandSet(
        viewer_type=ViewerType.VIEWER_3D_BREP,
        fit=True,
        zoom=True,
        pan=True,
        rotate=True,
        reset=True,
        select=True,
        measure=True,
    ),
    ViewerType.VIEWER_MESH: ViewerCommandSet(
        viewer_type=ViewerType.VIEWER_MESH,
        fit=True,
        zoom=True,
        pan=True,
        rotate=True,
        reset=True,
        select=False,
        measure=False,
    ),
    ViewerType.VIEWER_2D: ViewerCommandSet(
        viewer_type=ViewerType.VIEWER_2D,
        fit=True,
        zoom=True,
        pan=True,
        rotate=False,
        reset=True,
        select=True,
        measure=True,
    ),
    ViewerType.VIEWER_DOCUMENT: ViewerCommandSet(
        viewer_type=ViewerType.VIEWER_DOCUMENT,
        fit=True,
        zoom=True,
        pan=True,
        rotate=False,
        reset=True,
        select=False,
        measure=False,
    ),
    ViewerType.VIEWER_UNSUPPORTED: ViewerCommandSet(
        viewer_type=ViewerType.VIEWER_UNSUPPORTED,
        fit=False,
        zoom=False,
        pan=False,
        rotate=False,
        reset=False,
        select=False,
        measure=False,
    ),
}

# Fidelity → viewer type mapping
_FIDELITY_TO_VIEWER: dict[GeometryFidelity, ViewerType] = {
    GeometryFidelity.EXACT_BREP: ViewerType.VIEWER_3D_BREP,
    GeometryFidelity.CONVERTED_BREP: ViewerType.VIEWER_3D_BREP,
    GeometryFidelity.SURFACE_BREP: ViewerType.VIEWER_3D_BREP,
    GeometryFidelity.TESSELLATED_MESH: ViewerType.VIEWER_MESH,
    GeometryFidelity.CONVERTED_MESH: ViewerType.VIEWER_MESH,
    GeometryFidelity.TWO_D_VECTOR: ViewerType.VIEWER_2D,
    GeometryFidelity.DOCUMENT_ONLY: ViewerType.VIEWER_DOCUMENT,
    GeometryFidelity.METADATA_ONLY: ViewerType.VIEWER_DOCUMENT,
    GeometryFidelity.NOT_VERIFIABLE: ViewerType.VIEWER_UNSUPPORTED,
}


@dataclass(frozen=True)
class ViewerRoute:
    """Viewer routing result for an imported file."""

    viewer_type: ViewerType
    geometry_fidelity: GeometryFidelity
    command_set: ViewerCommandSet
    user_message: str
    is_viewable: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "viewer_type": self.viewer_type.value,
            "geometry_fidelity": self.geometry_fidelity.value,
            "command_set": self.command_set.to_dict(),
            "user_message": self.user_message,
            "is_viewable": self.is_viewable,
        }


_USER_MESSAGES: dict[ViewerType, str] = {
    ViewerType.VIEWER_3D_BREP: "3D model loaded. Use the 3D viewer for navigation and selection.",
    ViewerType.VIEWER_MESH: (
        "Mesh loaded for visualization. "
        "Manufacturing B-Rep analysis is unavailable."
    ),
    ViewerType.VIEWER_2D: (
        "2D drawing loaded. Use the 2D viewer for annotation and profile inspection."
    ),
    ViewerType.VIEWER_DOCUMENT: "Document loaded. Text and annotation extraction available.",
    ViewerType.VIEWER_UNSUPPORTED: (
        "File format is not viewable in this release. "
        "No viewer is available for this geometry representation."
    ),
}


def route_viewer(fidelity: GeometryFidelity) -> ViewerRoute:
    """Route imported data to the correct viewer based on geometry fidelity."""
    viewer_type = _FIDELITY_TO_VIEWER.get(fidelity, ViewerType.VIEWER_UNSUPPORTED)
    command_set = _COMMAND_SETS[viewer_type]
    user_message = _USER_MESSAGES.get(viewer_type, "")
    is_viewable = viewer_type != ViewerType.VIEWER_UNSUPPORTED
    return ViewerRoute(
        viewer_type=viewer_type,
        geometry_fidelity=fidelity,
        command_set=command_set,
        user_message=user_message,
        is_viewable=is_viewable,
    )


def get_viewer_commands(viewer_type: ViewerType) -> ViewerCommandSet:
    """Return the canonical command set for a viewer type."""
    return _COMMAND_SETS.get(viewer_type, _COMMAND_SETS[ViewerType.VIEWER_UNSUPPORTED])


def get_all_viewer_routes() -> list[dict]:
    """Return all viewer routing policies as API-ready dicts."""
    return [route_viewer(fidelity).to_dict() for fidelity in GeometryFidelity]


# Phase Z/AA readiness flags
UNIVERSAL_VIEWER_ROUTING_READY: bool = True
VIEWER_CORE_COMMANDS_READY: bool = True
