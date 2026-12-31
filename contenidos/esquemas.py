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

COLOR = {"C": ("#1f2a5e", "#e8ebf6"), "E": ("#166068", "#e2f0f1")}  # banda y barras, fondo claro de las etiquetas
TEJAS = ("#1f2a5e", "#166068", "#4a3a84", "#842a24")
NARANJA = "#e27022"

CSS = """
@page { size: A4 landscape; margin: 0; }
:root { --naranja:#e27022; --oro:#f6a86e; --linea:#dfe3ea; }
* { box-sizing: border-box; }
html, body { margin: 0; }
body { font: 8.4pt/1.32 "Inter", "Helvetica Neue", Arial, sans-serif; color: #1e222c; }
.banda { position: relative; height: 29mm; background: var(--c); color: #fff; overflow: hidden;
         display: flex; align-items: center; padding: 0 10mm; gap: 6mm; }
.banda svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.banda .txt { position: relative; flex: 1; min-width: 0; }
.banda .kick { font-size: 7.2pt; font-weight: 700; color: var(--oro); letter-spacing: .05em; text-transform: uppercase; }
.banda h1 { margin: 1mm 0 .8mm; font-size: 17pt; line-height: 1.08; font-weight: 800; }
.banda .sub { font-size: 7pt; font-style: italic; color: #dfe3f0; }
.tejas { position: relative; display: flex; gap: 2mm; flex: none; }
.teja { width: 27mm; padding: 1.6mm 2.4mm; color: #fff; }
.teja b { display: block; font-size: 14pt; font-weight: 800; color: var(--oro); line-height: 1.1; }
.teja span { display: block; font-size: 6.4pt; font-weight: 700; }
.teja i { display: block; font-size: 5.6pt; color: #d7dcea; }
.rejilla { column-count: 3; column-gap: 4mm; padding: 4mm 10mm 0; }
.caja { break-inside: avoid; margin: 0 0 3.2mm; }
.caja h2 { margin: 0; padding: 1.2mm 2.4mm 1.2mm 3.6mm; font-size: 9pt; color: #fff; background: var(--c);
           border-left: 1.4mm solid var(--naranja); }
.caja h2 .n { color: var(--oro); font-weight: 800; margin-right: 2mm; }
.caja ul { list-style: none; margin: 0; padding: 0; }
.caja ul ul { padding-left: 3mm; }
.caja li { padding: .9mm 0 .9mm 3mm; border-bottom: .2mm solid var(--linea); position: relative; }
.caja li::before { content: ""; position: absolute; left: .3mm; top: 2.1mm; width: 1.1mm; height: 1.1mm; background: var(--naranja); }
.caja li p { margin: 0; }
.dato { background: var(--claro); color: var(--c); font-weight: 700; padding: 0 1.2mm; margin-right: .8mm; }
.caja blockquote { margin: 1mm 0 .6mm; padding: 1mm 2mm; background: #f2f3f7; border-left: .9mm solid var(--naranja);
                   font-weight: 600; color: var(--c); }
.caja blockquote p { margin: 0; }
b, strong { color: #11172a; }
.estrella { background: #fde6d4; color: #b4521a; font-weight: 700; font-size: .86em; padding: 0 1mm; white-space: nowrap; }
footer { position: fixed; bottom: 3.5mm; left: 10mm; right: 10mm; font-size: 6.4pt; color: #8a93a3;
         display: flex; justify-content: space-between; }
footer .ley { color: #b4521a; }
"""


def _curvas_svg(semilla, w=297, h=29):
    """Curvas de nivel inventadas y dos círculos discontinuos naranjas: el fondo de la banda (como el SAR Action)."""
    import math
    import random
    rnd = random.Random(semilla)
    trazos = []
    for cx, cy, base in ((w * 0.80, h * 0.1, 14), (w * 0.06, h * 1.1, 18), (w * 0.55, h * 0.9, 9)):
        f = [rnd.uniform(0, 6.28) for _ in range(3)]
        for k in range(10):
            r = base + k * 4.2
            pts = []
            for i in range(97):
                a = i / 96 * 2 * math.pi
                rr = r * (1 + .13 * math.sin(3 * a + f[0]) + .08 * math.sin(5 * a + f[1]) + .05 * math.sin(7 * a + f[2]))
                pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * .75 * math.sin(a):.1f}")
            trazos.append(f'<polyline points="{" ".join(pts)}"/>')
    cx, cy = w * 0.64, h * 0.5
    circ = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}"/>' for r in (5, 11))
    return (f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice">'
            f'<g fill="none" stroke="rgba(255,255,255,.22)" stroke-width=".18">{"".join(trazos)}</g>'
            f'<g fill="none" stroke="{NARANJA}" stroke-width=".3" stroke-dasharray="1 1">{circ}</g>'
            f'<circle cx="{cx}" cy="{cy}" r=".9" fill="{NARANJA}"/></svg>')


def _preguntas(codigo):
    import csv
    total = 0
    for ruta in sorted((RAIZ / "materiales" / BLOQUE[codigo[0]] / "tests").glob(f"{codigo}_*.csv")):
        texto = ruta.read_text(encoding="utf-8-sig")
        cab = texto.split("\n", 1)[0]
        sep = ";" if cab.count(";") > cab.count(",") else ","
        total += sum(1 for f in csv.DictReader(texto.splitlines(), delimiter=sep) if (f.get("pregunta") or "").strip())
    return total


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
    for n, bloque in enumerate(re.split(r"^## ", cuerpo, flags=re.M)[1:], 1):
        cabecera, _, resto = bloque.partition("\n")
        m = re.match(r"(.*?)\s*\{(\w+)\}\s*$", cabecera)
        titulo = re.sub(r"^\d+\s*·\s*", "", m.group(1) if m else cabecera)
        resto = re.sub(r"^(>.*)$", r"\n\1\n", resto, flags=re.M)  # la cita, aislada de las listas de antes y después
        cuerpo_html = re.sub(r"<li>(<p>)?<strong>([^<]{1,60}?):</strong>", r'<li>\1<span class="dato">\2</span>',
                             a_html(resto))
        cajas.append(f'<section class="caja"><h2><span class="n">{n}</span>{html.escape(titulo)}</h2>{cuerpo_html}</section>')
    e = html.escape
    anios = re.findall(r"⭐\s?(\d{4})", cuerpo)
    npreg = _preguntas(codigo)
    color, claro = COLOR[codigo[0]]
    bloque = "Materias Comunes" if codigo[0] == "C" else "Materias Específicas"
    tejas = [(len(anios) or "—", "Veces que ha caído", "en exámenes oficiales"),
             (max(anios) if anios else "—", "Última vez", "año del examen"),
             (npreg or "—", "Preguntas", "en el banco de test"),
             (len(cajas), "Bloques", "en este esquema")]
    tejas_html = "".join(f'<div class="teja" style="background:{TEJAS[k]}"><b>{v}</b><span>{et}</span><i>{nota}</i></div>'
                         for k, (v, et, nota) in enumerate(tejas))
    denso = ' style="column-count:4;column-gap:3.4mm;font-size:7.5pt"' if meta.get("columnas") == "4" else ""
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><style>{_fuentes()}{CSS}</style></head>
<body style="--c:{color};--claro:{claro}">
<div class="banda">{_curvas_svg(sum(map(ord, codigo)))}
<div class="txt"><div class="kick">Esquema de repaso · {codigo} · {bloque}</div><h1>{e(meta.get('titulo', ''))}</h1>
<div class="sub">{e(meta.get('subtitulo', ''))}</div></div><div class="tejas">{tejas_html}</div></div>
<div class="rejilla"{denso}>{''.join(cajas)}</div>
<footer><span>Uri Ros · Marina Civil 2027 · CC BY-NC-SA 4.0</span><span class="ley">★ año = pregunta de examen oficial de ese año</span><span>{codigo}</span></footer>
</body></html>"""


IMPRIMIR_JS = """
const { chromium } = require('playwright');
(async () => {
  const [h, pdf] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + h); await p.evaluate(() => document.fonts.ready);
  await p.setViewportSize({ width: 1123, height: 794 });
  // si no cabe en una página (210 mm, con el pie), se reduce la letra poco a poco
  await p.evaluate(() => {
    const r = document.querySelector('.rejilla');
    // la letra más grande que quepa en una página, entre 9,5 y 13 px
    const cabe = () => document.documentElement.scrollHeight <= 770;
    let fs = 13; r.style.fontSize = fs + 'px';
    while (!cabe() && fs > 9.5) { fs -= 0.25; r.style.fontSize = fs + 'px'; }
  });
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
