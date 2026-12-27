"""Assemble a Windows x64 folder from the repository and a pinned CPython ZIP."""
import json
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = 'ad4961a479dedbeb7c7d113253f8db1b1935586b73c27488712beec4f2c894e6'
FILES = (
    'Start Mosaic Library.cmd', 'index.html', 'exhibit.json', 'NOTICE.txt',
    'tools/portable.py', 'tools/mosaic.py', 'tools/minerva.py', 'tutorial/XT344.html', 'examples/XT344.md',
    'library/rendering.py', 'library/batch.py', 'library/partial.py', 'library/profiles.py', 'library/render.js',
    'library/live.py', 'library/live.js', 'library/reset.py', 'library/sharing.py', 'library/sharing.js',
    'library/catalog.py', 'library/folder_import.py', 'library/organize.py', 'library/server.py', 'library/picker.py', 'library/bridge.js',
    'docs/Collaboration.md', 'docs/Partial-Save.md', 'docs/Import.md', 'library/storage.py', 'library/online.js', 'library/engine.js', 'library/ome.js',
    'library/index.html', 'library/app.js', 'library/style.css', 'tools/contrast.css', 'library/crc.jpg',
    'library/kidney.jpg', 'library/README.md',
)


def build(runtime, dest, collaborator=False):
    if sha256(runtime.read_bytes()).hexdigest() != RUNTIME:
        raise ValueError('Expected the official CPython 3.14.3 Windows x64 embeddable ZIP.')
    prefix = 'Mosaic Library/'
    with ZipFile(runtime) as source, ZipFile(dest, 'x', ZIP_DEFLATED) as out:
        def write(name, content):
            # Normalize checkout line endings and metadata across build hosts.
            if name.endswith(('.txt', '.js', '.md', '.css', '.json', '.html', '.py')):
                content = content.replace(b'\r\n', b'\n')
            entry = ZipInfo(prefix + name)
            entry.create_system = 0
            out.writestr(entry, content, compress_type=ZIP_DEFLATED)

        for f in FILES:
            if f.endswith('.cmd'):
                launcher = (ROOT/f).read_text()
                if collaborator:
                    launcher = launcher.replace('%*','--collaborator')
                write(f, launcher.replace('\n', '\r\n').encode('utf8'))
            else:
                write(f, (ROOT / f).read_bytes())
        guide = 'COLLABORATOR.txt' if collaborator else 'START.txt'
        write('START HERE.txt', (ROOT / 'library' / guide).read_bytes())
        # Include only the published sample's tile paths, never scan local image folders.
        data = json.loads((ROOT/'exhibit.json').read_text(encoding='utf8'))
        image = data['Images'][0]
        tw, th = image['TileSize']
        for channel in data['Channels']:
            for z in range(image['MaxLevel'] + 1):
                for y in range((image['Height'] + (th << z) - 1) // (th << z)):
                    for x in range((image['Width'] + (tw << z) - 1) // (tw << z)):
                        tile = f"images/{channel['Path']}/{z}_{x}_{y}.jpg"
                        write(tile, (ROOT / tile).read_bytes())
        for name in source.namelist():
            content = source.read(name)
            if name == 'python314._pth':
                content += b'\r\n../library\r\n'
            write('runtime/'+name, content)


if __name__ == '__main__':
    if len(sys.argv) != 3 and not (len(sys.argv)==4 and sys.argv[3]=='--collaborator'):
        raise SystemExit('Usage: python library/bundle.py <embedded-python.zip> <new-output.zip> [--collaborator]')
    build(Path(sys.argv[1]), Path(sys.argv[2]), len(sys.argv)==4)
