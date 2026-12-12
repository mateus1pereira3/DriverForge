"""Licenciamento do DriverForge (Basic / Pro / VIP).

As licenças são assinadas com Ed25519 pelo gerador do autor. A app traz apenas
a CHAVE PÚBLICA (abaixo) e valida a assinatura — não consegue emitir licenças.

Formato da key:  DF1.<base64url(payload)>.<base64url(assinatura)>
payload = {"email":..., "exp":"lifetime"|"AAAA-MM-DD", "plan":"pro"|"vip", "id":...}

Sem key válida → plano "basic". A verificação Ed25519 é feita em Python puro
(sem dependências) para manter o executável leve.
"""
import base64
import datetime
import hashlib
import json
import os

# Chave pública Ed25519 (32 bytes) correspondente ao gerador de licenças.
_PUB = bytes.fromhex("1126f1cccb03ca21652a9f33b36decfae1520149d9ba9fb48b87f45da204e38e")

# ---------------------------------------------------------------- Ed25519 (verify)
_p = 2 ** 255 - 19
_d = (-121665 * pow(121666, _p - 2, _p)) % _p
_I = pow(2, (_p - 1) // 4, _p)


def _xrec(y):
    xx = (y * y - 1) * pow(_d * y * y + 1, _p - 2, _p) % _p
    x = pow(xx, (_p + 3) // 8, _p)
    if (x * x - xx) % _p != 0:
        x = (x * _I) % _p
    if x % 2:
        x = _p - x
    return x


_By = 4 * pow(5, _p - 2, _p) % _p
_B = [_xrec(_By) % _p, _By % _p]


def _ed(P, Q):
    x1, y1 = P
    x2, y2 = Q
    x3 = (x1 * y2 + x2 * y1) * pow(1 + _d * x1 * x2 * y1 * y2, _p - 2, _p) % _p
    y3 = (y1 * y2 + x1 * x2) * pow(1 - _d * x1 * x2 * y1 * y2, _p - 2, _p) % _p
    return [x3 % _p, y3 % _p]


def _mul(P, e):
    R = [0, 1]
    Q = P
    while e > 0:
        if e & 1:
            R = _ed(R, Q)
        Q = _ed(Q, Q)
        e >>= 1
    return R


def _bit(h, i):
    return (h[i >> 3] >> (i & 7)) & 1


def _oncurve(P):
    x, y = P
    return (-x * x + y * y - 1 - _d * x * x * y * y) % _p == 0


def _decpt(s):
    y = sum(1 << i for i in range(255) if _bit(s, i))
    x = _xrec(y)
    if x & 1 != _bit(s, 255):
        x = _p - x
    P = [x, y]
    if not _oncurve(P):
        raise ValueError("ponto fora da curva")
    return P


def _encpt(P):
    x, y = P
    bits = [(y >> i) & 1 for i in range(255)] + [x & 1]
    return bytes(sum(bits[i * 8 + j] << j for j in range(8)) for i in range(32))


def _ed_verify(sig, msg, pk):
    if len(sig) != 64 or len(pk) != 32:
        return False
    try:
        R = _decpt(sig[:32])
        A = _decpt(pk)
    except Exception:  # noqa: BLE001
        return False
    S = sum(1 << i for i in range(256) if _bit(sig[32:], i))
    hd = hashlib.sha512(_encpt(R) + pk + msg).digest()
    h = sum(1 << i for i in range(512) if _bit(hd, i))
    return _mul(_B, S) == _ed(R, _mul(A, h))


# ---------------------------------------------------------------- licença
def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _store_path():
    base = os.path.join(os.environ.get("LOCALAPPDATA", os.getcwd()), "DriverForge")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "license.key")


_cache = {}


def verify_key(key):
    """Valida a assinatura e a validade. Devolve dict com plan/email/exp/reason."""
    key = (key or "").strip()
    if key in _cache:
        return _cache[key]
    res = {"valid": False, "plan": "basic", "email": "", "exp": "", "reason": ""}
    try:
        parts = key.split(".")
        if len(parts) != 3 or parts[0] != "DF1":
            res["reason"] = "Formato de chave inválido."
            return res
        raw = _unb64(parts[1])
        sig = _unb64(parts[2])
        if not _ed_verify(sig, raw, _PUB):
            res["reason"] = "Assinatura inválida (chave não emitida por nós)."
            return res
        payload = json.loads(raw.decode("utf-8"))
        plan = payload.get("plan", "")
        if plan not in ("pro", "vip"):
            res["reason"] = "Plano desconhecido."
            return res
        exp = payload.get("exp", "lifetime")
        if exp != "lifetime":
            try:
                if datetime.date.today() > datetime.date.fromisoformat(exp):
                    res.update(reason=f"Licença expirada em {exp}.", exp=exp,
                               email=payload.get("email", ""), plan=plan)
                    return res
            except ValueError:
                res["reason"] = "Data de validade inválida."
                return res
        res.update(valid=True, plan=plan, email=payload.get("email", ""),
                   exp=exp, reason="")
    except Exception as exc:  # noqa: BLE001
        res["reason"] = f"Erro a ler a chave: {exc}"
    _cache[key] = res
    return res


def _load_stored():
    path = _store_path()
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def tier():
    """'basic' | 'pro' | 'vip' a partir da licença guardada."""
    v = verify_key(_load_stored())
    return v["plan"] if v["valid"] else "basic"


def is_pro():
    return tier() in ("pro", "vip")


def status(_payload=None):
    key = _load_stored()
    v = verify_key(key)
    t = v["plan"] if v["valid"] else "basic"
    return {
        "ok": True,
        "tier": t,
        "pro": t in ("pro", "vip"),
        "plan": v["plan"] if v["valid"] else "basic",
        "email": v.get("email", ""),
        "exp": v.get("exp", ""),
        "activated": bool(key) and v["valid"],
        "reason": v.get("reason", "") if key and not v["valid"] else "",
    }


def activate(payload):
    key = (payload or {}).get("key", "").strip()
    v = verify_key(key)
    if not v["valid"]:
        return {"ok": False, "error": v.get("reason") or "Licença inválida."}
    try:
        with open(_store_path(), "w", encoding="utf-8") as fh:
            fh.write(key)
    except OSError as exc:
        return {"ok": False, "error": f"Não foi possível guardar a licença: {exc}"}
    return {"ok": True, **status()}


def deactivate(_payload=None):
    try:
        path = _store_path()
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass
    return {"ok": True, **status()}
