#!/usr/bin/env python3
"""
Build an offline Python wheelhouse bundle on a connected machine.

Usage:
    python scripts/build_offline_bundle.py
    python scripts/build_offline_bundle.py --include-dev --output offline_bundle

On an air-gapped machine, install from the copied bundle directory:
    pip install --no-index --find-links=offline_bundle -r requirements.txt
    pip install --no-index --find-links=offline_bundle -e . --no-build-isolation
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Download wheels for offline Akasic-Hybrid installation")
    parser.add_argument("--output", default="offline_bundle", help="Target directory for downloaded wheels")
    parser.add_argument("--include-dev", action="store_true", help="Also download dev/test dependencies (pytest, hypothesis, ruff)")
    args = parser.parse_args()

    out_dir = (ROOT_DIR / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    req_file = ROOT_DIR / "requirements.txt"
    cmd = [sys.executable, "-m", "pip", "download", "-d", str(out_dir), "-r", str(req_file)]
    if args.include_dev:
        cmd.extend(["pytest>=8.0.0", "pytest-cov>=4.1.0", "hypothesis>=6.98.0", "ruff>=0.3.0"])

    print(f"[RUN] {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=str(ROOT_DIR))
    if res.returncode != 0:
        return res.returncode

    print(f"\n[OK] Offline wheelhouse created at: {out_dir}")
    print("To install on an air-gapped machine:")
    print(f"  pip install --no-index --find-links={args.output} -r requirements.txt")
    print(f"  pip install --no-index --find-links={args.output} -e . --no-build-isolation")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
