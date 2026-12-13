"""Instalador do DriverForge (por utilizador, sem necessitar de administrador).

Copia a app para %LOCALAPPDATA%\\Programs\\DriverForge, cria atalhos (Menu
Iniciar + Ambiente de trabalho), regista-se em "Adicionar ou remover programas"
e deixa um desinstalador.
"""
import os
import shutil
import subprocess
import sys
import winreg

APP = "DriverForge"
PUBLISHER = "Mateus.G.P"
NO_WINDOW = 0x08000000


def res(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def _version():
    try:
        with open(res("VERSION"), encoding="utf-8") as f:
            return f.read().strip() or "1.0.0"
    except Exception:  # noqa: BLE001
        return "1.0.0"


VERSION = _version()


def make_shortcut(lnk, target, args="", workdir="", admin=False):
    ps = (
        '$s=(New-Object -ComObject WScript.Shell).CreateShortcut(%r);'
        '$s.TargetPath=%r;$s.Arguments=%r;$s.WorkingDirectory=%r;'
        '$s.IconLocation=%r;$s.Save()'
    ) % (lnk, target, args, workdir or os.path.dirname(target), target)
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                   creationflags=NO_WINDOW)
    if admin and os.path.isfile(lnk):
        # Ativa o bit "Executar como administrador" no .lnk (offset 0x15, bit 0x20).
        with open(lnk, "r+b") as f:
            data = bytearray(f.read())
            if len(data) > 0x15:
                data[0x15] |= 0x20
                f.seek(0)
                f.write(data)


def main():
    local = os.environ["LOCALAPPDATA"]
    appdata = os.environ["APPDATA"]
    userprofile = os.environ["USERPROFILE"]
    windir = os.environ.get("WINDIR", r"C:\Windows")

    install = os.path.join(local, "Programs", APP)
    os.makedirs(install, exist_ok=True)
    exe_dst = os.path.join(install, "DriverForge.exe")

    print(f"A instalar o {APP} em:\n  {install}\n")
    shutil.copy2(res("payload/DriverForge.exe"), exe_dst)

    start_menu = os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs", APP)
    desktop = os.path.join(userprofile, "Desktop")
    uninstall_cmd = os.path.join(install, "uninstall.cmd")

    with open(uninstall_cmd, "w", encoding="utf-8") as f:
        f.write("@echo off\r\n")
        f.write(f'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP}" /f >nul 2>&1\r\n')
        f.write(f'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" /v {APP} /f >nul 2>&1\r\n')
        f.write(f'schtasks /Delete /TN "{APP} Autostart" /f >nul 2>&1\r\n')
        f.write(f'del "{os.path.join(desktop, APP + ".lnk")}" >nul 2>&1\r\n')
        f.write(f'rmdir /s /q "{start_menu}" >nul 2>&1\r\n')
        f.write(f'start "" cmd /c "timeout /t 2 >nul & rmdir /s /q ""{install}"""\r\n')

    os.makedirs(start_menu, exist_ok=True)
    make_shortcut(os.path.join(start_menu, APP + ".lnk"), exe_dst, workdir=install)
    make_shortcut(os.path.join(start_menu, APP + " (Administrador).lnk"), exe_dst, workdir=install, admin=True)
    make_shortcut(os.path.join(start_menu, "Desinstalar " + APP + ".lnk"),
                  os.path.join(windir, "System32", "cmd.exe"), args=f'/c "{uninstall_cmd}"', workdir=install)
    make_shortcut(os.path.join(desktop, APP + ".lnk"), exe_dst, workdir=install)
    print("Atalhos criados (Menu Iniciar e Ambiente de trabalho).")

    key = winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                           rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP}")
    for name, val in [
        ("DisplayName", APP), ("DisplayVersion", VERSION), ("Publisher", PUBLISHER),
        ("DisplayIcon", exe_dst), ("InstallLocation", install),
        ("UninstallString", f'cmd /c "{uninstall_cmd}"'),
    ]:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, val)
    winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
    winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
    winreg.CloseKey(key)
    print("Registado em 'Adicionar ou remover programas'.")

    # Arrancar com o Windows (por utilizador, sem administrador).
    try:
        run = winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                               r"Software\Microsoft\Windows\CurrentVersion\Run")
        winreg.SetValueEx(run, APP, 0, winreg.REG_SZ, f'"{exe_dst}"')
        winreg.CloseKey(run)
        print("Configurado para arrancar com o Windows.\n")
    except Exception as e:  # noqa: BLE001
        print("Aviso: não foi possível ativar o arranque automático:", e)

    if os.environ.get("DRIVERFORGE_NO_LAUNCH"):
        print("DriverForge instalado com sucesso.")
        return
    try:
        subprocess.Popen([exe_dst])
        print("DriverForge instalado com sucesso. A abrir a aplicação…")
    except Exception as e:  # noqa: BLE001
        print("Instalado. Não foi possível abrir automaticamente:", e)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print("ERRO na instalação:", e)
    try:
        if sys.stdin and sys.stdin.isatty():
            input("\nPrima Enter para fechar…")
    except Exception:  # noqa: BLE001
        pass
