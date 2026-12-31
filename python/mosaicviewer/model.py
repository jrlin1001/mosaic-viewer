"""Operations shared by file, browser, Python and MATLAB sessions."""
from copy import deepcopy
import math
import re

from .storage import require

PALETTE = '8285ff 16efc5 ff4285 ffd045 52dafa ffa52d ff5248 c668ff'.split()
AREAS = dict(box='Overlays', ellipse='MosaicEllipses', polygon='MosaicPolygons')


def number(x):
    require(type(x) in (int, float) and math.isfinite(x), 'Expected a finite number.')
    return x


def name(s):
    require(isinstance(s, str) and s.strip() and len(s) <= 512, 'Expected a nonempty name.')
    return s.strip()


def check_color(s):
    require(isinstance(s, str) and re.fullmatch('#?[a-fA-F0-9]{6}', s), 'Expected #RRGGBB.')
    return '#' + s.lstrip('#').lower()


def find(items, key):
    matches = [c for c in items if c['Name'] == key]
    require(len(matches) == 1, f'Unknown or ambiguous name: {key}')
    return matches[0]


def views(ex):
    return [w for s in ex.get('Stories', []) for w in s['Waypoints']]


def prepare(ex):
    if not views(ex):
        first = dict(Name='Overview', Group=ex.get('FirstGroup') or ex.get('DefaultGroup')
                     or ex['Groups'][0]['Name'], MosaicFit=not ex.get('FirstViewport'))
        first.update(ex.get('FirstViewport') or {})
        ex['Stories'] = [dict(Name=ex.get('Title', ''), Waypoints=[first])]
    i = ex.get('MosaicStart', 0)
    return i if type(i) is int and 0 <= i < len(views(ex)) else 0


def channels(ex):
    unique = {}
    for c in ex.get('Channels', []):
        unique.setdefault(c['Path'], c)
    for g in ex['Groups']:
        if g.get('Path') and (not ex.get('Channels') or not set(g.get('Channels', []))
                              <= {c['Name'] for c in unique.values()}):
            unique.setdefault(g['Path'], dict(Name=g['Name'], Path=g['Path'], Rendered=True))
    return list(unique.values())


def layers(ex, w):
    if w.get('MosaicLayers'):
        return w['MosaicLayers']
    g = find(ex['Groups'], w.get('Group') or ex['Groups'][0]['Name'])
    ids = g.get('Channels') or [g['Name']]
    result = []
    for i, c in enumerate(channels(ex)):
        j = ids.index(c['Name']) if c['Name'] in ids else -1
        def item(key, default):
            values = g.get(key) or []
            return values[j] if 0 <= j < len(values) else default
        result.append(dict(on=j >= 0 and item('MosaicChannelActive', True),
                           gain=item('MosaicGains', 100),
                           color=check_color(item('Colors', PALETTE[i % len(PALETTE)]))))
    return result


def frame(ex, units):
    h = ex['Images'][0]['Height']
    if units == 'source':
        r = ex.get('MosaicRegion') or {}
        return r.get('x', 0), r.get('y', 0), h * number(ex.get('MosaicDownsample', 1))
    if units == 'um':
        ppm = float(ex.get('PixelsPerMicron') or 0)
        require(math.isfinite(ppm) and ppm > 0, 'Missing pixel calibration.')
        return 0, 0, h / ppm
    require(units == 'px', 'Use px, source or um.')
    return 0, 0, h


def marks(w):
    for kind, field in AREAS.items():
        meta = w.get('MosaicRegionInfo', {}).get(kind, [])
        for i, shape in enumerate(w.get(field, [])):
            info = (meta[i] or {}) if i < len(meta) else {}
            if kind == 'box':
                x, y = shape['x'], shape['y']
                pts = [[x,y], [x+shape['width'], y+shape['height']]]
            elif kind == 'ellipse':
                pts = [[shape['x'], shape['y']], [shape['u'], shape['v']]]
            else:
                pts = shape
            yield kind, pts, info
    for m in w.get('MosaicPaths', []):
        yield m['type'], m['points'], m
    for a in w.get('Arrows', []):
        yield 'arrow', [a.get('MosaicTail', a['Point']), a['Point']], dict(
            layer=a.get('MosaicLayer'), author=a.get('MosaicAuthor'), name=a.get('Text'),
            category=a.get('MosaicCategory'))


def rois(ex, w, units='px', layer=None):
    x, y, k = frame(ex, units)
    def convert(pts):
        return [[x + a*k, y + b*k] for a,b in pts]
    result = []
    for kind, pts, meta in marks(w):
        group = meta.get('layer') or 'General'
        if layer is None or group == layer:
            result.append(dict(type=kind, points=convert(pts), units=units, layer=group,
                               name=meta.get('name') or '', author=meta.get('author') or '',
                               category=meta.get('category') or 'Unclassified',
                               holes=[convert(r) for r in meta.get('holes') or []]))
    return result


def add_mark(ex, w, kind, points, units='px', layer='General', category='Unclassified',
             name='', author='', color=None, holes=None):
    ox, oy, k = frame(ex, units)
    def convert(ring):
        return [[(number(a)-ox)/k, (number(b)-oy)/k] for a,b in ring]
    pts = convert(points)
    require(kind in (*AREAS, 'point', 'line', 'polyline', 'arrow'), 'Unknown ROI type.')
    minimum = {'polygon':3, 'point':1}.get(kind, 2)
    require(len(set(map(tuple, pts))) >= minimum and
            (kind in ('polygon','polyline') or len(pts) == minimum), 'Invalid ROI vertices.')
    require(not holes or kind == 'polygon', 'Only polygons can have holes.')
    require(all(isinstance(v, str) for v in (name, author, layer, category))
            and 0 < len(layer.strip()) <= 100 and len(author) <= 100
            and category.strip() and len(name) <= 512, 'Invalid annotation metadata.')
    meta = dict(layer=layer.strip(), category=category, author=author, name=name)
    palette = ex.setdefault('MosaicCategories', [])
    entry = next((v for v in palette if v['name'] == category), None)
    if color or (not entry and category not in ('Unclassified','Immune','Tumor','Stroma','Necrosis')):
        if not entry:
            entry = dict(name=category)
            palette.append(entry)
        entry['color'] = check_color(color or '#ffe261')
    if 'Overlay' in w and 'Overlays' not in w:
        old = w.pop('Overlay')
        w['Overlays'] = [] if old.get('x') == -100 else [old]
    order = w.setdefault('MosaicMarkOrder', [t for t,_,_ in marks(w)])
    order.append(kind)
    if kind in AREAS:
        shapes = w.setdefault(AREAS[kind], [])
        infos = w.setdefault('MosaicRegionInfo', {}).setdefault(kind, [])
        while len(infos) < len(shapes):
            infos.append({})
        shape = pts
        if kind == 'polygon':
            meta['holes'] = [convert(ring) for ring in holes or []]
            require(all(len(set(map(tuple, r))) >= 3 for r in meta['holes']), 'Invalid polygon hole.')
        else:
            (x,y),(u,v) = pts
            require(x != u and y != v, 'Empty area.')
            shape = (dict(x=min(x,u), y=min(y,v), width=abs(x-u), height=abs(y-v))
                     if kind == 'box' else dict(x=x, y=y, u=u, v=v))
        shapes.append(shape)
        infos.append(meta)
    elif kind == 'arrow':
        w.setdefault('Arrows', []).append(dict(Point=pts[1], MosaicTail=pts[0], Text=name,
                                               MosaicLayer=layer, MosaicAuthor=author))
    else:
        w.setdefault('MosaicPaths', []).append(dict(meta, type=kind, points=pts))




def command(ex, index, *, waypoint=None, group=None, channel=None, center=None, zoom=None,
            units='px', rotation=None, flip_h=None, flip_v=None, fit=None, create_group=None,
            roi=None, add_waypoint=None, comparison=None, lens=None):
    if waypoint is not None:
        require(type(waypoint) is int and 0 <= waypoint < len(views(ex)), 'Invalid waypoint index.')
        index = waypoint
    w = views(ex)[index]
    if add_waypoint is not None:
        w = deepcopy(w)
        w.pop('MosaicViewId', None)
        w.update(Name=name(add_waypoint['name']), Description=str(add_waypoint.get('description','')))
        ex['Stories'][-1]['Waypoints'].append(w)
        index = len(views(ex))-1
    if create_group is not None:
        label = name(create_group['name'])
        require(all(g['Name'] != label for g in ex['Groups']), 'Duplicate group.')
        markers = create_group['channels']
        require(isinstance(markers, dict) and markers, 'Supply a marker-to-color mapping.')
        for marker in markers:
            find(channels(ex), marker)
        ex['Groups'].append(dict(Name=label, Channels=list(markers),
                                 Colors=[check_color(v)[1:] for v in markers.values()]))
    if group is not None:
        w['Group'] = find(ex['Groups'], group)['Name']
        w.pop('MosaicLayers', None)
        for key in ('MosaicComparison','Lensing'):
            if (w.get(key) or {}).get('Group') == group:
                w.pop(key)
    if channel is not None:
        cs = channels(ex)
        c = find(cs, channel['name'])
        mix = w.setdefault('MosaicLayers', layers(ex,w))[cs.index(c)]
        if 'gain' in channel:
            require(0 <= number(channel['gain']) <= 200, 'Gain must be 0–200 percent.')
            mix['gain'] = channel['gain']
        if 'on' in channel:
            require(type(channel['on']) is bool, 'Visibility must be boolean.')
            mix['on'] = channel['on']
        if 'color' in channel:
            require(not c.get('Rendered'), 'Cannot recolor a rendered RGB image.')
            mix['color'] = check_color(channel['color'])
    for key, value, other in (('MosaicComparison',comparison,'Lensing'),('Lensing',lens,'MosaicComparison')):
        if value is False:
            w.pop(key, None)
        elif value is not None:
            require(value != w.get('Group'), 'Choose a different secondary group.')
            w[key] = dict(Group=find(ex['Groups'], value)['Name'])
            w.pop(other, None)
    if center is not None:
        x, y, k = frame(ex, units)
        a,b = center
        w.update(Pan=[(number(a)-x)/k,(number(b)-y)/k], MosaicFit=False)
        w['Zoom'] = w.get('Zoom') or 1
    if zoom is not None:
        require(number(zoom) > 0, 'Zoom must be positive.')
        im = ex['Images'][0]
        w.setdefault('Pan', [im['Width']/im['Height']/2, .5])
        w.update(Zoom=zoom, MosaicFit=False)
    if rotation is not None:
        w['MosaicRotation'] = number(rotation)
    for key, value in [('MosaicFlipH',flip_h), ('MosaicFlipV',flip_v), ('MosaicFit',fit)]:
        if value is not None:
            require(type(value) is bool, 'Expected boolean.')
            w[key] = value
    if roi is not None:
        add_mark(ex, w, **roi)
    ex['MosaicStart'] = index
    return index
