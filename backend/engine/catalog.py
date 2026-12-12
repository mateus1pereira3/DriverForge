"""Fonte VERIFICADA — Microsoft Update Catalog (usado dentro da app).

Pesquisa drivers assinados (WHQL) no catálogo oficial da Microsoft por nome ou
Hardware ID, mostra os resultados dentro do DriverForge e instala o pacote
escolhido com a ferramenta do próprio Windows (pnputil). É uma fonte diferente
do cliente do Windows Update e frequentemente tem drivers que este não oferece.
"""
import glob
import json
import os
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request

BASE = "https://www.catalog.update.microsoft.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
_NO_WINDOW = 0x08000000


def _get(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()


def search(query):
    query = (query or "").strip()
    if not query:
        return {"ok": False, "error": "Indique um nome de dispositivo ou Hardware ID."}
    try:
        html = _get(BASE + "/Search.aspx?q=" + urllib.parse.quote(query))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Sem ligação ao catálogo: {exc}"}

    results = []
    for mrow in re.finditer(r'<tr id="([0-9a-f\-]{36})_R\d+".*?</tr>', html, re.S):
        block, guid = mrow.group(0), mrow.group(1)

        def cell(n, b=block):
            m = re.search(r'_C%d_R\d+"[^>]*>(.*?)</td>' % n, b, re.S)
            return _text(m.group(1)) if m else ""

        tm = re.search(r"_link'[^>]*>(.*?)</a>", block, re.S)
        size_m = re.search(r'_size">(.*?)</span>', block, re.S)
        cls = cell(3)
        if "driver" not in cls.lower():
            continue
        results.append({
            "id": guid,
            "title": _text(tm.group(1)) if tm else "(sem título)",
            "products": cell(2),
            "classification": cls,
            "updated": cell(4),
            "version": cell(5),
            "size": size_m.group(1).strip() if size_m else "",
        })
    return {"ok": True, "query": query, "count": len(results), "results": results[:40]}


def _download_urls(guid):
    body = json.dumps([{"size": 0, "languages": "", "uidInfo": guid, "updateID": guid}])
    data = urllib.parse.urlencode({"updateIDs": body}).encode("utf-8")
    req = urllib.request.Request(BASE + "/DownloadDialog.aspx", data=data, headers=UA)
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    urls = re.findall(r"url\s*=\s*['\"](https?://[^'\"]+)['\"]", html)
    seen, out = set(), []
    for u in urls:
        if u not in seen and re.search(r"\.(cab|exe|msi|msu|zip)(\?|$)", u, re.I):
            seen.add(u)
            out.append(u)
    return out


def _is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def install(payload):
    guid = (payload or {}).get("id")
    title = (payload or {}).get("title") or guid
    if not guid:
        return {"ok": False, "error": "Sem identificador do driver."}
    try:
        urls = _download_urls(guid)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Falha a obter o download: {exc}"}
    if not urls:
        return {"ok": False, "error": "O catálogo não devolveu um ficheiro para este item."}

    url = urls[0]
    work = tempfile.mkdtemp(prefix="dfcatalog_")
    fname = os.path.basename(urllib.parse.urlparse(url).path) or "driver.bin"
    fpath = os.path.join(work, fname)
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=300) as r, open(fpath, "wb") as f:
            import shutil
            shutil.copyfileobj(r, f)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Falha a transferir o driver: {exc}"}

    low = fname.lower()
    if low.endswith(".cab"):
        if not _is_admin():
            return {"ok": False, "error": "A instalação de drivers requer administrador. "
                    "Ative o arranque como administrador ou reabra a app elevada.",
                    "downloaded": fpath}
        extract = os.path.join(work, "x")
        os.makedirs(extract, exist_ok=True)
        try:
            subprocess.run(["expand", fpath, "-F:*", extract], timeout=120,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           creationflags=_NO_WINDOW)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Falha a extrair o .cab: {exc}"}
        infs = glob.glob(os.path.join(extract, "**", "*.inf"), recursive=True)
        if not infs:
            return {"ok": False, "error": "O pacote não contém ficheiros .inf (talvez seja um instalador próprio)."}
        try:
            p = subprocess.run(["pnputil", "/add-driver",
                                os.path.join(extract, "**", "*.inf").replace("**", "*"),
                                "/install", "/subdirs"],
                               timeout=600, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, creationflags=_NO_WINDOW)
            out = (p.stdout or b"").decode("utf-8", "ignore")
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Falha no pnputil: {exc}"}
        added = len(re.findall(r"published name|added|importado|adicionad", out, re.I))
        return {"ok": True, "message": f"“{title}” instalado a partir do catálogo "
                f"({added or 'os'} pacote(s)).", "detail": out[-800:]}

    # .exe / .msi / .msu — instalador próprio: não executamos silenciosamente.
    return {"ok": True, "installer": fpath,
            "message": f"“{title}” transferido. É um instalador próprio ({fname}); "
            "abra-o para concluir a instalação.",
            "note": "Para sua segurança, instaladores .exe/.msi não correm automaticamente."}
