"""Limpeza do sistema (estilo CCleaner) — ficheiros temporários, caches, lixo."""
import ctypes
import os
import shutil

from . import core


def _expand(p):
    return os.path.expandvars(p)


# Categorias seguras de limpeza. needsAdmin=True → só com privilégios elevados.
CATEGORIES = [
    {"key": "temp_user", "label": "Ficheiros temporários (utilizador)",
     "paths": [r"%TEMP%", r"%TMP%"], "needsAdmin": False},
    {"key": "temp_win", "label": "Temporários do Windows",
     "paths": [r"%WINDIR%\Temp"], "needsAdmin": True},
    {"key": "winupdate", "label": "Cache do Windows Update",
     "paths": [r"%WINDIR%\SoftwareDistribution\Download"], "needsAdmin": True},
    {"key": "thumbs", "label": "Cache de miniaturas",
     "paths": [r"%LOCALAPPDATA%\Microsoft\Windows\Explorer"], "needsAdmin": False,
     "match": "thumbcache"},
    {"key": "crashdumps", "label": "Relatórios de erro / dumps",
     "paths": [r"%LOCALAPPDATA%\CrashDumps"], "needsAdmin": False},
    {"key": "prefetch", "label": "Prefetch do Windows",
     "paths": [r"%WINDIR%\Prefetch"], "needsAdmin": True},
    {"key": "recycle", "label": "Reciclagem", "paths": [], "needsAdmin": False,
     "special": "recycle"},
]


def _dir_size(path, match=None):
    total, count = 0, 0
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        for f in files:
            if match and match not in f.lower():
                continue
            try:
                total += os.path.getsize(os.path.join(root, f))
                count += 1
            except OSError:
                pass
    return total, count


def scan():
    """Calcula o espaço recuperável por categoria."""
    is_admin = core.is_admin()
    items = []
    total = 0
    for cat in CATEGORIES:
        size, count = 0, 0
        if cat.get("special") == "recycle":
            size, count = _recycle_size()
        else:
            for p in cat["paths"]:
                full = _expand(p)
                if os.path.isdir(full):
                    s, c = _dir_size(full, cat.get("match"))
                    size += s
                    count += c
        total += size
        items.append({
            "key": cat["key"], "label": cat["label"],
            "sizeBytes": size, "fileCount": count,
            "needsAdmin": cat["needsAdmin"],
            "locked": cat["needsAdmin"] and not is_admin,
        })
    return {"ok": True, "items": items, "totalBytes": total, "isAdmin": is_admin}


def _recycle_size():
    try:
        class SHQUERYRBINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("i64Size", ctypes.c_longlong),
                        ("i64NumItems", ctypes.c_longlong)]
        info = SHQUERYRBINFO()
        info.cbSize = ctypes.sizeof(SHQUERYRBINFO)
        res = ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
        if res == 0:
            return int(info.i64Size), int(info.i64NumItems)
    except Exception:  # noqa: BLE001
        pass
    return 0, 0


def _empty_recycle():
    try:
        # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x1 | 0x2 | 0x4)
        return True
    except Exception:  # noqa: BLE001
        return False


def _clean_dir(path, match=None):
    freed, removed = 0, 0
    if not os.path.isdir(path):
        return freed, removed
    for name in os.listdir(path):
        if match and match not in name.lower():
            continue
        full = os.path.join(path, name)
        try:
            if os.path.isdir(full) and not os.path.islink(full):
                s, _ = _dir_size(full)
                shutil.rmtree(full, ignore_errors=True)
                freed += s
                removed += 1
            else:
                s = os.path.getsize(full)
                os.remove(full)
                freed += s
                removed += 1
        except OSError:
            pass  # ficheiro em uso — ignora
    return freed, removed


def clean(keys):
    """Limpa as categorias indicadas. Devolve espaço libertado."""
    keys = set(keys or [])
    is_admin = core.is_admin()
    freed_total, removed_total = 0, 0
    results = []
    for cat in CATEGORIES:
        if cat["key"] not in keys:
            continue
        if cat["needsAdmin"] and not is_admin:
            results.append({"key": cat["key"], "ok": False, "reason": "needsAdmin"})
            continue
        freed, removed = 0, 0
        if cat.get("special") == "recycle":
            ok = _empty_recycle()
            results.append({"key": cat["key"], "ok": ok})
            continue
        for p in cat["paths"]:
            f, r = _clean_dir(_expand(p), cat.get("match"))
            freed += f
            removed += r
        freed_total += freed
        removed_total += removed
        results.append({"key": cat["key"], "ok": True, "freedBytes": freed, "removed": removed})
    return {"ok": True, "freedBytes": freed_total, "removed": removed_total, "results": results}
