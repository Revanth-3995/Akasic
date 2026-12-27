"""
Extract exact planner v1/v2, bridge.py, and Phase 5 Track B implementation details
with exact file paths, function names, and line numbers.
"""
import inspect
import json
from pathlib import Path

OUT = Path("AKASIC_PHASE_6/evidence/planner_internals_audit.json")


def loc(obj):
    try:
        lines, start = inspect.getsourcelines(obj)
        src_file = inspect.getsourcefile(obj)
        rel = str(Path(src_file).resolve().relative_to(Path(".").resolve()))
        return {"file": rel.replace("\\", "/"), "start_line": start, "end_line": start + len(lines) - 1}
    except Exception as e:
        return {"error": repr(e)}


def main():
    info = {}
    import akasic.api.planner_bridge.bridge as bridge_mod
    info["bridge_module"] = "akasic/api/planner_bridge/bridge.py"
    for name in dir(bridge_mod):
        obj = getattr(bridge_mod, name)
        if inspect.isclass(obj) or inspect.isfunction(obj):
            if getattr(obj, "__module__", "") == bridge_mod.__name__:
                info.setdefault("bridge_symbols", {})[name] = loc(obj)

    # Find planner files
    planner_files = sorted(str(p).replace("\\", "/") for p in Path("akasic/planner").rglob("*.py"))
    info["planner_files"] = planner_files

    # Inspect key planner classes/functions
    import importlib
    planner_symbols = {}
    for pf in planner_files:
        mod_name = pf[:-3].replace("/", ".")
        try:
            mod = importlib.import_module(mod_name)
            syms = {}
            for name in dir(mod):
                obj = getattr(mod, name)
                if (inspect.isclass(obj) or inspect.isfunction(obj)) and getattr(obj, "__module__", "") == mod.__name__:
                    syms[name] = loc(obj)
            planner_symbols[pf] = syms
        except Exception as e:
            planner_symbols[pf] = {"import_error": repr(e)}
    info["planner_symbols"] = planner_symbols

    # Check Phase 5 Track B script
    tb_scripts = [str(p).replace("\\", "/") for p in Path("AKASIC_PHASE_5").rglob("*track_b*")]
    info["track_b_files"] = tb_scripts

    OUT.write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
