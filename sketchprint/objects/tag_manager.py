"""Decoupled TagManager for cross-hierarchy visibility and filtered export (RF-021)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set

from sketchprint.objects.component_proxy import (
    COMPONENTS_LIBRARY_NAME,
    is_component_def,
)
from sketchprint.objects.guide_proxy import is_construction_entity

DEFAULT_TAG = "Untagged"
TAG_STORE_NAME = "SketchPrint_Tags"


@dataclass
class TagInfo:
    name: str
    visible: bool = True
    color_hex: str = "#90A4AE"


class TagStoreProxy:
    """Hidden FeaturePython storing tag definitions as JSON in .FCStd."""

    def __init__(self, obj: Any) -> None:
        obj.Proxy = self
        self.ensure_properties(obj)

    @staticmethod
    def ensure_properties(obj: Any) -> None:
        if not hasattr(obj, "SketchPrintType"):
            obj.addProperty("App::PropertyString", "SketchPrintType", "SketchPrint", "Entity type")
            obj.SketchPrintType = "TagStore"
        if not hasattr(obj, "TagsJson"):
            obj.addProperty("App::PropertyString", "TagsJson", "SketchPrint", "Serialized tag map")
            obj.TagsJson = json.dumps(
                {DEFAULT_TAG: {"visible": True, "color_hex": "#90A4AE"}}
            )

    def onDocumentRestored(self, obj: Any) -> None:
        self.ensure_properties(obj)

    def execute(self, obj: Any) -> None:
        pass

    def dumps(self) -> None:
        return None

    def loads(self, state: Any) -> None:
        return None


class TagManager:
    """Manages Tag visibility, colors, assignments, and export filtering."""

    def _get_or_create_store(self, doc: Any) -> Any:
        if doc is None:
            raise ValueError("Document cannot be None")
        store = doc.getObject(TAG_STORE_NAME)
        if store is None:
            store = doc.addObject("App::FeaturePython", TAG_STORE_NAME)
            TagStoreProxy(store)
        else:
            TagStoreProxy.ensure_properties(store)
        return store

    def _read_map(self, doc: Any) -> Dict[str, Dict[str, Any]]:
        store = self._get_or_create_store(doc)
        try:
            data = json.loads(store.TagsJson or "{}")
        except Exception:
            data = {}
        if DEFAULT_TAG not in data:
            data[DEFAULT_TAG] = {"visible": True, "color_hex": "#90A4AE"}
        return data

    def _write_map(self, doc: Any, data: Dict[str, Dict[str, Any]]) -> None:
        store = self._get_or_create_store(doc)
        store.TagsJson = json.dumps(data, sort_keys=True)

    def list_tags(self, doc: Any) -> List[TagInfo]:
        data = self._read_map(doc)
        return [
            TagInfo(
                name=k,
                visible=bool(v.get("visible", True)),
                color_hex=str(v.get("color_hex", "#90A4AE")),
            )
            for k, v in data.items()
        ]

    def create_tag(
        self,
        doc: Any,
        name: str,
        color_hex: str = "#90A4AE",
        visible: bool = True,
    ) -> TagInfo:
        tname = str(name).strip()
        if not tname:
            raise ValueError("Tag name cannot be empty")
        data = self._read_map(doc)
        if tname not in data:
            data[tname] = {"visible": bool(visible), "color_hex": str(color_hex)}
            self._write_map(doc, data)
        info = data[tname]
        return TagInfo(name=tname, visible=bool(info["visible"]), color_hex=str(info["color_hex"]))

    def remove_tag(self, doc: Any, name: str) -> bool:
        tname = str(name).strip()
        if not tname or tname == DEFAULT_TAG:
            return False
        data = self._read_map(doc)
        if tname not in data:
            return False
        for obj in self.get_objects_by_tag(doc, tname):
            self.assign_tag(doc, obj, DEFAULT_TAG)
        del data[tname]
        self._write_map(doc, data)
        return True

    def get_objects_by_tag(self, doc: Any, tag_name: str) -> List[Any]:
        if doc is None:
            return []
        return [
            obj
            for obj in getattr(doc, "Objects", [])
            if getattr(obj, "Tag", None) == tag_name
        ]

    @staticmethod
    def _apply_gui_visibility(obj: Any, visible: bool) -> None:
        vobj = getattr(obj, "ViewObject", None)
        if vobj is not None:
            try:
                vobj.Visibility = bool(visible)
            except Exception:
                pass

    def set_tag_visibility(self, doc: Any, name: str, visible: bool) -> List[Any]:
        data = self._read_map(doc)
        if name not in data:
            data[name] = {"visible": bool(visible), "color_hex": "#90A4AE"}
        else:
            data[name]["visible"] = bool(visible)
        self._write_map(doc, data)
        affected = self.get_objects_by_tag(doc, name)
        for obj in affected:
            self._apply_gui_visibility(obj, visible)
        return affected

    def set_tag_color(self, doc: Any, name: str, color_hex: str) -> None:
        data = self._read_map(doc)
        if name not in data:
            data[name] = {"visible": True, "color_hex": str(color_hex)}
        else:
            data[name]["color_hex"] = str(color_hex)
        self._write_map(doc, data)

    def assign_tag(self, doc: Any, obj: Any, tag_name: str) -> None:
        if obj is None:
            raise ValueError("Object cannot be None")
        tname = str(tag_name).strip() or DEFAULT_TAG
        info = self.create_tag(doc, tname)
        if not hasattr(obj, "Tag"):
            obj.addProperty("App::PropertyString", "Tag", "SketchPrint", "Visibility tag")
        obj.Tag = tname
        self._apply_gui_visibility(obj, info.visible)

    def is_object_visible(self, doc: Any, obj: Any) -> bool:
        if obj is None:
            return False
        data = self._read_map(doc)
        tname = getattr(obj, "Tag", DEFAULT_TAG) or DEFAULT_TAG
        tag_vis = bool(data.get(tname, {}).get("visible", True))
        if not tag_vis:
            return False
        vobj = getattr(obj, "ViewObject", None)
        if vobj is not None and hasattr(vobj, "Visibility"):
            try:
                return bool(vobj.Visibility)
            except Exception:
                pass
        return True

    def get_visible_export_objects(
        self,
        doc: Any,
        exclude_guides: bool = True,
    ) -> List[Any]:
        """Return top-level visible geometric objects eligible for export (excludes hidden tags & master defs)."""
        if doc is None:
            return []

        # Collect hidden internal library objects and children already owned by App::Part containers
        excluded_names: Set[str] = {TAG_STORE_NAME, COMPONENTS_LIBRARY_NAME}
        owned_child_names: Set[str] = set()

        lib = doc.getObject(COMPONENTS_LIBRARY_NAME)
        if lib is not None:
            for member in getattr(lib, "Group", []):
                excluded_names.add(member.Name)
                for sub in getattr(member, "Group", []):
                    excluded_names.add(sub.Name)

        for obj in getattr(doc, "Objects", []):
            if getattr(obj, "TypeId", "") in ("App::Part", "App::Origin") or hasattr(obj, "Group"):
                for ch in getattr(obj, "Group", []):
                    owned_child_names.add(ch.Name)
            origin_obj = getattr(obj, "Origin", None)
            if origin_obj is not None and getattr(origin_obj, "TypeId", "") == "App::Origin":
                excluded_names.add(origin_obj.Name)
                for ox in getattr(origin_obj, "OriginFeatures", []):
                    excluded_names.add(ox.Name)

        visible_objs: List[Any] = []
        for obj in getattr(doc, "Objects", []):
            if obj.Name in excluded_names or obj.Name in owned_child_names:
                continue
            if getattr(obj, "TypeId", "") in ("App::Origin", "App::Line", "App::Plane", "App::Placement"):
                continue
            if is_component_def(obj):
                continue
            if exclude_guides and is_construction_entity(obj):
                continue
            if not self.is_object_visible(doc, obj):
                continue
            # Include Groups, ComponentInstances, Solids, and legacy Part features with geometry
            stype = getattr(obj, "SketchPrintType", None)
            if stype in ("Solid", "Group", "ComponentInstance") or hasattr(obj, "Shape"):
                visible_objs.append(obj)
        return visible_objs
