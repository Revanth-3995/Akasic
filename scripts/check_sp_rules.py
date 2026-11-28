"""
Audit script checking web/ directory for compliance with:
- Zero student names / USN / institution identifiers
- Zero external URLs (100% offline runtime)
- Zero purple/indigo leftover tokens
"""
import os
import re

web_dir = 'web'
patterns = {
    'IDENTITY': [r'RVCE', r'1RV\d\d[A-Z\d]+', r'dept\s+of\s+cse', r'CD252IA', r'Department of Computer Science', r'Revanth', r'Vishnu'],
    'EXTERNAL_URLS': [r'https?://(?!localhost|127\.0\.0\.1|www\.w3\.org)[^\s\"\'\<\>]+'],
    'PURPLE_INDIGO': [r'#6366f1', r'#4f46e5', r'#4338ca', r'#7c3aed', r'#8b5cf6', r'#a855f7', r'#c084fc', r'\bindigo\b', r'\bpurple\b']
}

all_ok = True
for cat, pats in patterns.items():
    hits = 0
    for root, dirs, files in os.walk(web_dir):
        for f in files:
            if f.endswith(('.html', '.js', '.css')):
                path = os.path.join(root, f)
                with open(path, 'r', encoding='utf-8', errors='ignore') as fp:
                    content = fp.read()
                    for p in pats:
                        matches = re.findall(p, content, re.IGNORECASE)
                        if matches:
                            hits += len(matches)
                            print(f'[{cat}] Match {p} in {path}: {matches[:3]}')
    print(f'[{cat}] REMAINING_HITS={hits}')
    if hits > 0:
        all_ok = False

if all_ok:
    print("[PASS] All compliance grep checks passed: REMAINING_HITS=0 across all categories.")
else:
    print("[FAIL] Found forbidden pattern matches in web/.")
