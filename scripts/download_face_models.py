"""Download the official OpenCV Zoo YuNet and SFace ONNX models."""

from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "models" / "face"
MODELS = {
    "face_detection_yunet_2023mar.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/refs/heads/main/"
        "models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
    ),
    "face_recognition_sface_2021dec.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/refs/heads/main/"
        "models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
    ),
}


def main():
    DESTINATION.mkdir(parents=True, exist_ok=True)
    for filename, url in MODELS.items():
        target = DESTINATION / filename
        if target.exists() and target.stat().st_size > 1024:
            print(f"[READY] {target}")
            continue
        print(f"[DOWNLOAD] {filename}")
        urlretrieve(url, target)
        if target.stat().st_size <= 1024:
            target.unlink(missing_ok=True)
            raise RuntimeError(f"Downloaded model is incomplete: {filename}")
        print(f"[READY] {target} ({target.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
