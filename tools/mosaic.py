"""Build offline Mosaic files. The published Minerva route uses only the standard library."""
import argparse
import base64
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from portable import portable_payload
from minerva import read_project, unpack_published

TILE = 512
HTML_LIMIT = 500_000_000
BLOCK_SIZE = 3 * 1024 * 1024
PALETTE = ['8285ff', '16efc5', 'ff4285', 'ffd045', '52dafa', 'ffa52d', 'ff5248', 'c668ff']


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def normalized(s):
    parts = str(s).replace(chr(92), '/').split('/')
    check(not any(p == '..' or re.search(r'[:?#%\x00]', p) for p in parts),
          'Use a published exhibit with local relative paths.')
    return '/'.join(p for p in parts if p not in ('', '.'))


def set_rotation(d, degrees):
    """Apply an absolute story angle while keeping Minerva arrows on the tissue."""
    check(math.isfinite(degrees), 'Invalid image rotation.')
    for story in d.get('Stories', []):
        for wp in story.get('Waypoints', []):
            previous = wp.pop('MosaicRotation', d.get('Rotation', 0))
            delta = degrees % 360 - float(previous) % 360
            for arrow in wp.get('Arrows', []):
                arrow['Angle'] = (float(arrow.get('Angle') or 0) + delta) % 360
    d['Rotation'] = degrees


def collect(d, folder):
    check(len(d.get('Images', [])) == 1 and d.get('Groups'),
          'Expected exhibit.json with one image and at least one group.')
    check(math.isfinite(float(d.get('Rotation', 0))), 'Invalid image rotation.')
    for story in d.get('Stories', []):
        for wp in story.get('Waypoints', []):
            value = wp.get('MosaicRotation', 0)
            check(type(value) in (int, float) and math.isfinite(value), 'Invalid waypoint rotation.')
    image = d['Images'][0]
    folder = folder.resolve()
    root = normalized(image.get('Path', ''))
    channels = list(d.get('Channels', []))
    known = {c['Name'] for c in channels}
    for g in d['Groups']:
        if not known or not set(g.get('Channels', [])) <= known:
            check(g.get('Path'), 'Group lacks a local path or required channel definitions.')
            channels.append(g)
    files = {}
    for sub in dict.fromkeys(normalized(c['Path']) for c in channels):
        directory = folder / root / sub
        check(directory.resolve().is_relative_to(folder) and directory.is_dir(),
              f'Missing or external tile directory: {sub}')
        count = 0
        for f in sorted(directory.iterdir()):
            match = re.fullmatch(r'(\d+)_(\d+)_(\d+)\.(jpg|jpeg|webp|png)', f.name, re.I)
            if not match or not f.is_file():
                continue
            check(f.resolve().is_relative_to(folder) and not f.is_symlink(), 'External tile link.')
            z, x, y = map(int, match.groups()[:3])
            if z > image.get('MaxLevel', 0):
                continue
            key = f.relative_to(folder).as_posix()
            check(key.rsplit('.', 1)[0] not in files, f'Duplicate tile: {key}')
            files[key.rsplit('.', 1)[0]] = (key, f)
            count += 1
        check(count, f'No supported tiles in {sub}')
    return files


def encode(data):
    return json.dumps(data, allow_nan=False, separators=(',', ':')).replace('<', r'\u003c')


def viewer_template():
    template = Path(__file__).with_name('viewer.html').read_text(encoding='utf-8')
    for marker, name in [('/*__CODECS__*/', 'codecs.js'), ('/*__IMPORTS__*/', 'imports.js'),
                         ('/*__CONTRAST__*/', 'contrast.js'), ('/*__CONTRAST_CSS__*/', 'contrast.css'),
                         ('/*__STUDIO_CSS__*/', 'studio.css'), ('/*__REMOTE__*/', 'remote.js'),
                         ('/*__STUDIO__*/', 'studio.js'), ('/*__VIDEO__*/', 'video.js'),
                         ('/*__LENS__*/', 'lens.js'), ('/*__ROI__*/', 'roi.js'),
                         ('/*__MEASURE__*/', 'measure.js'),
                         ('/*__MAP__*/', 'navigator.js'), ('/*__ANNOTATION__*/', 'annotation.js'),
                         ('/*__PROFILES__*/', 'profiles.js'), ('/*__SAVE__*/', 'save.js'), ('/*__FOCUS__*/', 'focus.js'), ('/*__COMPARE__*/', 'compare.js')]:
        code = Path(__file__).with_name(name).read_text(encoding='utf-8')
        check('</script' not in code.lower(), 'Unexpected closing script tag in ' + name)
        template = template.replace(marker, code)
    return template


def package(d, folder, output):
    template = viewer_template()
    files = collect(d, folder)
    ext = output.suffix.lower()
    d['MosaicExtensions'] = {k: f.suffix[1:] for k, (_, f) in files.items() if f.suffix != '.jpg'}
    total = sum(f.stat().st_size for _, f in files.values())
    print(f'{len(files):,} tiles, {total / 1e6:.1f} MB')
    if ext == '.html':
        check(total <= HTML_LIMIT, 'HTML supports up to 500 MB of source tiles. Choose ZIP for larger stories.')
        before, after = template.split('__PAYLOAD__')
        tiles = [(key, f.stat().st_size) for key, f in files.values()]
        # Separate inert blocks keep both packaging and browser decoding bounded.
        with output.open('x', encoding='utf-8') as out:
            out.write(before + portable_payload(d, tiles, BLOCK_SIZE).decode())
            for _, f in files.values():
                fmt = f.suffix.lower()[1:].replace('jpg', 'jpeg')
                with f.open('rb') as source:
                    while block := source.read(BLOCK_SIZE):
                        out.write('</script><script type="application/octet-stream" class="mosaic-block">')
                        out.write('data:image/' + fmt + ';base64,' + base64.b64encode(block).decode('ascii'))
            out.write(after)
    else:
        html = template.replace('__PAYLOAD__', encode({'exhibit': d, 'linked': True}))
        with zipfile.ZipFile(output, 'x', allowZip64=True) as out:
            out.writestr('index.html', html, compress_type=zipfile.ZIP_DEFLATED)
            out.writestr('exhibit.json', json.dumps(d, indent=2), compress_type=zipfile.ZIP_DEFLATED)
            for key, f in files.values():
                out.write(f, key)


def metadata(tf, count):
    names = [f'Channel {i+1}' for i in range(count)]
    mpp = 0
    if tf.ome_metadata:
        root = ET.fromstring(tf.ome_metadata)
        pixels = root.find('./{*}Image/{*}Pixels')
        if pixels is not None:
            for i, c in enumerate(pixels.findall('{*}Channel')[:count]):
                names[i] = c.get('Name') or names[i]
            def spacing(axis):
                key = 'PhysicalSize' + axis
                factor = {'µm': 1, 'um': 1, 'nm': .001, 'mm': 1000}.get(pixels.get(key+'Unit', 'µm'), 0)
                return float(pixels.get(key, 0)) * factor
            x, y = spacing('X'), spacing('Y')
            if x > 0 and math.isclose(x, y, rel_tol=.001):
                mpp = x
    return names, mpp


def create_tiles(plane, folder, levels, limits, window=None):
    import numpy as np
    from PIL import Image
    folder.mkdir(parents=True)
    h, w = plane.shape
    stride = max(1, int(math.sqrt(w*h/1_000_000)))
    sample = plane[::stride, ::stride]
    lo, hi = window or np.percentile(sample, limits)
    if hi <= lo:
        hi = float(plane.max())
    if hi <= lo:
        lo, hi = float(plane.min()), float(plane.max())
    print(f'  window {lo:g} to {hi:g}', flush=True)
    for z in range(levels + 1):
        for y in range(0, h, TILE):
            for x in range(0, w, TILE):
                tx, ty = x//TILE, y//TILE
                if not z:
                    a = plane[y:y+TILE, x:x+TILE].astype('float32')
                    a = np.clip((a-float(lo))*(255/(float(hi-lo) or 1)), 0, 255)
                    tile = Image.fromarray(a.astype('uint8'))
                else:
                    block = Image.new('L', (min(2*TILE, prev_w-2*x), min(2*TILE, prev_h-2*y)))
                    for j in range(0, block.height, TILE):
                        for i in range(0, block.width, TILE):
                            name = f'{z-1}_{tx*2+i//TILE}_{ty*2+j//TILE}.jpg'
                            with Image.open(folder/name) as child:
                                block.paste(child, (i, j))
                    tile = block.resize((min(TILE, w-x), min(TILE, h-y)), Image.Resampling.LANCZOS)
                tile.save(folder/f'{z}_{tx}_{ty}.jpg', quality=92)
        prev_h, prev_w = h, w
        h, w = (h+1)//2, (w+1)//2
    return [float(lo), float(hi)]


def convert(args, folder):
    import tifffile
    with tifffile.TiffFile(args.input) as tf:
        series = tf.series[0]
        check(series.axes in ('CYX', 'YX') and series.dtype.kind == 'u' and series.dtype.itemsize <= 2,
              f'Expected unsigned 8/16-bit CYX or YX, got {series.axes} {series.dtype}.')
        h, w = series.shape[-2:]
        n = series.shape[0] if series.axes == 'CYX' else 1
        check(len(series.pages) == n, 'Expected one grayscale TIFF page per channel.')
        names, mpp = metadata(tf, n)
        select = [int(i)-1 for i in args.select.split(',')] if args.select else list(range(n))
        check(len(set(select)) == len(select) and all(0 <= i < n for i in select),
              f'Use unique channel numbers from 1 to {n}.')
        if args.names:
            labels = [s.strip() for s in args.names.split(',')]
            check(len(labels) == len(select) and all(labels), 'Provide one name per selected channel.')
        else:
            labels = [names[i] for i in select]
        check(getattr(args, 'story', None) or len(set(labels)) == len(labels), 'Duplicate names. Assign unique names with --names.')
        jobs = [(i, label, None) for i, label in zip(select, labels)]
        extra = {}
        if getattr(args, 'story', None):
            jobs, extra = read_project(args.story, n, 2**(8*series.dtype.itemsize)-1, args.input)
            if 'PixelsPerMicron' in extra:
                mpp = 1 / extra['PixelsPerMicron']
        x, y, rw, rh = getattr(args, 'region', None) or (0, 0, w, h)
        check(x >= 0 and y >= 0 and rw > 0 and rh > 0 and x+rw <= w and y+rh <= h,
              'Region must be inside the TIFF.')
        original = h, w
        h, w = rh, rw
        levels = max(0, math.ceil(math.log2(max(w, h)/TILE)))
        channels, groups = [], []
        for j, (i, label, fixed) in enumerate(jobs):
            print(f'Channel {i+1}: {label}', flush=True)
            page = series.pages[i]
            check(page is not None and page.shape == original and page.keyframe.photometric == 1,
                  'Expected a complete MINISBLACK grayscale page for each channel.')
            dest = f'c{j+1}' if extra else f'c{i+1}'
            plane = page.asarray(out='memmap', maxworkers=2)
            window = create_tiles(plane[y:y+h, x:x+w], folder/'images'/dest, levels, args.percentiles, fixed)
            del plane
            channels.append(dict(Name=label, Path=dest, Rendered=False, DisplayWindow=window, SourceChannel=i+1))
        for k in range(0, len(labels), 4):
            group = labels[k:k+4]
            groups.append(dict(Name=f'Panel {k//4+1}', Channels=group, Colors=PALETTE[:len(group)]))
        if args.mpp is not None:
            mpp = args.mpp
        result = dict(Title='Multiplex image', Images=[dict(Name='i0', Path='images',
                    Width=w, Height=h, MaxLevel=levels, TileSize=[TILE, TILE])], Channels=channels,
                    Groups=groups,
                    Header='Display tiles derived from an 8/16-bit image. Intensities are windowed per channel.')
        result.update(extra)
        result['PixelsPerMicron'] = 1/mpp if mpp else 0
        if args.title:
            result['Title'] = args.title
        result['MosaicRegion'] = dict(x=x, y=y, w=w, h=h)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='Published Minerva folder, ZIP, exhibit.json, or grayscale CYX OME-TIFF')
    parser.add_argument('output', type=Path, help='New .html or .zip file')
    parser.add_argument('--title')
    parser.add_argument('--flip-horizontal', action='store_true', help='Mirror all views horizontally after rotation')
    parser.add_argument('--flip-vertical', action='store_true', help='Mirror all views vertically after rotation')
    parser.add_argument('--rotation', type=float, metavar='DEGREES',
                        help='Set all views to this clockwise angle, overriding individual rotations')
    parser.add_argument('--story', type=Path, help='Minerva Author .story.json matching the input TIFF')
    parser.add_argument('--region', type=int, nargs=4, metavar=('X', 'Y', 'WIDTH', 'HEIGHT'),
                        help='Crop in full-resolution pixels before building the display pyramid')
    parser.add_argument('--select', help='TIFF channels, 1-based, comma separated')
    parser.add_argument('--names', help='Comma-separated TIFF channel names in selected order')
    parser.add_argument('--mpp', type=float, help='Override µm/pixel. Zero disables physical scale.')
    parser.add_argument('--percentiles', type=float, nargs=2, default=(1, 99.9), help='TIFF display window percentiles')
    parser.add_argument('--temp', type=Path, help='Parent for temporary tiles')
    args = parser.parse_args()
    try:
        check(args.output.suffix.lower() in ('.zip', '.html'), 'Output must be .zip or .html')
        check(not args.output.exists(), 'Output exists. Choose a new name.')
        check(args.mpp is None or (math.isfinite(args.mpp) and args.mpp >= 0), 'Invalid pixel size.')
        check(0 <= args.percentiles[0] < args.percentiles[1] <= 100, 'Invalid percentiles.')
        check(not args.story or not (args.select or args.names or args.region),
              'Minerva projects define their own channels and full-image coordinates.')
        with tempfile.TemporaryDirectory(dir=args.temp) as temp:
            root = Path(temp)
            if args.input.suffix.lower() in ('.tif', '.tiff') and args.input.is_file():
                d = convert(args, root)
            else:
                check(not any((args.select, args.names, args.story, args.region)), 'These options require a TIFF input.')
                f = args.input/'exhibit.json' if args.input.is_dir() else args.input
                if f.suffix.lower() == '.zip':
                    f = unpack_published(f, root)
                d = json.loads(f.read_text(encoding='utf-8-sig'))
                check('groups' not in d or 'Images' in d, 'Use the TIFF as input and add --story project.story.json.')
                root = f.parent
                if args.title:
                    d['Title'] = args.title
                if args.mpp is not None:
                    d['PixelsPerMicron'] = 1/args.mpp if args.mpp else 0
            if args.rotation is not None:
                set_rotation(d, args.rotation)
            for key, enabled in [('MosaicFlipH', args.flip_horizontal), ('MosaicFlipV', args.flip_vertical)]:
                if enabled:
                    d[key] = True
                    for story in d.get('Stories', []):
                        for wp in story.get('Waypoints', []):
                            wp.pop(key, None)
            package(d, root, args.output)
        print('Saved', args.output)
    except (OSError, ValueError, KeyError, ImportError, TypeError, zipfile.BadZipFile, ET.ParseError) as e:
        sys.exit(f'Could not package: {e}')


if __name__ == '__main__':
    main()
