"""SketchPrint::ComponentDef and App::Link ComponentInstance helpers (RF-020, zero top-level GUI imports)."""

from __future__ import annotations

from typing import Any, List, Optional, Tuple

from sketchprint import get_icon_path
from sketchprint.geometry.direct_transforms import scale_shape
from sketchprint.objects.group_proxy import merge_exploded_shape_into_solid
from sketchprint.objects.solid_proxy import (
    create_sketchprint_solid,
    get_or_create_active_solid,
    is_sketchprint_solid,
)

COMPONENTS_LIBRARY_NAME = "ComponentsLibrary"


def _part() -> Any:
    import Part  # type: ignore

    return Part


def _freecad() -> Any:
    import FreeCAD  # type: ignore

    return FreeCAD


def get_or_create_components_library(doc: Any) -> Any:
    """Return or create the hidden/dedicated ComponentsLibrary container in doc."""
    if doc is None:
        raise ValueError("FreeCAD Document cannot be None")
    existing = doc.getObject(COMPONENTS_LIBRARY_NAME)
    if existing is not None:
        return existing
    lib = doc.addObject("App::DocumentObjectGroup", COMPONENTS_LIBRARY_NAME)
    try:
        FreeCAD = _freecad()
        if getattr(FreeCAD, "GuiUp", False) and getattr(lib, "ViewObject", None) is not None:
            lib.ViewObject.Visibility = False
    except Exception:
        pass
    return lib


def ensure_component_def_properties(
    obj: Any,
    component_name: str = "Component",
    description: str = "",
) -> None:
    if not hasattr(obj, "SketchPrintType"):
        obj.addProperty(
            "App::PropertyString",
            "SketchPrintType",
            "SketchPrint",
            "Logical SketchPrint entity type",
        )
        obj.SketchPrintType = "ComponentDef"
    if not hasattr(obj, "ComponentName"):
        obj.addProperty(
            "App::PropertyString",
            "ComponentName",
            "SketchPrint",
            "Human-readable component definition name",
        )
        obj.ComponentName = str(component_name)
    if not hasattr(obj, "Description"):
        obj.addProperty(
            "App::PropertyString",
            "Description",
            "SketchPrint",
            "Component description",
        )
        obj.Description = str(description)
    if not hasattr(obj, "AxesPlacement"):
        obj.addProperty(
            "App::PropertyPlacement",
            "AxesPlacement",
            "SketchPrint",
            "Local component axes",
        )


def ensure_component_instance_properties(obj: Any, tag: str = "Untagged") -> None:
    if not hasattr(obj, "SketchPrintType"):
        obj.addProperty(
            "App::PropertyString",
            "SketchPrintType",
            "SketchPrint",
            "Logical SketchPrint entity type",
        )
        obj.SketchPrintType = "ComponentInstance"
    if not hasattr(obj, "Tag"):
        obj.addProperty(
            "App::PropertyString",
            "Tag",
            "SketchPrint",
            "Organizational visibility tag",
        )
        obj.Tag = str(tag)
    if not hasattr(obj, "MaterialOverride"):
        obj.addProperty(
            "App::PropertyString",
            "MaterialOverride",
            "SketchPrint",
            "Material/color override for unpainted faces on this instance",
        )
        obj.MaterialOverride = ""


def is_component_def(obj: Any) -> bool:
    if obj is None:
        return False
    if getattr(obj, "TypeId", "") == "App::Link" or hasattr(obj, "LinkedObject"):
        return False
    return getattr(obj, "SketchPrintType", None) == "ComponentDef"


def is_component_instance(obj: Any) -> bool:
    if obj is None:
        return False
    if getattr(obj, "TypeId", "") == "App::Link" or hasattr(obj, "LinkedObject"):
        return is_component_def(getattr(obj, "LinkedObject", None)) or (
            getattr(obj, "SketchPrintType", None) == "ComponentInstance"
        )
    return getattr(obj, "SketchPrintType", None) == "ComponentInstance"


def get_component_def_icon_path() -> str:
    """Return the dedicated Tree View SVG icon path for SketchPrint::ComponentDef."""
    return get_icon_path("SP_Tree_ComponentDef.svg")


def get_component_instance_icon_path() -> str:
    """Return the dedicated Tree View SVG icon path for ComponentInstance (App::Link)."""
    return get_icon_path("SP_Tree_ComponentInstance.svg")


def get_component_def_solid(comp_def: Any) -> Optional[Any]:
    """Return the master SketchPrint::Solid inside comp_def."""
    for child in getattr(comp_def, "Group", []):
        if is_sketchprint_solid(child):
            return child
    return None


def get_component_instance_shape(link_obj: Any) -> Any:
    """Return world-space Part.Shape for a component App::Link instance."""
    Part = _part()
    if link_obj is None:
        return Part.Shape()

    comp_def = getattr(link_obj, "LinkedObject", None)
    if is_component_def(comp_def):
        master_solid = get_component_def_solid(comp_def)
        if master_solid is not None and getattr(master_solid, "Shape", None) is not None:
            base = master_solid.Shape.copy()
            if not base.isNull():
                # Apply Link scale if present
                sv = getattr(link_obj, "ScaleVector", None)
                sc = getattr(link_obj, "Scale", 1.0)
                if sv is not None and (
                    abs(sv.x - 1.0) > 1e-6 or abs(sv.y - 1.0) > 1e-6 or abs(sv.z - 1.0) > 1e-6
                ):
                    base = scale_shape(base, factors=(sv.x, sv.y, sv.z), pivot=(0, 0, 0)).shape
                elif abs(float(sc) - 1.0) > 1e-6:
                    base = scale_shape(base, factors=float(sc), pivot=(0, 0, 0)).shape

                pl = getattr(link_obj, "Placement", None)
                if pl is not None and not pl.isIdentity():
                    base.Placement = pl.multiply(base.Placement)
                return base

    try:
        sh = Part.getShape(link_obj)
        if sh is not None and not sh.isNull():
            return sh
    except Exception:
        pass
    return Part.Shape()


def instantiate_component(
    doc: Any,
    comp_def: Any,
    placement: Any = None,
    name: Optional[str] = None,
    tag: str = "Untagged",
) -> Any:
    """Create a synchronized App::Link instance pointing to comp_def."""
    if doc is None or not is_component_def(comp_def):
        raise ValueError("instantiate_component requires a valid doc and ComponentDef")
    inst_name = name or f"{comp_def.ComponentName}_Inst"
    link = doc.addObject("App::Link", inst_name)
    ensure_component_instance_properties(link, tag=tag)
    link.LinkedObject = comp_def
    if placement is not None:
        link.Placement = placement
    return link


def make_component(
    doc: Any,
    source_obj_or_shape: Any,
    component_name: str = "Component",
    description: str = "",
    placement: Any = None,
    tag: str = "Untagged",
) -> Tuple[Any, Any]:
    """Create a ComponentDef in ComponentsLibrary and replace/wrap source with an App::Link instance."""
    if doc is None:
        raise ValueError("FreeCAD Document cannot be None")

    lib = get_or_create_components_library(doc)
    comp_def = doc.addObject("App::Part", f"Def_{component_name}")
    ensure_component_def_properties(comp_def, component_name=component_name, description=description)
    lib.addObject(comp_def)

    inst_placement = placement
    inst_tag = tag
    if hasattr(source_obj_or_shape, "ShapeType"):
        # Raw Part.Shape
        master_solid = create_sketchprint_solid(
            doc,
            name=f"{component_name}_MasterSolid",
            shape=source_obj_or_shape.copy(),
            tag=tag,
        )
        comp_def.addObject(master_solid)
    elif is_sketchprint_solid(source_obj_or_shape):
        inst_tag = getattr(source_obj_or_shape, "Tag", tag) or tag
        if inst_placement is None and not source_obj_or_shape.Placement.isIdentity():
            inst_placement = source_obj_or_shape.Placement
        # Move existing solid into ComponentDef
        comp_def.addObject(source_obj_or_shape)
    else:
        src_shape = getattr(source_obj_or_shape, "Shape", None)
        if src_shape is None or src_shape.isNull():
            raise ValueError("Source object/shape has no valid geometry for Component")
        inst_tag = getattr(source_obj_or_shape, "Tag", tag) or tag
        master_solid = create_sketchprint_solid(
            doc,
            name=f"{component_name}_MasterSolid",
            shape=src_shape.copy(),
            tag=inst_tag,
        )
        comp_def.addObject(master_solid)

    link_inst = instantiate_component(
        doc,
        comp_def,
        placement=inst_placement,
        name=component_name,
        tag=inst_tag,
    )
    return comp_def, link_inst


def get_component_instances(doc: Any, comp_def: Any) -> List[Any]:
    """Return all App::Link instances in doc referencing comp_def."""
    if doc is None or not is_component_def(comp_def):
        return []
    return [
        obj
        for obj in getattr(doc, "Objects", [])
        if is_component_instance(obj) and getattr(obj, "LinkedObject", None) is comp_def
    ]


def make_unique(doc: Any, link_instance: Any) -> Tuple[Any, Any]:
    """Detach an App::Link instance onto its own independent cloned ComponentDef."""
    if doc is None or not is_component_instance(link_instance):
        raise ValueError("make_unique requires a valid ComponentInstance (App::Link)")

    old_def = link_instance.LinkedObject
    old_solid = get_component_def_solid(old_def)
    lib = get_or_create_components_library(doc)

    new_name = f"{getattr(old_def, 'ComponentName', 'Component')}_Unique"
    new_def = doc.addObject("App::Part", f"Def_{new_name}")
    ensure_component_def_properties(
        new_def,
        component_name=new_name,
        description=getattr(old_def, "Description", ""),
    )
    lib.addObject(new_def)

    if old_solid is not None:
        cloned_shape = old_solid.Shape.copy() if getattr(old_solid, "Shape", None) else None
        new_solid = create_sketchprint_solid(
            doc,
            name=f"{new_name}_MasterSolid",
            shape=cloned_shape,
            tag=getattr(old_solid, "Tag", "Untagged"),
        )
        new_solid.FaceMaterials = dict(getattr(old_solid, "FaceMaterials", {}) or {})
        new_def.addObject(new_solid)

    link_instance.LinkedObject = new_def
    return new_def, link_instance


def explode_component(doc: Any, link_instance: Any, parent_solid: Any = None) -> Any:
    """Dissolve a ComponentInstance into parent_solid with face imprinting."""
    if doc is None or not is_component_instance(link_instance):
        raise ValueError("explode_component requires a valid ComponentInstance")
    target = parent_solid or get_or_create_active_solid(doc)
    world_shape = get_component_instance_shape(link_instance)
    merge_exploded_shape_into_solid(target, world_shape)
    try:
        doc.removeObject(link_instance.Name)
    except Exception:
        pass
    return target
