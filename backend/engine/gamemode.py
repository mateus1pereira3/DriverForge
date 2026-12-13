"""Modo Gamer do DriverForge.

Conjunto de otimizações para jogar, cada uma reversível. As que mexem no
sistema (energia, rede, Windows Update) pedem administrador; as de utilizador
(Modo de Jogo, gravação, efeitos, notificações) não pedem.
"""
import re
import subprocess

from . import cleaner, core

NO_WINDOW = 0x08000000

_HIGH = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"      # Alto desempenho
_ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"  # Desempenho máximo
_BAL = "381b4222-f694-41f0-9685-ff5bb260df2e"       # Equilibrado

# Funções que precisam de administrador.
_ADMIN = {"power", "nosleep", "network", "pauseupdate"}


def _run(cmd, timeout=90):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout,
                           creationflags=NO_WINDOW)
        return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
    except Exception as exc:  # noqa: BLE001
        return 1, str(exc)


def _reg_add(root, key, name, typ, val):
    _run(["reg", "add", f"{root}\\{key}", "/v", name, "/t", typ, "/d", str(val), "/f"])


def _reg_get(root, key, name):
    rc, out = _run(["reg", "query", f"{root}\\{key}", "/v", name])
    if rc != 0:
        return None
    m = re.search(re.escape(name) + r"\s+REG_\w+\s+(.+)", out)
    return m.group(1).strip() if m else None


# ---------------------------------------------------------------- toggles
def _set_power(on):
    if on:
        _run(["powercfg", "-duplicatescheme", _ULTIMATE])
        rc, _o = _run(["powercfg", "/setactive", _ULTIMATE])
        if rc != 0:
            _run(["powercfg", "/setactive", _HIGH])
    else:
        _run(["powercfg", "/setactive", _BAL])


def _set_gamemode(on):
    _reg_add("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled",
             "REG_DWORD", 1 if on else 0)
    _reg_add("HKCU", r"Software\Microsoft\GameBar", "AllowAutoGameMode",
             "REG_DWORD", 1 if on else 0)


def _set_gamedvr(on):
    # on = desligar a gravação em segundo plano (menos overhead).
    _reg_add("HKCU", r"System\GameConfigStore", "GameDVR_Enabled",
             "REG_DWORD", 0 if on else 1)
    _reg_add("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
             "AppCaptureEnabled", "REG_DWORD", 0 if on else 1)


def _set_visualfx(on):
    # 2 = ajustar para melhor desempenho; 0 = deixar o Windows decidir.
    _reg_add("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
             "VisualFXSetting", "REG_DWORD", 2 if on else 0)


def _set_notifications(on):
    # on = silenciar notificações (ToastEnabled 0).
    _reg_add("HKCU", r"Software\Microsoft\Windows\CurrentVersion\PushNotifications",
             "ToastEnabled", "REG_DWORD", 0 if on else 1)


def _set_nosleep(on):
    if on:
        _run(["powercfg", "/change", "standby-timeout-ac", "0"])
        _run(["powercfg", "/change", "monitor-timeout-ac", "0"])
    else:
        _run(["powercfg", "/change", "standby-timeout-ac", "30"])
        _run(["powercfg", "/change", "monitor-timeout-ac", "10"])


def _set_network(on):
    # Nagle off em todas as interfaces (menos latência em jogos).
    val = "1" if on else "0"
    ps = (
        "Get-ChildItem 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\Tcpip\\Parameters\\Interfaces' | "
        "ForEach-Object { "
        f"New-ItemProperty -Path $_.PSPath -Name TcpAckFrequency -PropertyType DWord -Value {val} -Force | Out-Null; "
        f"New-ItemProperty -Path $_.PSPath -Name TCPNoDelay -PropertyType DWord -Value {val} -Force | Out-Null }}; 'ok'"
    )
    _run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
          "-Command", ps])


def _set_pauseupdate(on):
    if on:
        _run(["net", "stop", "wuauserv", "/y"])
        _run(["net", "stop", "bits", "/y"])
    else:
        _run(["net", "start", "wuauserv"])
        _run(["net", "start", "bits"])


_TOGGLES = {
    "power": _set_power,
    "gamemode": _set_gamemode,
    "gamedvr": _set_gamedvr,
    "visualfx": _set_visualfx,
    "notifications": _set_notifications,
    "nosleep": _set_nosleep,
    "network": _set_network,
    "pauseupdate": _set_pauseupdate,
}


# ---------------------------------------------------------------- estado
def _status_map():
    st = {}
    try:
        _rc, act = _run(["powercfg", "/getactivescheme"])
        st["power"] = (_ULTIMATE in act.lower()) or (_HIGH in act.lower())
    except Exception:  # noqa: BLE001
        st["power"] = False
    st["gamemode"] = _reg_get("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled") in ("0x1", "0x1 ")
    st["gamedvr"] = _reg_get("HKCU", r"System\GameConfigStore", "GameDVR_Enabled") == "0x0"
    st["visualfx"] = _reg_get("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects", "VisualFXSetting") == "0x2"
    st["notifications"] = _reg_get("HKCU", r"Software\Microsoft\Windows\CurrentVersion\PushNotifications", "ToastEnabled") == "0x0"
    rc, so = _run(["powercfg", "/query", "SCHEME_CURRENT", "SUB_SLEEP", "STANDBYIDLE"])
    st["nosleep"] = bool(re.search(r"0x00000000", so)) if rc == 0 else False
    iface = _reg_get("HKLM", r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces", "TcpAckFrequency")
    st["network"] = False  # lido por interface abaixo (melhor esforço)
    try:
        rc, q = _run(["reg", "query", r"HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces", "/s", "/v", "TcpAckFrequency"])
        st["network"] = ("0x1" in q) if rc == 0 else False
    except Exception:  # noqa: BLE001
        pass
    rc, sv = _run(["sc", "query", "wuauserv"])
    st["pauseupdate"] = ("STOPPED" in sv.upper()) if rc == 0 else False
    return st


def status(_payload=None):
    st = _status_map()
    return {"ok": True, "state": st, "isAdmin": core.is_admin(),
            "adminKeys": sorted(_ADMIN), "active": sum(1 for v in st.values() if v)}


# ---------------------------------------------------------------- API
def set_feature(payload=None):
    payload = payload or {}
    key = payload.get("key", "")
    on = bool(payload.get("on"))
    fn = _TOGGLES.get(key)
    if not fn:
        return {"ok": False, "error": "Função desconhecida."}
    if key in _ADMIN and not core.is_admin():
        return {"ok": False, "needsAdmin": True,
                "error": "Esta opção precisa de administrador. Reabra o DriverForge como administrador."}
    fn(on)
    return {"ok": True, **status()}


def apply_all(_payload=None):
    # Liga tudo o que for possível (as de admin só se houver admin).
    adm = core.is_admin()
    for key, fn in _TOGGLES.items():
        if key in _ADMIN and not adm:
            continue
        fn(True)
    res = status()
    res["message"] = ("Modo Gamer ativado." if adm else
                      "Modo Gamer ativado (algumas opções precisam de administrador e ficaram de fora).")
    return {"ok": True, **res}


def revert_all(_payload=None):
    adm = core.is_admin()
    for key, fn in _TOGGLES.items():
        if key in _ADMIN and not adm:
            continue
        fn(False)
    res = status()
    res["message"] = "Definições repostas ao normal."
    return {"ok": True, **res}


# ---------------------------------------------------------------- ações
def free_memory(_payload=None):
    ps = (
        "Add-Type -Name M -Namespace W -MemberDefinition "
        "'[DllImport(\"psapi.dll\")]public static extern bool EmptyWorkingSet(IntPtr h);'; "
        "$n=0; Get-Process | ForEach-Object { try { if([W.M]::EmptyWorkingSet($_.Handle)){$n++} } catch {} }; \"$n\""
    )
    rc, out = _run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                    "Bypass", "-Command", ps], timeout=120)
    n = re.search(r"(\d+)\s*$", out)
    return {"ok": True, "message": f"Memória libertada de {n.group(1) if n else '0'} processos."}


def clean_temp(_payload=None):
    try:
        res = cleaner.clean(["temp_user", "temp_win", "thumbs"])
        mb = round((res.get("freedBytes") or 0) / (1024 * 1024), 1)
        return {"ok": True, "message": f"Temporários limpos ({mb} MB libertados)."}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Não foi possível limpar: {exc}"}


def gpu_live(_payload=None):
    """Temperatura/carga da GPU ao vivo (reusa o leitor de sensores)."""
    from . import repair
    return repair.sensors()
