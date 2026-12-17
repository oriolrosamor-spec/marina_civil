#!/usr/bin/env python3
"""Inserta en cada resumen el recuadro «Novedades respecto a la edición 2020».

Lee data/novedades.json (una entrada por enmienda y tema) y escribe, entre los
marcadores <!-- novedades:inicio --> y <!-- novedades:fin --> de contenidos/E0XX.md,
una tabla ordenada por fecha de entrada en vigor. Es idempotente: si el bloque ya
existe, lo sustituye; si no, lo coloca antes del apartado «Ideas clave» (o al final).

Para una convocatoria nueva basta con añadir las enmiendas nuevas al JSON, cambiar
la fecha «comprobado» y volver a ejecutar el script (y maquetar.py para los PDF).

Uso:  python3 contenidos/novedades.py E025 E026 ...   |   python3 contenidos/novedades.py todos
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data" / "novedades.json"
INI, FIN = "<!-- novedades:inicio -->", "<!-- novedades:fin -->"
RANGO = [f"E0{i}" for i in range(25, 51)]   # temas del SOLAS y sus códigos


def fecha(iso):
    a, m, d = iso.split("-")
    return f"{int(d)}-{int(m)}-{a}"


def bloque(codigo, datos):
    hoy = date.fromisoformat(datos["comprobado"])
    filas = sorted((e for e in datos["enmiendas"] if codigo in e["temas"]), key=lambda e: (e["vigor"], e["resolucion"]))
    out = [INI, "", "## Novedades respecto a la edición 2020", ""]
    if not filas:
        out += [f"Sin enmiendas que afecten a este tema desde 2020 (comprobado a {fecha(datos['comprobado'])}).", ""]
    else:
        out += [f"Cambios introducidos desde 2020 en las normas de este tema, que no recoge la edición de 2020 "
                f"que puede estar consultando el lector (comprobado a {fecha(datos['comprobado'])}). "
                f"Las marcadas como *adoptada* aún no están en vigor: no se usan como respuesta vigente.", "",
                "| Norma y regla | Cambio | Resolución | Vigor |", "|----|----------|---|---|"]
        for e in filas:
            vigor = fecha(e["vigor"])
            if date.fromisoformat(e["vigor"]) > hoy:
                vigor = f"*adoptada*; en vigor el {vigor}"
            celda = lambda s: s.replace("|", "/")
            out.append(f"| {celda(e['instrumento'])}: {celda(e['ambito'])} | {celda(e['resumen'])} | "
                       f"[{e['resolucion']}]({e['url']}) | {vigor} |")
        out.append("")
    out.append(FIN)
    return "\n".join(out)


def aplicar(codigo, datos):
    ruta = RAIZ / "contenidos" / f"{codigo}.md"
    md = ruta.read_text(encoding="utf-8")
    nuevo = bloque(codigo, datos)
    if INI in md:
        md2 = re.sub(re.escape(INI) + r".*?" + re.escape(FIN), lambda _: nuevo, md, flags=re.S)
    else:
        m = re.search(r"^## [^\n]*Ideas clave[^\n]*$", md, flags=re.M)
        if m:
            md2 = md[: m.start()] + nuevo + "\n\n" + md[m.start():]
        else:
            md2 = md.rstrip("\n") + "\n\n" + nuevo + "\n"
    if md2 != md:
        ruta.write_text(md2, encoding="utf-8")
        print(f"{codigo}: recuadro de novedades actualizado")
    else:
        print(f"{codigo}: sin cambios")


def main():
    datos = json.loads(DATOS.read_text(encoding="utf-8"))
    args = sys.argv[1:] or ["todos"]
    codigos = RANGO if args == ["todos"] else args
    for c in codigos:
        aplicar(c, datos)


if __name__ == "__main__":
    main()
