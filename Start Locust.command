#!/usr/bin/env bash
set -euo pipefail

# Pindah ke folder tempat script ini berada (root proyek)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Pilih Python dari .venv jika tersedia, jika tidak gunakan python3
if [ -x "$SCRIPT_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$SCRIPT_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
else
  echo "Error: Python 3 (.venv atau python3) tidak ditemukan."
  exit 1
fi

# Pastikan locustfile.py tersedia
if [ ! -f "$SCRIPT_DIR/locustfile.py" ]; then
  echo "Error: locustfile.py tidak ditemukan di $SCRIPT_DIR"
  exit 1
fi

# Jalankan Locust Web UI (mengambil default dari locust.conf; tidak memulai swarm otomatis)
exec "$PYTHON_BIN" -m locust -f "$SCRIPT_DIR/locustfile.py"