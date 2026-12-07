"""Kaggle Blender 4.2.3 LTS installation and GPU/Cycles validation system.

Designed to run inside Kaggle kernels (or CI Linux environments) to install Blender cleanly,
verify headless OpenGL/X11 dependencies + FFmpeg, enumerate CUDA/OptiX GPU devices, and execute
a 1-frame Cycles smoke render before starting multi-scene production jobs.

Never accesses, logs, or exposes Kaggle credentials.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

BLENDER_VERSION = "4.2.3"
BLENDER_TARBALL_URL = f"https://download.blender.org/release/Blender4.2/blender-{BLENDER_VERSION}-linux-x64.tar.xz"
DEFAULT_KAGGLE_BLENDER_DIR = Path(f"/tmp/blender-{BLENDER_VERSION}-linux-x64")

_GPU_PROBE_SCRIPT = '''
import json
import sys
import bpy

res = {"cycles_gpu_backends": [], "devices": [], "smoke_png": ""}
prefs = bpy.context.preferences.addons.get("cycles")
if prefs:
    cp = prefs.preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            cp.compute_device_type = backend
            cp.get_devices()
            devs = [{"name": d.name, "type": d.type} for d in cp.devices if d.type in ("CUDA", "OPTIX")]
            if devs:
                res["cycles_gpu_backends"].append(backend)
                for d in devs:
                    if d not in res["devices"]:
                        res["devices"].append(d)
        except Exception:
            pass

smoke_out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else ""
if smoke_out:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 2
    scene.render.resolution_x = 64
    scene.render.resolution_y = 64
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = smoke_out
    if res["cycles_gpu_backends"]:
        backend = res["cycles_gpu_backends"][0]
        prefs.preferences.compute_device_type = backend
        prefs.preferences.get_devices()
        for d in prefs.preferences.devices:
            d.use = d.type in ("CUDA", "OPTIX")
        scene.cycles.device = "GPU"
        res["smoke_device"] = f"GPU:{backend}"
    else:
        scene.cycles.device = "CPU"
        res["smoke_device"] = "CPU"
    bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))
    bpy.ops.object.light_add(type="SUN", location=(2, -2, 4))
    bpy.ops.object.camera_add(location=(0, -3.5, 1.2), rotation=(1.35, 0, 0))
    scene.camera = bpy.context.active_object
    bpy.ops.render.render(write_still=True)
    res["smoke_png"] = smoke_out

print("KAGGLE_BLENDER_PROBE:" + json.dumps(res), flush=True)
'''


def _run_capture(cmd: list[str], check: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def find_blender(blender_dir: Path = DEFAULT_KAGGLE_BLENDER_DIR) -> Path | None:
    env_bin = os.environ.get("BLENDER_PATH", "").strip()
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    candidate = blender_dir / "blender"
    if candidate.is_file():
        return candidate
    in_path = shutil.which("blender")
    return Path(in_path) if in_path else None


def install_blender_and_deps(blender_dir: Path = DEFAULT_KAGGLE_BLENDER_DIR) -> Path:
    """Install FFmpeg, headless Blender runtime libraries, and Blender 4.2.3 LTS on Linux/Kaggle."""
    if shutil.which("apt-get"):
        subprocess.run(["apt-get", "update", "-qq"], check=False)
        subprocess.run(
            [
                "apt-get", "install", "-y", "-qq",
                "ffmpeg", "fonts-dejavu-core", "libxi6", "libxxf86vm1",
                "libxfixes3", "libxrender1", "libgl1", "libxkbcommon0",
                "libsm6", "xz-utils", "wget",
            ],
            check=True,
        )

    existing = find_blender(blender_dir)
    if existing:
        return existing

    tar_path = blender_dir.parent / f"blender-{BLENDER_VERSION}.tar.xz"
    blender_dir.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["wget", "-q", BLENDER_TARBALL_URL, "-O", str(tar_path)], check=True)
    subprocess.run(["tar", "-xf", str(tar_path), "-C", str(blender_dir.parent)], check=True)
    tar_path.unlink(missing_ok=True)

    installed = find_blender(blender_dir)
    if not installed:
        raise FileNotFoundError(f"Blender installation finished, but binary not found at {blender_dir / 'blender'}")
    return installed


def validate_blender_environment(
    blender_dir: Path = DEFAULT_KAGGLE_BLENDER_DIR,
    run_smoke_render: bool = True,
) -> dict[str, Any]:
    """Validate GPU visibility, Blender version, FFmpeg, and optional headless Cycles smoke render."""
    report: dict[str, Any] = {
        "blender_found": False,
        "blender_path": "",
        "blender_version": "",
        "ffmpeg_found": False,
        "gpu_detected": False,
        "nvidia_smi": "",
        "cycles_probe": {},
        "smoke_render_passed": False,
        "ready": False,
    }

    smi_bin = shutil.which("nvidia-smi")
    if smi_bin:
        smi = _run_capture([smi_bin, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"])
        if smi.returncode == 0 and smi.stdout.strip():
            report["gpu_detected"] = True
            report["nvidia_smi"] = smi.stdout.strip()

    ff_bin = shutil.which("ffmpeg")
    if ff_bin:
        ff = _run_capture([ff_bin, "-version"])
        report["ffmpeg_found"] = (ff.returncode == 0)

    b_bin = find_blender(blender_dir)
    if not b_bin:
        return report

    ver = _run_capture([str(b_bin), "--version"])
    if ver.returncode != 0:
        return report

    report["blender_found"] = True
    report["blender_path"] = str(b_bin)
    report["blender_version"] = ver.stdout.splitlines()[0].strip() if ver.stdout else ""

    with tempfile.TemporaryDirectory() as tmpdir:
        probe_py = Path(tmpdir) / "probe.py"
        probe_py.write_text(_GPU_PROBE_SCRIPT, encoding="utf-8")
        smoke_png = Path(tmpdir) / "smoke.png"
        cmd = [str(b_bin), "-b", "--factory-startup", "-P", str(probe_py)]
        if run_smoke_render:
            cmd.extend(["--", str(smoke_png)])
        proc = _run_capture(cmd)
        for line in proc.stdout.splitlines():
            if line.startswith("KAGGLE_BLENDER_PROBE:"):
                try:
                    report["cycles_probe"] = json.loads(line.split(":", 1)[1])
                except json.JSONDecodeError:
                    pass
        if run_smoke_render and smoke_png.is_file() and smoke_png.stat().st_size > 100:
            report["smoke_render_passed"] = True

    report["ready"] = (
        report["blender_found"]
        and report["ffmpeg_found"]
        and (not run_smoke_render or report["smoke_render_passed"])
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Install & validate Blender 4.2.3 LTS for Kaggle GPU")
    parser.add_argument("--install", action="store_true", help="Install Blender & Linux runtime libs if missing")
    parser.add_argument("--no-smoke", action="store_true", help="Skip 1-frame Cycles smoke render")
    parser.add_argument("--json-out", default="", help="Optional path to save validation JSON report")
    args = parser.parse_args()

    if args.install:
        install_blender_and_deps()

    report = validate_blender_environment(run_smoke_render=not args.no_smoke)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if args.install and not report["ready"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
