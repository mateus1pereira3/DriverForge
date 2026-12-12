"""Arranque com o Windows (próprio) + gestor de programas de arranque."""
import os
import subprocess
import sys
import winreg

from . import core

APP = "DriverForge"
TASK = "DriverForge Autostart"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
SETTINGS_KEY = r"Software\DriverForge"
NO_WINDOW = 0x08000000


def app_exe():
    """Caminho do executável da app (empacotada ou instalada)."""
    if getattr(sys, "frozen", False):
        return sys.executable
    installed = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", APP, "DriverForge.exe")
    return installed if os.path.isfile(installed) else None


# ----------------------------------------------------------------- auto-arranque próprio
def _run_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            v, _ = winreg.QueryValueEx(k, APP)
            return v
    except OSError:
        return None


def _task_exists():
    r = subprocess.run(["schtasks", "/Query", "/TN", TASK], capture_output=True,
                       text=True, creationflags=NO_WINDOW)
    return r.returncode == 0


def _always_admin():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SETTINGS_KEY) as k:
            v, _ = winreg.QueryValueEx(k, "AlwaysAdmin")
            return str(v) == "1"
    except OSError:
        return False


def status():
    exe = app_exe()
    return {
        "ok": True,
        "exe": exe,
        "canConfigure": bool(exe),
        "runAtStartup": _run_value() is not None or _task_exists(),
        "adminStartup": _task_exists(),
        "alwaysAdmin": _always_admin(),
        "isAdmin": core.is_admin(),
    }


def set_autostart(enabled, admin=False):
    exe = app_exe()
    if not exe:
        return {"ok": False, "error": "Instale a aplicação primeiro (DriverForge-Setup.exe)."}

    # Limpa ambos os métodos antes de aplicar o pedido.
    _remove_run_value()
    if admin or not enabled:
        if _task_exists() and (not enabled or not admin):
            if not core.is_admin():
                return {"ok": False, "needsAdmin": True,
                        "error": "Para alterar o arranque como administrador, reabra como administrador."}
            subprocess.run(["schtasks", "/Delete", "/TN", TASK, "/F"],
                           capture_output=True, creationflags=NO_WINDOW)

    if not enabled:
        return {"ok": True, **status()}

    if admin:
        if not core.is_admin():
            return {"ok": False, "needsAdmin": True,
                    "error": "Para arrancar como administrador, reabra o DriverForge como administrador."}
        r = subprocess.run(
            ["schtasks", "/Create", "/TN", TASK, "/TR", f'"{exe}"',
             "/SC", "ONLOGON", "/RL", "HIGHEST", "/F"],
            capture_output=True, text=True, creationflags=NO_WINDOW)
        if r.returncode != 0:
            return {"ok": False, "error": (r.stderr or r.stdout or "schtasks falhou").strip()}
    else:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, f'"{exe}"')

    return {"ok": True, **status()}


def _remove_run_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, APP)
    except OSError:
        pass


def set_always_admin(enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, SETTINGS_KEY) as k:
        winreg.SetValueEx(k, "AlwaysAdmin", 0, winreg.REG_SZ, "1" if enabled else "0")
    return {"ok": True, "alwaysAdmin": bool(enabled)}


# ----------------------------------------------------------------- gestor de arranque
_DISABLED_KEY = r"Software\DriverForge\DisabledStartup"


def list_startup_items():
    items = []
    # Registo Run (HKCU + HKLM)
    for hive, hname in [(winreg.HKEY_CURRENT_USER, "HKCU"), (winreg.HKEY_LOCAL_MACHINE, "HKLM")]:
        try:
            with winreg.OpenKey(hive, RUN_KEY) as k:
                i = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(k, i)
                        items.append({"id": f"{hname}|{name}", "name": name, "command": val,
                                      "location": f"Registo ({hname})", "enabled": True,
                                      "needsAdmin": hname == "HKLM"})
                        i += 1
                    except OSError:
                        break
        except OSError:
            pass
    # Itens desativados pelo DriverForge (registo)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _DISABLED_KEY) as k:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(k, i)
                    items.append({"id": f"DIS|{name}", "name": name, "command": val,
                                  "location": "Registo (HKCU)", "enabled": False, "needsAdmin": False})
                    i += 1
                except OSError:
                    break
    except OSError:
        pass
    # Pastas de arranque
    folders = [
        (os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"), "Pasta de arranque"),
        (os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"), "Pasta de arranque (todos)"),
    ]
    for folder, loc in folders:
        if not os.path.isdir(folder):
            continue
        for fn in os.listdir(folder):
            low = fn.lower()
            if low.endswith(".ini"):
                continue
            enabled = not low.endswith(".disabled")
            name = fn[:-9] if not enabled else fn
            items.append({"id": f"FILE|{os.path.join(folder, fn)}", "name": name,
                          "command": fn, "location": loc, "enabled": enabled, "needsAdmin": False})
    return {"ok": True, "items": items}


def set_startup_item(item_id, enabled):
    try:
        kind, rest = item_id.split("|", 1)
    except ValueError:
        return {"ok": False, "error": "Item inválido"}

    if kind in ("HKCU", "DIS"):
        name = rest
        if not enabled and kind == "HKCU":
            # move de Run → DisabledStartup
            val = _read_run(winreg.HKEY_CURRENT_USER, name)
            if val is None:
                return {"ok": False, "error": "Não encontrado"}
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _DISABLED_KEY) as dk:
                winreg.SetValueEx(dk, name, 0, winreg.REG_SZ, val)
            _delete_run(winreg.HKEY_CURRENT_USER, name)
            return {"ok": True}
        if enabled and kind == "DIS":
            val = _read_run_disabled(name)
            if val is None:
                return {"ok": False, "error": "Não encontrado"}
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as rk:
                winreg.SetValueEx(rk, name, 0, winreg.REG_SZ, val)
            _delete_run_disabled(name)
            return {"ok": True}
        return {"ok": False, "error": "Operação não suportada para este item."}

    if kind == "HKLM":
        return {"ok": False, "needsAdmin": True,
                "error": "Itens HKLM exigem administrador (ainda não suportado nesta versão)."}

    if kind == "FILE":
        path = rest
        try:
            if not enabled and not path.lower().endswith(".disabled"):
                os.rename(path, path + ".disabled")
            elif enabled and path.lower().endswith(".disabled"):
                os.rename(path, path[:-9])
            return {"ok": True}
        except OSError as e:
            return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "Tipo desconhecido"}


def _read_run(hive, name):
    try:
        with winreg.OpenKey(hive, RUN_KEY) as k:
            v, _ = winreg.QueryValueEx(k, name)
            return v
    except OSError:
        return None


def _delete_run(hive, name):
    try:
        with winreg.OpenKey(hive, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
    except OSError:
        pass


def _read_run_disabled(name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _DISABLED_KEY) as k:
            v, _ = winreg.QueryValueEx(k, name)
            return v
    except OSError:
        return None


def _delete_run_disabled(name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _DISABLED_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
    except OSError:
        pass
