"""Ponto de entrada da app nativa (DriverForge.exe).

Arranca o servidor local e abre uma JANELA NATIVA (WebView2 via pywebview) —
não é um browser nem uma webapp: é uma aplicação de desktop com janela própria.
"""
import os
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
        return rc > 32
    except Exception:  # noqa: BLE001
        return False


def _shutdown(httpd, url):
    try:
        urllib.request.urlopen(url + "/api/shutdown", data=b"{}", timeout=2)
    except Exception:  # noqa: BLE001
        pass
    try:
        httpd.shutdown()
    except Exception:  # noqa: BLE001
        pass


def main():
    # Arrancar sempre como administrador, se configurado.
    if not os.environ.get("DRIVERFORGE_SERVEONLY") and _maybe_elevate():
        return

    httpd, url = server.build_server()

    # Modo "só servidor" (testes): não abre janela.
    if os.environ.get("DRIVERFORGE_SERVEONLY"):
        print(f"DRIVERFORGE_READY {url}", flush=True)
        try:
            httpd.serve_forever()
        finally:
            httpd.server_close()
        return

    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    # Janela NATIVA (WebView2). Bloqueia até a janela fechar.
    try:
        import webview
        webview.create_window(
            "DriverForge", url,
            width=1240, height=840, min_size=(1000, 680),
            background_color="#0b1016",
        )
        webview.start()
    except Exception:  # noqa: BLE001
        # Último recurso: abre no navegador predefinido e mantém o servidor vivo.
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass
        threading.Event().wait()
        return
    finally:
        _shutdown(httpd, url)


if __name__ == "__main__":
    main()
