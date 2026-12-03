"""Disputatio: conector MCP para la Stanford Encyclopedia of Philosophy.

Hadrianus Muratellensis me fecit. CC BY-NC-SA 4.0.
"""
import datetime
import os

import uvicorn
from mcp.server import MCPServer
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, PlainTextResponse

import sep

PAGE = 6000

mcp = MCPServer("Disputatio", instructions=(
    "Apoyo académico para discutir argumentos filosóficos con la Stanford Encyclopedia of Philosophy. "
    "Orden: buscar (términos en inglés) → indice → leer solo el apartado necesario. "
    "Al responder, distingue lo que dice la entrada de lo que añades tú, cita autor, apartado y URL, "
    "y no copies ni traduzcas apartados enteros: resume y remite al enlace. "
    "Al reconstruir un argumento, expón premisas, conclusión, objeciones y réplicas. "
    "Si una herramienta falla, dilo; no atribuyas a la SEP nada que no hayas leído."))


@mcp.tool()
def buscar(consulta: str, limite: int = 10) -> str:
    """Busca entradas por título en el índice de la SEP. Usa términos en inglés."""
    res = sep.search(consulta, max(1, min(limite, 25)))
    if not res:
        return "Sin resultados en los títulos. Prueba un término más general o un sinónimo en inglés."
    return "\n".join(f"{slug} — {title}" for slug, title in res)


@mcp.tool()
def indice(entrada: str) -> str:
    """Autor, fechas, apartados (con su extensión) y entradas relacionadas."""
    e = sep.entry(entrada)
    lines = [e["title"], ", ".join(e["authors"]), e["pubinfo"], e["url"], ""]
    lines += [f"{'  ' * (s['level'] - 2)}{s['id']} {s['title']} ({len(s['text'])} car.)" for s in e["sections"]]
    if e["related"]:
        lines += ["", "Relacionadas: " + ", ".join(slug for slug, _ in e["related"])]
    return "\n".join(lines)


@mcp.tool()
def leer(entrada: str, apartado: str, desde: int = 0) -> str:
    """Lee un apartado (número que da `indice`; 0 = preámbulo), por fragmentos."""
    e = sep.entry(entrada)
    text = sep.section(e, apartado)
    start = max(0, desde)
    end = start + PAGE
    tail = f"\n\n[Continúa: desde={end}; total {len(text)}]" if end < len(text) else ""
    return f"{e['title']} — {e['url']}\n\n{text[start:end]}{tail}"


@mcp.tool()
def citar(entrada: str) -> str:
    """Referencia bibliográfica de una entrada."""
    e = sep.entry(entrada)
    ed = sep.edition(datetime.date.today())
    return (f"Autoría: {'; '.join(e['authors']) or 'no detectada'}\n"
            f"Título: {e['title']}\n{e['pubinfo']}\n"
            "En: Stanford Encyclopedia of Philosophy, eds. Edward N. Zalta y Uri Nodelman.\n"
            f"URL viva: {e['url']}\n"
            f"Edición fija (sin comprobar): {sep.BASE}archives/{ed}/entries/{e['slug']}/\n"
            "La edición fija puede no recoger revisiones posteriores a su cierre.")


@mcp.tool()
def bibliografia(entrada: str, filtro: str = "", desde: int = 0) -> str:
    """Bibliografía de una entrada, filtrable por autor o palabra; 20 referencias por vez."""
    e = sep.entry(entrada)
    refs = [r for r in e["bibliography"] if sep.norm(filtro) in sep.norm(r)]
    if not refs:
        return "No hay referencias que coincidan."
    start = max(0, desde)
    tail = f"\n[Más: desde={start + 20}; total {len(refs)}]" if start + 20 < len(refs) else ""
    return "\n".join(f"- {r}" for r in refs[start:start + 20]) + tail


@mcp.custom_route("/", methods=["GET"])
async def health(_):
    return PlainTextResponse("Disputatio: conector MCP en /mcp")


def _diagnostico() -> dict:
    """Comprueba la lectura de la SEP con una entrada fija; solo devuelve recuentos."""
    try:
        res = sep.search("free will", 5)
        e = sep.entry("freewill")
        return {"busqueda": [slug for slug, _ in res], "titulo": e["title"], "autoria": e["authors"],
                "publicacion": e["pubinfo"][:200],
                "apartados": [[s["id"], s["title"], len(s["text"])] for s in e["sections"]],
                "referencias": len(e["bibliography"]), "relacionadas": len(e["related"])}
    except sep.SepError as err:
        return {"error": str(err)}


@mcp.custom_route("/diagnostico", methods=["GET"])
async def diagnostico(_):
    return JSONResponse(await run_in_threadpool(_diagnostico))


app = mcp.streamable_http_app(host="0.0.0.0", stateless_http=True, json_response=True)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
