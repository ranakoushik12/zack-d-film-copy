"""Automated Kaggle GPU runner for production Blender Cycles CUDA/OptiX rendering."""

from __future__ import annotations

import argparse
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from src.config_loader import PROJECT_ROOT

KAGGLE_CREDS_PATH = Path.home() / ".kaggle" / "kaggle.json"
REPO_HTTPS_URL = "https://github.com/ranakoushik12/zack-d-film-copy.git"
DEFAULT_SLUG = "zack-d-films-blender-cycles-gpu-render"


def _sanitize_secrets(text: str, creds_key: str = "") -> str:
    """Redact any API keys or Basic Auth headers before printing or raising."""
    cleaned = text
    if creds_key:
        cleaned = cleaned.replace(creds_key, "***REDACTED***")
    return cleaned


def _load_kaggle_auth() -> tuple[str, dict[str, str]]:
    if not KAGGLE_CREDS_PATH.exists():
        raise FileNotFoundError(f"Kaggle credentials not found at {KAGGLE_CREDS_PATH}")
    creds = json.loads(KAGGLE_CREDS_PATH.read_text(encoding="utf-8"))
    user = creds["username"]
    token = base64.b64encode(f"{user}:{creds['key']}".encode("utf-8")).decode("ascii")
    return user, {"Authorization": f"Basic {token}", "User-Agent": "Mobile3DVideoFactory/1.0"}


def _kaggle_request(method: str, url: str, headers: dict[str, str], payload: dict[str, Any] | None = None) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = dict(headers)
    if data is not None:
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = _sanitize_secrets(exc.read().decode("utf-8", errors="replace"))
        raise RuntimeError(f"Kaggle API {method} {url} failed ({exc.code}): {body}") from exc


def _build_kaggle_script(topic: str, duration: int, style_mode: str, quality_profile: str) -> str:
    return f'''import json
import os
import shutil
import subprocess
import time
from pathlib import Path

t_start = time.time()
WORK = Path("/kaggle/working")
REPO = WORK / "repo"

def run(cmd, cwd=None, env=None):
    print(f">>> {{' '.join(cmd) if isinstance(cmd, list) else cmd}}", flush=True)
    res = subprocess.run(cmd, cwd=cwd, env=env, check=True)
    return res

print("=== 1. GPU Check (nvidia-smi) ===", flush=True)
subprocess.run(["nvidia-smi"], check=False)

print("=== 2. Clone latest repository ===", flush=True)
if REPO.exists():
    shutil.rmtree(REPO)
run(["git", "clone", "--depth", "1", {REPO_HTTPS_URL!r}, str(REPO)])

print("=== 3. Install Python dependencies ===", flush=True)
run(["pip", "install", "-q", "piper-tts>=1.8.0,<2.0.0", "pathvalidate>=3.0.0,<4.0.0", "numpy", "pillow", "requests"])

print("=== 4. Install & Validate Blender 4.2.3 LTS + GPU Cycles ===", flush=True)
env = dict(os.environ)
env["PYTHONPATH"] = "."
env["PYTHONUNBUFFERED"] = "1"
env["ORT_LOG_SEVERITY_LEVEL"] = "3"
run(["python3", "-u", "src/kaggle_blender.py", "--install", "--json-out", str(WORK / "kaggle_blender_validation.json")], cwd=str(REPO), env=env)
BLENDER_DIR = Path("/tmp/blender-4.2.3-linux-x64")

print("=== 5. Run Full Production Pipeline on Kaggle GPU ===", flush=True)
env["BLENDER_PATH"] = str(BLENDER_DIR / "blender")
env["STYLE_MODE"] = {style_mode!r}
env["QUALITY_PROFILE"] = {quality_profile!r}
env["VIDEO_TOPIC"] = {topic!r}
env["VIDEO_DURATION_SEC"] = {str(duration)!r}

t_pipe = time.time()
try:
    run(["python3", "-u", "src/run_pipeline.py", "--mode", "full_pipeline", "--resume"], cwd=str(REPO), env=env)
except Exception:
    for crash in Path("/tmp").glob("*.crash.txt"):
        print(f"=== CRASH LOG: {{crash}} ===", flush=True)
        print(crash.read_text(errors="replace")[:3000], flush=True)
    raise
pipe_elapsed = round(time.time() - t_pipe, 2)
print(f"=== Pipeline finished in {{pipe_elapsed}}s ===", flush=True)

# Copy outputs + provenance + logs + 3 preview frames into /kaggle/working for download
for fname in ["final_video.mp4", "narration.wav", "subtitles.srt", "quality_report.json", "render_provenance.json", "validation_report.json", "object_manifest.json"]:
    src = REPO / "output" / fname
    if src.exists():
        shutil.copy2(src, WORK / fname)
for log_f in (REPO / "output" / "logs").glob("*.log"):
    shutil.copy2(log_f, WORK / log_f.name)
shutil.copy2(REPO / "script.md", WORK / "script.md")

# Extract 3 PNG frames for inspection
for idx, ts in enumerate(["1.0", "4.5", "8.2"], start=1):
    subprocess.run(["ffmpeg", "-y", "-ss", ts, "-i", str(WORK / "final_video.mp4"), "-frames:v", "1", str(WORK / f"preview_scene_{{idx}}.png")], check=False)

bench = {{
    "total_kaggle_wall_sec": round(time.time() - t_start, 2),
    "pipeline_sec": pipe_elapsed,
    "style_mode": {style_mode!r},
    "quality_profile": {quality_profile!r},
    "topic": {topic!r},
}}
(WORK / "kaggle_benchmark.json").write_text(json.dumps(bench, indent=2), encoding="utf-8")
print(json.dumps(bench, indent=2), flush=True)
'''


def wait_and_download(
    user: str,
    headers: dict[str, str],
    slug_name: str,
    poll_timeout_sec: int = 1200,
) -> Path:
    """Poll an active Kaggle kernel until completion and download all output files."""
    status_url = (
        "https://www.kaggle.com/api/v1/kernels/status?"
        + urllib.parse.urlencode({"userName": user, "kernelSlug": slug_name})
    )
    t0 = time.time()
    last_status = ""
    while time.time() - t0 < poll_timeout_sec:
        st = _kaggle_request("GET", status_url, headers)
        cur = str(st.get("status", "unknown")).lower()
        if cur != last_status:
            print(f"[kaggle_runner] Status ({slug_name}): {cur} ({int(time.time() - t0)}s)", flush=True)
            last_status = cur
        if cur == "complete":
            break
        if cur in ("error", "cancelacknowledged", "cancelled"):
            raise RuntimeError(f"Kaggle kernel failed: {st}")
        time.sleep(15)
    else:
        raise TimeoutError(f"Kaggle kernel did not finish within {poll_timeout_sec}s.")

    out_url = (
        "https://www.kaggle.com/api/v1/kernels/output?"
        + urllib.parse.urlencode({"userName": user, "kernelSlug": slug_name})
    )
    out_data = _kaggle_request("GET", out_url, headers)
    out_dir = PROJECT_ROOT / "output" / "kaggle"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_text = out_data.get("log") or out_data.get("logNullable") or ""
    if log_text:
        (out_dir / "kaggle_run.log").write_text(log_text, encoding="utf-8")
        print(f"[kaggle_runner] Saved kaggle_run.log ({len(log_text)} chars)", flush=True)

    for fobj in out_data.get("files", []):
        fname = fobj.get("fileName")
        furl = fobj.get("url")
        if fname and furl:
            target = out_dir / fname
            target.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(furl, headers=headers)
            with urllib.request.urlopen(req, timeout=120) as resp:
                target.write_bytes(resp.read())
            print(f"[kaggle_runner] Downloaded {fname} ({target.stat().st_size} bytes)", flush=True)

    return out_dir


def push_and_wait(
    topic: str,
    duration: int,
    style_mode: str = "zack_d_films",
    quality_profile: str = "production",
    slug_name: str = DEFAULT_SLUG,
    machine_shape: str = "",
    poll_timeout_sec: int = 1200,
) -> Path:
    """Push Kaggle GPU script, wait for completion, and download outputs to output/kaggle/."""
    user, headers = _load_kaggle_auth()
    full_slug = f"{user}/{slug_name}"
    script_text = _build_kaggle_script(topic, duration, style_mode, quality_profile)

    payload: dict[str, Any] = {
        "slug": full_slug,
        "language": "python",
        "kernelType": "script",
        "isPrivate": True,
        "enableGpu": True,
        "enableInternet": True,
        "enableTpu": False,
        "datasetDataSources": [],
        "competitionDataSources": [],
        "kernelDataSources": [],
        "text": script_text,
    }
    if machine_shape:
        payload["machineShape"] = machine_shape
    print(f"[kaggle_runner] Pushing GPU kernel {full_slug}...", flush=True)
    push_resp = _kaggle_request("POST", "https://www.kaggle.com/api/v1/kernels/push", headers, payload)
    if push_resp.get("hasError") and "title" in str(push_resp.get("error", "")).lower():
        payload["newTitle"] = slug_name.replace("-", " ").title()
        push_resp = _kaggle_request("POST", "https://www.kaggle.com/api/v1/kernels/push", headers, payload)
    if push_resp.get("hasError"):
        raise RuntimeError(f"Kaggle push failed: {push_resp}")
    print(f"[kaggle_runner] Push response: {push_resp}", flush=True)

    actual_slug = (push_resp.get("ref") or full_slug).rstrip("/").split("/")[-1]
    return wait_and_download(user, headers, actual_slug, poll_timeout_sec=poll_timeout_sec)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 3D Video Factory on Kaggle GPU")
    parser.add_argument("--topic", default="Why Your Ears Pop On An Airplane")
    parser.add_argument("--duration", type=int, default=10)
    parser.add_argument("--style-mode", default="zack_d_films")
    parser.add_argument("--quality-profile", default="production")
    parser.add_argument("--slug", default=DEFAULT_SLUG)
    parser.add_argument("--machine-shape", default="", help="Optional Kaggle GPU shape, e.g. NvidiaTeslaP100 or NvidiaTeslaT4")
    parser.add_argument("--watch-only", default="", help="Watch an already-running Kaggle kernel slug")
    args = parser.parse_args()

    if args.watch_only:
        user, headers = _load_kaggle_auth()
        out_dir = wait_and_download(user, headers, args.watch_only)
    else:
        out_dir = push_and_wait(
            topic=args.topic,
            duration=args.duration,
            style_mode=args.style_mode,
            quality_profile=args.quality_profile,
            slug_name=args.slug,
            machine_shape=args.machine_shape,
        )
    print(f"[kaggle_runner] Outputs saved in {out_dir}")


if __name__ == "__main__":
    main()
