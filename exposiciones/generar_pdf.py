#!/usr/bin/env python3
"""Convierte exposiciones/CXXX.md en materiales/comunes/resumenes/CXXX_01_Exposicion_Oral_Resumen.pdf.

Uso:  python3 exposiciones/generar_pdf.py C001 [C002 ...]   (sin argumentos: todos)
Requiere pandoc y Node con Playwright (Chromium) para imprimir el PDF.
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).parent
SALIDA = AQUI.parent / "materiales" / "comunes" / "resumenes"

CSS = """
@page { size: A4; margin: 14mm 16mm 14mm 16mm; }
body { font: 10.4pt/1.46 "Source Serif 4", Georgia, serif; color: #111; }
.cab { border-bottom: 2px solid #0b2e59; padding-bottom: 6px; margin-bottom: 10px; }
.cab .cod { font: 600 9pt/1 Helvetica, Arial, sans-serif; color: #0b2e59; letter-spacing: .08em; text-transform: uppercase; }
.cab h1 { font: 700 19pt/1.2 Helvetica, Arial, sans-serif; color: #0b2e59; margin: 4px 0 4px; }
.cab .epi { font-style: italic; color: #475569; font-size: 9.6pt; }
.cab .meta { font: 8.5pt Helvetica, Arial, sans-serif; color: #64748b; margin-top: 4px; }
h2 { font: 700 12.5pt Helvetica, Arial, sans-serif; color: #0b2e59; margin: 16px 0 6px; border-bottom: 1px solid #cbd5e1; padding-bottom: 2px; }
h3 { font: 700 10.8pt Helvetica, Arial, sans-serif; color: #0b2e59; margin: 12px 0 4px; break-after: avoid; }
p { margin: 0 0 7px; text-align: justify; hyphens: auto; }
.guion { background: #f1f5f9; border-left: 4px solid #0b2e59; padding: 8px 12px; font: 9.2pt/1.45 Helvetica, Arial, sans-serif; break-inside: avoid; }
.guion p { text-align: left; margin-bottom: 4px; }
.guion ol { margin: 4px 0 0 16px; padding: 0; } .guion li { margin-bottom: 3px; }
table { border-collapse: collapse; width: 100%; font: 8.8pt/1.35 Helvetica, Arial, sans-serif; break-inside: avoid; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 4px 6px; text-align: left; vertical-align: top; }
th { color: #0b2e59; }
ul { margin: 4px 0 0 16px; padding: 0; font-size: 9.8pt; } li { margin-bottom: 4px; }
.pie { margin-top: 14px; font: 7.8pt Helvetica, Arial, sans-serif; color: #94a3b8; }
"""

IMPRIMIR_JS = """
const { chromium } = require('playwright');
(async () => {
  const [html, pdf] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + html); await p.pdf({ path: pdf, format: 'A4', printBackground: true,
    displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="font:7pt Helvetica;color:#94a3b8;width:100%;text-align:center"><span class="pageNumber"></span> / <span class="totalPages"></span></div>' });
  await b.close();
})();
"""


def palabras_exposicion(md):
    cuerpo = md.split("## Exposición", 1)[1].split("## Datos clave", 1)[0]
    return len(re.sub(r"^###.*$", "", cuerpo, flags=re.M).split())


def generar(codigo):
    fuente = AQUI / f"{codigo}.md"
    md = fuente.read_text(encoding="utf-8")
    meta = dict(re.findall(r'^(\w+): "?(.*?)"?$', md.split("---")[1], flags=re.M))
    cuerpo = md.split("---", 2)[2]
    html_cuerpo = subprocess.run(
        ["pandoc", "-f", "markdown", "-t", "html5"], input=cuerpo, capture_output=True, text=True, check=True
    ).stdout
    n = palabras_exposicion(md)
    html = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<div class="cab"><div class="cod">Materias comunes · Tema {int(codigo[1:])} · Exposición oral (3.er ejercicio, parte B)</div>
<h1>{meta['titulo']}</h1><div class="epi">{meta['epigrafe']}</div>
<div class="meta">Exposición: {n} palabras · ≈ 10 minutos · Preparación: 5 minutos sin apuntes</div></div>
{html_cuerpo}
<div class="pie">Plataforma no oficial de preparación · Marina Civil 2027 · Revisa la vigencia de la normativa antes del examen.</div>
</body></html>"""
    SALIDA.mkdir(parents=True, exist_ok=True)
    destino = SALIDA / f"{codigo}_01_Exposicion_Oral_Resumen.pdf"
    with tempfile.TemporaryDirectory() as tmp:
        h = Path(tmp) / "t.html"
        h.write_text(html, encoding="utf-8")
        js = Path(tmp) / "imprimir.js"
        js.write_text(IMPRIMIR_JS)
        subprocess.run(["node", str(js), str(h), str(destino)], check=True)
    print(f"{codigo}: {n} palabras → {destino.relative_to(AQUI.parent)}")


if __name__ == "__main__":
    codigos = sys.argv[1:] or sorted(p.stem for p in AQUI.glob("C0*.md"))
    for c in codigos:
        generar(c)
