"""Ficha infográfica de un tema, a partir de su esquema (markdown con secciones «## n · título», línea clave «>» y
viñetas «- **Dato:** valor»). Una o dos páginas A4: banda de cabecera con curvas de nivel, cuatro cifras, «OJO» con
lo que más pregunta el Tribunal (⭐año) y cada sección como tabla «dato → valor».

    from ficha import ficha_pdf, leer_esquema
    datos = leer_esquema(texto_md)
    pdf_bytes = ficha_pdf(datos, codigo="E010", bloque="Materias Específicas", color="teal", preguntas=78)
"""
import math
import random
import re
from pathlib import Path

from fpdf import FPDF

_RAIZ = Path(__file__).resolve().parent
FUENTES = next((d for d in (_RAIZ / "contenidos" / "fuentes", _RAIZ / "fuentes") if (d / "Inter-800-normal.ttf").exists()),
               _RAIZ / "fuentes")
DEJAVU = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")  # símbolos que Inter no tiene (∇…), si está
AUTOR = "Uri Ros"

NAVY, NARANJA, ORO_CLARO = (31, 42, 94), (226, 112, 34), (246, 168, 110)
COLORES = {  # fondo de banda y barras, fondo claro de las etiquetas
    "navy": ((31, 42, 94), (232, 235, 246)),
    "teal": ((22, 96, 104), (226, 240, 241)),
    "morado": ((74, 58, 132), (236, 233, 246)),
    "granate": ((132, 42, 36), (248, 232, 230)),
}
TEJAS = ("navy", "teal", "morado", "granate")
GRIS, LINEA = (90, 98, 112), (214, 218, 226)


# ---------------------------------------------------------------- lectura del esquema
def leer_esquema(texto):
    meta, cuerpo = {}, texto
    m = re.match(r"---\n(.*?)\n---\n", texto, re.S)
    if m:
        for linea in m.group(1).splitlines():
            if ":" in linea:
                k, v = linea.split(":", 1)
                meta[k.strip()] = v.strip()
        cuerpo = texto[m.end():]
    secciones, actual = [], None
    for linea in cuerpo.splitlines():
        s = linea.strip()
        if s.startswith("## "):
            titulo = re.sub(r"^\d+\s*[·.-]\s*", "", s[3:]).strip()
            actual = {"titulo": titulo, "clave": "", "items": []}
            secciones.append(actual)
        elif s.startswith(">"):
            if actual is None:
                actual = {"titulo": "", "clave": "", "items": []}
                secciones.append(actual)
            actual["clave"] = s.lstrip("> ").strip()
        elif s.startswith("- "):
            if actual is None:
                actual = {"titulo": "", "clave": "", "items": []}
                secciones.append(actual)
            actual["items"].append(s[2:].strip())
    return {"titulo": meta.get("titulo", ""), "subtitulo": meta.get("subtitulo", ""), "secciones": secciones}


def _estrellas(t):
    return re.findall(r"⭐\s*(\d{4})", t)


def _limpio(t):
    """Markdown del esquema → el de fpdf: **negrita**, __cursiva__; fuera las ⭐ (van en el OJO)."""
    t = re.sub(r"\s*⭐\s*\d{4}", "", t)
    t = t.replace("⭐", "").replace("\ufe0f", "")
    t = re.sub(r"\*\*\*([^*]+?)\*\*\*", r"**\1**", t)  # ***x*** → **x**
    t = re.sub(r"(?<![*\w])\*(?!\*)([^*]+?)\*(?!\*)", r"__\1__", t)  # *cursiva* → __cursiva__
    t = re.sub(r"\*\*(\s*)\*\*", r"\1", t)
    return t.strip()


def _partir(item):
    """«**Dato:** valor» → (dato, valor). Si no, (None, texto)."""
    m = re.match(r"\*\*([^*]{1,60}?):\*\*\s*(.+)", item)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.match(r"\*\*([^*]{1,60}?)\*\*:\s*(.+)", item)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None, item


def _sin_md(t):
    return re.sub(r"\*\*|__", "", t)


# ---------------------------------------------------------------- PDF
class _Pdf(FPDF):
    def __init__(self, pie):
        super().__init__(format="A4")
        self.pie_texto = pie
        self.set_auto_page_break(True, 18)
        self.set_margins(14, 14, 14)
        for estilo, f in (("", "Inter-400-normal.ttf"), ("B", "Inter-700-normal.ttf"), ("I", "Inter-400-italic.ttf"),
                          ("BI", "Inter-700-normal.ttf")):
            self.add_font("Inter", estilo, str(FUENTES / f))
        self.add_font("InterX", "", str(FUENTES / "Inter-800-normal.ttf"))

    def footer(self):
        self.set_y(-13)
        self.set_font("Inter", "", 7)
        self.set_text_color(*GRIS)
        self.cell(150, 4, self.pie_texto)
        self.set_font("Inter", "B", 8)
        self.set_text_color(*NAVY)
        self.cell(0, 4, str(self.page_no()), align="R")


def _curvas(pdf, x0, y0, w, h, color, semilla, franjas=True):
    """Curvas de nivel genéricas (islas inventadas) y círculos discontinuos: el fondo de la banda."""
    rnd = random.Random(semilla)
    claro = tuple(min(255, c + 70) for c in color)
    pdf.set_draw_color(*claro)
    pdf.set_line_width(0.18)
    with pdf.local_context():
        pdf.rect(x0, y0, w, h)  # recorte aproximado: todo se dibuja dentro de la banda
    for cx, cy, base in ((x0 + w * 0.78, y0 + h * 0.15, 26), (x0 + w * 0.12, y0 + h * 1.05, 30), (x0 + w * 0.52, y0 + h * 0.75, 14)):
        fases = [rnd.uniform(0, 6.28) for _ in range(4)]
        for k in range(9):
            r = base + k * 5.5
            pts = []
            for i in range(73):
                a = i / 72 * 2 * math.pi
                rr = r * (1 + 0.13 * math.sin(3 * a + fases[0]) + 0.08 * math.sin(5 * a + fases[1])
                          + 0.05 * math.sin(7 * a + fases[2]))
                px, py = cx + rr * math.cos(a), cy + rr * 0.8 * math.sin(a)
                pts.append((min(max(px, x0), x0 + w), min(max(py, y0), y0 + h)))
            pdf.polyline(pts)
    # círculos discontinuos naranjas y el punto
    cx, cy = x0 + w * 0.6, y0 + h * 0.48
    pdf.set_draw_color(*NARANJA)
    pdf.set_line_width(0.3)
    pdf.set_dash_pattern(dash=1.2, gap=1.2)
    for r in (9, 20):
        pdf.ellipse(cx - r, cy - r, 2 * r, 2 * r)
    pdf.set_dash_pattern()
    pdf.set_fill_color(*NARANJA)
    pdf.ellipse(cx - 1.2, cy - 1.2, 2.4, 2.4, style="F")
    if not franjas:
        return
    # franjas diagonales a la derecha (estilo SASEMAR)
    pdf.set_fill_color(*NARANJA)
    for dx, ancho in ((0, 7), (10, 3)):
        xa = x0 + w - 26 + dx
        pdf.polygon([(xa, y0), (xa + ancho, y0), (xa + ancho + 14, y0 + h), (xa + 14, y0 + h)], style="F")


def _cabecera(pdf, color, kicker, titulo, subtitulo, linea3, semilla, franjas=True):
    fondo = COLORES[color][0]
    pdf.set_fill_color(*fondo)
    pdf.rect(0, 0, 210, 58, style="F")
    _curvas(pdf, 0, 0, 210, 58, fondo, semilla, franjas)
    pdf.set_xy(14, 10)
    pdf.set_font("Inter", "B", 7.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 4, f"{AUTOR.upper()} · OPOSICIONES 2027")
    pdf.set_xy(14, 20)
    pdf.set_font("Inter", "B", 8.5)
    pdf.set_text_color(*ORO_CLARO)
    pdf.cell(0, 5, kicker.upper())
    pdf.set_xy(14, 25.5)
    pdf.set_text_color(255, 255, 255)
    tam = 21 if len(titulo) < 48 else (17 if len(titulo) < 75 else 14)
    pdf.set_font("InterX", "", tam)
    pdf.multi_cell(150, tam * 0.42, titulo, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(14)
    pdf.set_font("Inter", "I", 8.5)
    pdf.set_text_color(225, 228, 240)
    if subtitulo:
        pdf.multi_cell(150, 4, subtitulo, align="L", new_x="LMARGIN", new_y="NEXT")
    if linea3:
        pdf.set_x(14)
        pdf.set_font("Inter", "", 8.5)
        pdf.cell(150, 5, linea3)
    pdf.set_y(64)


def _tejas(pdf, cifras):
    x, y, ancho, alto, hueco = 14, pdf.get_y(), 43, 21, 3.3
    for i, (valor, etiqueta, nota) in enumerate(cifras[:4]):
        pdf.set_fill_color(*COLORES[TEJAS[i]][0])
        pdf.rect(x, y, ancho, alto, style="F")
        pdf.set_xy(x + 3.5, y + 2.5)
        pdf.set_font("InterX", "", 17)
        pdf.set_text_color(*ORO_CLARO)
        pdf.cell(ancho - 6, 8, str(valor))
        pdf.set_xy(x + 3.5, y + 11)
        pdf.set_font("Inter", "B", 8.5)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(ancho - 6, 4, etiqueta)
        pdf.set_xy(x + 3.5, y + 15.3)
        pdf.set_font("Inter", "I", 6.8)
        pdf.set_text_color(215, 220, 235)
        pdf.cell(ancho - 6, 3.5, nota)
        x += ancho + hueco
    pdf.set_y(y + alto + 5)


def _barra(pdf, n, titulo, clave, color):
    fondo = COLORES[color][0]
    if pdf.get_y() > 255:
        pdf.add_page()
    y = pdf.get_y()
    pdf.set_fill_color(*fondo)
    pdf.rect(14, y, 182, 8, style="F")
    pdf.set_fill_color(*NARANJA)
    pdf.rect(14, y, 1.6, 8, style="F")
    pdf.set_xy(18, y + 1.3)
    pdf.set_font("InterX", "", 10.5)
    pdf.set_text_color(*ORO_CLARO)
    pdf.cell(8, 5.4, str(n))
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Inter", "B", 10)
    pdf.cell(165, 5.4, titulo[:95])
    pdf.set_y(y + 9)
    if clave:
        pdf.set_x(14)
        pdf.set_font("Inter", "I", 7.8)
        pdf.set_text_color(*GRIS)
        pdf.multi_cell(182, 3.8, _limpio(clave), markdown=True, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(0.8)


def _tabla(pdf, items, color):
    claro = COLORES[color][1]
    oscuro = COLORES[color][0]
    for item in items:
        dato, valor = _partir(item)
        valor = _limpio(valor)
        if dato:
            pdf.set_font("Inter", "", 8.2)
            h = max(6.2, pdf.multi_cell(128, 4, valor, markdown=True, dry_run=True, output="HEIGHT") + 2.2)
            pdf.set_font("Inter", "B", 8.2)
            h = max(h, pdf.multi_cell(50, 4, _sin_md(dato), dry_run=True, output="HEIGHT") + 2.2)
        else:
            pdf.set_font("Inter", "", 8.2)
            h = max(6.2, pdf.multi_cell(178, 4, valor, markdown=True, dry_run=True, output="HEIGHT") + 2.2)
        if pdf.get_y() + h > 280:
            pdf.add_page()
            pdf.set_y(16)
        y = pdf.get_y()
        if dato:
            pdf.set_fill_color(*claro)
            pdf.rect(14, y, 52, h, style="F")
            pdf.set_xy(15.5, y + 1.1)
            pdf.set_font("Inter", "B", 8.2)
            pdf.set_text_color(*oscuro)
            pdf.multi_cell(50, 4, _sin_md(dato), align="L")
            pdf.set_xy(67.5, y + 1.1)
            pdf.set_font("Inter", "", 8.2)
            pdf.set_text_color(30, 34, 44)
            pdf.multi_cell(128, 4, valor, markdown=True, align="L")
        else:
            pdf.set_fill_color(*NARANJA)
            pdf.rect(15.5, y + 2.6, 1.1, 1.1, style="F")
            pdf.set_xy(18.5, y + 1.1)
            pdf.set_font("Inter", "", 8.2)
            pdf.set_text_color(30, 34, 44)
            pdf.multi_cell(177, 4, valor, markdown=True, align="L")
        pdf.set_draw_color(*LINEA)
        pdf.set_line_width(0.2)
        pdf.line(14, y + h, 196, y + h)
        pdf.set_y(y + h)
    pdf.ln(3.5)


def _ojo(pdf, lineas):
    if not lineas:
        return
    pdf.set_font("Inter", "", 8.2)
    alto = 7 + sum(pdf.multi_cell(172, 4, l, markdown=True, dry_run=True, output="HEIGHT") + 0.8 for l in lineas)
    if pdf.get_y() + alto > 280:
        pdf.add_page()
    y = pdf.get_y()
    pdf.set_fill_color(242, 243, 247)
    pdf.rect(14, y, 182, alto, style="F")
    pdf.set_fill_color(*NARANJA)
    pdf.rect(14, y, 1.6, alto, style="F")
    pdf.set_xy(19, y + 2)
    pdf.set_font("Inter", "B", 8)
    pdf.set_text_color(*NARANJA)
    pdf.cell(0, 4, "OJO · LO QUE MÁS HA PREGUNTADO EL TRIBUNAL")
    pdf.set_y(y + 6.5)
    for l in lineas:
        pdf.set_x(19)
        pdf.set_text_color(*NARANJA)
        pdf.set_font("Inter", "B", 8.2)
        pdf.cell(3.5, 4, "›")
        pdf.set_text_color(30, 34, 44)
        pdf.set_font("Inter", "", 8.2)
        pdf.multi_cell(172, 4, l, markdown=True, align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.8)
    pdf.set_y(y + alto + 4)


def _simbolos(pdf):
    if DEJAVU.exists() and "simbolos" not in pdf.fonts:
        for estilo in ("", "B", "I"):
            pdf.add_font("Simbolos", estilo, str(DEJAVU))
        pdf.set_fallback_fonts(["Simbolos"], exact_match=False)


def dibujar(pdf, datos, codigo, bloque, color="navy", cifras=None, preguntas=None, franjas=True, nueva_pagina=True):
    """Dibuja la ficha en un FPDF que ya tenga registradas Inter (normal, B, I) e InterX (800).

    Sirve para el PDF suelto (ficha_pdf) y para meterla dentro de un libro hecho con fpdf.
    cifras: [(valor, etiqueta, nota)] ×4; por defecto, las del Tribunal (⭐año) y el banco.
    """
    secciones = [s for s in datos["secciones"] if s["items"] or s["clave"]]
    anios = [a for s in secciones for t in s["items"] + [s["clave"]] for a in _estrellas(t)]
    _simbolos(pdf)
    margenes = pdf.l_margin, pdf.t_margin, pdf.r_margin
    pdf.set_margins(14, 14, 14)
    try:
        if nueva_pagina:
            pdf.add_page()
        ideas = sum(len(s["items"]) for s in secciones)
        _cabecera(pdf, color, f"Ficha del tema · {codigo} · {bloque}", datos["titulo"], datos["subtitulo"],
                  (f"{len(secciones)} bloques · " if len(secciones) > 1 else "") + f"{ideas} ideas clave",
                  semilla=sum(map(ord, codigo)), franjas=franjas)
        _tejas(pdf, cifras or [
            (len(anios) or "—", "Veces que ha caído", "en exámenes oficiales" if anios else "sin datos de exámenes"),
            (max(anios) if anios else "—", "Última vez", "año del examen"),
            (preguntas if preguntas else "—", "Preguntas", "en el banco de test"),
            (len(secciones), "Bloques", "en este esquema"),
        ])
        # OJO: las ideas con más ⭐ (las más preguntadas), con sus años
        estrelladas = []
        for s in secciones:
            for t in s["items"] + ([s["clave"]] if s["clave"] else []):
                ys = _estrellas(t)
                if ys:
                    estrelladas.append((len(ys), int(max(ys)), _limpio(t) + "  **(" + ", ".join(sorted(set(ys))) + ")**"))
        _ojo(pdf, [e[2] for e in sorted(estrelladas, key=lambda e: (-e[0], -e[1]))[:5]])
        for i, s in enumerate(secciones, 1):
            _barra(pdf, i, s["titulo"] or "Lo esencial", s["clave"], color)
            _tabla(pdf, s["items"], color)
    finally:
        pdf.set_margins(*margenes)


def ficha_pdf(datos, codigo, bloque, color="navy", preguntas=None, pie_extra="", licencia="CC BY-NC-SA 4.0",
              franjas=True, cifras=None):
    """La ficha en un PDF suelto. franjas: las dos líneas naranjas de la cabecera (SASEMAR sí, Marina Civil no)."""
    pie = f"{AUTOR} · {bloque} · {codigo} · {licencia}" + (f" · {pie_extra}" if pie_extra else "")
    pdf = _Pdf(pie)
    pdf.set_title(f"{codigo} · {datos['titulo']} · ficha")
    pdf.set_author(AUTOR)
    dibujar(pdf, datos, codigo, bloque, color, cifras=cifras, preguntas=preguntas, franjas=franjas)
    return bytes(pdf.output())
