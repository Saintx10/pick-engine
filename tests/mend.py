"""Mender's repairs, put in place: python tests/mend.py <file with {"edits": [...]}>. Only the look and the workings of the pages, only small, and nothing that could
reach out of the phone. Anything else stops here, whoever asked for it."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAY = re.compile(r"^(\.\./app\.css|[a-z]+\.js)$")
NEVER = re.compile(r"fetch\s*\(|https?:|//[a-z]|\beval\b|Function\s*\(|import\s*\(|^\s*import\b|XMLHttp|WebSocket|sendBeacon|EventSource|postMessage|document\.cookie|cookieStore|indexedDB|atob|fromCharCode|password|stretch|\bapi\s*\(|Worker|<script|<iframe|srcdoc|\.src\s*=|\\x|\\u00", re.I | re.M)


def wrong(edits: list, root: Path = ROOT) -> str:
    if not 1 <= len(edits) <= 6:
        return "Between one and six changes"
    if sum(max(0, len(e["new"]) - len(e["old"])) for e in edits) > 1500 or sum(len(e["old"]) - len(e["new"]) for e in edits) > 1500:
        return "Too big for a repair"
    for e in edits:
        f = root / "public/js" / e["file"]
        if not MAY.match(e["file"]) or not f.is_file():
            return f"{e['file']} isn't a page of Nod"
        if f.read_text().count(e["old"]) != 1:
            return f"The old text isn't in {e['file']} once"
        was, now = (len(NEVER.findall(e[k])) for k in ("old", "new"))
        if now > was:
            return f"{e['file']}: that reaches further than a repair may"
    return ""


def put(edits: list, root: Path = ROOT) -> None:
    for e in edits:
        f = root / "public/js" / e["file"]
        f.write_text(f.read_text().replace(e["old"], e["new"], 1))


if __name__ == "__main__":
    edits = json.loads(Path(sys.argv[1]).read_text())["edits"]
    no = wrong(edits)
    if no:
        sys.exit(no)
    put(edits)
    print(len(edits), "changes in place")
