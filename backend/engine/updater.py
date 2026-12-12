"""OTA — auto-atualização do DriverForge via GitHub Releases."""
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

GITHUB_REPO = "mateus1pereira3/DriverForge"
APP_VERSION = "1.1.0"
UA = {"User-Agent": "DriverForge-Updater", "Accept": "application/vnd.github+json"}


def _ver_tuple(v):
    v = (v or "").strip().lstrip("vV")
    out = []
    for part in v.split("."):
        digits = "".join(c for c in part if c.isdigit())
        out.append(int(digits) if digits else 0)
    while len(out) < 3:
        out.append(0)
    return tuple(out[:3])


def app_info():
    return {"ok": True, "version": APP_VERSION, "repo": GITHUB_REPO,
            "repoUrl": f"https://github.com/{GITHUB_REPO}"}


def check_update():
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"ok": True, "current": APP_VERSION, "latest": APP_VERSION,
                    "updateAvailable": False, "message": "Ainda não há versões publicadas."}
        return {"ok": False, "error": f"GitHub respondeu HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"Sem ligação ao GitHub: {e}"}

    tag = data.get("tag_name", "")
    assets = data.get("assets", []) or []
    setup = next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")), None)
    available = _ver_tuple(tag) > _ver_tuple(APP_VERSION)
    return {
        "ok": True,
        "current": APP_VERSION,
        "latest": tag.lstrip("vV") or APP_VERSION,
        "updateAvailable": available,
        "downloadUrl": setup["browser_download_url"] if setup else data.get("html_url"),
        "assetName": setup["name"] if setup else None,
        "notes": (data.get("body") or "")[:600],
        "url": data.get("html_url"),
    }


def apply_update(download_url=None, asset_name=None):
    info = check_update()
    if not info.get("ok"):
        return info
    if not info.get("updateAvailable"):
        return {"ok": True, "updated": False, "message": "Já tem a versão mais recente."}
    download_url = download_url or info.get("downloadUrl")
    asset_name = asset_name or info.get("assetName") or "DriverForge-Setup.exe"
    if not download_url or not asset_name.lower().endswith(".exe"):
        return {"ok": False, "error": "A versão nova não tem instalador para transferir.",
                "url": info.get("url")}
    try:
        dest = os.path.join(tempfile.gettempdir(), asset_name)
        with urllib.request.urlopen(urllib.request.Request(download_url, headers=UA), timeout=180) as r, \
                open(dest, "wb") as f:
            f.write(r.read())
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"Falha ao transferir a atualização: {e}"}
    try:
        subprocess.Popen([dest])  # lança o instalador da versão nova
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"Transferido, mas não arrancou: {e}", "path": dest}
    return {"ok": True, "updated": True, "path": dest,
            "message": f"Instalador da versão {info['latest']} iniciado. Siga os passos para concluir."}
