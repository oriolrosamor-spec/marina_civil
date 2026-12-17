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
      python3 contenidos/preguntas.py --revisar C002   (solo informa del sesgo de longitud)

Control de calidad: la respuesta correcta no debe delatarse por su longitud.
Por azar sería la más larga (y la más corta) en torno al 25 % de las preguntas.
Se avisa si es la más larga en más del 35 % o la más corta (estrictamente) en menos
del 15 %, y se listan las preguntas en que la correcta supera en más de un 30 % al
distractor más largo.
"""

import csv
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "contenidos" / "preguntas"
BLOQUE = {"C": "comunes", "E": "especificas"}
LETRAS = "ABCD"
# Bancos cuyo CSV conserva un nombre propio (la app ya los enlaza así)
NOMBRE = {"C001": "C001_00_General_Test.csv"}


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


UMBRAL_SESGO = 0.35   # proporción máxima tolerada de preguntas con la correcta como opción más larga
UMBRAL_CORTA = 0.15   # proporción mínima de preguntas con la correcta como opción estrictamente más corta
UMBRAL_RATIO = 1.30   # la correcta no debe superar en más de un 30 % al distractor más largo


def sesgo(preguntas, codigo, detalle=True):
    """Informa de cuántas veces la correcta es la opción más larga y señala los casos claros."""
    larga, claras = 0, []
    for q in preguntas:
        mayor = max(len(m) for m in q["mal"])
        if len(q["ok"]) > mayor:
            larga += 1
        if len(q["ok"]) > UMBRAL_RATIO * mayor:
            claras.append(q)
    corta = sum(1 for q in preguntas if len(q["ok"]) < min(len(m) for m in q["mal"]))
    prop = larga / len(preguntas) if preguntas else 0
    prop_c = corta / len(preguntas) if preguntas else 0
    fallos = []
    if prop > UMBRAL_SESGO or claras:
        fallos.append("más larga")
    if preguntas and prop_c < UMBRAL_CORTA:
        fallos.append("casi nunca la más corta")
    aviso = f"  ⚠ SESGO ({', '.join(fallos)})" if fallos else "  ✓"
    print(f"{codigo}: la correcta es la más larga en {larga}/{len(preguntas)} ({prop:.0%}); "
          f"la más corta en {corta} ({prop_c:.0%}); claramente más larga en {len(claras)}{aviso}")
    if detalle:
        for q in claras:
            print(f"   l.{q['linea']}: {q['p'][:90]}")
    return prop, claras


def generar(codigo):
    preguntas = leer(FUENTE / f"{codigo}.txt")
    azar = random.Random(codigo)
    # Letras correctas repartidas por igual y barajadas
    letras = [LETRAS[i % 4] for i in range(len(preguntas))]
    azar.shuffle(letras)
    destino = RAIZ / "materiales" / BLOQUE[codigo[0]] / "tests" / NOMBRE.get(codigo, f"{codigo}_01_Banco_Test.csv")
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
    sesgo(preguntas, codigo, detalle=False)
    print(f"{codigo}: {len(preguntas)} preguntas → {destino.relative_to(RAIZ)}  {reparto}")


def main():
    args = [a.upper() for a in sys.argv[1:]]
    revisar = "--REVISAR" in args
    args = [a for a in args if a != "--REVISAR"]
    if not args or args == ["TODOS"]:
        args = sorted(p.stem for p in FUENTE.glob("*.txt"))
    for codigo in args:
        if revisar:
            sesgo(leer(FUENTE / f"{codigo}.txt"), codigo)
        else:
            generar(codigo)


if __name__ == "__main__":
    main()
