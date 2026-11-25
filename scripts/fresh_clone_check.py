"""
Step 5 (demo-5) Fresh Clone & Offline Verification Script.
Clones HEAD to a temporary directory (without copying data/), creates an offline-safe
venv inheriting installed Python site-packages, runs init_pristine_demo + preflight +
hybrid query + crash + reset, and writes docs/evidence/fresh_clone_demo.log.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    log_path = root / "docs" / "evidence" / "fresh_clone_demo.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [
        "# Akasic-Hybrid Fresh Clone & Offline Verification Log",
        f"# Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        clone_dir = tmp / "akasic_fresh"
        venv_dir = tmp / "fresh_venv"

        # 1. Clean git clone from local HEAD
        r_clone = subprocess.run(
            ["git", "clone", "--depth", "1", str(root), str(clone_dir)],
            capture_output=True,
            text=True,
            check=True,
        )
        lines.append(f"[STEP 1] git clone -> {clone_dir} (exit {r_clone.returncode})")

        # 2. Offline check inside web/
        web_dir = clone_dir / "web"
        net_hits = []
        for f in web_dir.rglob("*"):
            if f.is_file():
                txt = f.read_text(encoding="utf-8", errors="ignore")
                for needle in ("http://", "https://", "fonts.googleapis", "cdn."):
                    if needle in txt.lower():
                        net_hits.append(f"{f.name}: {needle}")
        assert not net_hits, f"External URLs found in web/: {net_hits}"
        lines.append("[STEP 2] Offline audit on fresh clone web/: 0 external HTTP(S)/CDN references")

        # 3. Create isolated venv pointing at clone_dir FIRST (offline-safe, guaranteed importing from clone_dir)
        subprocess.run(
            [sys.executable, "-m", "venv", "--without-pip", str(venv_dir)],
            check=True,
            capture_output=True,
        )
        base_sp = root / ".venv" / "Lib" / "site-packages"
        new_sp = venv_dir / "Lib" / "site-packages"
        new_sp.mkdir(parents=True, exist_ok=True)
        pth_lines = [str(clone_dir)]
        if base_sp.exists():
            pth_lines.append(str(base_sp))
        (new_sp / "00_fresh_clone.pth").write_text("\n".join(pth_lines) + "\n", encoding="utf-8")
        py_venv = venv_dir / "Scripts" / "python.exe"
        lines.append(f"[STEP 3] Fresh offline venv created cleanly ({py_venv})")

        # 4. Initialize pristine snapshot from zero data & exercise preflight, run, crash, reset inside fresh clone!
        t0 = time.perf_counter()
        subprocess.run(
            [str(py_venv), "scripts/init_pristine_demo.py"],
            cwd=str(clone_dir),
            check=True,
            capture_output=True,
            text=True,
        )
        lines.append(f"[STEP 4] init_pristine_demo.py completed in {time.perf_counter() - t0:.2f}s")

        verify_py = (
            "import json\n"
            "from pathlib import Path\n"
            "import akasic\n"
            f"assert Path(akasic.__file__).resolve().is_relative_to(Path(r'{clone_dir}').resolve()), akasic.__file__\n"
            "import akasic.api.server.app as srv\n"
            "try:\n"
            "    pf = srv.demo_preflight()\n"
            "    hyb = srv.demo_run(srv.DemoRunRequest(command_id='hybrid_predictive_safety', reps=2, rtt_ms=1.5))\n"
            "    cr = srv.demo_crash()\n"
            "    rs = srv.demo_reset()\n"
            "    assert pf['ready'] is True\n"
            "    assert hyb['result_match']['matched'] is True\n"
            "    assert cr['entry']['akasic']['orphans_found'] == 0\n"
            "    assert cr['entry']['conventional']['orphans_found'] == 1\n"
            "    assert rs['within_10s'] is True\n"
            "    print(json.dumps({'import_from_clone': True, 'preflight': True, 'hybrid_ms': hyb['akasic']['median_ms'], 'conv_ms': hyb['conventional']['median_ms'], 'reset_ms': rs['elapsed_ms']}))\n"
            "finally:\n"
            "    if srv._conv_stack: srv._conv_stack.stop()\n"
            "    if srv._conn: srv._conn.close()\n"
        )
        r_run = subprocess.run(
            [str(py_venv), "-c", verify_py],
            cwd=str(clone_dir),
            capture_output=True,
            text=True,
            check=True,
        )
        lines.append(f"[STEP 5] Fresh clone runtime check output: {r_run.stdout.strip()}")
        lines.append("\n[PASS] Fresh clone verification PASSED cleanly from zero initial data/.")

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
