#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
DEMUCS_PYTHON="${DEMUCS_PYTHON:-python3.12}"
"$DEMUCS_PYTHON" -m venv .venv-demucs
.venv-demucs/bin/python -m pip install "torch<2.9" "torchaudio<2.9" demucs soundfile
# Local Demucs is used automatically when .venv-demucs exists. Set DEMUCS_LOCAL=0 to force Replicate.
