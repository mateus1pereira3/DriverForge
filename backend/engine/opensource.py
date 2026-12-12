"""Fonte de drivers OPEN SOURCE — Snappy Driver Installer Origin (SDIO).

SDIO é um projeto GPL com um banco de driverpacks aberto, mantido pela
comunidade. Serve de alternativa quando o Windows Update e o fabricante não
têm o driver. Nota de segurança: os driverpacks NÃO têm a verificação WHQL da
Microsoft — por isso o utilizador controla sempre o download e a instalação,
e nada é instalado automaticamente por aqui.
"""
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile

HOST = "https://www.glenn.delahoy.com"
PAGE = HOST + "/snappy-driver-installer-origin/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
NOTE = ("Projeto open source (GPL). Os driverpacks são da comunidade e não têm "
        "a verificação WHQL da Microsoft — reveja antes de aplicar.")


def _dir():
    base = os.path.join(os.environ.get("LOCALAPPDATA", os.getcwd()),
                        "DriverForge", "sources", "SDIO")
    os.makedirs(base, exist_ok=True)
    return base


def _find_exe(root):
    best = None
    for dp, _dirs, files in os.walk(root):
        for f in files:
            lf = f.lower()
            if lf == "sdio_x64.exe":
                return os.path.join(dp, f)
            if lf == "sdio_x86.exe" and not best:
                best = os.path.join(dp, f)
    return best


def _latest():
    """(version, absolute_url) da versão oficial mais recente, ou (None, None)."""
    try:
        req = urllib.request.Request(PAGE, headers=UA)
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
        m = re.search(r'href="(/downloads/sdio/SDIO_(\d+(?:\.\d+)+)\.zip)"', html)
        if m:
            return m.group(2), HOST + m.group(1)
    except Exception:  # noqa: BLE001
        pass
    return None, None


def info(_payload=None):
    ver, url = _latest()
    exe = _find_exe(_dir())
    return {
        "ok": True,
        "name": "Snappy Driver Installer Origin",
        "version": ver,
        "url": url,
        "installed": bool(exe),
        "exe": exe,
        "source": HOST,
        "note": NOTE,
    }


def download(_payload=None):
    ver, url = _latest()
    if not url:
        return {"ok": False, "error": "Não foi possível obter a versão oficial do SDIO."}
    dest = _dir()
    zip_path = os.path.join(dest, os.path.basename(url))
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=180) as r, open(zip_path, "wb") as f:
            shutil.copyfileobj(r, f)
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(dest)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Falha ao transferir o SDIO: {exc}"}
    finally:
        if os.path.isfile(zip_path):
            try:
                os.remove(zip_path)
            except OSError:
                pass
    exe = _find_exe(dest)
    if not exe:
        return {"ok": False, "error": "SDIO transferido, mas o executável não foi encontrado."}
    return {"ok": True, "exe": exe, "version": ver}


def launch(_payload=None):
    exe = _find_exe(_dir())
    if not exe:
        return {"ok": False, "error": "O SDIO ainda não está transferido."}
    try:
        subprocess.Popen([exe], cwd=os.path.dirname(exe))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Não foi possível abrir o SDIO: {exc}"}
    return {"ok": True}
