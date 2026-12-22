"""HUD testi: hud/index.html betiğini Node'da sahte tarayıcıyla çalıştırır (ses, mikrofon, ağ yok).

    uv run python tests/test_hud.py
"""
import pathlib
import shutil
import subprocess
import sys

node = shutil.which("node")
if not node:
    print("ATLANDI: node yok")
    sys.exit(0)
js = pathlib.Path(__file__).with_name("hud_test.js")
sys.exit(subprocess.run([node, str(js)], timeout=60).returncode)
