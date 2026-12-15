"""Genera los tests de los exámenes oficiales (primer ejercicio) a partir de contenidos/examenes/EX<año>.json.

    python3 contenidos/examenes.py          # todos los años
    python3 contenidos/examenes.py 2026     # uno

Salida: materiales/examenes/<año>/EX<año>_1_Test.csv, en el formato de motor_test.py
más las columnas «numero» (orden oficial) y «tema» (tema equivalente del temario 2026).
La respuesta correcta es la de la plantilla del Tribunal; si la pregunta aún no tiene
explicación propia, se indica la fuente y el tema relacionado.
"""

import csv
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "contenidos" / "examenes"
SALIDA = RAIZ / "materiales" / "examenes"


def generar(anio):
    datos = json.loads((FUENTE / f"EX{anio}.json").read_text(encoding="utf-8"))
    meta = json.loads((RAIZ / "data" / "examenes.json").read_text(encoding="utf-8"))[str(anio)]
    plantilla = meta["primer_ejercicio"].get("plantilla", "definitiva")
    destino = SALIDA / str(anio) / f"EX{anio}_1_Test.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["pregunta", "opcion_a", "opcion_b", "opcion_c", "opcion_d", "correcta", "explicacion", "numero", "tema"])
        for p in datos["preguntas"]:
            if p.get("anulada"):
                continue  # anulada por el Tribunal: no tiene respuesta correcta
            expl = p.get("explicacion") or ""
            fuente = f"Examen {anio}, pregunta {p['n']}. Respuesta según la plantilla {plantilla} del Tribunal."
            if p.get("tema"):
                fuente += f" Tema relacionado: {p['tema']}."
            w.writerow([p["enunciado"], p["a"], p["b"], p["c"], p["d"], p["correcta"],
                        f"{expl} {fuente}".strip(), p["n"], p.get("tema") or ""])
    print(f"EX{anio}: {len(datos['preguntas'])} preguntas → {destino.relative_to(RAIZ)}")


if __name__ == "__main__":
    anios = sys.argv[1:] or sorted(p.stem[2:] for p in FUENTE.glob("EX*.json"))
    for a in anios:
        generar(a)
