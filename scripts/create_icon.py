"""Render the native flight-path mark into the Mac bundle icon."""
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
from ui_components import logo_icon

qt = QApplication([])
folder = Path(__file__).resolve().parent.parent / 'assets'
iconset = folder / 'LeadPilot.iconset'
iconset.mkdir(parents=True, exist_ok=True)
for size in (16, 32, 128, 256, 512):
    for scale in (1, 2):
        suffix = '@2x' if scale == 2 else ''
        logo_icon(size * scale).pixmap(size * scale).save(str(iconset / f'icon_{size}x{size}{suffix}.png'))
subprocess.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(folder / 'LeadPilot.icns')], check=True)
