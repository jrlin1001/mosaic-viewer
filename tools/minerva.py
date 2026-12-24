"""Read local Minerva Author projects and published ZIPs without executing their HTML."""
import json
import math
from pathlib import PurePosixPath
import re
import shutil
from zipfile import ZipFile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_project(path, count, dtype_max, image=None):
    """Return display jobs (zero-based index, label, window) and portable metadata."""
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if image and data.get('in_file'):
        stored = str(data['in_file']).replace(chr(92), '/').split('/')[-1]
        if stored.casefold() != image.name.casefold():
            print('Warning: TIFF filename differs from the saved project. Verify that this is the correct slide.')
    sample = data.get('sample_info') or data.get('image') or {}
    rotation = float(sample.get('rotation', data.get('rotation')) or 0)
    require(math.isfinite(rotation), 'Invalid image rotation.')
    jobs, groups, labels, unique, titles = [], [], set(), {}, set()
    for g in data.get('groups', []):
        name = str(g['label']).strip()
        require(name and name not in titles and g.get('channels'),
                'Each group must have a unique name and at least one channel.')
        titles.add(name)
        group = dict(Name=name, Channels=[], Colors=[], Descriptions=[])
        renders = g.get('render') or g['channels']
        require(len(renders) == len(g['channels']), 'Inconsistent Minerva render list.')
        for c, render in zip(g['channels'], renders):
            index = int(str(render.get('id', c.get('id'))))
            require(0 <= index < count, f'Channel index {index} is missing from the TIFF.')
            low, high = float(render.get('min', 0)), float(render.get('max', 1))
            require(0 <= low < high <= 1, f'Invalid Minerva display range for channel {index}.')
            label = str(c.get('label') or f'Channel {index+1}')
            key = index, label, low, high
            if key not in unique:
                candidate, k = label, 2
                while candidate in labels:
                    candidate = f'{label} ({k})'
                    k += 1
                labels.add(candidate)
                unique[key] = candidate
                jobs.append((index, candidate, (low*dtype_max, high*dtype_max)))
            group['Channels'].append(unique[key])
            color = str(c.get('color') or 'ffffff').lstrip('#')
            require(re.fullmatch('[0-9a-fA-F]{6}', color), f'Invalid color for {label}.')
            group['Colors'].append(color)
            group['Descriptions'].append(str(c.get('info') or ''))
        groups.append(group)
    require(groups, 'Choose a Minerva Author .story.json with channel groups.')
    first = data.get('first_group') or data.get('default_group') or groups[0]['Name']
    waypoints = []
    for w in data.get('waypoints', []):
        group = w.get('group') or first
        require(group in titles, f'Unknown group {group}.')
        arrows = [dict(Point=a['position'], Text=a.get('text', ''), HideArrow=bool(a.get('hide')),
                       Angle=float(60 if a.get('angle') in ('', None) else a['angle']))
                  for a in w.get('arrows', [])]
        boxes = [dict(x=x, y=y, width=width, height=height) for x, y, width, height in w.get('overlays', [])]
        waypoints.append(dict(Name=w.get('name') or '', Description=w.get('text') or '', Group=group,
                              Pan=w.get('pan'), Zoom=w.get('zoom'), Arrows=arrows, Overlays=boxes))
    title = sample.get('name') or sample.get('description') or data.get('out_name') or 'Imported story'
    extra = dict(Title=title, Rotation=rotation, Header=sample.get('text') or data.get('header') or '', Groups=groups,
                 Stories=[dict(Name=title, Waypoints=waypoints)], FirstGroup=first)
    if data.get('first_viewport'):
        extra['FirstViewport'] = data['first_viewport']
    ppm = float(sample.get('pixels_per_micron') or 0)
    if math.isfinite(ppm) and ppm > 0:
        extra['PixelsPerMicron'] = ppm
    if data.get('masks') or any(any(k.startswith('Vis') for k in w) for w in data.get('waypoints', [])):
        print('Omitting masks and linked plots.')
    return jobs, extra


def unpack_published(archive, temp):
    """Copy only the manifest and raster tiles into a fresh scratch directory."""
    with ZipFile(archive) as z:
        entries = [item for item in z.infolist() if not item.filename.startswith('__MACOSX/')]
        manifests = [item for item in entries if PurePosixPath(item.filename).name.lower() == 'exhibit.json']
        require(len(manifests) == 1, 'Expected one published exhibit.json in the ZIP.')
        manifest = manifests[0]
        require(manifest.file_size <= 16_000_000, 'Exhibit JSON too large.')
        parent = PurePosixPath(manifest.filename).parent
        require(not parent.is_absolute() and '..' not in parent.parts, 'Invalid archive path.')
        target = temp/'exhibit.json'
        target.write_bytes(z.read(manifest))
        total = 0
        available = shutil.disk_usage(temp).free
        for item in entries:
            name = PurePosixPath(item.filename)
            if not re.fullmatch(r'\d+_\d+_\d+\.(jpe?g|png|webp)', name.name, re.I):
                continue
            require(not name.is_absolute() and '..' not in name.parts and
                    not any(c in item.filename for c in (':', chr(92), chr(0))), 'Invalid tile path.')
            if not name.is_relative_to(parent):
                continue
            total += item.file_size
            require(item.file_size <= 64_000_000 and total < available, 'Tile too large or insufficient temporary space.')
            dest = temp.joinpath(*name.relative_to(parent).parts)
            require(dest.resolve().is_relative_to(temp.resolve()), 'Invalid tile path.')
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as src, dest.open('xb') as dst:
                shutil.copyfileobj(src, dst)
        return target
