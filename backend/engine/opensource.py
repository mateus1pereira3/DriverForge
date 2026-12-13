"""Banco de drivers OPEN SOURCE usado DENTRO da app.

Usa o motor do Snappy Driver Installer Origin (SDIO, GPL) em modo silencioso
(sem janela, sem abrir outro programa). O SDIO fica numa pasta privada da app
e é conduzido por um script: atualiza os índices, transfere só os driverpacks
necessários a este PC e instala os drivers em falta/melhores — tudo reportado
dentro do DriverForge.

Segurança: os driverpacks são da comunidade e NÃO têm verificação WHQL da
Microsoft. Por isso a atualização só corre quando o utilizador a pede, cria
sempre um ponto de restauro antes e nunca reinicia o PC sozinho.
"""
import os
import re
import shutil
import subprocess
import threading
import urllib.request
import zipfile

HOST = "https://www.glenn.delahoy.com"
PAGE = HOST + "/snappy-driver-installer-origin/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
NOTE = ("Banco open source (GPL). Os driverpacks são da comunidade e não têm "
        "verificação WHQL da Microsoft. A app cria um ponto de restauro antes "
        "de instalar e nunca reinicia sozinha.")
_NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def _dir():
    base = os.path.join(os.environ.get("LOCALAPPDATA", os.getcwd()),
                        "DriverForge", "sources", "SDIO")
    os.makedirs(base, exist_ok=True)
    return base


def _find_exe(root):
    """Executável do motor (64 bits moderno de preferência), ignorando as
    variantes XP e a ferramenta de tradução."""
    best = None
    for f in os.listdir(root) if os.path.isdir(root) else []:
        lf = f.lower()
        if not lf.endswith(".exe") or "xp" in lf or "translation" in lf:
            continue
        if re.match(r"sdio_x64_r\d+\.exe$", lf):
            return os.path.join(root, f)
        if re.match(r"sdio_r\d+\.exe$", lf) and not best:
            best = os.path.join(root, f)
    return best


def _latest():
    try:
        req = urllib.request.Request(PAGE, headers=UA)
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
        m = re.search(r'href="(/downloads/sdio/SDIO_(\d+(?:\.\d+)+)\.zip)"', html)
        if m:
            return m.group(2), HOST + m.group(1)
    except Exception:  # noqa: BLE001
        pass
    return None, None


def _ensure_engine():
    """Garante o motor do SDIO localmente (transfere uma vez, em silêncio)."""
    exe = _find_exe(_dir())
    if exe:
        return exe, None
    ver, url = _latest()
    if not url:
        return None, "Não foi possível obter o motor open source (sem ligação?)."
    dest = _dir()
    zip_path = os.path.join(dest, os.path.basename(url))
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=180) as r, open(zip_path, "wb") as f:
            shutil.copyfileobj(r, f)
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(dest)
    except Exception as exc:  # noqa: BLE001
        return None, f"Falha a preparar o motor open source: {exc}"
    finally:
        if os.path.isfile(zip_path):
            try:
                os.remove(zip_path)
            except OSError:
                pass
    return _find_exe(dest), None


def info(_payload=None):
    ver, _url = _latest()
    exe = _find_exe(_dir())
    return {
        "ok": True,
        "name": "Snappy Driver Installer Origin",
        "version": ver,
        "ready": bool(exe),
        "source": HOST,
        "note": NOTE,
    }


def _newest_log(sdio_dir):
    logs = os.path.join(sdio_dir, "logs")
    if not os.path.isdir(logs):
        return ""
    files = [os.path.join(logs, f) for f in os.listdir(logs) if f.lower().endswith(".txt")]
    if not files:
        return ""
    newest = max(files, key=os.path.getmtime)
    try:
        with open(newest, encoding="utf-8", errors="ignore") as fh:
            return fh.read()
    except OSError:
        return ""


def _hide_pid_windows(pid, stop_evt):
    """Mantém escondidas as janelas do processo do motor (corre dentro da app)."""
    try:
        import ctypes
        from ctypes import wintypes
    except Exception:  # noqa: BLE001
        return
    u = ctypes.windll.user32
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd, _l):
        pv = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pv))
        if pv.value == pid and u.IsWindowVisible(hwnd):
            u.ShowWindow(hwnd, 0)  # SW_HIDE
        return True

    cb = WNDENUMPROC(_cb)
    while not stop_evt.is_set():
        try:
            u.EnumWindows(cb, 0)
        except Exception:  # noqa: BLE001
            pass
        stop_evt.wait(0.25)


def _run_script(lines, timeout):
    """Corre o SDIO em modo script, com a janela escondida (uso interno da app).
    Devolve (stdout, logtext)."""
    exe, err = _ensure_engine()
    if not exe:
        raise RuntimeError(err or "Motor open source indisponível.")
    sdio_dir = os.path.dirname(exe)
    script = os.path.join(sdio_dir, "driverforge.txt")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    cmd = [exe, "-nogui", "-license", "-nostop",
           "-script:" + os.path.basename(script)]
    proc = subprocess.Popen(
        cmd, cwd=sdio_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        creationflags=_NO_WINDOW,
    )
    stop = threading.Event()
    threading.Thread(target=_hide_pid_windows, args=(proc.pid, stop), daemon=True).start()
    try:
        out = (proc.communicate(timeout=timeout)[0] or b"").decode("utf-8", "ignore")
    except subprocess.TimeoutExpired:
        proc.kill()
        out = "(tempo limite excedido)"
    finally:
        stop.set()
    return out, _newest_log(sdio_dir)


def _count_installed(log):
    if not log:
        return None
    n = len(re.findall(r"install(?:ed|ing)\b", log, re.I))
    return n or None


def update(_payload=None):
    """Atualiza os drivers a partir do banco open source, dentro da app:
    ponto de restauro → índices → só os packs necessários → instalar."""
    script = [
        "verbose 384",
        "logging on",
        "enableinstall on",
        "activetorrent 0",
        "checkupdates",
        "onerror goto end",
        "get indexes",
        "init",
        "restorepoint",
        "get driverpacks missing",
        "init",
        "select missing better",
        "install",
        ":end",
        "logging off",
        "end",
    ]
    out, log = _run_script(script, timeout=3600)
    text = ((log or "") + "\n" + (out or "")).strip()
    low = text.lower()
    installed = _count_installed(log)
    tail = "\n".join(text.splitlines()[-14:])

    # O SDIO transfere os driverpacks por BitTorrent. Se isso falhar (rede ou
    # firewall a bloquear o torrent, ou sem seeds), não houve atualização
    # nenhuma — não mentimos a dizer "concluída".
    torrent_fail = ("download failed" in low) or ("torrent" in low and "failed" in low)
    if torrent_fail and not installed:
        return {
            "ok": False,
            "source": "torrent",
            "error": ("O banco open source transfere os driverpacks por BitTorrent "
                      "e a transferência falhou. Em geral é a rede ou a firewall a "
                      "bloquear o BitTorrent (porta 50171 / DHT), ou não havia seeds "
                      "nesse momento. Tente mais tarde. A atualização pela Microsoft "
                      "(Windows Update e Catálogo) não depende disto e continua a "
                      "funcionar normalmente."),
            "detail": tail,
        }
    if installed:
        return {
            "ok": True,
            "installed": installed,
            "message": f"{installed} operação(ões) de driver concluída(s) pelo banco open source.",
            "detail": tail,
        }
    return {
        "ok": True,
        "installed": 0,
        "message": ("Nada a instalar pelo banco open source "
                    "(sem packs em falta ou sem alterações)."),
        "detail": tail,
    }
