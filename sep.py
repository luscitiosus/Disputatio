"""Lectura de la Stanford Encyclopedia of Philosophy (SEP), bajo demanda.

Respeta robots.txt: 5 s entre peticiones; no usa /search/ ni descarga /archives/.
No guarda artículos en disco (solo caché en memoria de 10 minutos).

Hadrianus Muratellensis me fecit. CC BY-NC-SA 4.0.
"""
import datetime
import re
import threading
import time
import unicodedata
from urllib.parse import urljoin

import httpx2
from bs4 import BeautifulSoup
from mcp.server.mcpserver.exceptions import ToolError

BASE = "https://plato.stanford.edu/"
DELAY, TTL, MAX_CACHE = 5.0, 600, 20
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

_cache: dict = {}
_lock = threading.Lock()
_last = 0.0


class SepError(ToolError):
    pass


def fetch(path: str) -> str:
    global _last
    with _lock:
        hit = _cache.get(path)
        if hit and time.monotonic() - hit[0] < TTL:
            return hit[1]
        time.sleep(max(0.0, DELAY - (time.monotonic() - _last)))
        try:
            r = httpx2.get(urljoin(BASE, path), timeout=30, follow_redirects=True,
                           headers={"User-Agent": "Disputatio/0.1 (+https://github.com/luscitiosus/Disputatio)"})
        except httpx2.HTTPError as e:
            raise SepError(f"No se pudo conectar con la SEP: {e}") from e
        finally:
            _last = time.monotonic()
        if r.status_code != 200:
            raise SepError(f"La SEP respondió {r.status_code} para {path}")
        if len(_cache) >= MAX_CACHE:
            del _cache[min(_cache, key=lambda k: _cache[k][0])]
        _cache[path] = (time.monotonic(), r.text)
        return r.text


def slug_of(entry: str) -> str:
    s = entry.strip().lower()
    m = re.search(r"/entries/([a-z0-9-]+)", s)
    s = m.group(1) if m else s.strip("/")
    if not SLUG.match(s):
        raise SepError("Identificador no válido: usa el que devuelve `buscar` (p. ej. 'freewill').")
    return s


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def own_text(li) -> str:
    """Texto de un <li> sin contar sus sublistas."""
    parts = []
    for c in li.children:
        if getattr(c, "name", None) in ("ul", "ol"):
            continue
        parts.append(c.get_text(" ") if hasattr(c, "get_text") else str(c))
    return clean(" ".join(parts))


def parse_contents(html: str) -> dict:
    """slug -> conjunto de rótulos del índice general."""
    out: dict = {}
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        m = re.search(r"(?:^|/)entries/([a-z0-9-]+)/?$", a["href"])
        if not m:
            continue
        label = clean(a.get_text(" "))
        li = a.find_parent("li")
        parent = li.find_parent("li") if li else None
        if parent:
            head = re.split(r"\s*[\[(—]", own_text(parent))[0].strip(" :,")
            if head and norm(head) not in norm(label):
                label = f"{head}: {label}"
        out.setdefault(m.group(1), set()).add(label)
    return out


def search(query: str, limit: int = 10) -> list:
    words = [w for w in re.findall(r"[a-z0-9]+", norm(query)) if w not in {"the", "of", "and", "a", "in", "on"}]
    if not words:
        raise SepError("Escribe al menos una palabra (en inglés).")
    index = parse_contents(fetch("contents.html"))
    if not index:
        raise SepError("No se pudo leer el índice de la SEP (¿ha cambiado su formato?).")
    scored = []
    for slug, labels in index.items():
        hay = norm(" ".join(labels) + " " + slug)
        n = sum(w in hay for w in words)
        if n:
            label = min(labels, key=lambda t: (-sum(w in norm(t) for w in words), len(t)))
            scored.append((-n, len(label), label, slug))
    return [(slug, label) for _, _, label, slug in sorted(scored)[:limit]]


def entry(name: str) -> dict:
    slug = slug_of(name)
    soup = BeautifulSoup(fetch(f"entries/{slug}/"), "html.parser")
    main = soup.find(id="main-text")
    h1 = soup.find("h1")
    if main is None or h1 is None:
        raise SepError("La página no tiene el formato esperado de una entrada de la SEP.")
    for tag in soup(["script", "style"]):
        tag.decompose()

    sections = []
    pre = soup.find(id="preamble")
    if pre:
        sections.append({"id": "0", "title": "Preamble", "level": 2, "text": clean(pre.get_text(""))})
    current = None
    for el in main.find_all(["h2", "h3", "h4", "p", "li", "blockquote", "pre", "table", "dt", "dd"]):
        if el.name in ("h2", "h3", "h4"):
            title = clean(el.get_text(""))
            m = re.match(r"^(\d+(?:\.\d+)*)\.?\s+(.*)$", title)
            current = {"id": m.group(1) if m else f"s{len(sections)}",
                       "title": m.group(2) if m else title, "level": int(el.name[1]), "text": ""}
            sections.append(current)
        elif not el.find_parent(["li", "blockquote", "table", "dd", "p"]):
            if current is None:
                current = {"id": "1", "title": "Texto", "level": 2, "text": ""}
                sections.append(current)
            text = clean(el.get_text(""))
            if text:
                current["text"] += ("- " if el.name == "li" else "") + text + "\n\n"

    def meta(n):
        return [t["content"].strip() for t in soup.find_all("meta", attrs={"name": n}) if t.get("content")]

    pub = soup.find(id="pubinfo")
    bib = soup.find(id="bibliography")
    related = soup.find(id="related-entries")
    return {
        "slug": slug,
        "url": f"{BASE}entries/{slug}/",
        "title": clean(h1.get_text("")),
        "authors": meta("DC.creator") or meta("citation_author"),
        "pubinfo": clean(pub.get_text("")) if pub else "",
        "sections": sections,
        "bibliography": [clean(li.get_text("")) for li in bib.find_all("li") if not li.find("li")] if bib else [],
        "related": [(m.group(1), clean(a.get_text(""))) for a in related.find_all("a", href=True)
                    if (m := re.search(r"\.\./([a-z0-9-]+)/", a["href"]))] if related else [],
    }


def section(e: dict, sid: str) -> str:
    """Apartado pedido junto con sus subapartados."""
    secs = e["sections"]
    sid = sid.strip().rstrip(".")
    for i, s in enumerate(secs):
        if s["id"] == sid:
            block = [s]
            for t in secs[i + 1:]:
                if t["level"] <= s["level"]:
                    break
                block.append(t)
            return "\n".join(f"## {b['id']} {b['title']}\n\n{b['text']}" for b in block).strip()
    raise SepError(f"No existe el apartado '{sid}'. Consulta `indice`.")


def edition(today: datetime.date) -> str:
    """Última edición trimestral fija (21 de marzo, junio, septiembre y diciembre)."""
    md = (today.month, today.day)
    for start, name in (((12, 21), "win"), ((9, 21), "fall"), ((6, 21), "sum"), ((3, 21), "spr")):
        if md >= start:
            return f"{name}{today.year}"
    return f"win{today.year - 1}"
