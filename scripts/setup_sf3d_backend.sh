#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="${ROOT}/assets/cache/stable-fast-3d"

if [[ -d "${BACKEND}/.git" ]]; then
  git -C "${BACKEND}" pull --ff-only
else
  mkdir -p "$(dirname "${BACKEND}")"
  git clone https://github.com/Stability-AI/stable-fast-3d.git "${BACKEND}"
fi

python -m pip install -U setuptools==69.5.1 wheel
python -m pip install -r "${BACKEND}/requirements.txt"

echo
echo "Stable Fast 3D code and dependencies installed."
echo "If Hugging Face access is gated, authenticate with: huggingface-cli login"
echo "Then run from the AEROS project root:"
echo "  python scripts/reconstruct_vehicle_asset.py --track-id <TRACK_ID>"
