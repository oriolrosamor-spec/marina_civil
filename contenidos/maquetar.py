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


CSS = """
@page { size: A4; margin: 16mm 17mm 18mm 17mm; }
:root { --azul:#0b2e59; --azul2:#1d4f91; --oro:#b8892d; --gris:#5b6474; --claro:#eef2f7; }
* { box-sizing: border-box; }
body { font: 10.8pt/1.6 "Source Serif 4", Georgia, serif; font-variant-numeric: oldstyle-nums; color: #17202c; margin: 0;
       -webkit-font-smoothing: antialiased; }
.sans { font-family: "Inter", Helvetica, Arial, sans-serif; }

.portada { border-top: 5px solid var(--azul); padding-top: 9px; margin-bottom: 14px; }
.franja { display: flex; justify-content: space-between; align-items: baseline;
          font: 600 7.6pt/1 "Inter", sans-serif; letter-spacing: .14em; text-transform: uppercase; color: var(--gris); }
.franja .marca { color: var(--azul); }
.titular { display: flex; gap: 13px; align-items: flex-start; margin: 13px 0 10px; }
.sello { flex: none; width: 58px; height: 58px; border-radius: 10px; background: var(--azul); color: #fff;
         display: flex; flex-direction: column; align-items: center; justify-content: center;
         font: 800 17pt/1 "Inter", sans-serif; letter-spacing: .02em; }
.sello small { font: 600 6.4pt/1 "Inter", sans-serif; letter-spacing: .16em; opacity: .75; margin-bottom: 4px; }
h1 { font: 700 18.5pt/1.18 "Inter", sans-serif; color: var(--azul); margin: 2px 0 0; letter-spacing: -.01em; }
.ficha { border: 1px solid #d5dde8; border-radius: 8px; overflow: hidden; font: 8.6pt/1.5 "Inter", sans-serif; }
.ficha div { display: flex; gap: 10px; padding: 6px 11px; }
.ficha div + div { border-top: 1px solid #e3e8ef; }
.ficha b { flex: none; width: 74px; color: var(--azul); font-weight: 650; text-transform: uppercase;
           letter-spacing: .08em; font-size: 6.9pt; padding-top: 1.5px; }
.ficha span { color: #334155; }
.ficha .epi span { font-style: italic; }

h2 { font: 700 12pt/1.3 "Inter", sans-serif; color: var(--azul); margin: 17px 0 7px; padding-left: 10px;
     border-left: 3.5px solid var(--oro); break-after: avoid; }
h3 { font: 650 10.6pt/1.3 "Inter", sans-serif; color: var(--azul2); margin: 12px 0 5px; break-after: avoid; }
p { margin: 0 0 8.5px; text-align: justify; hyphens: auto; orphans: 3; widows: 3; }
strong { font-weight: 700; color: #0f1d33; }
.cierre { margin-top: 16px; padding-top: 7px; border-top: 1px solid #d5dde8; text-align: center;
          font: 600 7.4pt/1 "Inter", sans-serif; letter-spacing: .14em; text-transform: uppercase; color: #9aa4b2; }
"""

PIE = """<div style="width:100%;padding:0 17mm;display:flex;justify-content:space-between;
font:600 6.6pt Inter,Helvetica,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#9aa4b2">
<span>{autor} · {edicion}</span><span>{codigo} · {corto}</span>
<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>"""

IMPRIMIR_JS = """
const { chromium } = require('playwright');
(async () => {
  const [html, pdf, pie] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + html); await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: pdf, format: 'A4', printBackground: true, displayHeaderFooter: true,
    headerTemplate: '<span></span>', footerTemplate: require('fs').readFileSync(pie, 'utf8'),
    margin: { top: '16mm', bottom: '18mm', left: '17mm', right: '17mm' } });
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


def documento(codigo, bloque, titulo, filas, cuerpo_html, css_extra=""):
    """Página completa con la portada común. filas: [(etiqueta, texto, clase)]."""
    e = html.escape
    ficha = "".join(f'<div class="{c}"><b>{e(k)}</b><span>{e(v)}</span></div>' for k, v, c in filas)
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><style>{_fuentes()}{CSS}{css_extra}</style></head><body>
<div class="portada">
  <div class="franja"><span class="marca">{e(EDICION)} · {e(bloque)}</span><span>{e(AUTOR)}</span></div>
  <div class="titular"><div class="sello"><small>TEMA</small>{int(codigo[1:4])}</div><h1>{e(titulo)}</h1></div>
  <div class="ficha">{ficha}</div>
</div>
{cuerpo_html}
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
    imprimir(documento(codigo, t["bloque"], meta["titulo"], filas, cuerpo_html), destino, codigo, meta["titulo"])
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
                       "th{color:#0b2e59;border-bottom:1pt solid #b8892d}td:first-child{width:24%;white-space:nowrap}"),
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
