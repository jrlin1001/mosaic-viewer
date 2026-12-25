"""Mosaic 2.2 embedded HTML. All offsets and capacities are UTF-8 bytes."""
import json
import re
from uuid import uuid4

MIB = 1024 * 1024
MAX_JSON = 16_000_000 - 128
BOUNDARY = b',"tiles":'


def encode_json(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c').encode()


def prefix(exhibit, info):
    # Omit the closing brace. The immutable tile table completes the JSON object.
    return encode_json(dict(mosaicSave=info, exhibit=exhibit))[:-1]


def check_info(info):
    if not (isinstance(info, dict) and info.get('version') == 1
            and type(info.get('room')) is int and info['room'] in (MIB, 2*MIB, 4*MIB, 8*MIB)
            and all(re.fullmatch('[0-9a-f]{32}', str(info.get(k))) for k in ('id', 'revision'))):
        raise ValueError('Unsupported save layout. Use Save As to create a new story.')


def portable_payload(exhibit, tiles, block_size, *, fresh=True, info=None, minimum=MIB):
    if fresh:
        info = dict(version=1, id=uuid4().hex, revision=uuid4().hex, room=MIB)
        while info['room'] < minimum or len(prefix(exhibit, info)) > info['room']:
            info['room'] *= 2
            if info['room'] > 8*MIB:
                raise ValueError('Story settings are too large. Reduce the annotations or split the story.')
    check_info(info)
    settings = prefix(exhibit, info)
    if len(settings) > info['room']:
        raise ValueError('Settings area full. Use Save As to create a larger file.')
    table = BOUNDARY + encode_json(tiles) + b',"blockSize":' + encode_json(block_size) + b'}'
    if info['room'] + len(table) > MAX_JSON:
        raise ValueError('Tile index and settings exceed the 16 MB limit. Use ZIP.')
    return settings.ljust(info['room']) + table
