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

    # VALIDA antes de mexer: criar a tarefa admin, ou apagar uma tarefa já
    # existente, exige administrador. Só mutamos depois de confirmar, para não
    # apagar o arranque atual e falhar a seguir.
    task_here = _task_exists()
    need_admin = (admin and enabled) or (task_here and (not enabled or not admin))
    if need_admin and not core.is_admin():
        return {"ok": False, "needsAdmin": True,
                "error": "Para alterar o arranque como administrador, "
                         "reabra o DriverForge como administrador."}

    # Seguro a partir daqui.
    _remove_run_value()
    if task_here and (not enabled or not admin):
        subprocess.run(["schtasks", "/Delete", "/TN", TASK, "/F"],
                       capture_output=True, creationflags=NO_WINDOW)

    if not enabled:
        return {"ok": True, **status()}

    if admin:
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
_DISABLED_KEY = r"Software\DriverForge\DisabledStartup"  # legado (migração)
# Onde o próprio Windows (Gestor de Tarefas) guarda o estado ativado/desativado:
_SA_RUN = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
_SA_FOLDER = (r"Software\Microsoft\Windows\CurrentVersion\Explorer"
              r"\StartupApproved\StartupFolder")


def _startup_folders():
    return [
        os.path.join(os.environ.get("APPDATA", ""),
                     r"Microsoft\Windows\Start Menu\Programs\Startup"),
        os.path.join(os.environ.get("PROGRAMDATA", ""),
                     r"Microsoft\Windows\Start Menu\Programs\Startup"),
    ]


def _approved_enabled(hive, subkey, name):
    """Lê o estado em StartupApproved. byte0 par (0x02/0x06) = ativo,
    ímpar (0x03/0x07) = desativado. None = sem registo (assume ativo)."""
    try:
        with winreg.OpenKey(hive, subkey) as k:
            v, _ = winreg.QueryValueEx(k, name)
            if v and len(v) >= 1:
                return (v[0] & 0x01) == 0
    except OSError:
        pass
    return None


def _set_approved(hive, subkey, name, enabled):
    data = bytes([0x02 if enabled else 0x03]) + b"\x00" * 11
    with winreg.CreateKey(hive, subkey) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_BINARY, data)


def _in_startup_folder(path):
    """True se `path` está DIRETAMENTE numa pasta de arranque (evita renomear
    ficheiros arbitrários noutros sítios)."""
    parent = os.path.normcase(os.path.dirname(os.path.abspath(path)))
    return any(parent == os.path.normcase(os.path.abspath(f))
               for f in _startup_folders() if f)


def list_startup_items():
    items = []
    seen_names = set()
    # Registo Run (HKCU + HKLM) — estado real lido de StartupApproved\Run.
    for hive, hname in [(winreg.HKEY_CURRENT_USER, "HKCU"),
                        (winreg.HKEY_LOCAL_MACHINE, "HKLM")]:
        try:
            with winreg.OpenKey(hive, RUN_KEY) as k:
                i = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(k, i)
                        i += 1
                    except OSError:
                        break
                    state = _approved_enabled(hive, _SA_RUN, name)
                    enabled = True if state is None else state
                    seen_names.add(name)
                    items.append({"id": f"{hname}|{name}", "name": name,
                                  "command": val, "location": f"Registo ({hname})",
                                  "enabled": enabled, "needsAdmin": hname == "HKLM"})
        except OSError:
            pass
    # Legado: itens que versões antigas moveram para a chave do DriverForge.
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _DISABLED_KEY) as k:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(k, i)
                    i += 1
                except OSError:
                    break
                if name in seen_names:
                    continue
                items.append({"id": f"DIS|{name}", "name": name, "command": val,
                              "location": "Registo (HKCU)", "enabled": False,
                              "needsAdmin": False})
    except OSError:
        pass
    # Pastas de arranque — estado de .disabled (legado) ou StartupApproved\StartupFolder.
    labels = ["Pasta de arranque", "Pasta de arranque (todos)"]
    for folder, loc in zip(_startup_folders(), labels):
        if not os.path.isdir(folder):
            continue
        for fn in os.listdir(folder):
            low = fn.lower()
            if low.endswith(".ini"):
                continue
            legacy_off = low.endswith(".disabled")
            base = fn[:-9] if legacy_off else fn
            sa = _approved_enabled(winreg.HKEY_CURRENT_USER, _SA_FOLDER, base)
            enabled = (not legacy_off) and (sa is not False)
            items.append({"id": f"FILE|{os.path.join(folder, fn)}", "name": base,
                          "command": fn, "location": loc, "enabled": enabled,
                          "needsAdmin": False})
    return {"ok": True, "items": items}


def set_startup_item(item_id, enabled):
    try:
        kind, rest = item_id.split("|", 1)
    except ValueError:
        return {"ok": False, "error": "Item inválido"}

    if kind == "HKCU":
        name = rest
        # Migra um eventual item legado de volta para Run.
        if _read_run(winreg.HKEY_CURRENT_USER, name) is None:
            val = _read_run_disabled(name)
            if val is None:
                return {"ok": False, "error": "Não encontrado"}
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as rk:
                winreg.SetValueEx(rk, name, 0, winreg.REG_SZ, val)
            _delete_run_disabled(name)
        try:
            _set_approved(winreg.HKEY_CURRENT_USER, _SA_RUN, name, enabled)
        except OSError as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "enabled": bool(enabled)}

    if kind == "DIS":
        # Item legado guardado só na chave do DriverForge: restaura para Run.
        name = rest
        val = _read_run_disabled(name)
        if val is None:
            return {"ok": False, "error": "Não encontrado"}
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as rk:
            winreg.SetValueEx(rk, name, 0, winreg.REG_SZ, val)
        _delete_run_disabled(name)
        try:
            _set_approved(winreg.HKEY_CURRENT_USER, _SA_RUN, name, enabled)
        except OSError:
            pass
        return {"ok": True, "enabled": bool(enabled)}

    if kind == "HKLM":
        if not core.is_admin():
            return {"ok": False, "needsAdmin": True,
                    "error": "Itens do sistema (HKLM) exigem administrador."}
        name = rest
        try:
            _set_approved(winreg.HKEY_LOCAL_MACHINE, _SA_RUN, name, enabled)
        except OSError as e:
            return {"ok": False, "error": "Sem permissão para alterar: " + str(e)}
        return {"ok": True, "enabled": bool(enabled)}

    if kind == "FILE":
        path = rest
        if not _in_startup_folder(path):
            return {"ok": False, "error": "O ficheiro não está numa pasta de arranque."}
        base = os.path.basename(path)
        if base.lower().endswith(".disabled"):
            base = base[:-9]
        try:
            # Desfaz o esquema antigo (.disabled) ao reativar.
            if enabled and path.lower().endswith(".disabled"):
                dest = path[:-9]
                if not os.path.exists(dest):
                    os.rename(path, dest)
            _set_approved(winreg.HKEY_CURRENT_USER, _SA_FOLDER, base, enabled)
            return {"ok": True, "enabled": bool(enabled)}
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
