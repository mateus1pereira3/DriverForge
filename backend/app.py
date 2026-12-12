"""Ponto de entrada da app empacotada (DriverForge.exe).

Arranca o servidor local, abre a janela (Edge em modo --app) e encerra tudo
quando a janela fecha.
"""
import os
import subprocess
import sys
import threading
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server  # noqa: E402


def _wants_always_admin():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\DriverForge") as k:
            v, _ = winreg.QueryValueEx(k, "AlwaysAdmin")
            return str(v) == "1"
    except Exception:  # noqa: BLE001
        return False


def _is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def _maybe_elevate():
    """Se 'sempre como administrador' estiver ativo e não estivermos elevados,
    relança a app elevada (pede UAC) e termina esta instância."""
    if not getattr(sys, "frozen", False):
        return False
    if not _wants_always_admin() or _is_admin():
        return False
    try:
        import ctypes
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, "", None, 1)
        return rc > 32  # sucesso → a instância elevada arranca
    except Exception:  # noqa: BLE001
        return False


def find_edge():
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(var)
        if not root:
            continue
        p = os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe")
        if os.path.isfile(p):
            return p
    return None


def main():
    # Se configurado para arrancar sempre como administrador, eleva primeiro.
    if not os.environ.get("DRIVERFORGE_SERVEONLY") and _maybe_elevate():
        return

    httpd, url = server.build_server()

    # Modo "só servidor" (testes / sem Edge): não abre janela.
    if os.environ.get("DRIVERFORGE_SERVEONLY"):
        print(f"DRIVERFORGE_READY {url}", flush=True)
        try:
            httpd.serve_forever()
        finally:
            httpd.server_close()
        return

    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    edge = find_edge()
    profile = os.path.join(os.environ.get("LOCALAPPDATA", os.getcwd()), "DriverForge", "edgeprofile")
    try:
        if edge:
            proc = subprocess.Popen([
                edge, f"--app={url}", f"--user-data-dir={profile}",
                "--window-size=1240,840", "--no-first-run",
                "--disable-features=Translate",
            ])
            proc.wait()
        else:
            import webbrowser
            webbrowser.open(url)
            print("DriverForge a correr em", url)
            print("Prima Enter nesta janela para fechar.")
            try:
                input()
            except EOFError:
                import time
                while True:
                    time.sleep(3600)
    finally:
        try:
            urllib.request.urlopen(url + "/api/shutdown", data=b"{}", timeout=2)
        except Exception:  # noqa: BLE001
            pass
        httpd.shutdown()


if __name__ == "__main__":
    main()
