"""Windows file picker using only the embedded runtime."""
import ctypes as ct
from ctypes import wintypes as wt
from pathlib import Path


def choose():
    class OpenFileName(ct.Structure):
        _fields_ = [
            ('size', wt.DWORD), ('owner', wt.HWND), ('instance', wt.HINSTANCE),
            ('filters', wt.LPCWSTR), ('custom', wt.LPWSTR), ('custom_size', wt.DWORD),
            ('index', wt.DWORD), ('files', wt.LPWSTR), ('capacity', wt.DWORD),
            ('filetitle', wt.LPWSTR), ('title_size', wt.DWORD), ('initial', wt.LPCWSTR),
            ('title', wt.LPCWSTR), ('flags', wt.DWORD), ('offset', wt.WORD),
            ('ext_offset', wt.WORD), ('extension', wt.LPCWSTR), ('data', wt.LPARAM),
            ('hook', ct.c_void_p), ('template', wt.LPCWSTR), ('reserved', ct.c_void_p),
            ('unused', wt.DWORD), ('extra', wt.DWORD),
        ]

    buf = ct.create_unicode_buffer(65536)
    config = OpenFileName()
    config.size = ct.sizeof(config)
    config.files = ct.cast(buf, wt.LPWSTR)
    config.capacity = len(buf)
    config.title = 'Link images or stories to Mosaic Library'
    config.filters = 'Mosaic sources\0*.tif;*.tiff;*.zip;*.html;exhibit.json\0All files\0*.*\0\0'
    config.index = 1
    config.flags = 0x80000 | 0x1000 | 0x200 | 0x8  # Explorer, existing, multiple, no chdir
    dialog = ct.windll.comdlg32
    if not dialog.GetOpenFileNameW(ct.byref(config)):
        if dialog.CommDlgExtendedError():
            raise ValueError('File picker unavailable. Paste full paths instead.')
        return []
    parts = buf[:].split('\0\0', 1)[0].split('\0')
    if len(parts) == 1:
        return parts
    return [str(Path(parts[0])/name) for name in parts[1:]]
