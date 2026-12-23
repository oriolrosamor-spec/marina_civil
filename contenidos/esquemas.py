"""Esquemas de una página (A4 apaisado) a partir de contenidos/esquemas/XXXX.md.

  contenidos/esquemas/EXXX.md -> materiales/especificas/diagramas/EXXX_01_Diagramas.pdf
  contenidos/esquemas/CXXX.md -> materiales/comunes/diagramas/CXXX_01_Diagramas.pdf

Formato de la fuente:
  ---
  titulo: ...
  subtitulo: normas de referencia
  columnas: 4                       (opcional, para temas densos)
  ---
  ## Título del bloque              (un solo estilo: azul con raya ocre, como los resúmenes)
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from maquetar import _fuentes  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "contenidos" / "esquemas"
BLOQUE = {"C": "comunes", "E": "especificas"}

CSS = """
@page { size: A4 landscape; margin: 9mm 10mm 9mm 10mm; }
:root { --azul:#0b2e59; --azul2:#1d4f91; --oro:#b8892d; --claro:#eef2f7; --linea:#d5dde8; }
* { box-sizing: border-box; }
body { font: 8.6pt/1.34 "Inter", "Helvetica Neue", Arial, sans-serif; color: #17202c; margin: 0; }
header { display: flex; align-items: center; gap: 10px; border-top: 4px solid var(--azul);
         padding-top: 6px; margin-bottom: 8px; }
header .cod { flex: none; font-weight: 800; font-size: 13pt; color: #fff; background: var(--azul);
              padding: 2px 9px; border-radius: 6px; }
header h1 { font-size: 15pt; margin: 0; font-weight: 800; color: var(--azul); }
header .sub { margin-left: auto; font-size: 7.2pt; color: #5b6474; text-align: right; max-width: 42%; }
header .sub .leyenda { display: block; margin-top: 2px; color: #8a6a26; }
.rejilla { column-count: 3; column-gap: 9px; }
.caja { break-inside: avoid; border: 1px solid var(--linea); border-radius: 7px; margin: 0 0 8px;
        padding: 5px 8px 4px; background: #fff; }
.caja h2 { margin: 0 0 3px; padding-left: 8px; font-size: 9.8pt; color: var(--azul);
           border-left: 3.5px solid var(--oro); }
.caja ul { margin: 2px 0 3px; padding-left: 14px; }
.caja li { margin: 1.5px 0; }
.caja li::marker { color: var(--azul2); }
.caja blockquote { margin: 4px 0 3px; padding: 3px 7px; background: var(--claro);
                   border-left: 3px solid var(--oro); font-weight: 600; color: var(--azul); border-radius: 0 4px 4px 0; }
.caja blockquote p { margin: 0; }
b, strong { color: #0f1d33; }
.estrella { color: var(--oro); font-weight: 700; white-space: nowrap; }
footer { position: fixed; bottom: 0; left: 0; right: 0; font-size: 6.6pt; color: #9aa4b2;
         display: flex; justify-content: space-between; letter-spacing: .06em; text-transform: uppercase; }
"""


def leer(codigo):
    texto = (FUENTE / f"{codigo}.md").read_text(encoding="utf-8")
    _, cab, cuerpo = texto.split("---", 2)
    meta = {k: v.strip() for k, v in re.findall(r"^(\w+):\s*(.*)$", cab, flags=re.M)}
    return meta, cuerpo


def a_html(md):
    out = subprocess.run(["pandoc", "-f", "markdown-fancy_lists", "-t", "html5"], input=md,
                         capture_output=True, text=True, check=True).stdout
    return re.sub(r"⭐\s?(\d{4})", r'<span class="estrella">★\1</span>', out)


def pagina(codigo, meta, cuerpo):
    cajas = []
    for bloque in re.split(r"^## ", cuerpo, flags=re.M)[1:]:
        cabecera, _, resto = bloque.partition("\n")
        m = re.match(r"(.*?)\s*\{(\w+)\}\s*$", cabecera)
        titulo, color = (m.group(1), m.group(2)) if m else (cabecera, "gris")
        resto = re.sub(r"^(>.*)$", r"\n\1\n", resto, flags=re.M)  # la cita, aislada de las listas de antes y después
        cajas.append(f'<section class="caja">'
                     f'<h2>{html.escape(titulo)}</h2>{a_html(resto)}</section>')
    e = html.escape
    denso = ' style="column-count:4;column-gap:8px;font-size:7.6pt"' if meta.get("columnas") == "4" else ""
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><style>{_fuentes()}{CSS}</style></head><body>
<header><span class="cod">{codigo}</span><h1>{e(meta.get('titulo', ''))}</h1>
<span class="sub">{e(meta.get('subtitulo', ''))}<span class="leyenda">★ año = pregunta de examen oficial de ese año</span></span></header>
<div class="rejilla"{denso}>{''.join(cajas)}</div>
<footer><span>Esquema de repaso</span><span>{codigo}</span></footer>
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
