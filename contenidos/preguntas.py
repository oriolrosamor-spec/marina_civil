"""Bancos de preguntas tipo test a partir de un texto sencillo.

    contenidos/preguntas/CXXX.txt  ->  materiales/<bloque>/tests/CXXX_01_Banco_Test.csv

Formato del .txt (bloques separados por una línea en blanco):

    P: Enunciado de la pregunta
    + Respuesta correcta
    - Distractor
    - Distractor
    - Distractor
    E: Explicación con el artículo que la respalda

El orden de las opciones se baraja de forma reproducible y la letra correcta
se reparte por igual entre A, B, C y D.

Uso:  python3 contenidos/preguntas.py C002 C003   |   python3 contenidos/preguntas.py todos
"""

import csv
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "contenidos" / "preguntas"
BLOQUE = {"C": "comunes", "E": "especificas"}
LETRAS = "ABCD"


def leer(ruta):
    preguntas, actual = [], None
    for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        clave, _, texto = linea.partition(" ") if linea[0] in "+-" else linea.partition(":")
        texto = texto.strip()
        if clave == "P":
            actual = {"p": texto, "ok": None, "mal": [], "e": "", "linea": n}
            preguntas.append(actual)
        elif clave == "+":
            actual["ok"] = texto
        elif clave == "-":
            actual["mal"].append(texto)
        elif clave == "E":
            actual["e"] = texto
        else:
            raise ValueError(f"{ruta.name}:{n}: línea no reconocida: {linea[:60]}")
    for q in preguntas:
        if not q["ok"] or len(q["mal"]) != 3:
            raise ValueError(f"{ruta.name}:{q['linea']}: cada pregunta necesita 1 correcta (+) y 3 distractores (-)")
    textos = [q["p"] for q in preguntas]
    repetidas = {t for t in textos if textos.count(t) > 1}
    if repetidas:
        raise ValueError(f"{ruta.name}: preguntas repetidas: {sorted(repetidas)[:3]}")
    return preguntas


def generar(codigo):
    preguntas = leer(FUENTE / f"{codigo}.txt")
    azar = random.Random(codigo)
    # Letras correctas repartidas por igual y barajadas
    letras = [LETRAS[i % 4] for i in range(len(preguntas))]
    azar.shuffle(letras)
    destino = RAIZ / "materiales" / BLOQUE[codigo[0]] / "tests" / f"{codigo}_01_Banco_Test.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["pregunta", "opcion_a", "opcion_b", "opcion_c", "opcion_d", "correcta", "explicacion"])
        for q, letra in zip(preguntas, letras):
            mal = q["mal"][:]
            azar.shuffle(mal)
            opciones = mal[:]
            opciones.insert(LETRAS.index(letra), q["ok"])
            w.writerow([q["p"], *opciones, letra, q["e"]])
    reparto = {l: letras.count(l) for l in LETRAS}
    print(f"{codigo}: {len(preguntas)} preguntas → {destino.relative_to(RAIZ)}  {reparto}")


def main():
    args = [a.upper() for a in sys.argv[1:]]
    if not args or args == ["TODOS"]:
        args = sorted(p.stem for p in FUENTE.glob("*.txt"))
    for codigo in args:
        generar(codigo)


if __name__ == "__main__":
    main()
