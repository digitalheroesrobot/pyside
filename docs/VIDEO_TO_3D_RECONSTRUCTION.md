# AEROS Fixed-CCTV Vehicle 3D Reconstruction

## Current pipeline

1. YOLO segmentation and ByteTrack continue to detect and track vehicles.
2. The capture manager saves up to eight quality-ranked, full-resolution RGBA crops per track under:
   `assets/models/video_to_3d/reconstructed/track_XXXXXX/`
3. Each track has a `manifest.json` describing the source frames, segmentation, confidence and capture quality.
4. Stable Fast 3D can generate a textured GLB from the highest-quality captured view.

The GLB is an AI-completed single-view asset. A fixed CCTV camera cannot observe the hidden sides of a passing vehicle, so those surfaces are inferred, not measured. The stored multi-frame observations are retained for later multi-view/video reconstruction research; the current SF3D backend does not fuse them into one mesh.

## Prepare the reconstruction backend

Run from the project root:

```bash
bash scripts/setup_sf3d_backend.sh
```

The script clones the official Stable Fast 3D repository into the project-local cache and installs its Python dependencies into a separate project-local virtual environment. This keeps the existing AEROS runtime isolated. Install a PyTorch build that matches the machine CUDA/CPU setup into that environment using the command from https://pytorch.org/get-started/locally/.

The model may require Hugging Face access approval and authentication:

```bash
assets/cache/stable-fast-3d-venv/bin/python -m huggingface_hub.cli login
```

Stable Fast 3D's published usage reports approximately 6 GB VRAM for one image. CPU execution may be substantially slower. Check the model's current license and usage terms before commercial deployment.

## Generate a vehicle GLB

Start the CCTV/video pipeline and let a vehicle collect at least three captured observations. The track folder and ID are visible in the project assets directory. Then run:

```bash
assets/cache/stable-fast-3d-venv/bin/python scripts/reconstruct_vehicle_asset.py --track-id 1
```

Replace `1` with the actual ByteTrack ID. The script selects the best quality-ranked RGBA observation and writes `track_XXXXXX.glb` beside the manifest.

## Important limitation

The generated GLB is not a measurement-accurate digital twin. SF3D creates plausible hidden geometry from one image. Metric dimensions, exact vehicle identity, unseen surfaces and physical accuracy require additional calibrated viewpoints or a multi-camera / moving-camera capture setup.
