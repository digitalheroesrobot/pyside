"""Prepare all Video-to-3D model assets inside this repository.

Run from the project root:
    python scripts/prepare_video_to_3d_assets.py
"""
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "assets" / "models" / "video_to_3d"
TORCH_HUB_DIR = ROOT / "assets" / "cache" / "torch_hub"
YOLO_PATH = MODEL_DIR / "yolov8n-seg.pt"
YOLO_URL = (
    "https://github.com/ultralytics/assets/releases/download/"
    "v8.3.0/yolov8n-seg.pt"
)


def download_file(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and destination.stat().st_size > 1024 * 1024:
        print(f"[READY] {destination.relative_to(ROOT)}")
        return
    temporary = destination.with_suffix(destination.suffix + ".download")
    print(f"[DOWNLOAD] {url}")
    try:
        urllib.request.urlretrieve(url, temporary)
        if temporary.stat().st_size <= 1024 * 1024:
            raise RuntimeError(f"Invalid model download: {destination.name}")
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    print(f"[SAVED] {destination.relative_to(ROOT)}")


def main() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    TORCH_HUB_DIR.mkdir(parents=True, exist_ok=True)

    download_file(YOLO_URL, YOLO_PATH)

    try:
        import torch
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Install requirements-video-to-3d.txt before preparing model assets."
        ) from exc

    torch.set_num_threads(2)
    torch.hub.set_dir(str(TORCH_HUB_DIR))
    print("[PREPARE] MiDaS_small source and checkpoint")
    model = torch.hub.load("intel-isl/MiDaS", "MiDaS_small", pretrained=True)
    del model
    torch.hub.load("intel-isl/MiDaS", "transforms")
    print("[PREPARE] YOLOv8n-seg local weights")
    YOLO(str(YOLO_PATH))
    print("[COMPLETE] Video-to-3D assets are stored under project/assets/")


if __name__ == "__main__":
    main()
