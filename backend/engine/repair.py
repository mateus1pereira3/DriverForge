"""Reparações do sistema: diagnóstico de ecrãs azuis (BSOD) e correção de
problemas comuns de som, gráfica e rede.

Cada correção precisa de administrador. Nada é feito sem o utilizador pedir.
"""
import subprocess

from . import core, psbridge

NO_WINDOW = 0x08000000
_PS = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass"]


def _run(cmd, timeout=120):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, creationflags=NO_WINDOW)
        return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
    except subprocess.TimeoutExpired:
        return 1, "(tempo limite excedido)"
    except Exception as exc:  # noqa: BLE001
        return 1, str(exc)


def _need_admin():
    return {"ok": False, "needsAdmin": True,
            "error": "Esta reparação precisa de administrador. Reabra o "
                     "DriverForge como administrador."}


def scan(_payload=None):
    """Vasculha BSODs, minidumps, encerramentos inesperados e o estado dos
    dispositivos de som, gráfica e rede."""
    return psbridge.run_ps("diagnose.ps1", timeout=120)


def fix_system(_payload=None):
    """Verifica e repara ficheiros do sistema (SFC + DISM). Pode demorar."""
    if not core.is_admin():
        return _need_admin()
    steps = []
    rc, out = _run(["sfc", "/scannow"], timeout=2400)
    low = out.lower()
    if "no integrity violations" in low or "não encontrou nenhuma violação" in low:
        d = "Sem ficheiros de sistema corrompidos."
    elif "unable to fix" in low or "não foi possível reparar" in low:
        d = "Encontrou problemas que não conseguiu reparar sozinho."
    elif "repaired" in low or "reparou" in low:
        d = "Encontrou e reparou ficheiros de sistema."
    else:
        d = "Verificação concluída."
    steps.append({"step": "sfc", "ok": rc == 0, "detail": d})

    rc2, out2 = _run(["dism", "/online", "/cleanup-image", "/restorehealth"],
                     timeout=2400)
    low2 = out2.lower()
    if ("completed successfully" in low2 or "concluída com êxito" in low2
            or "operação foi concluída" in low2):
        d2 = "Imagem do Windows íntegra/reparada."
    else:
        d2 = "DISM terminou (ver detalhe)."
    steps.append({"step": "dism", "ok": rc2 == 0, "detail": d2})

    return {"ok": True, "steps": steps,
            "message": "Verificação de ficheiros do sistema concluída.",
            "detail": (out[-500:] + "\n---\n" + out2[-500:]).strip()}


def fix_sound(_payload=None):
    """Reinicia os serviços de áudio e recarrega os dispositivos de som."""
    if not core.is_admin():
        return _need_admin()
    log = []
    rc, _ = _run(["net", "stop", "AudioEndpointBuilder", "/y"], timeout=90)
    log.append(f"parar áudio: {'ok' if rc == 0 else 'rc' + str(rc)}")
    rc, _ = _run(["net", "start", "Audiosrv"], timeout=90)
    log.append(f"iniciar áudio: {'ok' if rc == 0 else 'rc' + str(rc)}")
    rc, o = _run(_PS + ["-Command",
                 "Get-PnpDevice -Class MEDIA -Status OK | ForEach-Object { "
                 "Disable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false; "
                 "Start-Sleep -Milliseconds 400; "
                 "Enable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false }; 'ok'"],
                 timeout=120)
    log.append(f"recarregar dispositivos de som: {'ok' if rc == 0 else 'rc' + str(rc)}")
    return {"ok": True,
            "message": "Serviços de áudio reiniciados e dispositivos de som recarregados.",
            "detail": "\n".join(log)}


def fix_graphics(_payload=None):
    """Reinicia o adaptador gráfico (o ecrã pode piscar por instantes)."""
    if not core.is_admin():
        return _need_admin()
    rc, o = _run(_PS + ["-Command",
                 "Get-PnpDevice -Class Display -Status OK | ForEach-Object { "
                 "Disable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false; "
                 "Start-Sleep -Milliseconds 800; "
                 "Enable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false }; 'ok'"],
                 timeout=120)
    return {"ok": rc == 0,
            "message": "Placa gráfica reiniciada (o ecrã pode ter piscado).",
            "detail": o[-400:] if rc != 0 else "Adaptador(es) gráfico(s) reiniciado(s)."}


def fix_network(_payload=None):
    """Repõe a pilha de rede (Winsock/IP), limpa o DNS e renova o IP."""
    if not core.is_admin():
        return _need_admin()
    log = []
    for cmd, label in [
        (["ipconfig", "/flushdns"], "limpar DNS"),
        (["netsh", "winsock", "reset"], "repor Winsock"),
        (["netsh", "int", "ip", "reset"], "repor IP"),
        (["ipconfig", "/release"], "libertar IP"),
        (["ipconfig", "/renew"], "renovar IP"),
    ]:
        rc, _o = _run(cmd, timeout=120)
        log.append(f"{label}: {'ok' if rc == 0 else 'rc' + str(rc)}")
    return {"ok": True, "rebootRecommended": True,
            "message": "Rede reposta (Winsock/IP), DNS limpo e IP renovado. "
                       "Reinicie o PC para concluir.",
            "detail": "\n".join(log)}
