"""Funções de alto nível do motor: scan, updates, backup, sistema."""
import ctypes
import datetime

from . import psbridge


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def _is_outdated(driver, months=60):
    """Driver "antigo": > N meses E de fabricante não-Microsoft.

    Drivers nativos (inbox) da Microsoft são propositadamente antigos e estão
    corretos, por isso são excluídos — o sinal fiável de atualização vem do
    Windows Update (search_updates)."""
    date = driver.get("driverDate")
    if not date:
        return False
    provider = (driver.get("provider") or driver.get("manufacturer") or "").lower()
    if "microsoft" in provider:
        return False
    try:
        d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        return False
    cutoff = datetime.date.today() - datetime.timedelta(days=months * 30)
    return d < cutoff


def system_info():
    return psbridge.run_ps("sysinfo.ps1", timeout=60)


def scan():
    """Scan combinado: drivers instalados + dispositivos com problemas."""
    drivers = psbridge.run_ps("scan_drivers.ps1", timeout=120)
    devices = psbridge.run_ps("scan_devices.ps1", timeout=90)

    result = {"ok": True, "drivers": [], "devices": {}, "summary": {}}

    if drivers.get("ok"):
        lst = drivers.get("drivers", [])
        for d in lst:
            d["outdated"] = _is_outdated(d)
        result["drivers"] = lst
    else:
        result["ok"] = False
        result["driversError"] = drivers.get("error")

    if devices.get("ok"):
        result["devices"] = devices
    else:
        result["devicesError"] = devices.get("error")

    outdated = sum(1 for d in result["drivers"] if d.get("outdated"))
    unsigned = sum(1 for d in result["drivers"] if d.get("signed") is False)
    problems = devices.get("problemCount", 0) if devices.get("ok") else 0
    total = len(result["drivers"])

    # Pontuação de saúde (0-100): dispositivos com problema pesam mais;
    # antigos/não assinados pesam pouco e com limite, para não distorcer.
    # Se a análise de drivers falhou, NÃO inventamos uma pontuação — fica nula
    # para a interface mostrar o erro em vez de "sistema saudável".
    if not result["ok"]:
        score = None
    else:
        score = 100
        score -= min(problems * 15, 45)
        score -= min(unsigned * 5, 15)
        score -= min(outdated * 1, 20)
        score = max(0, min(100, score))

    result["summary"] = {
        "totalDrivers": total if result["ok"] else None,
        "outdated": outdated,
        "unsigned": unsigned,
        "problemDevices": problems,
        "devicesFailed": not devices.get("ok"),
        "healthScore": score,
        "scannedAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    return result


def search_updates():
    """Procura drivers na fonte pública verificada (Windows Update)."""
    return psbridge.run_ps("search_updates.ps1", timeout=240)


def install_updates(ids=None):
    """Instala drivers selecionados. Requer admin."""
    if not is_admin():
        return {"ok": False, "error": "Precisa de privilégios de administrador.",
                "needsAdmin": True}
    csv = ",".join(ids) if ids else ""
    return psbridge.run_ps("install_updates.ps1", args=["-IdsCsv", csv], timeout=1800)


def backup_drivers(destination=""):
    if not is_admin():
        return {"ok": False, "error": "Precisa de privilégios de administrador.",
                "needsAdmin": True}
    args = ["-Destination", destination] if destination else []
    return psbridge.run_ps("backup_drivers.ps1", args=args, timeout=1800)


def create_restore_point():
    if not is_admin():
        return {"ok": False, "error": "Precisa de privilégios de administrador.",
                "needsAdmin": True}
    return psbridge.run_ps("restore_point.ps1", timeout=300)


def auto_optimize():
    """Modo automático: ponto de restauro → backup → instalar todos os drivers."""
    if not is_admin():
        return {"ok": False, "error": "Precisa de privilégios de administrador.",
                "needsAdmin": True}
    steps = []
    rp = create_restore_point()
    steps.append({"step": "restore-point", "ok": bool(rp.get("ok")),
                  "detail": rp.get("message") or rp.get("error")})
    bk = backup_drivers()
    steps.append({"step": "backup", "ok": bool(bk.get("ok")),
                  "detail": bk.get("destination") or bk.get("error")})

    # Rede de segurança: só instala se houver ponto de restauro OU backup.
    # Se os dois falharem, aborta para não mexer nos drivers sem rede.
    if not (rp.get("ok") or bk.get("ok")):
        steps.append({"step": "install", "ok": False,
                      "detail": "Cancelado: sem ponto de restauro nem backup, "
                                "a instalação automática não avança."})
        return {"ok": False, "aborted": True, "steps": steps,
                "error": "Não foi criada nenhuma rede de segurança "
                         "(ponto de restauro e backup falharam)."}

    inst = install_updates(None)
    steps.append({"step": "install", "ok": bool(inst.get("ok")),
                  "detail": (f"{inst.get('installed', 0)} driver(s)" if inst.get("ok") else inst.get("error"))})
    return {"ok": bool(inst.get("ok")), "steps": steps,
            "rebootRequired": bool(inst.get("rebootRequired"))}
