"""M6 Headless Test Suite: Manufacturing Export (3MF/STL/STEP), Manifold Check,
Cross-Platform Slicer Discovery, QuickSketch Bridge, SketchUp Navigation, i18n,
and FreeCAD Addon Standards Compliance."""

from __future__ import annotations

import os
import pathlib
import pkgutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    import freecad  # type: ignore

    freecad.__path__ = pkgutil.extend_path(freecad.__path__, "freecad")
except Exception:
    pass


def _has_freecad_part() -> bool:
    try:
        import FreeCAD  # noqa: F401
        import Part  # noqa: F401

        return True
    except Exception:
        return False


HAS_FREECAD_PART = _has_freecad_part()


class TestM6PurePythonAndStandards(unittest.TestCase):
    """Pure Python M6 tests runnable even outside FreeCADCmd."""

    def test_headless_isolation_zero_gui_imports(self) -> None:
        code = (
            "import sys; "
            f"sys.path.insert(0, {ROOT!r}); "
            "import sketchprint.geometry.manifold_check; "
            "import sketchprint.export.slicer_registry; "
            "import sketchprint.export.exporter; "
            "import sketchprint.core.i18n; "
            "import sketchprint.tools.quick_sketch_bridge; "
            "import sketchprint.viewport.navigation_preset; "
            "import sketchprint.ui.preferences_page; "
            "bad = [m for m in ('FreeCADGui', 'PySide6', 'pivy') if m in sys.modules]; "
            "assert not bad, f'GUI modules imported: {bad}'"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)

    def test_cross_platform_slicer_discovery_linux_macos_windows_custom(self) -> None:
        from sketchprint.export.slicer_registry import (
            discover_slicers,
            launch_slicer_async,
            resolve_slicer_command,
        )

        # 1. Linux PATH + Flatpak
        linux_files = {"/var/lib/flatpak/app/io.github.softfever.OrcaSlicer"}
        linux_which = {"prusa-slicer": "/usr/bin/prusa-slicer", "flatpak": "/usr/bin/flatpak"}
        profs_lin = discover_slicers(
            platform_name="linux",
            which_fn=lambda name: linux_which.get(name),
            path_exists_fn=lambda p: p in linux_files,
            env={"HOME": "/home/maker"},
        )
        self.assertTrue(profs_lin["prusaslicer"].found)
        self.assertEqual(profs_lin["prusaslicer"].executable, "/usr/bin/prusa-slicer")
        self.assertTrue(profs_lin["orcaslicer"].found)
        self.assertEqual(profs_lin["orcaslicer"].source, "flatpak")
        self.assertEqual(
            profs_lin["orcaslicer"].args_prefix,
            ("run", "io.github.softfever.OrcaSlicer"),
        )
        self.assertFalse(profs_lin["cura"].found)

        # 2. macOS .app bundle discovery
        mac_files = {
            "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio",
            "/Users/maker/Applications/UltiMaker Cura.app/Contents/MacOS/UltiMaker-Cura",
        }
        profs_mac = discover_slicers(
            platform_name="darwin",
            which_fn=lambda _name: None,
            path_exists_fn=lambda p: p in mac_files,
            env={"HOME": "/Users/maker"},
        )
        self.assertTrue(profs_mac["bambustudio"].found)
        self.assertEqual(profs_mac["bambustudio"].source, "macos_app")
        self.assertTrue(profs_mac["cura"].found)
        self.assertFalse(profs_mac["prusaslicer"].found)

        # 3. Windows Program Files + Custom executable
        win_files = {
            "C:\\Program Files\\Prusa3D\\PrusaSlicer\\prusa-slicer.exe",
            "C:\\Tools\\MySlicer.exe",
        }
        profs_win = discover_slicers(
            platform_name="win32",
            which_fn=lambda _name: None,
            path_exists_fn=lambda p: p in win_files,
            env={"ProgramFiles": "C:\\Program Files", "ProgramFiles(x86)": "", "LOCALAPPDATA": ""},
            custom_path="C:\\Tools\\MySlicer.exe",
        )
        self.assertTrue(profs_win["prusaslicer"].found)
        self.assertEqual(profs_win["prusaslicer"].source, "windows_program_files")
        self.assertTrue(profs_win["custom"].found)

        chosen_id, cmd = resolve_slicer_command(
            "custom",
            "model.3mf",
            custom_path="C:\\Tools\\MySlicer.exe",
            platform_name="win32",
            which_fn=lambda _name: None,
            path_exists_fn=lambda p: p in win_files,
            env={"ProgramFiles": "C:\\Program Files"},
        )
        self.assertEqual(chosen_id, "custom")
        self.assertEqual(cmd, ["C:\\Tools\\MySlicer.exe", "model.3mf"])

        # 4. Async launch + OS fallback when no slicer is present
        launched_cmds = []
        res_ok = launch_slicer_async(
            "part.3mf",
            profile_id="auto",
            platform_name="linux",
            popen_fn=lambda c: launched_cmds.append(c),
            which_fn=lambda name: linux_which.get(name),
            path_exists_fn=lambda p: p in linux_files,
            env={"HOME": "/home/maker"},
        )
        self.assertTrue(res_ok.launched)
        self.assertFalse(res_ok.used_fallback)
        self.assertEqual(
            launched_cmds[-1],
            ["/usr/bin/flatpak", "run", "io.github.softfever.OrcaSlicer", "part.3mf"],
        )

        res_fb = launch_slicer_async(
            "part.stl",
            profile_id="auto",
            platform_name="linux",
            popen_fn=lambda c: launched_cmds.append(c),
            which_fn=lambda _n: None,
            path_exists_fn=lambda _p: False,
            env={"HOME": "/home/empty"},
        )
        self.assertTrue(res_fb.launched)
        self.assertTrue(res_fb.used_fallback)
        self.assertEqual(launched_cmds[-1], ["xdg-open", "part.stl"])

    def test_sketchup_navigation_preset_classification(self) -> None:
        from sketchprint.viewport.navigation_preset import (
            NavigationAction,
            NavigationPreset,
            SketchUpNavigationController,
        )

        nav = SketchUpNavigationController(preset="freecad")
        self.assertEqual(
            nav.classify_input("mouse_move", button="middle", shift=False),
            NavigationAction.NONE,
        )

        nav.set_preset(NavigationPreset.SKETCHUP)
        self.assertTrue(nav.is_sketchup_mode())
        self.assertEqual(
            nav.classify_input("mouse_move", button="middle", shift=False),
            NavigationAction.ORBIT,
        )
        self.assertEqual(
            nav.classify_input("mouse_move", button="middle", shift=True),
            NavigationAction.PAN,
        )
        self.assertEqual(
            nav.classify_input("wheel", wheel_delta=120),
            NavigationAction.ZOOM,
        )
        self.assertEqual(
            nav.classify_input("key_press", shift=True, key="z"),
            NavigationAction.ZOOM_EXTENTS,
        )

    def test_i18n_and_preferences_snapshot(self) -> None:
        from sketchprint import translate
        from sketchprint.core.i18n import get_translations_dir
        from sketchprint.core.preferences import SketchPrintPreferences
        from sketchprint.ui.preferences_page import (
            PreferencesSnapshot,
            load_preferences_snapshot,
            save_preferences_snapshot,
        )

        self.assertEqual(
            translate("SketchPrint", "Export to Slicer", lang="pt_BR"),
            "Exportar para Fatiador",
        )
        self.assertEqual(
            translate("SketchPrint", "Export to Slicer", lang="en_US"),
            "Export to Slicer",
        )

        tdir = get_translations_dir()
        for fname in ("SketchPrint_pt_BR.ts", "SketchPrint_en_US.ts"):
            fpath = tdir / fname
            self.assertTrue(fpath.is_file(), f"Missing translation file: {fpath}")
            tree = ET.parse(str(fpath))
            self.assertEqual(tree.getroot().tag, "TS")

        prefs = SketchPrintPreferences(
            param_group="User parameter:BaseApp/Preferences/Mod/SketchPrintTestM6"
        )
        save_preferences_snapshot(
            PreferencesSnapshot(
                slicer_profile="orcaslicer",
                export_format="step",
                linear_deflection=0.02,
                angular_deflection=6.0,
                navigation_preset="sketchup",
                language="pt_BR",
            ),
            prefs=prefs,
        )
        loaded = load_preferences_snapshot(prefs=prefs)
        self.assertEqual(loaded.slicer_profile, "orcaslicer")
        self.assertEqual(loaded.export_format, "step")
        self.assertAlmostEqual(loaded.linear_deflection, 0.02, places=4)
        self.assertEqual(loaded.navigation_preset, "sketchup")
        self.assertEqual(loaded.language, "pt_BR")

    def test_freecad_standards_compliance(self) -> None:
        # 1. PEP 420 rule: NO freecad/__init__.py
        self.assertFalse(os.path.exists(os.path.join(ROOT, "freecad", "__init__.py")))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "freecad", "sketchprint", "__init__.py")))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "freecad", "sketchprint", "init_gui.py")))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "Init.py")))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "InitGui.py")))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "CONTRIBUTING.md")))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "ARCHITECTURE.md")))

        # 2. pyproject.toml valid & version parity
        import tomllib

        with open(os.path.join(ROOT, "pyproject.toml"), "rb") as fh:
            pyp = tomllib.load(fh)
        self.assertEqual(pyp["project"]["name"], "freecad-sketchprint")
        self.assertEqual(pyp["project"]["version"], "2.0.1")
        self.assertEqual(pyp["project"]["license"]["text"], "LGPL-2.1-or-later")

        # 3. package.xml valid Package Metadata v1 XML
        pkg_tree = ET.parse(os.path.join(ROOT, "package.xml"))
        pkg_root = pkg_tree.getroot()
        ns = {"p": "https://wiki.freecad.org/Package_Metadata"}
        self.assertEqual(pkg_root.findtext("p:version", namespaces=ns), "2.0.1")
        self.assertEqual(pkg_root.findtext("p:freecadmin", namespaces=ns), "1.0.0")
        lic = pkg_root.find("p:license", namespaces=ns)
        self.assertIsNotNone(lic)
        self.assertEqual(lic.attrib.get("file"), "LICENSE")
        self.assertTrue(pkg_root.findtext("p:icon", namespaces=ns).endswith("SketchPrint.svg"))

        # 4. CI & automated GitHub Release workflow + CHANGELOG parity
        ci_wf = pathlib.Path(ROOT) / ".github" / "workflows" / "ci.yml"
        rel_wf = pathlib.Path(ROOT) / ".github" / "workflows" / "release.yml"
        changelog = pathlib.Path(ROOT) / "CHANGELOG.md"
        self.assertTrue(ci_wf.is_file())
        self.assertTrue(rel_wf.is_file())
        self.assertTrue(changelog.is_file())

        rel_txt = rel_wf.read_text(encoding="utf-8")
        self.assertIn("concurrency:", rel_txt)
        self.assertIn("branches: [main]", rel_txt)
        self.assertIn("git push origin", rel_txt)
        self.assertIn("tags:", rel_txt)
        self.assertIn("gh release", rel_txt)
        self.assertIn("workflow_dispatch:", rel_txt)

        import re
        import sketchprint

        pkg_ver = pkg_root.findtext("p:version", namespaces=ns)
        self.assertEqual(sketchprint.__version__, pkg_ver)
        root_init_txt = (pathlib.Path(ROOT) / "__init__.py").read_text(encoding="utf-8")
        m_root = re.search(r'^__version__\s*=\s*"([^"]+)"', root_init_txt, re.MULTILINE)
        self.assertIsNotNone(m_root)
        self.assertEqual(m_root.group(1), pkg_ver)
        self.assertIn(f"## [{pkg_ver}]", changelog.read_text(encoding="utf-8"))


@unittest.skipUnless(HAS_FREECAD_PART, "Requires FreeCADCmd / Part module")
class TestM6FreeCADExportAndManifold(unittest.TestCase):
    """Full headless FreeCADCmd tests for Manifold Check, 3MF/STL/STEP, QuickSketch & Metadata."""

    def setUp(self) -> None:
        import FreeCAD  # type: ignore

        self.doc = FreeCAD.newDocument("TestM6Doc")

    def tearDown(self) -> None:
        import FreeCAD  # type: ignore

        FreeCAD.closeDocument(self.doc.Name)

    def test_freecad_metadata_and_namespace_import(self) -> None:
        import FreeCAD  # type: ignore
        import freecad.sketchprint

        self.assertEqual(freecad.sketchprint.__version__, "2.0.1")
        meta = FreeCAD.Metadata(os.path.join(ROOT, "package.xml"))
        self.assertEqual(meta.Name, "SketchPrint")
        self.assertEqual(meta.Version, "2.0.1")
        self.assertEqual(meta.FreeCADMin, "1.0.0")
        self.assertTrue(meta.Icon.endswith("SketchPrint.svg"))
        self.assertTrue(any(u.get("type") == "repository" for u in meta.Urls))
        self.assertTrue(any(l.get("file") == "LICENSE" for l in meta.License))
        self.assertIn("workbench", meta.Content)

    def test_manifold_validator_solid_cylinder_sphere_and_open_shell(self) -> None:
        import Part  # type: ignore
        from sketchprint.geometry.manifold_check import (
            check_solid_manifold,
            validate_objects_manifold,
        )
        from sketchprint.objects.group_proxy import make_group
        from sketchprint.objects.solid_proxy import create_sketchprint_solid

        box = Part.makeBox(20, 20, 10)
        rep_box = check_solid_manifold(box)
        self.assertTrue(rep_box.is_manifold)
        self.assertEqual(len(rep_box.open_edges), 0)

        # Seam edges on periodic surfaces must NOT produce false positives
        cyl = Part.makeCylinder(8, 25)
        rep_cyl = check_solid_manifold(cyl)
        self.assertTrue(rep_cyl.is_manifold, msg=str(rep_cyl.issues))
        self.assertEqual(len(rep_cyl.open_edges), 0)

        sphere = Part.makeSphere(12)
        rep_sph = check_solid_manifold(sphere)
        self.assertTrue(rep_sph.is_manifold, msg=str(rep_sph.issues))
        self.assertEqual(len(rep_sph.open_edges), 0)

        # Open shell (remove 1 face) -> 4 naked edges
        open_shell = Part.Shell(box.Faces[:-1])
        rep_open = check_solid_manifold(open_shell)
        self.assertFalse(rep_open.is_manifold)
        self.assertEqual(len(rep_open.open_edges), 4)

        # Validate across Solid and Group
        solid_obj = create_sketchprint_solid(self.doc, name="SolidBox", shape=box)
        grp_obj = make_group(self.doc, cyl, name="CylGroup")
        self.doc.recompute()
        res_list = validate_objects_manifold([solid_obj, grp_obj])
        self.assertEqual(len(res_list), 2)
        self.assertTrue(all(r.report.is_manifold for r in res_list))

    def test_export_stl_3mf_step_deflection_tags_and_colors(self) -> None:
        import FreeCAD  # type: ignore
        import Mesh  # type: ignore
        import Part  # type: ignore
        from sketchprint.export.exporter import ExportOptions, export_objects, export_to_slicer
        from sketchprint.objects.guide_proxy import create_guide_line
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.objects.tag_manager import TagManager
        from sketchprint.tools.paint_tool import PaintBucketTool

        box_solid = create_sketchprint_solid(self.doc, name="PaintedBox", shape=Part.makeBox(20, 20, 10))
        painter = PaintBucketTool(active_material="PETG_Laranja")
        painter.activate(doc=self.doc)
        painter.paint_face(box_solid, 0)
        cyl_solid = create_sketchprint_solid(
            self.doc,
            name="AnalyticCyl",
            shape=Part.makeCylinder(10, 20, FreeCAD.Vector(40, 0, 0)),
        )
        hidden_box = create_sketchprint_solid(
            self.doc,
            name="HiddenSupport",
            shape=Part.makeBox(5, 5, 5, FreeCAD.Vector(80, 0, 0)),
        )
        tm = TagManager()
        tm.create_tag(self.doc, "Supports", visible=False)
        tm.assign_tag(self.doc, hidden_box, "Supports")
        tm.set_tag_visibility(self.doc, "Supports", False)

        # Add a construction guideline that must always be excluded from export
        create_guide_line(self.doc, (0, 0, 0), (1, 0, 0), name="Guide1")
        self.doc.recompute()

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)

            # 1. Binary STL + Deflection resolution comparison
            stl_coarse = tmp / "coarse.stl"
            stl_fine = tmp / "fine.stl"
            res_c = export_objects(
                self.doc,
                stl_coarse,
                options=ExportOptions(format="stl", linear_deflection=0.4, angular_deflection_deg=30.0),
            )
            res_f = export_objects(
                self.doc,
                stl_fine,
                options=ExportOptions(format="stl", linear_deflection=0.01, angular_deflection_deg=5.0),
            )
            self.assertTrue(res_c.success and res_f.success)
            self.assertEqual(res_f.object_count, 2)  # PaintedBox + AnalyticCyl (hidden_box & Guide excluded)
            mesh_c = Mesh.Mesh(str(stl_coarse))
            mesh_f = Mesh.Mesh(str(stl_fine))
            self.assertGreater(mesh_f.CountFacets, mesh_c.CountFacets)

            # 2. 3MF Multi-Body + Millimeter + BaseMaterials color XML check
            out_3mf = tmp / "assembly.3mf"
            res_3mf = export_objects(self.doc, out_3mf, options=ExportOptions(format="3mf"))
            self.assertTrue(res_3mf.success, msg=res_3mf.message)
            self.assertEqual(res_3mf.object_count, 2)
            self.assertTrue(zipfile.is_zipfile(str(out_3mf)))
            with zipfile.ZipFile(str(out_3mf)) as zf:
                names = set(zf.namelist())
                self.assertIn("3D/3dmodel.model", names)
                self.assertIn("[Content_Types].xml", names)
                self.assertIn("_rels/.rels", names)
                model_root = ET.fromstring(zf.read("3D/3dmodel.model"))
            ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
            self.assertEqual(model_root.attrib.get("unit"), "millimeter")
            objs = model_root.findall(".//m:resources/m:object", namespaces=ns)
            self.assertEqual(len(objs), 2)
            base_mats = model_root.findall(".//m:basematerials/m:base", namespaces=ns)
            self.assertEqual(len(base_mats), 1)
            self.assertEqual(base_mats[0].attrib.get("name"), "PETG_Laranja")

            # 3. STEP analytic preservation (Cylinder face stays Part.Cylinder, Circle edges stay Circle)
            out_step = tmp / "precision.step"
            res_step = export_objects(self.doc, out_step, options=ExportOptions(format="step"))
            self.assertTrue(res_step.success, msg=res_step.message)
            reloaded = Part.read(str(out_step))
            self.assertEqual(len(reloaded.Solids), 2)
            has_cyl_surface = any(
                getattr(getattr(f, "Surface", None), "TypeId", "") == "Part::GeomCylinder"
                or isinstance(getattr(f, "Surface", None), Part.Cylinder)
                for f in reloaded.Faces
            )
            self.assertTrue(has_cyl_surface)

            # 4. export_to_slicer writes to temp_dir and launches asynchronously
            calls = []
            exp_r, launch_r = export_to_slicer(
                self.doc,
                options=ExportOptions(format="3mf"),
                slicer_profile="custom",
                custom_slicer_path=sys.executable,
                temp_dir=tmp,
                launch=True,
                popen_fn=lambda cmd: calls.append(cmd),
            )
            self.assertTrue(exp_r.success)
            self.assertIsNotNone(launch_r)
            self.assertTrue(launch_r.launched)
            self.assertEqual(len(calls), 1)
            self.assertTrue(os.path.isfile(calls[0][1]))

    def test_non_manifold_blocks_export_with_open_edges(self) -> None:
        import Part  # type: ignore
        from sketchprint.export.exporter import ExportOptions, export_objects
        from sketchprint.objects.solid_proxy import create_sketchprint_solid

        open_shell = Part.Shell(Part.makeBox(10, 10, 10).Faces[:-1])
        create_sketchprint_solid(self.doc, name="BrokenSolid", shape=open_shell)
        self.doc.recompute()

        with tempfile.TemporaryDirectory() as tmpdir:
            res = export_objects(
                self.doc,
                pathlib.Path(tmpdir) / "broken.3mf",
                options=ExportOptions(format="3mf", validate_manifold=True),
            )
            self.assertFalse(res.success)
            self.assertEqual(len(res.open_edges), 4)

    def test_quicksketch_bridge_flatface_and_analytic_imprint(self) -> None:
        import FreeCAD  # type: ignore
        import Part  # type: ignore
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.quick_sketch_bridge import (
            create_quick_sketch,
            imprint_sketch_into_solid,
            is_planar_face,
        )

        box = Part.makeBox(40, 40, 10)
        cyl = Part.makeCylinder(10, 10)
        solid = create_sketchprint_solid(self.doc, name="BasePlate", shape=box)
        self.doc.recompute()

        # Find top face (Z == 10)
        top_idx = next(
            i for i, f in enumerate(solid.Shape.Faces) if abs(f.CenterOfMass.z - 10.0) < 1e-4
        )
        self.assertTrue(is_planar_face(solid.Shape.Faces[top_idx]))
        cyl_lat = next(f for f in cyl.Faces if isinstance(f.Surface, Part.Cylinder))
        self.assertFalse(is_planar_face(cyl_lat))

        sketch = create_quick_sketch(
            self.doc,
            target_obj=solid,
            target_face_name=f"Face{top_idx + 1}",
        )
        self.assertEqual(sketch.MapMode, "FlatFace")

        # Add a closed circle inside sketch local coordinates (centered on face center)
        sketch.addGeometry(
            Part.Circle(FreeCAD.Vector(20, 20, 0), FreeCAD.Vector(0, 0, 1), 6.0),
            False,
        )
        self.doc.recompute()

        res = imprint_sketch_into_solid(self.doc, sketch, target_solid=solid)
        self.assertGreaterEqual(len(res.shape.Faces), 7)
        has_circle = any(
            getattr(getattr(e, "Curve", None), "TypeId", "") == "Part::GeomCircle"
            or isinstance(getattr(e, "Curve", None), Part.Circle)
            for e in solid.Shape.Edges
        )
        self.assertTrue(has_circle)
        self.assertAlmostEqual(solid.Shape.Volume, 16000.0, places=2)


if __name__ == "__main__":
    unittest.main()
