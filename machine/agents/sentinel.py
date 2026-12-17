"""Sentinel: security and privacy.

Runs as the last step before the night run commits (the repository is public, so a commit is a publication):
  1  SECRETS   every secret value in the environment (names ending KEY / TOKEN / SECRET) and well-known token
               shapes are searched for in every file about to be committed; a hit is redacted in place
  2  PRIVACY   e-mail addresses and phone numbers in the public app files are flagged
  3  INTERNALS the user-facing files must not carry the brain's internals; extra fields are flagged
"""
from __future__ import annotations

import json
import os
import re
import subprocess

from . import ROOT, finding, status

TOKEN_SHAPES = [
    ("github token", re.compile(r"\b(ghp|gho|ghs|ghu|github_pat)_[A-Za-z0-9_]{20,}")),
    ("anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("openai-style key", re.compile(r"\bsk-[A-Za-z0-9]{32,}")),
    ("aws key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("cloudflare token", re.compile(r"\b[A-Za-z0-9_-]{40}\b(?=.*cloudflare)", re.I)),
]
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"(?<![\d.])\+?234[\s-]?\d{3}[\s-]?\d{3}[\s-]?\d{4}(?!\d)|(?<![\d.])0[789][01]\d{8}(?!\d)")
ALLOWED_EMAILS = {"the-machine@users.noreply.github.com"}
PUBLIC_FIELDS = {"fixture_id", "kickoff", "competition", "home", "away", "home_logo", "away_logo", "final_score", "id",
                 "market", "selection", "odds", "label", "result", "withdrawn", "story", "live", "predicted", "lam",
                 "out", "more", "p", "reads"}
TEXT = {".json", ".jsonl", ".js", ".html", ".csv", ".txt", ".md", ".py", ".yml", ".webmanifest", ".svg"}


def secret_values() -> dict[str, str]:
    return {k: v for k, v in os.environ.items()
            if re.search(r"(KEY|TOKEN|SECRET|PASSWORD)$", k) and v and len(v) >= 12 and k not in {"GITHUB_TOKEN_TYPE"}}


def staged() -> list[str]:
    try:
        out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"], cwd=ROOT,
                             capture_output=True, text=True, timeout=60).stdout
        return [x for x in out.splitlines() if x]
    except Exception:
        return []


def scan_text(text: str, secrets: dict[str, str]) -> list[tuple[str, str]]:
    hits = [(name, v) for name, v in secrets.items() if v in text]
    hits += [(name, m.group(0)) for name, rx in TOKEN_SHAPES for m in rx.finditer(text)
             if name != "cloudflare token"]
    return hits


def gate(files: list[str] | None = None, redact: bool = True) -> list[dict]:
    """Search the files about to be committed for secrets; redact any found. Returns findings."""
    secrets, out = secret_values(), []
    for rel in files if files is not None else staged():
        p = ROOT / rel
        if p.suffix not in TEXT or not p.is_file() or p.stat().st_size > 20_000_000:
            continue
        try:
            text = p.read_text(errors="ignore")
        except Exception:
            continue
        hits = scan_text(text, secrets)
        if not hits:
            continue
        for name, val in hits:
            text = text.replace(val, "[REDACTED]")
        if redact:
            p.write_text(text)
            subprocess.run(["git", "add", rel], cwd=ROOT, capture_output=True)
        out.append(finding("fault", f"secret in {rel}", kinds=sorted({n for n, _ in hits}), redacted=redact))
    return out


def privacy() -> list[dict]:
    out = []
    for p in (ROOT / "app").glob("*"):
        if p.suffix not in TEXT or not p.is_file():
            continue
        text = p.read_text(errors="ignore")
        mails = {m for m in EMAIL.findall(text) if m not in ALLOWED_EMAILS and not m.endswith((".png", ".svg"))}
        phones = set(PHONE.findall(text))
        if mails or phones:
            out.append(finding("watch", f"personal data shape in app/{p.name}", emails=len(mails), phones=len(phones)))
    return out


def internals() -> list[dict]:
    p = ROOT / "app" / "latest.json"
    try:
        doc = json.loads(p.read_text())
    except Exception:
        return []
    extra = set()
    for r in (doc.get("fixtures") or []) + (doc.get("irrelevant") or []):
        extra |= set(r) - PUBLIC_FIELDS
    return [finding("watch", "internal fields in the public board", fields=sorted(extra))] if extra else []


def run(ctx: dict | None = None) -> dict:
    found = gate(files=_tracked_app(), redact=False) + privacy() + internals()
    return {"status": status(found), "findings": found,
            "secrets_in_env": sorted(secret_values()),
            "summary": "nothing exposed" if not found else f"{len(found)} issue(s)"}


def _tracked_app() -> list[str]:
    return [str(p.relative_to(ROOT)) for p in (ROOT / "app").rglob("*") if p.is_file()]
