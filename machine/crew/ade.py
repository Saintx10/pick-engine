"""Ade: the butler. Before anything leaves for the public repository he searches it for secrets and redacts them.

    python -m machine.crew.ade gate     (exit 1 if he had to redact something)
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

from . import ROOT

SHAPES = [re.compile(r"\b(ghp|gho|ghs|ghu|github_pat)_[A-Za-z0-9_]{20,}"), re.compile(r"\bsk-[A-Za-z0-9_-]{32,}"),
          re.compile(r"\bAKIA[0-9A-Z]{16}\b"), re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")]
TEXT = {".json", ".jsonl", ".js", ".html", ".csv", ".txt", ".md", ".py", ".yml", ".webmanifest", ".svg"}


def secrets() -> list[str]:
    return [v for k, v in os.environ.items() if re.search(r"(KEY|TOKEN|SECRET|PASSWORD)$", k) and v and len(v) >= 12]


def scan(text: str, values: list[str]) -> list[str]:
    return [v for v in values if v in text] + [m.group(0) for rx in SHAPES for m in rx.finditer(text)]


def gate(files: list[str] | None = None) -> list[str]:
    """Redacts every secret found in the staged files; returns the files he had to clean."""
    if files is None:
        out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"], cwd=ROOT,
                             capture_output=True, text=True).stdout
        files = out.split()
    values, cleaned = secrets(), []
    for rel in files:
        p = ROOT / rel
        if p.suffix not in TEXT or not p.is_file() or p.stat().st_size > 20_000_000:
            continue
        text = p.read_text(errors="ignore")
        hits = scan(text, values)
        if hits:
            for h in hits:
                text = text.replace(h, "[REDACTED]")
            p.write_text(text)
            subprocess.run(["git", "add", rel], cwd=ROOT)
            cleaned.append(rel)
    return cleaned


if __name__ == "__main__" and sys.argv[1:] == ["gate"]:
    found = gate()
    for f in found:
        print("ADE: redacted a secret in", f)
    sys.exit(1 if found else 0)
