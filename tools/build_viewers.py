"""Refresh the bundled viewer shells while retaining their existing story data."""
import json
from pathlib import Path

from mosaic import viewer_template
from build_guide import build

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = '<script id="payload" type="application/json">'
END = '</script>\n<script>\n'


def refresh(path, template):
    old = path.read_text(encoding="utf-8")
    _, start, rest = old.partition(PAYLOAD)
    payload, end, _ = rest.partition(END)
    if not start or not end or "exhibit" not in json.loads(payload.split("</script>", 1)[0]):
        raise ValueError(f"Missing Mosaic payload in {path}")
    updated = template.replace("__PAYLOAD__", payload)
    if updated != old:
        path.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    shell = viewer_template()
    for file in ("index.html", "tutorial/XT344.html"):
        refresh(ROOT / file, shell)
    build()
