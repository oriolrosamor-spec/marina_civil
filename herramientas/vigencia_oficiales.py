"""Vigencia de las normas que citan las preguntas oficiales.

Recorre materiales/examenes/*/EX*_1_Test.csv, saca las normas españolas citadas en cada enunciado
(Ley, Real Decreto, Orden…), consulta su estado en el BOE y lista las preguntas que citan una norma
derogada y todavía no llevan nota en la explicación («⚠️ Desfasada» o «ℹ️ Norma derogada, respuesta vigente»).

Las normas de la UE (reglamentos y directivas) no se consultan: se revisan a mano en EUR-Lex.
Cada pregunta se revisa a mano con la norma que sustituye a la derogada: el script solo avisa.

Uso:  python3 herramientas/vigencia_oficiales.py          (las respuestas del BOE se guardan en datos_local/boe_cache)
"""
import csv
import glob
import html
import re
import subprocess
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CACHE = BASE / "datos_local" / "boe_cache"
NORMA = re.compile(r"(Real Decreto Legislativo|Real Decreto-ley|Real Decreto|Ley Orgánica|Ley|Orden(?: Ministerial)?"
                   r"(?: [A-Z]{2,4})?)\s*([A-Z]{2,4}/)?(\d{1,4})/(\d{4})", re.I)


def _get(url, nombre):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / nombre
    if not p.exists():
        subprocess.run(["curl", "-s", "-o", str(p), url], check=False)
        time.sleep(0.4)
    return p.read_text(encoding="utf-8", errors="ignore")


def _texto(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))


def buscar(norma):
    """Referencia BOE-A de la norma (la disposición, no sus correcciones ni modificaciones)."""
    q = norma.replace(" ", "+").replace("/", "%2F")
    h = _get("https://www.boe.es/buscar/boe.php?campo%5B1%5D=TITULOS&dato%5B1%5D=%22" + q +
             "%22&operador%5B1%5D=and&page_hits=50&accion=Buscar", "b_" + re.sub(r"\W", "_", norma) + ".html")
    for m in re.finditer(r'<li class="resultado-busqueda">(.*?)</li>', h, re.S):
        t, ref = _texto(m.group(1)), re.search(r"BOE-A-\d{4}-\d+", m.group(1))
        k = t.lower().find(norma.lower())
        if ref and k >= 0 and t[k + len(norma):k + len(norma) + 4] in (", de", " de "):
            if not t[:k].lower().rstrip().endswith(("corrección de errores del", "corrección de errores de la")):
                return ref.group(0)
    return None


def estado(ref):
    t = _texto(_get(f"https://www.boe.es/buscar/act.php?id={ref}", ref + ".html"))
    if "Referencia: " + ref in t:  # hay texto consolidado
        if "[Disposición derogada]" in t:
            m = re.search(r"Norma derogada[^.]{0,250}", t)
            return "derogada", m.group(0) if m else ""
        return "vigente", ""
    t = _texto(_get(f"https://www.boe.es/buscar/doc.php?id={ref}", ref + "_doc.html"))
    m = re.search(r"Fecha de derogación: [0-9/]+", t)
    return ("derogada", m.group(0)) if m else ("vigente", "")


def main():
    citas = {}
    for f in sorted(glob.glob(str(BASE / "materiales/examenes/*/EX*_1_Test.csv"))):
        anio = Path(f).parent.name
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            if "⚠️" in r.get("explicacion", "") or "ℹ️" in r.get("explicacion", ""):
                continue  # ya revisada
            for m in {re.sub(r"\s+", " ", m.group(0)) for m in NORMA.finditer(r["pregunta"])}:
                citas.setdefault(m, []).append(f"{anio}-{r['numero']} [{r['tema']}]")
    pendientes = 0
    for norma, preguntas in sorted(citas.items(), key=lambda x: -len(x[1])):
        ref = buscar(norma)
        if not ref:
            print(f"?  {norma}: no encontrada en el BOE · {', '.join(preguntas)}")
            continue
        est, detalle = estado(ref)
        if est == "derogada":
            pendientes += len(preguntas)
            print(f"⚠️  {norma} ({ref}) · {detalle} · {', '.join(preguntas)}")
    print(f"\n{len(citas)} normas citadas en preguntas sin nota; {pendientes} pregunta(s) citan una norma derogada.")


if __name__ == "__main__":
    main()
