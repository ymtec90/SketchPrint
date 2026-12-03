"""Entity Info inspector (headless data model + lazy PySide6 QDockWidget)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from sketchprint import get_icon_path
from sketchprint.objects.component_proxy import (
    get_component_def_solid,
    get_component_instance_shape,
    get_component_instances,
    is_component_def,
    is_component_instance,
)
from sketchprint.objects.group_proxy import get_group_shape, is_sketchprint_group
from sketchprint.objects.guide_proxy import is_construction_entity
from sketchprint.objects.solid_proxy import is_sketchprint_solid
from sketchprint.tools.paint_tool import resolve_face_material


@dataclass
class EntityInfoSummary:
    entity_type: str
    name: str
    tag: str
    material: str
    area_mm2: float = 0.0
    length_mm: float = 0.0
    volume_mm3: float = 0.0
    face_count: int = 0
    edge_count: int = 0
    instance_count: int = 0
    is_closed: bool = False


def inspect_entity(
    doc: Any,
    obj: Any,
    face_index: Optional[int] = None,
    edge_index: Optional[int] = None,
) -> EntityInfoSummary:
    """Inspect a SketchPrint Solid, Group, ComponentInstance, Guide, or sub-entity headlessly."""
    if obj is None:
        return EntityInfoSummary(entity_type="None", name="", tag="Untagged", material="")

    name = str(getattr(obj, "Label", None) or getattr(obj, "Name", ""))
    tag = str(getattr(obj, "Tag", "Untagged") or "Untagged")

    if is_construction_entity(obj):
        stype = str(getattr(obj, "SketchPrintType", "Guide"))
        length = float(getattr(obj, "MeasuredValue", 0.0)) if stype == "Dimension3D" else 0.0
        return EntityInfoSummary(
            entity_type=stype,
            name=name,
            tag=tag,
            material="",
            length_mm=length,
        )

    if is_component_instance(obj):
        comp_def = getattr(obj, "LinkedObject", None)
        comp_name = str(getattr(comp_def, "ComponentName", name) if comp_def else name)
        inst_count = len(get_component_instances(doc, comp_def)) if doc and comp_def else 1
        shape = get_component_instance_shape(obj)
        master_solid = get_component_def_solid(comp_def) if comp_def else None
        mat = str(getattr(obj, "MaterialOverride", "") or "")
        if not mat and master_solid is not None and face_index is not None:
            mat = resolve_face_material(master_solid, face_index, parent_override=mat)
        return EntityInfoSummary(
            entity_type="ComponentInstance",
            name=comp_name,
            tag=tag,
            material=mat,
            area_mm2=float(getattr(shape, "Area", 0.0)) if shape and not shape.isNull() else 0.0,
            volume_mm3=float(getattr(shape, "Volume", 0.0)) if shape and not shape.isNull() else 0.0,
            face_count=len(getattr(shape, "Faces", [])) if shape and not shape.isNull() else 0,
            edge_count=len(getattr(shape, "Edges", [])) if shape and not shape.isNull() else 0,
            instance_count=inst_count,
            is_closed=bool(shape.isClosed()) if shape and not shape.isNull() else False,
        )

    if is_component_def(obj):
        inst_count = len(get_component_instances(doc, obj)) if doc else 0
        master_solid = get_component_def_solid(obj)
        shape = getattr(master_solid, "Shape", None) if master_solid else None
        return EntityInfoSummary(
            entity_type="ComponentDef",
            name=str(getattr(obj, "ComponentName", name)),
            tag=tag,
            material="",
            area_mm2=float(getattr(shape, "Area", 0.0)) if shape and not shape.isNull() else 0.0,
            volume_mm3=float(getattr(shape, "Volume", 0.0)) if shape and not shape.isNull() else 0.0,
            face_count=len(getattr(shape, "Faces", [])) if shape and not shape.isNull() else 0,
            edge_count=len(getattr(shape, "Edges", [])) if shape and not shape.isNull() else 0,
            instance_count=inst_count,
            is_closed=bool(shape.isClosed()) if shape and not shape.isNull() else False,
        )

    if is_sketchprint_group(obj):
        shape = get_group_shape(obj)
        mat = str(getattr(obj, "MaterialOverride", "") or "")
        return EntityInfoSummary(
            entity_type="Group",
            name=name,
            tag=tag,
            material=mat,
            area_mm2=float(getattr(shape, "Area", 0.0)) if shape and not shape.isNull() else 0.0,
            volume_mm3=float(getattr(shape, "Volume", 0.0)) if shape and not shape.isNull() else 0.0,
            face_count=len(getattr(shape, "Faces", [])) if shape and not shape.isNull() else 0,
            edge_count=len(getattr(shape, "Edges", [])) if shape and not shape.isNull() else 0,
            is_closed=bool(shape.isClosed()) if shape and not shape.isNull() else False,
        )

    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull():
        return EntityInfoSummary(
            entity_type="Solid" if is_sketchprint_solid(obj) else "Object",
            name=name,
            tag=tag,
            material="",
        )

    if face_index is not None and 0 <= face_index < len(shape.Faces):
        face = shape.Faces[face_index]
        mat = resolve_face_material(obj, face_index)
        return EntityInfoSummary(
            entity_type="Face",
            name=f"{name}.Face{face_index + 1}",
            tag=tag,
            material=mat,
            area_mm2=float(face.Area),
            face_count=1,
            edge_count=len(face.Edges),
        )

    if edge_index is not None and 0 <= edge_index < len(shape.Edges):
        edge = shape.Edges[edge_index]
        return EntityInfoSummary(
            entity_type="Edge",
            name=f"{name}.Edge{edge_index + 1}",
            tag=tag,
            material="",
            length_mm=float(edge.Length),
            edge_count=1,
        )

    return EntityInfoSummary(
        entity_type="Solid" if is_sketchprint_solid(obj) else "Part",
        name=name,
        tag=tag,
        material=resolve_face_material(obj, 0),
        area_mm2=float(getattr(shape, "Area", 0.0)),
        volume_mm3=float(getattr(shape, "Volume", 0.0)),
        face_count=len(getattr(shape, "Faces", [])),
        edge_count=len(getattr(shape, "Edges", [])),
        is_closed=bool(shape.isClosed()),
    )


class EntityInfoPanel:
    """Dockable PySide6 Entity Info panel (instantiated only when QApplication is active)."""

    icon_name = "SP_Panel_EntityInfo.svg"

    def __init__(self, parent: Any = None) -> None:
        self.dock: Any = None
        self._labels: dict[str, Any] = {}
        try:
            from PySide6 import QtGui, QtWidgets  # type: ignore

            if QtWidgets.QApplication.instance() is None:
                return
            dock = QtWidgets.QDockWidget("Entity Info", parent)
            dock.setObjectName("SketchPrint_EntityInfoDock")
            icon_path = get_icon_path(self.icon_name)
            if icon_path:
                dock.setWindowIcon(QtGui.QIcon(icon_path))
            body = QtWidgets.QWidget(dock)
            form = QtWidgets.QFormLayout(body)
            for key, title in (
                ("type", "Tipo:"),
                ("name", "Nome:"),
                ("tag", "Tag:"),
                ("material", "Material:"),
                ("area", "Area:"),
                ("length", "Comprimento:"),
                ("volume", "Volume:"),
                ("instances", "Instancias:"),
            ):
                lbl = QtWidgets.QLabel("-")
                self._labels[key] = lbl
                form.addRow(title, lbl)
            dock.setWidget(body)
            self.dock = dock
        except Exception:
            self.dock = None

    def update_from_summary(self, summary: EntityInfoSummary) -> None:
        if not self._labels:
            return
        self._labels["type"].setText(summary.entity_type)
        self._labels["name"].setText(summary.name or "-")
        self._labels["tag"].setText(summary.tag)
        self._labels["material"].setText(summary.material or "-")
        self._labels["area"].setText(f"{summary.area_mm2:.2f} mm2")
        self._labels["length"].setText(f"{summary.length_mm:.2f} mm")
        self._labels["volume"].setText(f"{summary.volume_mm3:.2f} mm3")
        self._labels["instances"].setText(str(summary.instance_count))
