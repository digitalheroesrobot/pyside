"""Generate a textured GLB vehicle asset from a captured fixed-CCTV observation.

This is an offline reconstruction step. SF3D is a single-image mesh generator:
the capture manager retains multiple observations, but this first backend selects
the highest-quality segmented frame. It does not claim hidden surfaces are measured.
"""
from __future__ import annotations

import argparse
import json
import sys
from contextlib import nullcontext
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CAPTURE_ROOT = ROOT / "assets" / "models" / "video_to_3d" / "reconstructed"
BACKEND_ROOT = ROOT / "assets" / "cache" / "stable-fast-3d"


def main() -> int:
    parser = argparse.ArgumentParser(description="Reconstruct one tracked vehicle as a textured GLB.")
    parser.add_argument("--track-id", type=int, required=True, help="ByteTrack vehicle ID")
    parser.add_argument("--backend", type=Path, default=BACKEND_ROOT, help="Local Stable Fast 3D checkout")
    parser.add_argument("--texture-resolution", type=int, default=1024)
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    args = parser.parse_args()

    track_dir = CAPTURE_ROOT / f"track_{args.track_id:06d}"
    manifest_path = track_dir / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"No capture manifest found: {manifest_path}")
    if not (args.backend / "sf3d" / "system.py").is_file():
        raise SystemExit(
            "Stable Fast 3D backend is not installed. Run "
            "bash scripts/setup_sf3d_backend.sh, then authenticate with Hugging Face "
            "if model access is required."
        )

    sys.path.insert(0, str(args.backend.resolve()))
    try:
        import torch
        from PIL import Image
        from sf3d.system import SF3D
        from sf3d.utils import resize_foreground
    except ImportError as exc:
        raise SystemExit(
            "Stable Fast 3D dependencies are missing. Run scripts/setup_sf3d_backend.sh "
            "in the same Python environment used for AEROS."
        ) from exc

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    frames = manifest.get("frames", [])
    if not frames:
        raise SystemExit("The vehicle has no valid segmented capture frames.")
    best = max(frames, key=lambda item: float(item.get("score", 0.0)))
    image_path = track_dir / best["image"]
    if not image_path.is_file():
        raise SystemExit(f"Captured image is missing: {image_path}")

    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA was requested but is not available.")

    print(f"[LOAD] Vehicle track {args.track_id}; source frame {best['frame']}")
    print(f"[DEVICE] {device}")
    model = SF3D.from_pretrained(
        "stabilityai/stable-fast-3d",
        config_name="config.yaml",
        weight_name="model.safetensors",
    )
    model.to(device)
    model.eval()

    image = Image.open(image_path).convert("RGBA")
    image = resize_foreground(image, 0.85)
    autocast = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if device == "cuda"
        else nullcontext()
    )
    with torch.inference_mode(), autocast:
        mesh, _ = model.run_image(
            image,
            bake_resolution=max(512, int(args.texture_resolution)),
            remesh="none",
            vertex_count=-1,
        )

    output_path = track_dir / f"track_{args.track_id:06d}.glb"
    mesh.export(str(output_path), include_normals=True)
    manifest["reconstruction"] = {
        "backend": "Stable Fast 3D",
        "mode": "single-view AI-completed mesh",
        "source_frame": int(best["frame"]),
        "source_image": best["image"],
        "observed_frame_count": len(frames),
        "output_glb": output_path.name,
        "device": device,
        "hidden_geometry": "AI-inferred; not directly observed by fixed CCTV",
    }
    manifest["reconstruction_status"] = "GLB_GENERATED"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[SAVED] {output_path.relative_to(ROOT)}")
    print("[NOTE] The model is a plausible completed asset, not a metric scan of unseen sides.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
