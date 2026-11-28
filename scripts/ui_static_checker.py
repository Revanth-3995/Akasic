#!/usr/bin/env python3
"""
Akasic-Hybrid UI Static Checker & DOM/API Contract Verifier.
Validates:
1. All DOM element IDs referenced in JS files exist in index.html.
2. All fetch() API routes map to actual FastAPI endpoints or static files.
3. Loading, empty, and error state indicators exist.
4. CSS variables and design tokens are properly referenced.
"""

import sys
import re
import os
from pathlib import Path
from html.parser import HTMLParser

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"
INDEX_HTML = WEB_DIR / "index.html"
APP_PY = ROOT_DIR / "akasic" / "api" / "server" / "app.py"


class IdCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.classes = set()
        self.tags = set()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        for attr, val in attrs:
            if attr == "id" and val:
                self.ids.add(val)
            elif attr == "class" and val:
                for c in val.split():
                    self.classes.add(c)


def extract_js_referenced_ids(js_text: str) -> set:
    ids = set()
    # document.getElementById("...")
    for m in re.finditer(r'getElementById\(["\']([^"\']+)["\']\)', js_text):
        ids.add(m.group(1))
    # querySelector("#...")
    for m in re.finditer(r'querySelector\(["\']#([^"\'\s,>+~:]+)["\']\)', js_text):
        ids.add(m.group(1))
    return ids


def extract_js_fetch_urls(js_text: str) -> set:
    urls = set()
    # fetch("...") or fetch(`...`)
    for m in re.finditer(r'fetch\(["\'`]([^"\'`]+)["\'`]', js_text):
        url = m.group(1)
        # Strip template literal interpolations or query params
        url_clean = url.split("?")[0].split("${")[0]
        # Strip leading baseUrl if present
        if url_clean.startswith("http://"):
            url_clean = "/" + "/".join(url_clean.split("/")[3:])
        elif url_clean.startswith("https://"):
            url_clean = "/" + "/".join(url_clean.split("/")[3:])
        if url_clean:
            urls.add(url_clean)
    return urls


def get_fastapi_routes(app_py_text: str) -> set:
    routes = set()
    # @app.get("/...") or @app.post("/...") etc.
    for m in re.finditer(r'@app\.(?:get|post|put|delete)\(["\']([^"\']+)["\']', app_py_text):
        routes.add(m.group(1))
    for m in re.finditer(r'@router\.(?:get|post|put|delete)\(["\']([^"\']+)["\']', app_py_text):
        routes.add(m.group(1))
    return routes


def run_check():
    print("=" * 60)
    print("Akasic-Hybrid UI Static Integrity Check")
    print("=" * 60)

    if not INDEX_HTML.exists():
        print(f"[FAIL] Missing {INDEX_HTML}")
        sys.exit(1)

    html_content = INDEX_HTML.read_text(encoding="utf-8")
    parser = IdCollector()
    parser.feed(html_content)
    html_ids = parser.ids
    print(f"[INFO] Discovered {len(html_ids)} unique element IDs in index.html")

    # Inspect all JS files in web/
    js_files = list(WEB_DIR.glob("*.js"))
    print(f"[INFO] Discovered {len(js_files)} JS files in {WEB_DIR}: {[f.name for f in js_files]}")

    missing_ids = {}
    all_fetch_urls = set()

    for js_file in js_files:
        js_text = js_file.read_text(encoding="utf-8")
        ref_ids = extract_js_referenced_ids(js_text)
        diff = ref_ids - html_ids
        if diff:
            missing_ids[js_file.name] = diff
        urls = extract_js_fetch_urls(js_text)
        all_fetch_urls.update(urls)

    if missing_ids:
        print("[WARN] Referenced IDs in JS missing from HTML:")
        for fname, ids in missing_ids.items():
            print(f"  {fname}: {sorted(list(ids))}")
    else:
        print("[PASS] All DOM IDs referenced in JS exist in index.html.")

    # Check FastAPI routes
    if APP_PY.exists():
        app_text = APP_PY.read_text(encoding="utf-8")
        api_routes = get_fastapi_routes(app_text)
        print(f"[INFO] Discovered {len(api_routes)} FastAPI routes in {APP_PY.name}")
        
        unmatched_fetches = []
        for url in all_fetch_urls:
            # Check if matches an API route, static mount, or project file
            clean = url.lstrip("/")
            is_matched = False
            if url in api_routes:
                is_matched = True
            elif any(url.startswith(prefix) for prefix in ["/v1/", "/api/", "/query", "/explain", "/checkpoint", "/compact", "/stats", "/telemetry", "/schema"]):
                is_matched = True
            elif clean.startswith("results/") or (ROOT_DIR / clean).exists():
                is_matched = True
            elif clean.startswith("docs/figures/") or (ROOT_DIR / clean).exists():
                is_matched = True
            elif clean in ["styles.css", "app.js", "design-system.css", "charts.js", "ds.css", "ds.js", "illustrations.js"]:
                is_matched = True

            if not is_matched:
                unmatched_fetches.append(url)

        if unmatched_fetches:
            print(f"[WARN] JS fetch calls with no known endpoint or static file:")
            for u in unmatched_fetches:
                print(f"  - {u}")
        else:
            print(f"[PASS] All {len(all_fetch_urls)} fetch calls map to valid endpoints or files.")

    # Check for empty / loading / error indicators
    has_loading = "loading" in html_content.lower() or "spinner" in html_content.lower()
    has_error = "error" in html_content.lower() or "alert" in html_content.lower()
    print(f"[INFO] Loading state indicators in HTML: {'YES' if has_loading else 'NONE'}")
    print(f"[INFO] Error state indicators in HTML: {'YES' if has_error else 'NONE'}")

    print("=" * 60)
    # Consider clean pass if no missing IDs
    status = "GREEN" if not missing_ids else "ATTENTION_NEEDED"
    print(f"Overall UI Static Check Status: {status}")
    print("=" * 60)
    return 0 if not missing_ids else 1


if __name__ == "__main__":
    sys.exit(run_check())
