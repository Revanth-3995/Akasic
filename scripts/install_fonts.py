"""
One-time OFL font installer for Akasic-Hybrid Pixel-Specific Redesign.
Installs @fontsource/newsreader, @fontsource/inter, @fontsource/jetbrains-mono,
extracts required latin woff2 files to web/fonts/, and logs to docs/evidence/font_install.log.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB_FONTS = ROOT / "web" / "fonts"
WEB_FONTS.mkdir(parents=True, exist_ok=True)
LOG_FILE = ROOT / "docs" / "evidence" / "font_install.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def main():
    log_lines = [
        "# Akasic-Hybrid Font Installation Log",
        f"# Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        print(f"[FONTS] Installing packages into temp directory {tmp_path}...")
        log_lines.append(f"[STEP 1] Temp directory created: {tmp_path}")

        # npm install
        cmd = ["npm.cmd" if os.name == "nt" else "npm", "install", "--no-save", "--no-package-lock",
               "@fontsource/newsreader@^5.0.0", "@fontsource/inter@^5.0.0", "@fontsource/jetbrains-mono@^5.0.0"]
        res = subprocess.run(cmd, cwd=str(tmp_path), capture_output=True, text=True)
        if res.returncode != 0:
            print(f"[ERROR] npm install failed: {res.stderr}")
            log_lines.append(f"[FAIL] npm install: {res.stderr}")
            LOG_FILE.write_text("\n".join(log_lines), encoding="utf-8")
            sys.exit(1)

        log_lines.append("[STEP 2] npm install packages: @fontsource/newsreader, @fontsource/inter, @fontsource/jetbrains-mono")

        node_modules = tmp_path / "node_modules"

        # Search patterns for required woff2 files (latin subset)
        target_fonts = [
            # Newsreader
            ("newsreader", "files/newsreader-latin-400-normal.woff2", "newsreader-latin-400-normal.woff2"),
            ("newsreader", "files/newsreader-latin-500-normal.woff2", "newsreader-latin-500-normal.woff2"),
            ("newsreader", "files/newsreader-latin-400-italic.woff2", "newsreader-latin-400-italic.woff2"),
            # Inter
            ("inter", "files/inter-latin-400-normal.woff2", "inter-latin-400-normal.woff2"),
            ("inter", "files/inter-latin-500-normal.woff2", "inter-latin-500-normal.woff2"),
            ("inter", "files/inter-latin-600-normal.woff2", "inter-latin-600-normal.woff2"),
            # JetBrains Mono
            ("jetbrains-mono", "files/jetbrains-mono-latin-400-normal.woff2", "jetbrains-mono-latin-400-normal.woff2"),
            ("jetbrains-mono", "files/jetbrains-mono-latin-500-normal.woff2", "jetbrains-mono-latin-500-normal.woff2"),
            ("jetbrains-mono", "files/jetbrains-mono-latin-600-normal.woff2", "jetbrains-mono-latin-600-normal.woff2"),
        ]

        copied = []
        for pkg, rel_src, dst_name in target_fonts:
            src_file = node_modules / f"@fontsource/{pkg}" / rel_src
            if not src_file.exists():
                # Fallback: search for any matching file in pkg
                candidates = list((node_modules / f"@fontsource/{pkg}").rglob("*.woff2"))
                matched = [c for c in candidates if "latin" in c.name and (dst_name.split("-")[2] in c.name or dst_name.split("-")[1] in c.name)]
                if matched:
                    src_file = matched[0]

            if src_file.exists():
                dst_file = WEB_FONTS / dst_name
                shutil.copy2(src_file, dst_file)
                size_kb = dst_file.stat().st_size / 1024
                msg = f"[OK] Vendored {dst_name} ({size_kb:.1f} KB) from {src_file.name}"
                print(msg)
                log_lines.append(msg)
                copied.append(dst_name)
            else:
                msg = f"[WARN] Could not find {dst_name} in {pkg}"
                print(msg)
                log_lines.append(msg)

        log_lines.append(f"\n[SUMMARY] Successfully vendored {len(copied)} woff2 fonts to web/fonts/.")
        print(f"[FONTS] Vendored {len(copied)} fonts to {WEB_FONTS}")

    LOG_FILE.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    print(f"[FONTS] Log written to {LOG_FILE}")


if __name__ == "__main__":
    main()
