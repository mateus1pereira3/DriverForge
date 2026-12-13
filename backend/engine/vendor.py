"""Fonte de drivers dos fabricantes, por HTTPS (Catálogo Microsoft Update).

Esta é a segunda fonte fiável do DriverForge: ao contrário do banco open source
(SDIO), NÃO usa BitTorrent, por isso funciona em redes que bloqueiam torrents.
Para cada dispositivo-chave (gráfica, som, rede) procura no Catálogo Microsoft
o driver WHQL assinado mais recente.
"""
import re

from . import catalog, psbridge

_STRIP = re.compile(r"\((?:microsoft|r|tm)\)", re.I)
_CLASS = {"Display": ("display", "Gráfica"),
          "MEDIA": ("sound", "Som"),
          "Net": ("network", "Rede")}


def _clean(name):
    n = _STRIP.sub("", name or "")
    n = re.sub(r"\s{2,}", " ", n).strip(" -")
    return n.strip()


def scan(_payload=None):
    """Enumera gráfica/som/rede (hardware real) e procura no Catálogo Microsoft
    o driver do fabricante mais recente, por HTTPS."""
    dev = psbridge.run_ps("vendor_devices.ps1", timeout=60)
    devices = dev.get("devices", []) if isinstance(dev, dict) else []
    seen = set()
    items = []
    for d in devices:
        name = (d or {}).get("name") or ""
        cat, label = _CLASS.get((d or {}).get("class", ""), (None, None))
        q = _clean(name)
        if not cat or not q or q.lower() in seen:
            continue
        seen.add(q.lower())
        res = []
        try:
            cr = catalog.search(q)
            if cr.get("ok"):
                res = cr.get("results") or []
        except Exception:  # noqa: BLE001
            res = []
        items.append({
            "category": cat,
            "categoryLabel": label,
            "device": name,
            "query": q,
            "match": res[0] if res else None,
            "count": len(res),
        })
    return {"ok": True, "items": items}
