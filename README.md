# Disputatio

Conector MCP para consultar la [Stanford Encyclopedia of Philosophy](https://plato.stanford.edu/)
como apoyo académico al discutir ideas y argumentos. Proyecto no oficial, sin relación con la SEP.

| Herramienta | Qué hace |
|---|---|
| `buscar` | Entradas por título (en inglés) |
| `indice` | Autor, fechas, apartados y entradas relacionadas |
| `leer` | Un apartado, por fragmentos |
| `citar` | Referencia y enlaces |
| `bibliografia` | Bibliografía, filtrable |

## Respeto a la fuente
- 5 segundos entre peticiones (`robots.txt`); no usa `/search/` ni descarga `/archives/`.
- No guarda ni republica artículos: solo caché en memoria de 10 minutos.
- Los autores conservan el copyright de sus entradas ([condiciones](https://plato.stanford.edu/info.html)).
  Al alumnado, el enlace, no copias.

## Uso
Despliegue en Render con `render.yaml`. El conector queda en `https://<servicio>.onrender.com/mcp`.

Local: `pip install -r requirements.txt && python server.py`. Pruebas: `python -m pytest`.

## Estado
Probado con HTML de ejemplo; falta verificarlo contra la SEP real tras el despliegue.

## Licencia
Código: CC BY-NC-SA 4.0. No cubre el contenido de la SEP.

*Hadrianus Muratellensis me fecit.*
