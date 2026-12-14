#!/usr/bin/env python3
"""Normativa con el diseño común · Uri Ros · Marina Civil 2027.

Descarga del BOE (API de datos abiertos, legislación consolidada) el tramo de cada
norma que pide el epígrafe y lo maqueta con la misma portada y tipografía que los
temas. Qué tramo corresponde a cada tema está en contenidos/normativa.json:

  "E001": [{"boe": "BOE-A-2014-7877", "desde": "tpreliminar", "hasta": "a55",
            "alcance": "Título preliminar y título I (arts. 1 a 55)", "archivo": "LNM_Tit_Preliminar_y_Tit_I"}]

«desde» y «hasta» son identificadores de bloque del BOE (a1, ti, cii-2, dfprimera…).
Uso (desde la raíz del repositorio):
  python3 contenidos/normativa.py E001 C006 …     # o: todos
  python3 contenidos/normativa.py --buscar "638/2007"          # localizar una norma
  python3 contenidos/normativa.py --indice BOE-A-2007-10951    # ver sus bloques (títulos, capítulos, artículos)
"""

import datetime as dt
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from maquetar import RAIZ, documento, imprimir  # noqa: E402

API = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{id}/{que}"
CONFIG = Path(__file__).resolve().parent / "normativa.json"
CACHE = Path(__file__).resolve().parent / ".cache_boe"
BLOQUES = {"C": ("comunes", "Materias Comunes"), "E": ("especificas", "Materias Específicas")}

CSS_LEY = """
body { font-size: 10.2pt; line-height: 1.5; }
.ley h2 { margin-top: 18px; }
.ley .tit { text-align: center; font: 700 10.4pt/1.35 "Inter", sans-serif; color: var(--azul);
            text-transform: uppercase; letter-spacing: .05em; margin: 16px 0 2px; break-after: avoid; }
.ley .subtit { text-align: center; font: 600 9.8pt/1.35 "Inter", sans-serif; color: var(--azul2); margin: 0 0 10px; break-after: avoid; }
.ley .art { font: 700 10pt/1.35 "Inter", sans-serif; color: var(--azul); margin: 12px 0 4px; break-after: avoid; }
.ley p { text-align: justify; margin: 0 0 6px; }
.ley .nota { font: italic 8.2pt/1.4 "Inter", sans-serif; color: var(--gris); margin: 2px 0 8px; }
.ley table { border-collapse: collapse; width: 100%; font-size: 8.8pt; margin: 6px 0 10px; break-inside: avoid; }
.ley td, .ley th { border: 1px solid #cfd8e3; padding: 3px 5px; vertical-align: top; }
"""

CLASES_TITULO = {"titulo_num", "capitulo_num", "seccion", "libro_num", "parte_num", "anexo_num", "titulo",
                 "capitulo", "libro", "parte", "anexo"}
CLASES_SUBTITULO = {"titulo_tit", "capitulo_tit", "seccion_tit", "libro_tit", "parte_tit", "anexo_tit", "subseccion"}


def _get(url, cache):
    CACHE.mkdir(exist_ok=True)
    f = CACHE / cache
    if f.exists():
        return f.read_bytes()
    req = urllib.request.Request(url, headers={"Accept": "application/xml", "User-Agent": "marina-civil-estudio"})
    with urllib.request.urlopen(req, timeout=120) as r:
        datos = r.read()
    f.write_bytes(datos)
    return datos


def metadatos(boe):
    raiz = ET.fromstring(_get(API.format(id=boe, que="metadatos"), f"{boe}_meta.xml"))
    m = raiz.find("data/metadatos")
    return {h.tag: (h.text or "").strip() for h in m}


def bloques(boe):
    """[(id, elemento <version> vigente)] en el orden del BOE."""
    raiz = ET.fromstring(_get(API.format(id=boe, que="texto"), f"{boe}_texto.xml"))
    salida = []
    for b in raiz.iter("bloque"):
        versiones = b.findall("version")
        if versiones:
            salida.append((b.get("id"), versiones[-1]))  # la última versión es la vigente
    return salida


def _texto(el):
    return html.escape("".join(el.itertext()).strip())


def bloque_html(version):
    trozos = []
    for el in version:
        clase = el.get("class", "")
        if el.tag == "table":
            trozos.append(ET.tostring(el, encoding="unicode", method="html"))
        elif el.tag != "p":
            continue
        elif clase in ("articulo",):
            trozos.append(f'<div class="art">{_texto(el)}</div>')
        elif clase in CLASES_TITULO:
            trozos.append(f'<div class="tit">{_texto(el)}</div>')
        elif clase in CLASES_SUBTITULO:
            trozos.append(f'<div class="subtit">{_texto(el)}</div>')
        elif clase.startswith("nota"):
            trozos.append(f'<p class="nota">{_texto(el)}</p>')
        elif _texto(el):
            trozos.append(f"<p>{_texto(el)}</p>")
    return "\n".join(trozos)


NIVEL = [("lib", 0), ("l", 0), ("par", 0), ("t", 1), ("c", 2), ("ss", 4), ("s", 3)]


def _nivel(bid):
    """Nivel jerárquico de un encabezado (libro 0, título 1, capítulo 2, sección 3…); None si no lo es."""
    if re.match(r"^(a\d|d[aftd]|an|preambulo|firma|no|texto|co|aunico)", bid):
        return None
    for pref, n in NIVEL:
        if bid.startswith(pref):
            return n
    return None


def tramo(boe, desde, hasta=None, antes=None):
    """Bloques de «desde» a «hasta» (incluido) o hasta justo antes de «antes».

    Antepone los encabezados superiores (libro, título…) que dan contexto al tramo.
    """
    lista = bloques(boe)
    ids = [i for i, _ in lista]
    if desde == "tpreliminar" and desde not in ids:   # normas sin título preliminar: desde el principio del articulado
        desde = next(i for i in ids if i not in ("no", "preambulo", "texto", "co", "firma", "encabezado"))
    for clave in filter(None, (desde, hasta, antes)):
        if clave not in ids:
            raise ValueError(f"{boe}: no existe el bloque «{clave}»")
    a = ids.index(desde)
    b = ids.index(hasta) + 1 if hasta else (ids.index(antes) if antes else len(ids))
    contexto, nivel = [], _nivel(desde)
    nivel = 99 if nivel is None else nivel
    for i in range(a - 1, -1, -1):
        n = _nivel(ids[i])
        if n is not None and n < nivel:
            contexto.insert(0, lista[i])
            nivel = n
    return contexto + lista[a:b]


def fecha(aaaammdd):
    s = aaaammdd[:8]
    return f"{s[6:8]}/{s[4:6]}/{s[0:4]}" if len(s) == 8 else aaaammdd


def generar(codigo, piezas, temario):
    tipo, nombre_bloque = BLOQUES[codigo[0]]
    epigrafe = temario[tipo].get(str(int(codigo[1:])), "")
    for n, pieza in enumerate(piezas):
        meta = metadatos(pieza["boe"])
        tramos = pieza.get("tramos") or [[pieza["desde"], None, pieza["hasta"]]]
        seleccion = []
        for tr in tramos:  # [desde, antes] o [desde, None, hasta]
            if len(tr) == 2 and tr[0] == tr[1]:          # un único bloque
                seleccion += tramo(pieza["boe"], tr[0], hasta=tr[0])
            else:
                seleccion += tramo(pieza["boe"], tr[0], antes=tr[1] if len(tr) > 1 else None,
                                   hasta=tr[2] if len(tr) > 2 else None)
        cuerpo = "\n".join(bloque_html(v) for _, v in seleccion)
        ultima = max(v.get("fecha_publicacion", "") for _, v in seleccion)
        filas = [
            ("Epígrafe", epigrafe, "epi"),
            ("Norma", f'{meta["titulo"]} ({pieza["boe"]})', ""),
            ("Contenido", pieza["alcance"], ""),
            ("Versión", f'Texto consolidado del BOE · última modificación de este tramo: {fecha(ultima)} · '
                        f'consultado el {dt.date.today():%d/%m/%Y}', ""),
            ("Fuente", meta.get("url_html_consolidada", ""), ""),
        ]
        titulo = re.sub(r"\.$", "", meta["titulo"])
        pagina = documento(codigo, nombre_bloque, titulo, filas, f'<div class="ley">{cuerpo}</div>', CSS_LEY)
        sub = pieza.get("sub", f"{n:02d}")
        destino = RAIZ / "materiales" / tipo / "pdfs" / f"{codigo}_{sub}_{pieza['archivo']}_Normativa.pdf"
        imprimir(pagina, destino, codigo, pieza.get("pie", titulo))
        print(f"{codigo}: {pieza['boe']} {len(seleccion)} bloques → "
              f"{destino.relative_to(RAIZ)}")


def buscar(texto):
    q = json.dumps({"query": {"query_string": {"query": f'numero_oficial:"{texto}" OR titulo:({texto})'}},
                    "sort": [{"fecha_publicacion": "desc"}]})
    url = API.split("/id/")[0] + "?" + urllib.parse.urlencode({"query": q, "limit": 8})
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "marina-civil-estudio"})
    with urllib.request.urlopen(req, timeout=60) as r:
        for d in json.load(r).get("data", []):
            print(d["identificador"], "|", d["titulo"][:150], "| derogada" if d.get("estatus_derogacion") == "S" else "")


def indice(boe):
    raiz = ET.fromstring(_get(API.format(id=boe, que="texto/indice"), f"{boe}_indice.xml"))
    for b in raiz.iter("bloque"):
        print(f'{b.findtext("id"):<16} {b.findtext("titulo") or ""}')


ENLACES = RAIZ / "data" / "normativa_enlaces.json"


def guardar_enlaces(codigo, piezas):
    """data/normativa_enlaces.json: enlaces oficiales del BOE de cada tema, para la web."""
    todos = json.loads(ENLACES.read_text(encoding="utf-8")) if ENLACES.exists() else {}
    lista = []
    for pieza in piezas:
        meta = metadatos(pieza["boe"])
        lista.append({"titulo": re.sub(r"\.$", "", meta["titulo"]), "boe": pieza["boe"],
                      "alcance": pieza["alcance"], "url": meta.get("url_html_consolidada")
                      or f"https://www.boe.es/buscar/act.php?id={pieza['boe']}"})
    todos[codigo] = lista
    ENLACES.write_text(json.dumps(dict(sorted(todos.items())), ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if sys.argv[1:2] == ["--buscar"]:
        return buscar(" ".join(sys.argv[2:]))
    if sys.argv[1:2] == ["--indice"]:
        return indice(sys.argv[2])
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    temario = json.loads((RAIZ / "data" / "temario.json").read_text(encoding="utf-8"))
    args = [a.upper() for a in sys.argv[1:]]
    if not args or args == ["TODOS"]:
        args = sorted(config)
    if args == ["--ENLACES"]:
        for codigo in sorted(config):
            guardar_enlaces(codigo, config[codigo])
        return
    for codigo in args:
        generar(codigo, config[codigo], temario)
        guardar_enlaces(codigo, config[codigo])


if __name__ == "__main__":
    main()
