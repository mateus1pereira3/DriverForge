"""DriverForge — servidor HTTP local (stdlib) + API JSON + gestor de jobs."""
import json
import mimetypes
import os
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
from engine import core  # noqa: E402
from engine import updater  # noqa: E402
from engine import cleaner  # noqa: E402
from engine import startup  # noqa: E402
from engine import opensource  # noqa: E402
from engine import catalog  # noqa: E402
from engine import repair  # noqa: E402
from engine import vendor  # noqa: E402
from engine import gamemode  # noqa: E402
from engine import license as licensing  # noqa: E402

FRONTEND = paths.frontend_dir()

# ----------------------------------------------------------------------------
# Gestor de jobs assíncronos
# ----------------------------------------------------------------------------
_jobs = {}
_jobs_lock = threading.Lock()

JOB_RUNNERS = {
    "scan": lambda payload: core.scan(),
    "search": lambda payload: core.search_updates(),
    "install": lambda payload: core.install_updates(payload.get("ids")),
    "backup": lambda payload: core.backup_drivers(payload.get("destination", "")),
    "restore-point": lambda payload: core.create_restore_point(),
    "optimize": lambda payload: core.auto_optimize(),
    "app-update": lambda payload: updater.apply_update(),  # ignora params do cliente (C5)
    "cleaner-scan": lambda payload: cleaner.scan(),
    "cleaner-clean": lambda payload: cleaner.clean(payload.get("keys")),
    "opensource-update": lambda payload: opensource.update(payload),
    "catalog-search": lambda payload: catalog.search(payload.get("query")),
    "catalog-install": lambda payload: catalog.install(payload),
    "repair-scan": lambda payload: repair.scan(payload),
    "repair-system": lambda payload: repair.fix_system(payload),
    "repair-sound": lambda payload: repair.fix_sound(payload),
    "repair-graphics": lambda payload: repair.fix_graphics(payload),
    "repair-network": lambda payload: repair.fix_network(payload),
    "repair-enable-dumps": lambda payload: repair.enable_dumps(payload),
    "sensors": lambda payload: repair.sensors(payload),
    "driver-list-backups": lambda payload: repair.list_backups(payload),
    "driver-backup": lambda payload: repair.backup_drivers(payload),
    "driver-restore": lambda payload: repair.restore_backup(payload),
    "vendor-scan": lambda payload: vendor.scan(payload),
    "gamemode-status": lambda payload: gamemode.status(payload),
    "gamemode-set": lambda payload: gamemode.set_feature(payload),
    "gamemode-apply": lambda payload: gamemode.apply_all(payload),
    "gamemode-revert": lambda payload: gamemode.revert_all(payload),
    "gamemode-freemem": lambda payload: gamemode.free_memory(payload),
    "gamemode-clean": lambda payload: gamemode.clean_temp(payload),
    "gamemode-gpu": lambda payload: gamemode.gpu_live(payload),
}

# Jobs exclusivos do plano Pro/VIP (Basic = só atualizar pela Microsoft).
PRO_JOBS = {"cleaner-scan", "cleaner-clean", "optimize", "backup",
            "restore-point", "opensource-update",
            "repair-scan", "repair-system", "repair-sound",
            "repair-graphics", "repair-network", "repair-enable-dumps",
            "sensors", "driver-list-backups", "driver-backup", "driver-restore",
            "vendor-scan", "gamemode-status", "gamemode-set", "gamemode-apply",
            "gamemode-revert", "gamemode-freemem", "gamemode-clean", "gamemode-gpu"}
# Rotas exclusivas do Pro (gestão de arranque de OUTROS programas).
PRO_ROUTES = {"/api/startup-items", "/api/startup/item"}


def _pro_block():
    return {"ok": False, "pro": True,
            "error": "Função Pro. Ative uma licença Pro ou VIP nas Definições."}

JOB_LABELS = {
    "scan": "A analisar o sistema…",
    "search": "A procurar drivers verificados na Microsoft…",
    "install": "A descarregar e instalar drivers…",
    "backup": "A fazer backup dos drivers…",
    "restore-point": "A criar ponto de restauro…",
    "optimize": "Otimização automática em curso…",
    "app-update": "A transferir a nova versão…",
    "cleaner-scan": "A analisar ficheiros a limpar…",
    "cleaner-clean": "A limpar…",
    "opensource-update": "A atualizar pelo banco open source (pode demorar)…",
    "catalog-search": "A procurar no Microsoft Update Catalog…",
    "catalog-install": "A transferir e instalar do catálogo…",
    "repair-scan": "A vasculhar o sistema (BSOD e dispositivos)…",
    "repair-system": "A verificar e reparar ficheiros do sistema (pode demorar)…",
    "repair-sound": "A reparar o som…",
    "repair-graphics": "A reparar a gráfica…",
    "repair-network": "A reparar a rede…",
    "repair-enable-dumps": "A ativar o registo de ecrãs azuis…",
    "sensors": "A ler sensores…",
    "driver-list-backups": "A procurar cópias de segurança…",
    "driver-backup": "A copiar os drivers (pode demorar)…",
    "driver-restore": "A restaurar os drivers da cópia…",
    "vendor-scan": "A procurar drivers dos fabricantes…",
    "gamemode-status": "A ler o estado do Modo Gamer…",
    "gamemode-set": "A aplicar a definição…",
    "gamemode-apply": "A ativar o Modo Gamer…",
    "gamemode-revert": "A repor as definições…",
    "gamemode-freemem": "A libertar memória…",
    "gamemode-clean": "A limpar temporários…",
    "gamemode-gpu": "A ler a GPU…",
}


def _run_job(job_id, kind, payload):
    with _jobs_lock:
        _jobs[job_id]["state"] = "running"
        _jobs[job_id]["message"] = JOB_LABELS.get(kind, "A processar…")
    try:
        result = JOB_RUNNERS[kind](payload)
        with _jobs_lock:
            _jobs[job_id]["state"] = "done"
            _jobs[job_id]["result"] = result
            _jobs[job_id]["message"] = "Concluído"
    except Exception as exc:  # noqa: BLE001
        with _jobs_lock:
            _jobs[job_id]["state"] = "error"
            _jobs[job_id]["result"] = {"ok": False, "error": str(exc)}
            _jobs[job_id]["message"] = "Erro"


def start_job(kind, payload):
    job_id = uuid.uuid4().hex[:12]
    with _jobs_lock:
        _jobs[job_id] = {"id": job_id, "kind": kind, "state": "queued",
                         "message": "Na fila…", "result": None}
    t = threading.Thread(target=_run_job, args=(job_id, kind, payload), daemon=True)
    t.start()
    return job_id


def get_job(job_id):
    with _jobs_lock:
        return dict(_jobs.get(job_id, {})) or None


# ----------------------------------------------------------------------------
# HTTP handler
# ----------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "DriverForge/1.0"

    def log_message(self, *args):  # silencioso
        pass

    # --- helpers ---
    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}

    def _serve_static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        rel = path.lstrip("/").replace("..", "")
        full = os.path.normpath(os.path.join(FRONTEND, rel))
        if not full.startswith(FRONTEND) or not os.path.isfile(full):
            self.send_error(404, "Not found")
            return
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        with open(full, "rb") as fh:
            data = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # --- GET ---
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/sysinfo":
            self._send_json(core.system_info())
            return
        if path == "/api/admin":
            self._send_json({"ok": True, "isAdmin": core.is_admin()})
            return
        if path == "/api/app-info":
            self._send_json(updater.app_info())
            return
        if path == "/api/app-update":
            self._send_json(updater.check_update())
            return
        if path == "/api/license":
            self._send_json(licensing.status())
            return
        if path == "/api/startup":
            self._send_json(startup.status())
            return
        if path == "/api/startup-items":
            if not licensing.is_pro():
                self._send_json(_pro_block())
                return
            self._send_json(startup.list_startup_items())
            return
        if path == "/api/source/opensource":
            self._send_json(opensource.info())
            return
        if path.startswith("/api/jobs/"):
            job_id = path.rsplit("/", 1)[-1]
            job = get_job(job_id)
            if job is None:
                self._send_json({"ok": False, "error": "Job não encontrado"}, 404)
            else:
                self._send_json({"ok": True, "job": job})
            return
        if path.startswith("/api/"):
            self._send_json({"ok": False, "error": "Rota desconhecida"}, 404)
            return
        self._serve_static(path)

    # --- POST ---
    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/jobs":
            payload = self._read_body()
            kind = payload.get("kind")
            if kind not in JOB_RUNNERS:
                self._send_json({"ok": False, "error": "Tipo de job inválido"}, 400)
                return
            if kind in PRO_JOBS and not licensing.is_pro():
                self._send_json(_pro_block())
                return
            job_id = start_job(kind, payload)
            self._send_json({"ok": True, "jobId": job_id})
            return
        if path == "/api/license/activate":
            self._send_json(licensing.activate(self._read_body()))
            return
        if path == "/api/license/deactivate":
            self._send_json(licensing.deactivate(self._read_body()))
            return
        if path == "/api/startup/autostart":
            p = self._read_body()
            self._send_json(startup.set_autostart(bool(p.get("enabled")), bool(p.get("admin"))))
            return
        if path == "/api/startup/always-admin":
            p = self._read_body()
            self._send_json(startup.set_always_admin(bool(p.get("enabled"))))
            return
        if path == "/api/startup/item":
            if not licensing.is_pro():
                self._send_json(_pro_block())
                return
            p = self._read_body()
            self._send_json(startup.set_startup_item(p.get("id"), bool(p.get("enabled"))))
            return
        if path == "/api/shutdown":
            self._send_json({"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        self._send_json({"ok": False, "error": "Rota desconhecida"}, 404)


def find_port(preferred=8777):
    import socket
    for port in range(preferred, preferred + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return preferred


def build_server(port=None):
    port = port or int(os.environ.get("DRIVERFORGE_PORT", 0)) or find_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    return httpd, f"http://127.0.0.1:{port}"


def main():
    httpd, url = build_server()
    print(f"DRIVERFORGE_READY {url}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
