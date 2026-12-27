"""Transfer display settings by marker identity, never by plane index."""
from copy import deepcopy
import json
import re
import unicodedata

from folder_import import PAYLOAD, END, BLOCK, check_story

PALETTE = '8285ff 16efc5 ff4285 ffd045 52dafa ffa52d ff5248 c668ff'.split()
MAX_HEADER = 16_000_000


class Unmatched(ValueError):
    def __init__(self, missing, markers):
        super().__init__('No applicable groups. Map missing markers or choose a different group policy.')
        self.missing = missing
        self.markers = markers


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(data):
    # The result lives inside a script tag, even though it is inert JSON.
    raw = json.dumps(data, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c').encode()
    require(len(raw) + len(PAYLOAD) <= MAX_HEADER, 'Updated metadata exceeds the viewer limit.')
    return raw


def header(path, *, settings=False):
    """Only read metadata for a preview. Return offsets bracketing the JSON."""
    check_story(path, path.stat().st_size)
    with path.open('rb') as f:
        data = bytearray(f.read(512 * 1024))
        start = data.index(PAYLOAD) + len(PAYLOAD)
        while True:
            end = data.find(END, start)
            if end >= 0:
                break
            block = f.read(256 * 1024)
            require(block and len(data) <= MAX_HEADER + start, 'Incomplete story metadata.')
            data.extend(block)
    doc = json.loads(data[start:end])
    validator = validate_settings if settings else validate
    validator(doc['exhibit'])
    return start, end, doc


def verify_tiles(path, end, doc):
    """Check every block's framing, encoded length and padding without decoding pixels."""
    with path.open('rb') as f:
        f.seek(end)
        step = doc['blockSize']
        for _, size in doc['tiles']:
            for pos in range(0, size, step):
                require(f.read(len(END)+len(BLOCK)) == END+BLOCK, 'Missing or displaced tile block.')
                url = re.match(rb'data:image/(?:jpeg|png|webp);base64,', f.peek(32)[:32])
                if not url:
                    # peek() may return fewer bytes at a buffer boundary.
                    offset = f.tell()
                    url = re.match(rb'data:image/(?:jpeg|png|webp);base64,', f.read(32))
                    f.seek(offset)
                require(url, 'Invalid image block.')
                f.read(url.end())
                n = min(step, size-pos)
                length, pad = 4*((n+2)//3), (-n)%3
                remaining = length-pad
                while remaining:
                    chunk = f.read(min(remaining, 256*1024))
                    require(re.fullmatch(rb'[A-Za-z0-9+/]+', chunk), 'Invalid or incomplete tile.')
                    remaining -= len(chunk)
                require(f.read(pad) == b'='*pad, 'Invalid tile padding.')
        require(f.read(len(END)) == END, 'Truncated or oversized image block.')
        return f.tell()-len(END)


def points(ex):
    return [w for s in ex.get('Stories', []) for w in s['Waypoints']]


def opening(ex):
    views = points(ex)
    i = ex.get('MosaicStart', 0)
    if views:
        return views[i if type(i) is int and 0 <= i < len(views) else 0]
    return dict(Group=ex.get('FirstGroup') or ex.get('DefaultGroup') or ex['Groups'][0]['Name'],
                Lensing=ex.get('Lensing'))


def channels(ex):
    # Imported Minerva manifests may repeat the same plane for several groups.
    # Mirror the viewer's first-path order without changing the embedded Channels list.
    planes = {}
    for c in ex.get('Channels',[]):
        key = c['Path']
        old = planes.setdefault(key,c)
        require(old['Name']==c['Name'] and bool(old.get('Rendered'))==bool(c.get('Rendered')),
                'One plane has conflicting marker names or types.')
    return list(planes.values())


def validate_settings(ex):
    """An older story may have pre-rendered groups instead of individual planes."""
    groups = ex.get('Groups') or []
    if not any(group.get('Path') for group in groups):
        return validate(ex)
    markers = {c['Name'] for c in channels(ex)}
    names = {g['Name'] for g in groups}
    require(len(names)==len(groups) and all(g.get('Path') or
            (g.get('Channels') and set(g['Channels'])<=markers) for g in groups),
            'Missing or inconsistent rendered groups.')
    require(all(not w.get('Group') or w['Group'] in names for w in points(ex)), 'Unknown waypoint group.')


def validate(ex):
    cs, gs = channels(ex), ex.get('Groups')
    require(isinstance(cs, list) and cs and isinstance(gs, list) and gs,
            'Requires named channels and groups. Export a standalone Mosaic story first.')
    for rows in [cs, gs]:
        names = [r['Name'] for r in rows]
        require(all(isinstance(n, str) and n.strip() for n in names) and len(names)==len(set(names)),
                'Duplicate or invalid channel or group names.')
    markers = {c['Name'] for c in cs}
    for g in gs:
        members = g.get('Channels')
        require(not g.get('Path') and isinstance(members, list) and members and
                set(members) <= markers and len(members)==len(set(members)),
                'Legacy or inconsistent channel group. Export named channel groups first.')
        visibility(g)
    names = {g['Name'] for g in gs}
    for w in points(ex):
        require((w.get('Group') or gs[0]['Name']) in names, 'Unknown waypoint group.')
        for v in (w, w.get('MosaicComparison') or {}):
            if 'MosaicLayers' in v:
                require(len(v['MosaicLayers']) == len(cs), 'Invalid waypoint mix.')


def normalize(name):
    # Retain +/- and other meaningful marker qualifiers. Do not equate stains or clones.
    value = unicodedata.normalize('NFC', name).casefold().strip()
    return re.sub(r'(?<=\w)[\s._-]+(?=\w)', '', value)


def channel_map(src, dst, manual):
    markers = {c['Name']: bool(c.get('Rendered')) for c in channels(dst)}
    lookup = {}
    for name in markers:
        lookup.setdefault(normalize(name), []).append(name)
    result, issues = {}, {}
    for c in channels(src):
        name = c['Name']
        if name in manual:
            target = manual[name]
            require(target in markers, 'Mapping changed. Preview again.')
        elif name in markers:
            target = name
        else:
            candidates = lookup.get(normalize(name), [])
            if len(candidates) != 1:
                issues[name] = 'ambiguous' if candidates else 'missing'
                continue
            target = candidates[0]
        if markers[target] != bool(c.get('Rendered')):
            issues[name] = 'different image type'
        else:
            result[name] = target
    for name, target in list(result.items()):
        if sum(t==target for t in result.values()) > 1:
            raise ValueError('Multiple source markers match '+target+'. Check the channel names.')
    return result, issues, list(markers)


def color(value, i):
    raw = str(value).lstrip('#')
    return raw if re.fullmatch('[0-9A-Fa-f]{6}',raw) else PALETTE[i%len(PALETTE)]


def gain(value):
    require(type(value) in (int, float) and 0 <= value <= 200, 'Invalid channel brightness.')
    return value


def visibility(group):
    members = group['Channels']
    flags = group.get('MosaicChannelActive', [True] * len(members))
    require(isinstance(flags, list) and len(flags) == len(members) and
            all(isinstance(on, bool) for on in flags), 'Invalid channel visibility settings.')
    return dict(zip(members, flags))


def styles(group, order):
    colors, gains = group.get('Colors', []), group.get('MosaicGains', [])
    return {n:(color(colors[j] if j<len(colors) else '', order[n]),
               gain(gains[j]) if j<len(gains) else 100) for j,n in enumerate(group['Channels'])}


def mix_group(ex, view):
    """Represent the visible channels of a saved or live mix as a group."""
    group = next(g for g in ex['Groups'] if g['Name']==view['Group'])
    mix = view.get('MosaicLayers')
    if not mix:
        return group
    require(len(mix)==len(channels(ex)), 'Invalid source mix.')
    by_name = {c['Name']:l for c,l in zip(channels(ex),mix)}
    ordered = dict.fromkeys(group['Channels']+list(by_name))
    active = [n for n in ordered if by_name[n]['on']]
    require(active, 'All channels are off in the source mix.')
    return dict(Name=group['Name'], Channels=active,
                Colors=[color(by_name[n]['color'],i) for i,n in enumerate(active)],
                MosaicGains=[gain(by_name[n]['gain']) for n in active])


def transform(src, dst, options, manual):
    """Only modify destination group definitions and explicitly selected rendering fields."""
    mode = options.get('policy','merge')
    require(mode in ('merge','append','replace'), 'Unknown group policy.')
    mapping, issues, markers = channel_map(src, dst, manual)
    source_order = {c['Name']:i for i,c in enumerate(channels(src))}
    target_order = {n:i for i,n in enumerate(markers)}
    planes = {c['Name']:c for c in channels(dst)}
    original = {g['Name']:g for g in dst['Groups']}
    fallback = {}
    for group in original.values():
        for n,style in styles(group,target_order).items():
            fallback.setdefault(n,style)
    view = opening(src)
    selected = options.get('only')
    incoming = [g for g in src['Groups'] if not selected or g['Name']==selected]
    require(incoming, 'Choose an existing source group.')
    secondary = view.get('MosaicComparison') or view.get('Lensing') or {}
    if options.get('view') and selected and secondary.get('Group')!=selected:
        incoming.extend(g for g in src['Groups'] if g['Name']==secondary.get('Group'))
    if options.get('mix'):
        for v in [view, view.get('MosaicComparison') or {}]:
            if v.get('Group') and v.get('MosaicLayers'):
                incoming = [mix_group(src,v) if v['Group']==g['Name'] else g for g in incoming]
    updated, skipped, used, transferred = {}, [], set(), {}
    for g in incoming:
        name = g['Name']
        old = original.get(name)
        if mode=='append' and old:
            continue
        if not options.get('membership', True) and not old:
            skipped.append(name)
            continue
        incoming_styles = styles(g,source_order)
        used.update(incoming_styles)
        matched = {mapping[n]:v for n,v in incoming_styles.items() if n in mapping}
        if not matched:
            skipped.append(name)
            continue
        members = list(matched) if options.get('membership',True) else old['Channels']
        existing = styles(old,target_order) if old else {}
        if not set(members).intersection(matched):
            skipped.append(name)
            continue
        new = dict(old or {}, Name=name, Channels=members, Colors=[], MosaicGains=[])
        for n in members:
            prior = existing.get(n, fallback.get(n, (color('',target_order[n]),100)))
            c,b = matched.get(n,prior)
            new['Colors'].append(c if options.get('colors', True) else prior[0])
            new['MosaicGains'].append(b if options.get('gains',True) else prior[1])
        if options.get('membership', True):
            # Transfer saved visibility by marker, including all-off groups.
            if 'MosaicChannelActive' in g or 'MosaicChannelActive' in new:
                flags = {mapping[n]:on for n,on in visibility(g).items() if n in mapping}
                new['MosaicChannelActive'] = [flags[n] for n in members]
            # The target JPEG planes already encode their own OMERO windows.
            for field, attr in [('DisplayWindows','DisplayWindow'), ('OMEROChannelNumbers','OMEROChannelNumber')]:
                if all(attr in planes[n] for n in members):
                    new[field] = [planes[n][attr] for n in members]
                elif field in new:
                    prior = dict(zip(old['Channels'], old[field]))
                    require(all(n in prior for n in members), 'Missing target channel metadata.')
                    new[field] = [prior[n] for n in members]
        if old and 'Descriptions' in old:
            desc = dict(zip(old['Channels'],old['Descriptions']))
            new['Descriptions'] = [desc.get(n,'') for n in members]
        if old and 'MosaicGains' not in old and all(b==100 for b in new['MosaicGains']):
            del new['MosaicGains']
        updated[name] = new
        transferred[name] = set(matched)
    if not updated:
        raise Unmatched({n:issues[n] for n in sorted(used & issues.keys())},markers)
    result = {} if mode=='replace' else original.copy()
    result.update(updated)
    waypoints = points(dst)
    references = {dst.get(k) for k in ('FirstGroup','DefaultGroup')}
    for w in [dst]+waypoints:
        references.update([w.get('Group'), (w.get('Lensing') or {}).get('Group'),
                           (w.get('MosaicComparison') or {}).get('Group')])
    lost = (references & original.keys()) - result.keys()
    require(not lost, 'Replace would remove referenced groups: '+', '.join(sorted(lost))+'. Use Merge.')
    if mode=='replace':
        require(not skipped and not (issues.keys() & used), 'Replace requires a complete match. Use Merge.')
        if next(iter(result))!=next(iter(original)):
            for w in waypoints:
                w.setdefault('Group', next(iter(original)))
            if not waypoints and not dst.get('FirstGroup') and not dst.get('DefaultGroup'):
                require(next(iter(original)) in result, 'Replace would remove the opening group. Use Merge.')
                dst['FirstGroup'] = next(iter(original))
    dst['Groups'] = list(result.values())
    adjusted = preserved = 0
    for w in waypoints:
        for v in [w, w.get('MosaicComparison') or {}]:
            name = v.get('Group') or next(iter(original))
            if name not in updated or not v.get('MosaicLayers'):
                continue
            if not options.get('waypoints'):
                preserved += 1
                continue
            defined = styles(updated[name],target_order)
            active = visibility(updated[name])
            for n,layer in zip(markers,v['MosaicLayers']):
                if options.get('membership', True):
                    layer['on'] = active.get(n, False)
                if n in defined and n in transferred[name]:
                    if options.get('colors',True):
                        layer['color'] = '#'+defined[n][0]
                    if options.get('gains',True):
                        layer['gain'] = defined[n][1]
            adjusted += 1
    if options.get('view'):
        require(waypoints, 'No destination waypoint to receive the lens or comparison.')
        target = opening(dst)
        key = 'MosaicComparison' if view.get('MosaicComparison') else 'Lensing'
        setting = view.get(key) or {}
        group = setting.get('Group')
        require(group in result and group!=(target.get('Group') or next(iter(result))),
                'Select a compatible lens or secondary group.')
        if key=='MosaicComparison':
            target.pop('Lensing',None)
            target[key] = {'Group':group}
            if options.get('mix') and setting.get('MosaicLayers'):
                base = styles(result[group],target_order)
                defaults = visibility(result[group])
                values = {mapping[c['Name']]:l for c,l in zip(channels(src),setting['MosaicLayers'])
                          if c['Name'] in mapping}
                mix = []
                for n in markers:
                    layer = values.get(n,{})
                    c,b = base.get(n, fallback.get(n,(color('',target_order[n]),100)))
                    if options.get('colors',True):
                        c = color(layer.get('color',c),target_order[n])
                    if options.get('gains',True):
                        b = gain(layer.get('gain',b))
                    visible = defaults.get(n, False)
                    if options.get('membership',True):
                        visible = layer.get('on', visible)
                    mix.append(dict(color='#'+c,gain=b,on=bool(visible)))
                target[key]['MosaicLayers'] = mix
        else:
            target.pop('MosaicComparison',None)
            target[key] = {k:deepcopy(setting[k]) for k in ('Group','Rad','MosaicOpacity','MosaicCenter') if k in setting}
    validate(dst)
    return dict(groups=list(updated), skipped=skipped, adjusted=adjusted, preserved=preserved,
                missing={n:issues[n] for n in sorted(used & issues.keys())},
                mapped={n:t for n,t in mapping.items() if n in used and n!=t},
                matched=len(used & mapping.keys()), markers=markers)
