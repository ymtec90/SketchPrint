"""SketchPrint::Group isolated container proxy and helpers (RF-020, zero top-level GUI imports)."""

from __future__ import annotations

from typing import Any, List, Optional, Sequence

from sketchprint import get_icon_path
from sketchprint.objects.solid_proxy import (
    apply_edges_to_solid,
    create_sketchprint_solid,
    get_or_create_active_solid,
    is_sketchprint_solid,
    update_solid_shape,
)


def _part() -> Any:
    import Part  # type: ignore

    return Part


def ensure_group_properties(obj: Any) -> None:
    if not hasattr(obj, "SketchPrintType"):
        obj.addProperty(
            "App::PropertyString",
            "SketchPrintType",
            "SketchPrint",
            "Logical SketchPrint entity type",
        )
        obj.SketchPrintType = "Group"
    if not hasattr(obj, "Tag"):
        obj.addProperty(
            "App::PropertyString",
            "Tag",
            "SketchPrint",
            "Organizational visibility tag",
        )
        obj.Tag = "Untagged"
    if not hasattr(obj, "MaterialOverride"):
        obj.addProperty(
            "App::PropertyString",
            "MaterialOverride",
            "SketchPrint",
            "Material/color applied to unpainted faces inside group",
        )
        obj.MaterialOverride = ""


def is_sketchprint_group(obj: Any) -> bool:
    return obj is not None and getattr(obj, "SketchPrintType", None) == "Group"


def get_group_icon_path() -> str:
    """Return the dedicated Tree View SVG icon path for SketchPrint::Group."""
    return get_icon_path("SP_Tree_Group.svg")


def get_group_solid(group_obj: Any) -> Optional[Any]:
    """Return the first SketchPrint::Solid inside group_obj, if any."""
    for child in getattr(group_obj, "Group", []):
        if is_sketchprint_solid(child):
            return child
    return None


def _shape_with_placement(shape: Any, placement: Any) -> Any:
    if shape is None or shape.isNull():
        return shape
    copied = shape.copy()
    if placement is not None and not placement.isIdentity():
        copied.Placement = placement.multiply(copied.Placement)
    return copied


def get_group_shape(group_obj: Any) -> Any:
    """Combine all member shapes transformed into the group's parent coordinates."""
    Part = _part()
    if group_obj is None:
        return Part.Shape()

    from sketchprint.objects.component_proxy import (
        get_component_instance_shape,
        is_component_instance,
    )

    items: List[Any] = []
    for child in getattr(group_obj, "Group", []):
        if is_sketchprint_group(child):
            sh = get_group_shape(child)
        elif is_component_instance(child):
            sh = get_component_instance_shape(child)
        else:
            sh = getattr(child, "Shape", None)
        if sh is not None and not sh.isNull():
            items.append(sh.copy())

    if not items:
        return Part.Shape()
    combined = items[0] if len(items) == 1 else Part.Compound(items)
    return _shape_with_placement(combined, getattr(group_obj, "Placement", None))


def make_group(
    doc: Any,
    objects_or_shape: Any = None,
    name: str = "SketchPrintGroup",
    tag: str = "Untagged",
) -> Any:
    """Encapsulate geometry or objects inside an isolated SketchPrint::Group (App::Part)."""
    if doc is None:
        raise ValueError("FreeCAD Document cannot be None")
    group = doc.addObject("App::Part", name)
    ensure_group_properties(group)
    group.Tag = str(tag)

    if objects_or_shape is None:
        solid = create_sketchprint_solid(doc, name=f"{group.Name}_Solid", tag=tag)
        group.addObject(solid)
        return group

    if hasattr(objects_or_shape, "ShapeType"):
        # Direct Part.Shape input
        solid = create_sketchprint_solid(
            doc, name=f"{group.Name}_Solid", shape=objects_or_shape.copy(), tag=tag
        )
        group.addObject(solid)
        return group

    if isinstance(objects_or_shape, Sequence):
        for item in objects_or_shape:
            if item is not None:
                group.addObject(item)
    else:
        group.addObject(objects_or_shape)
    return group


def _collect_group_leaf_shapes_and_children(group_obj: Any) -> tuple[List[Any], List[Any]]:
    from sketchprint.objects.component_proxy import (
        get_component_instance_shape,
        is_component_instance,
    )

    shapes: List[Any] = []
    to_remove: List[Any] = []
    pl = getattr(group_obj, "Placement", None)

    for child in list(getattr(group_obj, "Group", [])):
        if is_sketchprint_group(child):
            sub_shapes, sub_children = _collect_group_leaf_shapes_and_children(child)
            for sh in sub_shapes:
                shapes.append(_shape_with_placement(sh, pl))
            to_remove.extend(sub_children)
            to_remove.append(child)
        elif is_component_instance(child):
            sh = get_component_instance_shape(child)
            if sh is not None and not sh.isNull():
                shapes.append(_shape_with_placement(sh, pl))
            to_remove.append(child)
        else:
            sh = getattr(child, "Shape", None)
            if sh is not None and not sh.isNull():
                shapes.append(_shape_with_placement(sh, pl))
            to_remove.append(child)
    return shapes, to_remove


def merge_exploded_shape_into_solid(target_solid: Any, exploded_shape: Any) -> None:
    """Merge exploded geometry into target_solid with face imprinting for planar/edge geometry."""
    Part = _part()
    if exploded_shape is None or exploded_shape.isNull():
        return

    solids = list(getattr(exploded_shape, "Solids", []))
    cur = getattr(target_solid, "Shape", None)

    if not solids:
        # Standalone faces / wires / edges -> imprint into parent solid for sticky geometry!
        apply_edges_to_solid(target_solid, list(exploded_shape.Edges))
        return

    if cur is None or cur.isNull():
        update_solid_shape(target_solid, exploded_shape.copy())
        return

    cur_items = list(getattr(cur, "Solids", []))
    # Preserve standalone faces if any
    if not cur_items and getattr(cur, "Faces", []):
        cur_items = [cur]
    new_items = cur_items + solids
    combined = new_items[0] if len(new_items) == 1 else Part.Compound(new_items)
    update_solid_shape(target_solid, combined)


def explode_group(
    doc: Any,
    group_obj: Any,
    parent_solid: Any = None,
) -> Any:
    """Dissolve SketchPrint::Group into parent context with face imprinting (RF-020)."""
    if doc is None or not is_sketchprint_group(group_obj):
        raise ValueError("explode_group requires a valid SketchPrint::Group")

    target = parent_solid or get_or_create_active_solid(doc)
    shapes, children_to_remove = _collect_group_leaf_shapes_and_children(group_obj)

    for sh in shapes:
        merge_exploded_shape_into_solid(target, sh)

    # Clear group links and remove group + internal leaf nodes cleanly
    try:
        group_obj.Group = []
    except Exception:
        pass
    for ch in children_to_remove:
        try:
            doc.removeObject(ch.Name)
        except Exception:
            pass
    try:
        doc.removeObject(group_obj.Name)
    except Exception:
        pass
    return target
