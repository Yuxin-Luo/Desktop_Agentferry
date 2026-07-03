#!/usr/bin/env bash
set -euo pipefail
# Minimal Linux packaging: install + tarball; PyInstaller in Phase 2.
python -m pip install --upgrade build
python -m build
echo "Built dist/ — install with: pip install dist/aemeath-0.1.0-*.whl"