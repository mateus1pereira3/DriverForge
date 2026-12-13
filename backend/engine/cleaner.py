"""Limpeza do sistema (estilo CCleaner) — ficheiros temporários, caches, lixo."""
import ctypes
import os
import shutil
import sys
import time

from . import core


def _expand(p):
    return os.path.expandvars(p)


def _norm(p):
    try:
        return os.path.normcase(os.path.realpath(p))
    except OSError:
        return os.path.normcase(os.path.abspath(p))


def _protected_roots():
    """Pastas que a limpeza nunca pode tocar: a própria app extraída pelo
    PyInstaller e os dados do DriverForge (perfil do WebView2 incluído)."""
    roots = []
    mei = getattr(sys, "_MEIPASS", None)
    if mei:
        roots.append(_norm(mei))
    la = os.environ.get("LOCALAPPDATA")
    if la:
        roots.append(_norm(os.path.join(la, "DriverForge")))
    return roots


_PROTECTED = _protected_roots()
_RECENT_SECS = 24 * 3600  # ficheiros usados nas últimas 24h ficam a salvo


def _is_protected(full):
    n = _norm(full)
    for r in _PROTECTED:
        if n == r or n.startswith(r + os.sep):
            return True
    try:
        if time.time() - os.path.getmtime(full) < _RECENT_SECS:
            return True
    except OSError:
        pass
    return False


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
    {"key": "recycle", "label": "Reciclagem", "paths": [], "needsAdmin": False,
     "special": "recycle"},
]


def _dir_size(path, match=None, skip_protected=False):
    total, count = 0, 0
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        for f in files:
            if match and match not in f.lower():
                continue
            full = os.path.join(root, f)
            if skip_protected and _is_protected(full):
                continue
            try:
                total += os.path.getsize(full)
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
            seen = set()
            for p in cat["paths"]:
                full = _expand(p)
                key = _norm(full)
                if key in seen:  # %TEMP% e %TMP% são a mesma pasta — não contar 2x
                    continue
                seen.add(key)
                if os.path.isdir(full):
                    s, c = _dir_size(full, cat.get("match"), skip_protected=True)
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
    """Apaga o conteúdo de `path`, protegendo a app e ficheiros recentes.
    Mede o espaço REALMENTE libertado (não o que tentou apagar)."""
    freed, removed = 0, 0
    if not os.path.isdir(path):
        return freed, removed
    for name in os.listdir(path):
        if match and match not in name.lower():
            continue
        full = os.path.join(path, name)
        if _is_protected(full):  # nunca a pasta da app nem o que é recente
            continue
        try:
            if os.path.isdir(full) and not os.path.islink(full):
                before, _ = _dir_size(full)
                shutil.rmtree(full, ignore_errors=True)
                after, _ = _dir_size(full) if os.path.isdir(full) else (0, 0)
                got = before - after
                if got > 0:
                    freed += got
                if not os.path.isdir(full):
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
        seen = set()
        for p in cat["paths"]:
            full = _expand(p)
            key = _norm(full)
            if key in seen:  # mesma pasta (%TEMP%/%TMP%) — não limpar 2x
                continue
            seen.add(key)
            f, r = _clean_dir(full, cat.get("match"))
            freed += f
            removed += r
        freed_total += freed
        removed_total += removed
        results.append({"key": cat["key"], "ok": True, "freedBytes": freed, "removed": removed})
    return {"ok": True, "freedBytes": freed_total, "removed": removed_total, "results": results}
