"""Fail if a tracked file looks like it contains private data. This repository is public:
it may hold only code, configuration and simulated research results. Patterns are generic
on purpose (no personal strings are stored here)."""
import re
import subprocess
import sys

PATTERNS = {
    "email address": re.compile(r"[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com|anthropic\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "Google Docs/Drive link": re.compile(r"(docs|drive)\.google\.com/"),
    "Google file id": re.compile(r"(?<![A-Za-z0-9_-])1[A-Za-z0-9_-]{32,43}(?![A-Za-z0-9_-])"),
    "phone number": re.compile(r"\b\d{3}[-.]\d{3}[-.]\d{4}\b"),
    "account-like number": re.compile(r"\b(account|acct)[^\n]{0,20}\b\d{6,}\b", re.I),
    "secret": re.compile(r"(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}", re.I),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
SKIP = (".parquet", ".png", ".zip")

files = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.split()
hits = []
for f in files:
    if f.endswith(SKIP) or f == "scripts/privacy_check.py":
        continue
    try:
        text = open(f, encoding="utf-8").read()
    except (UnicodeDecodeError, FileNotFoundError):
        continue
    for name, pat in PATTERNS.items():
        for m in pat.finditer(text):
            hits.append(f"{f}: {name}: {m.group(0)[:12]}...")
if hits:
    print("PRIVACY CHECK FAILED\n" + "\n".join(hits))
    sys.exit(1)
print(f"privacy check passed ({len(files)} files)")
