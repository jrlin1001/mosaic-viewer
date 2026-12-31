"""Mosaic Viewer 2.7.0. Standard library only. Keep this package in the repository."""
from copy import deepcopy
import json
from threading import RLock
import webbrowser

from . import model, live
from .storage import Story, require

__version__ = '2.7.0'


class Viewer:
    """An editable in-memory story, optionally connected to one local browser."""

    def __init__(self):
        self._lock = RLock()
        self._story = self._session = self.url = None
        self._closed = False

    @classmethod
    def open(cls, filename):
        obj = cls()
        obj._story = Story(filename)
        obj._ex = deepcopy(obj._story.doc['exhibit'])
        obj._index = model.prepare(obj._ex)
        return obj

    @classmethod
    def attach(cls, url):
        obj = cls()
        obj.url = url
        obj.state()
        return obj

    def show(self, open_browser=True):
        require(not self._closed, 'Session closed.')
        if not self.url:
            self._session = live.Session(self)
            self.url = self._session.url
        if open_browser:
            webbrowser.open(self.url)
        return self.url

    def _sync(self):
        require(not self._closed, 'Session closed.')
        if self._session:
            self._ex = self._session.exchange()
            self._index = model.prepare(self._ex)

    def _call(self, op, args):
        require(not self._closed, 'Session closed.')
        if not self._story:
            return live.request(self.url, op, args)
        with self._lock:
            require(op in ('state','metadata','channels','groups','waypoints','rois','command'),
                    'Unsupported session operation.')
            self._sync()
            if op == 'command':
                candidate = deepcopy(self._ex)
                index = model.command(candidate, self._index, **args)
                if self._session:
                    candidate = self._session.exchange(candidate)
                    index = model.prepare(candidate)
                self._ex, self._index = candidate, index
            ex = self._ex
            ws = model.views(ex)
            w = ws[self._index]
            cs = model.channels(ex)
            if op == 'metadata':
                im = ex['Images'][0]
                return dict(title=ex.get('Title',''), width=im['Width'], height=im['Height'],
                            pixels_per_micron=ex.get('PixelsPerMicron'), region=ex.get('MosaicRegion'),
                            downsample=ex.get('MosaicDownsample',1), tiles=len(self._story.doc['tiles']),
                            settings_capacity=(self._story.info or {}).get('room',0))
            if op == 'channels':
                return deepcopy(cs)
            if op == 'groups':
                return deepcopy(ex['Groups'])
            if op == 'waypoints':
                return deepcopy(ws)
            if op == 'rois':
                return model.rois(ex, w, **args)
            h = ex['Images'][0]['Height']
            return dict(waypoint=self._index, name=w.get('Name',''), group=w.get('Group',ex['Groups'][0]['Name']),
                        center=[v*h for v in w['Pan']] if w.get('Pan') else None,
                        zoom=w.get('Zoom'), fit=bool(w.get('MosaicFit')),
                        rotation=w.get('MosaicRotation',ex.get('Rotation',0)),
                        flip_h=w.get('MosaicFlipH',ex.get('MosaicFlipH',False)),
                        flip_v=w.get('MosaicFlipV',ex.get('MosaicFlipV',False)),
                        layers=[dict(m, name=c['Name']) for c,m in zip(cs, model.layers(ex,w))],
                        comparison=(w.get('MosaicComparison') or {}).get('Group'),
                        lens=(w.get('Lensing') or {}).get('Group'))

    def state(self):
        return self._call('state', {})

    def metadata(self):
        return self._call('metadata', {})

    def channels(self):
        return self._call('channels', {})

    def groups(self):
        return self._call('groups', {})

    def waypoints(self):
        return self._call('waypoints', {})

    def get_rois(self, units='px', layer=None):
        return self._call('rois', dict(units=units, layer=layer))

    def command(self, **args):
        return self._call('command', args)

    def create_group(self, name, channels):
        return self.command(create_group=dict(name=name, channels=channels))

    def set_group(self, name):
        return self.command(group=name)

    def set_channel(self, name, **settings):
        return self.command(channel=dict(name=name, **settings))

    def set_brightness(self, name, factor):
        return self.set_channel(name, gain=100*factor)

    def zoom_to(self, x, y, zoom, units='px'):
        return self.command(center=[x,y], zoom=zoom, units=units)

    def add_roi(self, kind, points, **options):
        return self.command(roi=dict(kind=kind, points=points, **options))

    def add_circle(self, x, y, radius, **options):
        require(model.number(radius)>0, 'Radius must be positive.')
        return self.add_roi('ellipse', [[x-radius,y-radius],[x+radius,y+radius]], **options)

    def add_waypoint(self, name, description=''):
        return self.command(add_waypoint=dict(name=name, description=description))

    def _save(self, path):
        with self._lock:
            require(self._story, 'Only the session owner can save files.')
            self._sync()
            return self._story.save(self._ex, path)

    def save_as(self, path):
        """Create a new file. The handle stays on the original."""
        return self._save(path)

    def update_master(self):
        """Explicitly write only the fixed prefix of the open file."""
        return self._save(None)

    def close(self):
        if self._session:
            self._session.close()
            self._session = None
        self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def json_call(self, op, payload):
        """Preserve marker labels and nested arrays across MATLAB's Python bridge."""
        return json.dumps(self._call(op, json.loads(payload)), allow_nan=False)


# Module-level callables also work with MATLAB releases that do not allow
# chained indexing through a Python class on an imported module.
open_story = Viewer.open
attach = Viewer.attach
