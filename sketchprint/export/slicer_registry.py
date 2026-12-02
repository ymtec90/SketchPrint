"""Cross-platform slicer discovery and non-blocking async launcher (RF-023, RNF-003, RNF-010)."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

SUPPORTED_SLICER_ORDER: Tuple[str, ...] = (
    "orcaslicer",
    "prusaslicer",
    "bambustudio",
    "cura",
)


@dataclass
class SlicerProfile:
    id: str
    display_name: str
    executable: str = ""
    args_prefix: Tuple[str, ...] = ()
    found: bool = False
    source: str = ""


@dataclass
class SlicerLaunchResult:
    launched: bool
    slicer_id: str
    command: List[str]
    used_fallback: bool
    message: str


_SLICER_SPECS: Dict[str, Dict[str, Any]] = {
    "orcaslicer": {
        "display_name": "OrcaSlicer",
        "which_names": ("orca-slicer", "OrcaSlicer", "orcaslicer"),
        "flatpak_id": "io.github.softfever.OrcaSlicer",
        "mac_bundles": (
            ("OrcaSlicer.app", "OrcaSlicer"),
            ("OrcaSlicer.app", "orca-slicer"),
        ),
        "win_rel_paths": (
            ("OrcaSlicer", "orca-slicer.exe"),
            ("OrcaSlicer", "OrcaSlicer.exe"),
        ),
    },
    "prusaslicer": {
        "display_name": "PrusaSlicer",
        "which_names": ("prusa-slicer", "prusaslicer", "PrusaSlicer"),
        "flatpak_id": "com.prusa3d.PrusaSlicer",
        "mac_bundles": (
            ("PrusaSlicer.app", "PrusaSlicer"),
            ("Prusa3D", "PrusaSlicer.app", "PrusaSlicer"),
        ),
        "win_rel_paths": (
            ("Prusa3D", "PrusaSlicer", "prusa-slicer.exe"),
            ("PrusaSlicer", "prusa-slicer.exe"),
        ),
    },
    "bambustudio": {
        "display_name": "Bambu Studio",
        "which_names": ("bambu-studio", "BambuStudio", "bambustudio"),
        "flatpak_id": "com.bambulab.BambuStudio",
        "mac_bundles": (
            ("BambuStudio.app", "BambuStudio"),
            ("Bambu Studio.app", "Bambu Studio"),
        ),
        "win_rel_paths": (
            ("Bambu Studio", "bambu-studio.exe"),
            ("BambuStudio", "BambuStudio.exe"),
        ),
    },
    "cura": {
        "display_name": "UltiMaker Cura",
        "which_names": ("cura", "UltiMaker-Cura", "Cura"),
        "flatpak_id": "com.ultimaker.cura",
        "mac_bundles": (
            ("UltiMaker Cura.app", "UltiMaker-Cura"),
            ("UltiMaker-Cura.app", "UltiMaker-Cura"),
            ("UltiMaker Cura.app", "Cura"),
        ),
        "win_rel_paths": (
            ("UltiMaker Cura", "UltiMaker-Cura.exe"),
            ("UltiMaker Cura 5.8", "UltiMaker-Cura.exe"),
            ("UltiMaker Cura 5.7", "UltiMaker-Cura.exe"),
            ("UltiMaker Cura 5.6", "UltiMaker-Cura.exe"),
            ("Cura", "Cura.exe"),
        ),
    },
}


def _normalize_platform(platform_name: Optional[str]) -> str:
    plat = (platform_name or sys.platform).lower()
    if plat.startswith("darwin") or plat == "mac":
        return "darwin"
    if plat.startswith("win"):
        return "win32"
    return "linux"


def _join_path(parts: Sequence[str], plat: str) -> str:
    if plat == "win32":
        first = parts[0].rstrip("\\/")
        rest = [p.strip("\\/") for p in parts[1:]]
        return "\\".join([first, *rest]) if rest else first
    return str(pathlib.PurePosixPath(parts[0]).joinpath(*parts[1:]))


def _discover_macos_bundle(
    bundles: Sequence[Tuple[str, ...]],
    path_exists_fn: Callable[[str], bool],
    env: Mapping[str, str],
) -> Optional[str]:
    home = env.get("HOME") or str(pathlib.Path.home())
    roots = ["/Applications", _join_path([home, "Applications"], "darwin")]
    for root in roots:
        for entry in bundles:
            *subdirs, binary = entry
            candidate = _join_path([root, *subdirs, "Contents", "MacOS", binary], "darwin")
            if path_exists_fn(candidate):
                return candidate
    return None


def _discover_windows_exe(
    rel_paths: Sequence[Tuple[str, ...]],
    path_exists_fn: Callable[[str], bool],
    env: Mapping[str, str],
) -> Optional[str]:
    roots = [
        env.get("ProgramFiles", ""),
        env.get("ProgramFiles(x86)", ""),
        env.get("LOCALAPPDATA", ""),
        env.get("LOCALAPPDATA", "") + "\\Programs" if env.get("LOCALAPPDATA") else "",
    ]
    for root in roots:
        if not root:
            continue
        for rel in rel_paths:
            candidate = _join_path([root, *rel], "win32")
            if path_exists_fn(candidate):
                return candidate
    return None


def _discover_linux_flatpak(
    flatpak_id: str,
    which_fn: Callable[[str], Optional[str]],
    path_exists_fn: Callable[[str], bool],
    env: Mapping[str, str],
) -> Optional[Tuple[str, Tuple[str, ...]]]:
    flatpak_bin = which_fn("flatpak")
    if not flatpak_bin or not flatpak_id:
        return None
    home = env.get("HOME") or str(pathlib.Path.home())
    app_dirs = [
        f"/var/lib/flatpak/app/{flatpak_id}",
        f"{home.rstrip('/')}/.local/share/flatpak/app/{flatpak_id}",
    ]
    for adir in app_dirs:
        if path_exists_fn(adir):
            return (flatpak_bin, ("run", flatpak_id))
    return None


def discover_slicers(
    platform_name: Optional[str] = None,
    which_fn: Callable[[str], Optional[str]] = shutil.which,
    path_exists_fn: Callable[[str], bool] = os.path.exists,
    env: Optional[Mapping[str, str]] = None,
    custom_path: str = "",
) -> Dict[str, SlicerProfile]:
    """Discover installed slicers across Linux, macOS, Windows, plus custom profile."""
    plat = _normalize_platform(platform_name)
    env_map: Mapping[str, str] = os.environ if env is None else env
    profiles: Dict[str, SlicerProfile] = {}

    for sid in SUPPORTED_SLICER_ORDER:
        spec = _SLICER_SPECS[sid]
        found_exe = ""
        args_prefix: Tuple[str, ...] = ()
        source = ""

        # 1. OS-native installation paths first where applicable
        if plat == "darwin":
            mac_bin = _discover_macos_bundle(spec["mac_bundles"], path_exists_fn, env_map)
            if mac_bin:
                found_exe = mac_bin
                source = "macos_app"
        elif plat == "win32":
            win_exe = _discover_windows_exe(spec["win_rel_paths"], path_exists_fn, env_map)
            if win_exe:
                found_exe = win_exe
                source = "windows_program_files"

        # 2. PATH lookup via shutil.which
        if not found_exe:
            for bin_name in spec["which_names"]:
                hit = which_fn(bin_name)
                if hit:
                    found_exe = str(hit)
                    source = "path"
                    break

        # 3. Linux common AppImage/local bins or Flatpak
        if not found_exe and plat == "linux":
            home = env_map.get("HOME") or str(pathlib.Path.home())
            for bin_name in spec["which_names"]:
                for ldir in ("/usr/bin", "/usr/local/bin", f"{home.rstrip('/')}/.local/bin"):
                    cand = f"{ldir}/{bin_name}"
                    if path_exists_fn(cand):
                        found_exe = cand
                        source = "linux_bin"
                        break
                if found_exe:
                    break

        if not found_exe and plat == "linux":
            fp = _discover_linux_flatpak(spec["flatpak_id"], which_fn, path_exists_fn, env_map)
            if fp is not None:
                found_exe, args_prefix = fp
                source = "flatpak"

        profiles[sid] = SlicerProfile(
            id=sid,
            display_name=spec["display_name"],
            executable=found_exe,
            args_prefix=args_prefix,
            found=bool(found_exe),
            source=source,
        )

    custom_clean = str(custom_path or "").strip()
    custom_found = bool(custom_clean and (path_exists_fn(custom_clean) or which_fn(custom_clean)))
    custom_exe = custom_clean if custom_found else ""
    if not custom_exe and custom_clean:
        resolved_which = which_fn(custom_clean)
        if resolved_which:
            custom_exe = str(resolved_which)
            custom_found = True
    profiles["custom"] = SlicerProfile(
        id="custom",
        display_name="Custom Slicer",
        executable=custom_exe,
        args_prefix=(),
        found=custom_found,
        source="custom" if custom_found else "",
    )
    return profiles


def resolve_slicer_command(
    profile_id: str,
    file_path: str,
    custom_path: str = "",
    platform_name: Optional[str] = None,
    which_fn: Callable[[str], Optional[str]] = shutil.which,
    path_exists_fn: Callable[[str], bool] = os.path.exists,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[str, List[str]]:
    """Resolve (chosen_profile_id, argv_list) for the requested slicer profile."""
    profiles = discover_slicers(
        platform_name=platform_name,
        which_fn=which_fn,
        path_exists_fn=path_exists_fn,
        env=env,
        custom_path=custom_path,
    )
    req = (profile_id or "auto").strip().lower()

    if req == "custom":
        prof = profiles["custom"]
        if prof.found:
            return ("custom", [prof.executable, *prof.args_prefix, str(file_path)])
        return ("custom", [])

    if req != "auto" and req in profiles:
        prof = profiles[req]
        if prof.found:
            return (req, [prof.executable, *prof.args_prefix, str(file_path)])
        return (req, [])

    # "auto": prioritize OrcaSlicer -> PrusaSlicer -> Bambu Studio -> Cura -> Custom
    for sid in (*SUPPORTED_SLICER_ORDER, "custom"):
        prof = profiles.get(sid)
        if prof is not None and prof.found:
            return (sid, [prof.executable, *prof.args_prefix, str(file_path)])
    return (req, [])


def launch_slicer_async(
    file_path: str,
    profile_id: str = "auto",
    custom_path: str = "",
    platform_name: Optional[str] = None,
    popen_fn: Callable[..., Any] = subprocess.Popen,
    fallback_to_os: bool = True,
    which_fn: Callable[[str], Optional[str]] = shutil.which,
    path_exists_fn: Callable[[str], bool] = os.path.exists,
    env: Optional[Mapping[str, str]] = None,
) -> SlicerLaunchResult:
    """Launch the configured slicer asynchronously, falling back to OS default handler."""
    plat = _normalize_platform(platform_name)
    chosen_id, cmd = resolve_slicer_command(
        profile_id=profile_id,
        file_path=str(file_path),
        custom_path=custom_path,
        platform_name=plat,
        which_fn=which_fn,
        path_exists_fn=path_exists_fn,
        env=env,
    )

    if cmd:
        try:
            popen_fn(cmd)
            return SlicerLaunchResult(
                launched=True,
                slicer_id=chosen_id,
                command=list(cmd),
                used_fallback=False,
                message=f"Launched {chosen_id}: {' '.join(cmd)}",
            )
        except Exception as exc:
            if not fallback_to_os:
                return SlicerLaunchResult(
                    launched=False,
                    slicer_id=chosen_id,
                    command=list(cmd),
                    used_fallback=False,
                    message=f"Failed to launch {chosen_id}: {exc}",
                )

    if fallback_to_os:
        try:
            if plat == "darwin":
                fb_cmd = ["open", str(file_path)]
                popen_fn(fb_cmd)
            elif plat == "win32":
                fb_cmd = ["os.startfile", str(file_path)]
                startfile = getattr(os, "startfile", None)
                if startfile is not None:
                    startfile(str(file_path))
                else:
                    popen_fn(["cmd", "/c", "start", "", str(file_path)])
            else:
                fb_cmd = ["xdg-open", str(file_path)]
                popen_fn(fb_cmd)
            return SlicerLaunchResult(
                launched=True,
                slicer_id=chosen_id,
                command=fb_cmd,
                used_fallback=True,
                message=f"Opened '{file_path}' with OS default handler",
            )
        except Exception as exc:
            return SlicerLaunchResult(
                launched=False,
                slicer_id=chosen_id,
                command=[],
                used_fallback=True,
                message=f"No slicer found and OS fallback failed: {exc}",
            )

    return SlicerLaunchResult(
        launched=False,
        slicer_id=chosen_id,
        command=[],
        used_fallback=False,
        message=f"Slicer profile '{chosen_id}' not found",
    )
