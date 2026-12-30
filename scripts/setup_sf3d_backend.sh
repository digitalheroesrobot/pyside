#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="${ROOT}/assets/cache/stable-fast-3d"
VENV="${ROOT}/assets/cache/stable-fast-3d-venv"

if [[ -d "${BACKEND}/.git" ]]; then
  git -C "${BACKEND}" pull --ff-only
else
  mkdir -p "$(dirname "${BACKEND}")"
  git clone https://github.com/Stability-AI/stable-fast-3d.git "${BACKEND}"
fi

if [[ ! -x "${VENV}/bin/python" ]]; then
  python3 -m venv "${VENV}"
fi

"${VENV}/bin/python" -m pip install -U setuptools==69.5.1 wheel
"${VENV}/bin/python" -m pip install -r "${BACKEND}/requirements.txt"

echo
echo "Stable Fast 3D code and Python dependencies are installed in:"
echo "  ${VENV}"
echo
echo "Next, install a PyTorch build matching this computer's CUDA/CPU setup:"
echo "  ${VENV}/bin/python -m pip install torch torchvision"
echo "For CUDA-specific wheels, use the command from https://pytorch.org/get-started/locally/"
echo "If Hugging Face access is gated, authenticate in this environment:"
echo "  ${VENV}/bin/python -m pip install huggingface_hub"
echo "  ${VENV}/bin/python -m huggingface_hub.cli login"
echo
echo "Generate a vehicle GLB with:"
echo "  ${VENV}/bin/python scripts/reconstruct_vehicle_asset.py --track-id <TRACK_ID>"
