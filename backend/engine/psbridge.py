"""Ponte segura para executar scripts PowerShell e obter JSON."""
import json
import os
import subprocess
import sys

_BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)
import paths  # noqa: E402

PS_DIR = paths.ps_dir()


def _powershell_exe():
    # Usa Windows PowerShell 5.1 (sempre presente); cai para 'pwsh' se existir.
    return "powershell"


def run_ps(script, args=None, timeout=180):
    """Executa um script .ps1 e devolve o dict JSON que ele imprime."""
    path = os.path.join(PS_DIR, script)
    if not os.path.isfile(path):
        return {"ok": False, "error": f"Script não encontrado: {script}"}

    cmd = [
        _powershell_exe(),
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy", "Bypass",
        "-File", path,
    ]
    if args:
        cmd.extend(str(a) for a in args)

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Tempo esgotado ({timeout}s) em {script}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Falha ao executar {script}: {exc}"}

    out = (proc.stdout or "").strip()
    if not out:
        err = (proc.stderr or "").strip()
        return {"ok": False, "error": err or f"Sem saída de {script}"}

    return _parse_json(out, script)


def _parse_json(out, script):
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        # Pode haver avisos antes do JSON — tenta o último bloco { ... }.
        start = out.find("{")
        end = out.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(out[start:end + 1])
            except json.JSONDecodeError:
                pass
        return {"ok": False, "error": f"JSON inválido de {script}", "raw": out[:500]}
