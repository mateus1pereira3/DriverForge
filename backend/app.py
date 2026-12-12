"""Ponto de entrada da app nativa (DriverForge.exe).

Abre uma JANELA NATIVA (WebView2 via pywebview) com a interface embebida e
comunica com o Python pela ponte js_api — SEM servidor HTTP e SEM porta local
à escuta. É uma aplicação de desktop com janela própria, não uma webapp.
"""
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import server  # noqa: E402  (usado só no modo servidor/testes e no fallback)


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


def _load_ui():
    """Lê o frontend e devolve um único HTML com o CSS e o JS embebidos,
    para a janela nativa não precisar de servir ficheiros (sem porta)."""
    fe = paths.frontend_dir()

    def _read(*parts):
        with open(os.path.join(fe, *parts), encoding="utf-8") as fh:
            return fh.read()

    html = _read("index.html")
    css = _read("css", "styles.css")
    html = html.replace('<link rel="stylesheet" href="css/styles.css">',
                        "<style>\n" + css + "\n</style>")
    for rel in ("js/api.js", "js/app.js"):
        code = _read(*rel.split("/"))
        html = html.replace(f'<script src="{rel}"></script>',
                            "<script>\n" + code + "\n</script>")
    return html


def _fallback():
    """Sem WebView2: arranca o servidor local e abre no navegador predefinido."""
    httpd, url = server.build_server()
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        import webbrowser
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass
    threading.Event().wait()


def main():
    # Arrancar sempre como administrador, se configurado.
    if not os.environ.get("DRIVERFORGE_SERVEONLY") and _maybe_elevate():
        return

    # Modo "só servidor" (testes): HTTP, sem janela.
    if os.environ.get("DRIVERFORGE_SERVEONLY"):
        httpd, url = server.build_server()
        print(f"DRIVERFORGE_READY {url}", flush=True)
        try:
            httpd.serve_forever()
        finally:
            httpd.server_close()
        return

    # Janela NATIVA (WebView2) com ponte js_api — sem porta local.
    try:
        import webview
        from bridge import Api
        webview.create_window(
            "DriverForge", html=_load_ui(), js_api=Api(),
            width=1240, height=840, min_size=(1000, 680),
            background_color="#0b1016",
        )
        webview.start()
    except Exception:  # noqa: BLE001
        _fallback()


if __name__ == "__main__":
    main()
