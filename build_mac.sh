#!/bin/bash
# Run from any directory. Runtime reports and credentials are never bundled.
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${LEADPILOT_PYTHON:-.venv/bin/python}"
"$PYTHON" -c 'import platform,sys; assert sys.platform == "darwin" and platform.machine() == "arm64", "Build with native Apple Silicon Python"; assert (3,11) <= sys.version_info[:2] <= (3,12), "Use Python 3.11 or 3.12"'
"$PYTHON" -m unittest discover -s tests -v
QT_QPA_PLATFORM=offscreen "$PYTHON" scripts/create_icon.py
"$PYTHON" -m PyInstaller --noconfirm --clean --windowed --onedir \
  --target-architecture arm64 --name LeadPilot --icon assets/LeadPilot.icns \
  --osx-bundle-identifier com.sridharmalladi.leadpilot \
  --add-data "style.qss:." app.py
file dist/LeadPilot.app/Contents/MacOS/LeadPilot
codesign --verify --deep --strict dist/LeadPilot.app
