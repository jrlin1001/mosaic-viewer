"""Build the small offline tutorial download from the repository root."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "Mosaic-XT344-API"
FILES = [
    "index.html", "NOTICE.txt", "examples/XT344.md", "tutorial/XT344.html",
    "tools/portable.py", "matlab/mosaicViewer.m", "python/mosaicviewer/bridge.js",
    "python/mosaicviewer/__init__.py", "python/mosaicviewer/live.py",
    "python/mosaicviewer/model.py", "python/mosaicviewer/storage.py",
    "tutorial/api/XT344_Viewer.ipynb", "tutorial/api/XT344_Viewer.mlx",
    "tutorial/api/START-HERE.txt",
]


def build():
    dest = ROOT / "dist" / (NAME + ".zip")
    dest.parent.mkdir(exist_ok=True)
    with ZipFile(dest, "w") as archive:
        for path in FILES:
            entry = ZipInfo(NAME + "/" + path.removeprefix("tutorial/api/"))
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, (ROOT / path).read_bytes(), compress_type=ZIP_DEFLATED)
    return dest


if __name__ == "__main__":
    print(build())
