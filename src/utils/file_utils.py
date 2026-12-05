"""
RhythiaFinder - File System & Windows Shell Utilities
Handles hashing, safe deletion (Recycle Bin via Shell32), and Explorer opening.
"""

from __future__ import annotations

import os
import sys
import hashlib
import subprocess
from pathlib import Path
from typing import Optional, Tuple


def calculate_file_hash(file_path: str, chunk_size: int = 65536) -> str:
    """Calculates SHA-256 checksum of a file efficiently."""
    sha = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            while chunk := f.read(chunk_size):
                sha.update(chunk)
        return sha.hexdigest()
    except Exception:
        return ""


def calculate_bytes_hash(data: bytes) -> str:
    """Calculates SHA-256 checksum of memory bytes."""
    return hashlib.sha256(data).hexdigest()


def send_to_recycle_bin(file_path: str) -> Tuple[bool, str]:
    """
    Safely sends a file or directory to the Windows Recycle Bin using SHFileOperation.
    Falls back to normal unlink if on non-Windows or shell operation fails.
    """
    path_obj = Path(file_path).resolve()
    if not path_obj.exists():
        return False, f"File does not exist: {file_path}"

    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class SHFILEOPSTRUCTW(ctypes.Structure):
                _fields_ = [
                    ("hwnd", wintypes.HWND),
                    ("wFunc", wintypes.UINT),
                    ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR),
                    ("fFlags", wintypes.WORD),
                    ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", wintypes.LPCWSTR),
                ]

            FO_DELETE = 0x0003
            FOF_ALLOWUNDO = 0x0040
            FOF_NOCONFIRMATION = 0x0010
            FOF_SILENT = 0x0004

            # Path must be double-null terminated string in Windows Shell API
            from_path = str(path_obj) + "\0\0"
            
            fileop = SHFILEOPSTRUCTW()
            fileop.hwnd = 0
            fileop.wFunc = FO_DELETE
            fileop.pFrom = from_path
            fileop.pTo = None
            fileop.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT
            fileop.fAnyOperationsAborted = False
            fileop.hNameMappings = None
            fileop.lpszProgressTitle = None

            result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(fileop))
            if result == 0 and not fileop.fAnyOperationsAborted:
                return True, "Moved to Recycle Bin"
            else:
                return False, f"Shell error code: {result}"
        except Exception as e:
            pass

    # Fallback to standard permanent deletion if requested
    try:
        if path_obj.is_dir():
            import shutil
            shutil.rmtree(path_obj)
        else:
            path_obj.unlink()
        return True, "Permanently deleted (fallback)"
    except Exception as e:
        return False, str(e)


def reveal_in_explorer(file_path: str) -> None:
    """Opens Windows Explorer and highlights the specified file or folder."""
    path_obj = Path(file_path).resolve()
    if not path_obj.exists():
        return
    try:
        if sys.platform == "win32":
            subprocess.run(["explorer", f"/select,{str(path_obj)}"], check=False)
        else:
            subprocess.run(["xdg-open", str(path_obj.parent)], check=False)
    except Exception:
        pass


def open_folder(folder_path: str) -> None:
    """Opens a folder directly in the OS file manager."""
    path_obj = Path(folder_path).resolve()
    if not path_obj.exists():
        return
    try:
        if sys.platform == "win32":
            os.startfile(str(path_obj))
        else:
            subprocess.run(["xdg-open", str(path_obj)], check=False)
    except Exception:
        pass
