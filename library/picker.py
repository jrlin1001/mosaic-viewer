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
    config.filters = 'Mosaic sources\0*.tif;*.tiff;*.zip;*.html;*.htm;exhibit.json\0All files\0*.*\0\0'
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


def choose_folder():
    """Windows shell folder picker for the embedded runtime (no Tk dependency)."""
    class BrowseInfo(ct.Structure):
        _fields_ = [
            ('owner', wt.HWND), ('root', ct.c_void_p), ('display', wt.LPWSTR),
            ('title', wt.LPCWSTR), ('flags', wt.UINT), ('callback', ct.c_void_p),
            ('param', wt.LPARAM), ('image', ct.c_int),
        ]

    shell = ct.windll.shell32
    ole = ct.windll.ole32
    if ole.CoInitializeEx(None, 2) < 0:
        raise ValueError('Folder picker unavailable. Paste the full folder path.')
    try:
        info = BrowseInfo()
        display = ct.create_unicode_buffer(260)
        info.display = ct.cast(display, wt.LPWSTR)
        info.title = 'Choose a folder of Mosaic HTML stories'
        info.flags = 0x1 | 0x40 | 0x10 | 0x200  # filesystem, new dialog, edit box, no new folder
        shell.SHBrowseForFolderW.restype = ct.c_void_p
        item = shell.SHBrowseForFolderW(ct.byref(info))
        if not item:
            return ''
        try:
            path = ct.create_unicode_buffer(32768)
            if not shell.SHGetPathFromIDListEx(ct.c_void_p(item), path, len(path), 0):
                raise ValueError('Paste a full filesystem path instead.')
            return path.value
        finally:
            ole.CoTaskMemFree(ct.c_void_p(item))
    finally:
        ole.CoUninitialize()
