"""In-place editing ContextStack for Groups and Components (PRD Section 4.3, headless)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from sketchprint.objects.component_proxy import (
    get_component_def_solid,
    is_component_def,
    is_component_instance,
)
from sketchprint.objects.group_proxy import get_group_solid, is_sketchprint_group
from sketchprint.objects.solid_proxy import get_or_create_active_solid


def _freecad() -> Any:
    import FreeCAD  # type: ignore

    return FreeCAD


@dataclass
class ContextFrame:
    container: Any
    target_solid: Any
    local_placement: Any
    global_placement: Any
    kind: str  # "group" or "component"


class ContextStack:
    """Manages active editing context hierarchy and GlobalPlacement coordinate transforms."""

    def __init__(self, fade_opacity: float = 0.35, hide_rest_of_model: bool = False) -> None:
        self.frames: List[ContextFrame] = []
        self.fade_opacity: float = float(fade_opacity)
        self.hide_rest_of_model: bool = bool(hide_rest_of_model)

    @property
    def depth(self) -> int:
        return len(self.frames)

    @property
    def is_root(self) -> bool:
        return len(self.frames) == 0

    @property
    def active_frame(self) -> Optional[ContextFrame]:
        return self.frames[-1] if self.frames else None

    @property
    def global_placement(self) -> Any:
        FreeCAD = _freecad()
        if not self.frames:
            return FreeCAD.Placement()
        return self.frames[-1].global_placement

    def enter_context(self, doc: Any, container_obj: Any) -> ContextFrame:
        """Push a Group or ComponentInstance onto the in-place editing stack."""
        FreeCAD = _freecad()
        if container_obj is None:
            raise ValueError("Cannot enter null context")

        local_pl = getattr(container_obj, "Placement", None)
        if local_pl is None:
            local_pl = FreeCAD.Placement()

        if is_component_instance(container_obj):
            comp_def = container_obj.LinkedObject
            target_solid = get_component_def_solid(comp_def)
            kind = "component"
        elif is_component_def(container_obj):
            target_solid = get_component_def_solid(container_obj)
            kind = "component"
        elif is_sketchprint_group(container_obj):
            target_solid = get_group_solid(container_obj)
            kind = "group"
        else:
            raise ValueError(f"Unsupported context container: {container_obj!r}")

        if target_solid is None:
            raise ValueError(f"Container {getattr(container_obj, 'Name', '')} has no SketchPrint::Solid")

        parent_global = self.global_placement
        new_global = parent_global.multiply(local_pl)
        frame = ContextFrame(
            container=container_obj,
            target_solid=target_solid,
            local_placement=local_pl,
            global_placement=new_global,
            kind=kind,
        )
        self.frames.append(frame)
        return frame

    def exit_context(self) -> Optional[ContextFrame]:
        """Pop one level from the ContextStack; returns popped frame or None at root."""
        if not self.frames:
            return None
        return self.frames.pop()

    def clear(self) -> None:
        self.frames.clear()

    def get_active_solid(self, doc: Any) -> Any:
        """Return target_solid of active context, or root SketchPrint::Solid."""
        if self.frames:
            return self.frames[-1].target_solid
        return get_or_create_active_solid(doc)

    def world_to_local(self, point: Tuple[float, float, float]) -> Tuple[float, float, float]:
        """Transform global viewport coordinates into the active context's local space."""
        if not self.frames:
            return (float(point[0]), float(point[1]), float(point[2]))
        FreeCAD = _freecad()
        inv = self.global_placement.inverse()
        vec = inv.multVec(FreeCAD.Vector(float(point[0]), float(point[1]), float(point[2])))
        return (float(vec.x), float(vec.y), float(vec.z))

    def local_to_world(self, point: Tuple[float, float, float]) -> Tuple[float, float, float]:
        """Transform local coordinates from active context back to global space."""
        if not self.frames:
            return (float(point[0]), float(point[1]), float(point[2]))
        FreeCAD = _freecad()
        vec = self.global_placement.multVec(
            FreeCAD.Vector(float(point[0]), float(point[1]), float(point[2]))
        )
        return (float(vec.x), float(vec.y), float(vec.z))
