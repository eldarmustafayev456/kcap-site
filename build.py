"""Build the approved KCAP static source. Python 3.12; no dependencies."""
from pathlib import Path
import os
import shutil

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "website"
OUTPUT = ROOT / "dist"

if os.environ.get("BASE_PATH", "").strip("/"):
    raise SystemExit("This release requires root hosting (BASE_PATH must be empty).")
if not (SOURCE / "en/index.html").is_file():
    raise SystemExit("Missing website source.")
if OUTPUT.is_symlink():
    raise SystemExit("Refusing to replace a symlinked dist directory.")
if OUTPUT.exists():
    shutil.rmtree(OUTPUT)
shutil.copytree(SOURCE, OUTPUT)
print(f"Built {len(list(OUTPUT.rglob('*.*')))} static files in {OUTPUT}")
print("Canonical domain: https://www.koreacentralasia.com")
