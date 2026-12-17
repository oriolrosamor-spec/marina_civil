"""Esquemas de una página (A4 apaisado) a partir de contenidos/esquemas/XXXX.md.

  contenidos/esquemas/EXXX.md -> materiales/especificas/diagramas/EXXX_01_Diagramas.pdf
  contenidos/esquemas/CXXX.md -> materiales/comunes/diagramas/CXXX_01_Diagramas.pdf

Formato de la fuente:
  ---
  titulo: ...
  subtitulo: normas de referencia
  ---
  ## Título del bloque {color}      (azul, verde, naranja, morado, rojo, gris)
  > línea destacada (idea clave o flujo)
  - punto con **negritas** · separadores · ⭐año = preguntado por el Tribunal

Uso:  python3 contenidos/esquemas.py E024 [C007 ...]   |   python3 contenidos/esquemas.py todos
"""
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "contenidos" / "esquemas"
BLOQUE = {"C": "comunes", "E": "especificas"}
COLORES = {"azul": "#1f5fa8", "verde": "#2f7d4f", "naranja": "#c46a12", "morado": "#6b4aa0",
           "rojo": "#b3322c", "gris": "#55606e"}

CSS = """
@page { size: A4 landscape; margin: 9mm 10mm 9mm 10mm; }
* { box-sizing: border-box; }
body { font: 8.6pt/1.32 "Inter", "Helvetica Neue", Arial, sans-serif; color: #1d2430; margin: 0; }
header { display: flex; align-items: baseline; gap: 10px; border-bottom: 2.5px solid #1d2430;
         padding-bottom: 4px; margin-bottom: 7px; }
header .cod { font-weight: 800; font-size: 15pt; color: #fff; background: #1d2430; padding: 1px 8px; border-radius: 4px; }
header h1 { font-size: 15pt; margin: 0; font-weight: 800; }
header .sub { margin-left: auto; font-size: 7.4pt; color: #5b6573; text-align: right; max-width: 45%; }
.rejilla { column-count: 3; column-gap: 7px; }
.caja { break-inside: avoid; border: 1.4px solid var(--c); border-radius: 6px; margin: 0 0 7px; overflow: hidden; }
.caja h2 { margin: 0; padding: 3px 7px; font-size: 9.6pt; color: #fff; background: var(--c); }
.caja ul { margin: 4px 0 5px; padding-left: 15px; }
.caja li { margin: 1.5px 0; }
.caja blockquote { margin: 5px 6px 2px; padding: 3px 6px; background: color-mix(in srgb, var(--c) 12%, white);
                   border-left: 3px solid var(--c); font-weight: 600; }
.caja blockquote p { margin: 0; }
b, strong { color: #0f1520; }
.estrella { color: #b07a00; font-weight: 700; white-space: nowrap; }
footer { position: fixed; bottom: 0; left: 0; right: 0; font-size: 6.6pt; color: #8a93a0;
         display: flex; justify-content: space-between; }
"""


def leer(codigo):
    texto = (FUENTE / f"{codigo}.md").read_text(encoding="utf-8")
    _, cab, cuerpo = texto.split("---", 2)
    meta = {k: v.strip() for k, v in re.findall(r"^(\w+):\s*(.*)$", cab, flags=re.M)}
    return meta, cuerpo


def a_html(md):
    out = subprocess.run(["pandoc", "-f", "markdown", "-t", "html5"], input=md,
                         capture_output=True, text=True, check=True).stdout
    return re.sub(r"⭐\s?(\d{4})", r'<span class="estrella">★\1</span>', out)


def pagina(codigo, meta, cuerpo):
    cajas = []
    for bloque in re.split(r"^## ", cuerpo, flags=re.M)[1:]:
        cabecera, _, resto = bloque.partition("\n")
        m = re.match(r"(.*?)\s*\{(\w+)\}\s*$", cabecera)
        titulo, color = (m.group(1), m.group(2)) if m else (cabecera, "gris")
        resto = re.sub(r"^(>.*)$", r"\1\n", resto, flags=re.M)  # la cita no absorbe la lista siguiente
        cajas.append(f'<section class="caja" style="--c:{COLORES.get(color, COLORES["gris"])}">'
                     f'<h2>{html.escape(titulo)}</h2>{a_html(resto)}</section>')
    e = html.escape
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<header><span class="cod">{codigo}</span><h1>{e(meta.get('titulo', ''))}</h1>
<span class="sub">{e(meta.get('subtitulo', ''))}</span></header>
<div class="rejilla">{''.join(cajas)}</div>
<footer><span>Esquema de repaso · ★ = preguntado por el Tribunal (año)</span><span>{codigo}</span></footer>
</body></html>"""


IMPRIMIR_JS = """
const { chromium } = require('playwright');
(async () => {
  const [h, pdf] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + h); await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: pdf, preferCSSPageSize: true, printBackground: true });
  await b.close();
})();
"""


def generar(codigo):
    meta, cuerpo = leer(codigo)
    destino = RAIZ / "materiales" / BLOQUE[codigo[0]] / "diagramas" / f"{codigo}_01_Diagramas.pdf"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "e.html").write_text(pagina(codigo, meta, cuerpo), encoding="utf-8")
        (tmp / "imprimir.js").write_text(IMPRIMIR_JS)
        subprocess.run(["node", str(tmp / "imprimir.js"), str(tmp / "e.html"), str(destino)], check=True)
    paginas = subprocess.run(["pdfinfo", str(destino)], capture_output=True, text=True).stdout
    n = re.search(r"Pages:\s+(\d+)", paginas)
    aviso = "" if n and n.group(1) == "1" else f"  ⚠ ocupa {n.group(1) if n else '?'} páginas"
    print(f"{codigo}: esquema → {destino.relative_to(RAIZ)}{aviso}")


def main():
    args = sys.argv[1:]
    if args == ["todos"]:
        args = sorted(p.stem for p in FUENTE.glob("*.md"))
    for codigo in args:
        generar(codigo)


if __name__ == "__main__":
    main()
