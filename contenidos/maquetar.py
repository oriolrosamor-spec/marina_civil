#!/usr/bin/env python3
"""Maquetador común de los temas · Uri Ros · Marina Civil 2027.

Convierte los textos en markdown en PDFs con un único diseño:
  exposiciones/CXXX.md -> materiales/comunes/resumenes/CXXX_01_Exposicion_Oral_Resumen.pdf
  contenidos/EXXX.md   -> materiales/especificas/resumenes/EXXX_01_Desarrollo_Resumen.pdf

Uso (desde la raíz del repositorio):
  python3 contenidos/maquetar.py E001 C001 …     # temas concretos
  python3 contenidos/maquetar.py todos           # todo lo que haya

Requiere pandoc y Node con Playwright (Chromium). Tipografías incluidas en contenidos/fuentes: Source Serif 4 (texto) e Inter (títulos), licencia OFL.
"""

import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
AUTOR = "Uri Ros"
EDICION = "Marina Civil 2027"

TIPOS = {
    "C": {"fuente": RAIZ / "exposiciones", "salida": RAIZ / "materiales/comunes/resumenes",
          "sufijo": "_01_Exposicion_Oral_Resumen.pdf", "bloque": "Materias Comunes",
          "uso": "Exposición oral · 3.er ejercicio, parte B", "ritmo": 130, "medida": "de exposición"},
    "E": {"fuente": RAIZ / "contenidos", "salida": RAIZ / "materiales/especificas/resumenes",
          "sufijo": "_01_Desarrollo_Resumen.pdf", "bloque": "Materias Específicas",
          "uso": "Desarrollo escrito · 3.er ejercicio, parte A", "ritmo": 28, "medida": "de escritura"},
}

FUENTES = Path(__file__).resolve().parent / "fuentes"


def _fuentes():
    reglas = []
    for f in sorted(FUENTES.glob("*.ttf")):
        familia, peso, estilo = f.stem.rsplit("-", 2)
        nombre = "Source Serif 4" if familia == "SourceSerif4" else familia
        reglas.append(f'@font-face {{ font-family: "{nombre}"; font-weight: {peso}; font-style: {estilo}; '
                      f'src: url("{f.as_uri()}"); }}')
    return "\n".join(reglas)


COLOR = {"C": ("#1f2a5e", "#e8ebf6"), "E": ("#166068", "#e2f0f1")}  # como los esquemas
TEJAS = ("#1f2a5e", "#166068", "#4a3a84", "#842a24")

CSS = """
@page { size: A4; margin: 15mm 16mm 17mm 16mm; }
:root { --naranja:#e27022; --oro:#f6a86e; --linea:#dfe3ea; --gris:#5f6878; }
* { box-sizing: border-box; }
body { font: 9.9pt/1.55 "Inter", Helvetica, Arial, sans-serif; color: #1e222c; margin: 0; -webkit-font-smoothing: antialiased; }

.banda { position: relative; background: var(--c); color: #fff; padding: 7mm 7mm 6mm; overflow: hidden; }
.banda svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.banda > div { position: relative; }
.kick { font: 700 7.4pt/1 "Inter", sans-serif; color: var(--oro); letter-spacing: .06em; text-transform: uppercase; }
h1 { font: 800 19pt/1.15 "Inter", sans-serif; color: #fff; margin: 2.5mm 0 1.5mm; letter-spacing: -.01em; max-width: 150mm; }
.banda .marca { font: 600 7pt/1 "Inter", sans-serif; color: #dfe3f0; letter-spacing: .05em; text-transform: uppercase; }
.tejas { display: flex; gap: 2.6mm; margin: 3.2mm 0 3.5mm; }
.teja { flex: 1; padding: 2.2mm 3mm; color: #fff; }
.teja b { display: block; font: 800 15pt/1.1 "Inter", sans-serif; color: var(--oro); }
.teja span { display: block; font: 700 7.6pt/1.3 "Inter", sans-serif; }
.teja i { display: block; font: 400 6.4pt/1.3 "Inter", sans-serif; color: #d7dcea; }
.ficha { font: 8.4pt/1.45 "Inter", sans-serif; margin-bottom: 4mm; border-top: .3mm solid var(--linea); }
.ficha div { display: flex; border-bottom: .3mm solid var(--linea); }
.ficha b { flex: none; width: 30mm; background: var(--claro); color: var(--c); font-weight: 700; padding: 1.6mm 2.4mm; }
.ficha span { padding: 1.6mm 2.4mm; color: #2d3340; }
.ficha .epi span { font-style: italic; }

h2 { font: 700 11pt/1.3 "Inter", sans-serif; color: #fff; background: var(--c); margin: 6mm 0 3mm;
     padding: 1.8mm 3mm 1.8mm 3.4mm; border-left: 1.6mm solid var(--naranja); break-after: avoid; }
h2 .n { color: var(--oro); font-weight: 800; margin-right: 2.4mm; }
h3 { font: 700 10.2pt/1.3 "Inter", sans-serif; color: var(--c); margin: 4.5mm 0 2mm; break-after: avoid;
     padding-bottom: 1mm; border-bottom: .3mm solid var(--linea); }
h3 .n { color: var(--naranja); margin-right: 1.8mm; }
p { margin: 0 0 2.6mm; text-align: justify; hyphens: auto; orphans: 3; widows: 3; }
strong { font-weight: 700; color: #11172a; }
ul, ol { margin: 0 0 2.8mm; padding-left: 5mm; }
li { margin: .8mm 0; }
li::marker { color: var(--naranja); }
blockquote { margin: 3mm 0; padding: 2.2mm 3.2mm; background: #f2f3f7; border-left: 1.4mm solid var(--naranja); break-inside: avoid; }
blockquote p:last-child { margin: 0; }
table { border-collapse: collapse; width: 100%; font-size: 8.6pt; margin: 2.4mm 0 3.6mm; break-inside: auto; }
th { background: var(--c); color: #fff; text-align: left; font-weight: 700; padding: 1.6mm 2.2mm; font-size: 7.8pt;
     text-transform: uppercase; letter-spacing: .02em; }
td { padding: 1.5mm 2.2mm; border-bottom: .3mm solid var(--linea); vertical-align: top; }
td:first-child { background: var(--claro); color: var(--c); font-weight: 600; }
tr { break-inside: avoid; }
.cierre { margin-top: 6mm; padding-top: 2.4mm; border-top: .5mm solid var(--naranja); text-align: center;
          font: 700 7.2pt/1 "Inter", sans-serif; letter-spacing: .12em; text-transform: uppercase; color: var(--gris); }
"""

PIE = """<div style="width:100%;padding:0 16mm;display:flex;justify-content:space-between;
font:600 6.6pt Inter,Helvetica,sans-serif;color:#8a93a3">
<span>{autor} · {edicion} · CC BY-NC-SA 4.0</span><span style="color:#b4521a">{codigo} · {corto}</span>
<span style="color:#1f2a5e;font-weight:800"><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>"""

IMPRIMIR_JS = """
const { chromium } = require('playwright');
(async () => {
  const [html, pdf, pie] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + html); await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: pdf, format: 'A4', printBackground: true, displayHeaderFooter: true,
    headerTemplate: '<span></span>', footerTemplate: require('fs').readFileSync(pie, 'utf8'),
    margin: { top: '15mm', bottom: '17mm', left: '16mm', right: '16mm' } });
  await b.close();
})();
"""


def leer(codigo):
    t = TIPOS[codigo[0]]
    md = (t["fuente"] / f"{codigo}.md").read_text(encoding="utf-8")
    _, cabecera, cuerpo = md.split("---", 2)
    meta = {k: v.strip().strip('"') for k, v in re.findall(r"^(\w+):\s*(.*)$", cabecera, flags=re.M)}
    return t, meta, cuerpo


def palabras(cuerpo):
    return len(re.sub(r"^#.*$", "", cuerpo, flags=re.M).replace("**", "").split())


def corto(titulo, n=48):
    t = re.split(r"[.:(]", titulo)[0].strip()
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def _curvas_svg(semilla, w=178, h=70):
    """Curvas de nivel inventadas y círculos discontinuos naranjas, como en los esquemas."""
    import math
    import random
    rnd = random.Random(semilla)
    trazos = []
    for cx, cy, base in ((w * 0.86, h * 0.05, 12), (w * 0.04, h * 1.05, 16), (w * 0.6, h * 0.95, 8)):
        f = [rnd.uniform(0, 6.28) for _ in range(3)]
        for k in range(11):
            r = base + k * 4.4
            pts = []
            for i in range(97):
                a = i / 96 * 2 * math.pi
                rr = r * (1 + .13 * math.sin(3 * a + f[0]) + .08 * math.sin(5 * a + f[1]) + .05 * math.sin(7 * a + f[2]))
                pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * .8 * math.sin(a):.1f}")
            trazos.append(f'<polyline points="{" ".join(pts)}"/>')
    cx, cy = w * 0.8, h * 0.42
    circ = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}"/>' for r in (6, 13))
    return (f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice">'
            f'<g fill="none" stroke="rgba(255,255,255,.2)" stroke-width=".2">{"".join(trazos)}</g>'
            f'<g fill="none" stroke="#e27022" stroke-width=".35" stroke-dasharray="1.2 1.2">{circ}</g>'
            f'<circle cx="{cx}" cy="{cy}" r="1" fill="#e27022"/></svg>')


def _numerar(cuerpo_html):
    """«1. Introducción» → número en naranja y título en la barra."""
    return re.sub(r"<(h[23])([^>]*)>(\d+(?:\.\d+)*)\.?\s+", r'<\1\2><span class="n">\3</span>', cuerpo_html)


def _cifras_tema(codigo):
    """(veces que ha caído según el esquema, número de preguntas del banco)."""
    esq = RAIZ / "contenidos" / "esquemas" / f"{codigo[:4]}.md"
    anios = re.findall(r"⭐\s?(\d{4})", esq.read_text(encoding="utf-8")) if esq.exists() else []
    import csv
    total = 0
    carpeta = RAIZ / "materiales" / ("comunes" if codigo[0] == "C" else "especificas") / "tests"
    for ruta in sorted(carpeta.glob(f"{codigo[:4]}_*.csv")):
        texto = ruta.read_text(encoding="utf-8-sig")
        cab = texto.split("\n", 1)[0]
        sep = ";" if cab.count(";") > cab.count(",") else ","
        total += sum(1 for f in csv.DictReader(texto.splitlines(), delimiter=sep) if (f.get("pregunta") or "").strip())
    return anios, total


def documento(codigo, bloque, titulo, filas, cuerpo_html, css_extra="", tejas=None):
    """Página completa con la cabecera común (banda, cifras y ficha). filas: [(etiqueta, texto, clase)]."""
    e = html.escape
    color, claro = COLOR[codigo[0]]
    ficha = "".join(f'<div class="{c}"><b>{e(k)}</b><span>{e(v)}</span></div>' for k, v, c in filas)
    tejas_html = "".join(f'<div class="teja" style="background:{TEJAS[k]}"><b>{e(str(v))}</b><span>{e(et)}</span>'
                         f'<i>{e(nota)}</i></div>' for k, (v, et, nota) in enumerate(tejas or []))
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><style>{_fuentes()}{CSS}{css_extra}</style></head>
<body style="--c:{color};--claro:{claro}">
<div class="banda">{_curvas_svg(sum(map(ord, codigo)))}<div>
  <div class="kick">Resumen · {e(codigo[:4])} · {e(bloque)}</div>
  <h1>{e(titulo)}</h1>
  <div class="marca">{e(AUTOR)} · {e(EDICION)}</div>
</div></div>
{f'<div class="tejas">{tejas_html}</div>' if tejas_html else '<div style="height:4mm"></div>'}
<div class="ficha">{ficha}</div>
{_numerar(cuerpo_html)}
<div class="cierre">{e(AUTOR)} · {e(EDICION)}</div>
</body></html>"""


def imprimir(pagina, destino, codigo, titulo_pie):
    """Imprime el HTML a PDF A4 con el pie común."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    e = html.escape
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "t.html").write_text(pagina, encoding="utf-8")
        (tmp / "pie.html").write_text(PIE.format(autor=e(AUTOR), edicion=e(EDICION), codigo=codigo[:4],
                                                 corto=e(corto(titulo_pie))), encoding="utf-8")
        (tmp / "imprimir.js").write_text(IMPRIMIR_JS)
        subprocess.run(["node", str(tmp / "imprimir.js"), str(tmp / "t.html"), str(destino), str(tmp / "pie.html")],
                       check=True)


def maquetar(codigo):
    t, meta, cuerpo = leer(codigo)
    cuerpo_html = subprocess.run(["pandoc", "-f", "markdown", "-t", "html5"], input=cuerpo,
                                 capture_output=True, text=True, check=True).stdout
    n = palabras(cuerpo)
    minutos = round(n / t["ritmo"])
    filas = [("Epígrafe", meta.get("epigrafe", ""), "epi")]
    if meta.get("normativa"):
        filas.append(("Normativa", meta["normativa"], ""))
    cifra = f"{n:,}".replace(",", ".")
    filas.append(("Uso", f'{t["uso"]} · {cifra} palabras · ≈ {minutos} min {t["medida"]}', ""))
    destino = t["salida"] / f"{codigo}{t['sufijo']}"
    anios, npreg = _cifras_tema(codigo)
    tejas = [(cifra, "Palabras", t["uso"].split(" · ")[0].lower()), (f"≈ {minutos}", "Minutos", t["medida"]),
             (len(anios) or "—", "Veces que ha caído", "en exámenes oficiales"),
             (npreg or "—", "Preguntas", "en el banco de test")]
    imprimir(documento(codigo, t["bloque"], meta["titulo"], filas, cuerpo_html, tejas=tejas), destino, codigo,
             meta["titulo"])
    print(f"{codigo}: {n} palabras → {destino.relative_to(RAIZ)}")
    return n


def maquetar_apoyo(ruta):
    """contenidos/apoyo/CXXX_Nombre.md -> materiales/<bloque>/resumenes/CXXX_00_Nombre_Resumen.pdf"""
    ruta = Path(ruta)
    _, cabecera, cuerpo = ruta.read_text(encoding="utf-8").split("---", 2)
    meta = {k: v.strip().strip('"') for k, v in re.findall(r"^(\w+):\s*(.*)$", cabecera, flags=re.M)}
    codigo = meta["codigo"]
    t = TIPOS[codigo[0]]
    cuerpo_html = subprocess.run(["pandoc", "-f", "markdown", "-t", "html5"], input=cuerpo,
                                 capture_output=True, text=True, check=True).stdout
    filas = [("Epígrafe", meta.get("epigrafe", ""), "epi"),
             ("Fuente", meta.get("fuente", ""), ""),
             ("Uso", "Material de apoyo y consulta · datos para completar la exposición", "")]
    nombre = ruta.stem.split("_", 1)[1]
    destino = t["salida"] / f"{codigo}_00_{nombre}_Resumen.pdf"
    imprimir(documento(codigo, t["bloque"], meta["titulo"], filas, cuerpo_html,
                       "table{border-collapse:collapse;width:100%;font-size:9.5pt;margin:8pt 0}"
                       "th,td{border-bottom:.5pt solid #c9d3e0;padding:3pt 6pt;text-align:left;vertical-align:top}"
                       "td:first-child{width:24%;white-space:nowrap}"),
             destino, codigo, meta["titulo"])
    print(f"{codigo} apoyo: {palabras(cuerpo)} palabras → {destino.relative_to(RAIZ)}")


def main():
    args = sys.argv[1:]
    if args[:1] == ["--apoyo"]:
        for r in args[1:] or sorted((RAIZ / "contenidos/apoyo").glob("*.md")):
            maquetar_apoyo(r)
        return
    if not args or args == ["todos"]:
        args = sorted(p.stem for k in TIPOS for p in TIPOS[k]["fuente"].glob(f"{k}[0-9][0-9][0-9].md"))
    for codigo in args:
        maquetar(codigo.upper())


if __name__ == "__main__":
    main()
