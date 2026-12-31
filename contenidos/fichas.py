#!/usr/bin/env python3
"""Genera las fichas infográficas de los temas a partir de los esquemas (no toca los resúmenes).

  contenidos/esquemas/CXXX.md -> materiales/comunes/fichas/CXXX_00_Ficha.pdf
  contenidos/esquemas/EXXX.md -> materiales/especificas/fichas/EXXX_00_Ficha.pdf

Uso (desde la raíz):  python3 contenidos/fichas.py [todos | C001 E010 …]
"""
import csv
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from ficha import ficha_pdf, leer_esquema  # noqa: E402

BLOQUE = {"C": ("comunes", "Materias Comunes", "navy"), "E": ("especificas", "Materias Específicas", "teal")}


def preguntas(tipo, cod):
    total = 0
    for ruta in sorted((RAIZ / "materiales" / tipo / "tests").glob(f"{cod}_*.csv")):
        texto = ruta.read_text(encoding="utf-8-sig")
        cab = texto.split("\n", 1)[0]
        sep = ";" if cab.count(";") > cab.count(",") else ","
        total += sum(1 for f in csv.DictReader(texto.splitlines(), delimiter=sep) if (f.get("pregunta") or "").strip())
    return total


def generar(cod):
    tipo, nombre, color = BLOQUE[cod[0]]
    datos = leer_esquema((RAIZ / "contenidos" / "esquemas" / f"{cod}.md").read_text(encoding="utf-8"))
    salida = RAIZ / "materiales" / tipo / "fichas" / f"{cod}_00_Ficha.pdf"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_bytes(ficha_pdf(datos, cod, nombre, color, preguntas=preguntas(tipo, cod) or None, franjas=False))
    return salida


if __name__ == "__main__":
    args = sys.argv[1:] or ["todos"]
    cods = sorted(p.stem for p in (RAIZ / "contenidos" / "esquemas").glob("*.md")) if args == ["todos"] else args
    for c in cods:
        print(generar(c).relative_to(RAIZ))
