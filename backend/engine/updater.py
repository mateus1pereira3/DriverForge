"""OTA — auto-atualização do DriverForge via GitHub Releases."""
import hashlib
import json
import os
import subprocess
import urllib.error
import urllib.request

GITHUB_REPO = "mateus1pereira3/DriverForge"
APP_VERSION = "1.1.3"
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
        # URL só para o utilizador abrir no browser (nunca passado ao download):
        "url": data.get("html_url"),
        "hasInstaller": setup is not None,
        "notes": (data.get("body") or "")[:600],
    }


def _github_asset():
    """Devolve (download_url, digest) do instalador .exe do último Release,
    lido DIRETAMENTE do GitHub — nunca de parâmetros do cliente."""
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
        data = json.load(r)
    tag = data.get("tag_name", "")
    for a in data.get("assets", []) or []:
        if str(a.get("name", "")).lower().endswith(".exe"):
            return a.get("browser_download_url"), (a.get("digest") or ""), tag
    return None, "", tag


def _update_dir():
    base = os.path.join(os.environ.get("LOCALAPPDATA", os.getcwd()),
                        "DriverForge", "update")
    os.makedirs(base, exist_ok=True)
    return base


def apply_update(download_url=None, asset_name=None):
    """Transfere e lança o instalador da versão nova.

    Segurança: os parâmetros do cliente são IGNORADOS. O URL e o hash vêm só
    da API do GitHub, confirma-se o SHA-256 antes de executar e o ficheiro é
    gravado com nome fixo numa pasta própria (sem caminhos vindos do cliente).
    """
    info = check_update()
    if not info.get("ok"):
        return info
    if not info.get("updateAvailable"):
        return {"ok": True, "updated": False, "message": "Já tem a versão mais recente."}
    try:
        url, digest, _tag = _github_asset()
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"Sem ligação ao GitHub: {e}"}
    if not url:
        return {"ok": False, "error": "A versão nova não tem instalador para transferir.",
                "url": info.get("url")}

    dest = os.path.join(_update_dir(), "DriverForge-Setup.exe")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
            blob = r.read()
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"Falha ao transferir a atualização: {e}"}

    # Confirma o hash que o GitHub publica (formato "sha256:HEX").
    if digest and ":" in digest:
        algo, _, expected = digest.partition(":")
        if algo.lower() == "sha256":
            got = hashlib.sha256(blob).hexdigest()
            if got.lower() != expected.strip().lower():
                return {"ok": False, "error": "O instalador transferido não corresponde "
                                              "ao hash publicado. Atualização cancelada."}
    try:
        with open(dest, "wb") as f:
            f.write(blob)
    except OSError as e:
        return {"ok": False, "error": f"Falha a gravar a atualização: {e}"}
    try:
        subprocess.Popen([dest])  # lança o instalador da versão nova
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"Transferido, mas não arrancou: {e}", "path": dest}
    return {"ok": True, "updated": True, "path": dest,
            "message": f"Instalador da versão {info['latest']} iniciado. Siga os passos para concluir."}
