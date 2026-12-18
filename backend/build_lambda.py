"""Package the backend for AWS Lambda without Docker.

Downloads the Linux builds of OR-Tools and its dependencies, removes test
folders (232 MB -> about 156 MB, under Lambda's 250 MB limit) and copies the
code from src/. Output: backend/.build, which template.yaml deploys.

    python build_lambda.py
"""

import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / ".build"

shutil.rmtree(OUT, ignore_errors=True)
subprocess.run([
    sys.executable, "-m", "pip", "install", "--quiet", "--target", str(OUT),
    "--platform", "manylinux_2_28_x86_64", "--platform", "manylinux_2_27_x86_64",
    "--platform", "manylinux2014_x86_64", "--python-version", "3.13",
    "--only-binary=:all:", "-r", str(HERE / "src" / "requirements.txt"),
], check=True)

for d in list(OUT.rglob("*")):
    if d.is_dir() and d.name in ("tests", "__pycache__") and d.exists():
        shutil.rmtree(d, ignore_errors=True)

for f in (HERE / "src").glob("*.py"):
    shutil.copy(f, OUT / f.name)

size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1e6
print(f"Built {OUT} ({size:.0f} MB, limit 250 MB)")
