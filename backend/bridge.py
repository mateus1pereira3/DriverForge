"""Ponte nativa pywebview (js_api) — mesma API do servidor, SEM porta local.

A janela nativa chama window.pywebview.api.get(path) / .post(path, body),
que aqui são encaminhados para o mesmo motor e gestor de jobs do server.py.
Assim não há servidor HTTP nem porta TCP à escuta.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server  # noqa: E402  (reutiliza JOB_RUNNERS, start_job, get_job, PRO_*)
from engine import core, updater, startup, opensource  # noqa: E402
from engine import license as licensing  # noqa: E402


class Api:
    """Métodos públicos (get/post) expostos ao JavaScript."""

    def get(self, path):
        p = (path or "").split("?", 1)[0]
        if p == "/api/sysinfo":
            return core.system_info()
        if p == "/api/admin":
            return {"ok": True, "isAdmin": core.is_admin()}
        if p == "/api/app-info":
            return updater.app_info()
        if p == "/api/app-update":
            return updater.check_update()
        if p == "/api/license":
            return licensing.status()
        if p == "/api/startup":
            return startup.status()
        if p == "/api/startup-items":
            if not licensing.is_pro():
                return server._pro_block()
            return startup.list_startup_items()
        if p == "/api/source/opensource":
            return opensource.info()
        if p.startswith("/api/jobs/"):
            job_id = p.rsplit("/", 1)[-1]
            job = server.get_job(job_id)
            if job is None:
                return {"ok": False, "error": "Job não encontrado"}
            return {"ok": True, "job": job}
        return {"ok": False, "error": "Rota desconhecida"}

    def post(self, path, body=None):
        p = (path or "").split("?", 1)[0]
        b = body or {}
        if p == "/api/jobs":
            kind = b.get("kind")
            if kind not in server.JOB_RUNNERS:
                return {"ok": False, "error": "Tipo de job inválido"}
            if kind in server.PRO_JOBS and not licensing.is_pro():
                return server._pro_block()
            return {"ok": True, "jobId": server.start_job(kind, b)}
        if p == "/api/license/activate":
            return licensing.activate(b)
        if p == "/api/license/deactivate":
            return licensing.deactivate(b)
        if p == "/api/startup/autostart":
            return startup.set_autostart(bool(b.get("enabled")), bool(b.get("admin")))
        if p == "/api/startup/always-admin":
            return startup.set_always_admin(bool(b.get("enabled")))
        if p == "/api/startup/item":
            if not licensing.is_pro():
                return server._pro_block()
            return startup.set_startup_item(b.get("id"), bool(b.get("enabled")))
        return {"ok": False, "error": "Rota desconhecida"}
