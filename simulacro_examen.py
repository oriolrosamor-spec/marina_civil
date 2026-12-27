"""Generador de simulacros del primer ejercicio: en pantalla y en PDF para imprimir.

Formato de la base 6.4 de la convocatoria: 100 preguntas (25 de Materias comunes y 75 de
Materias específicas), cuatro opciones y una sola correcta, 3 horas, cada error resta 1/3
de un acierto y las respuestas en blanco no penalizan. Calificación sobre 20; aprobado con 10.

El reparto por temas es el de «Mi preparador» (más peso a lo que más pregunta el Tribunal).
Cada simulacro tiene un código: con el mismo código sale exactamente el mismo examen.
"""

import random
import string
from datetime import date
from pathlib import Path

import streamlit as st
from fpdf import FPDF

from comun import BASE_DIR, titulo_corto, tema_desde_codigo
from motor_test import LETRAS, cargar_preguntas, renderizar_test
from preparador import ETIQUETA_SIMULACRO, _bolsas, _generar_simulacro, _pesos_examen, firma_examenes

FUENTES = BASE_DIR / "contenidos" / "fuentes"
AZUL = (11, 46, 89)
OCRE = (184, 137, 45)
GRIS = (91, 100, 116)
_B36 = string.digits + string.ascii_uppercase


# ---------------------------------------------------------------- códigos
def _codigo(semilla):
    s, n = "", semilla
    while True:
        n, r = divmod(n, 36)
        s = _B36[r] + s
        if not n:
            break
    return "S-" + s.rjust(6, "0")


def _semilla(codigo):
    c = codigo.strip().upper().replace(" ", "")
    if c.startswith("S-"):
        c = c[2:]
    if not c or len(c) > 8 or any(ch not in _B36 for ch in c):
        return None
    return int(c, 36)


@st.cache_data(ttl=3600, show_spinner=False)
def _examen(semilla, _firma):
    """Lista de preguntas del simulacro, en orden: comunes y luego específicas, por temario."""
    rutas, ids = _generar_simulacro(semilla, _pesos_examen(_firma))
    banco = {p["id"]: p for p in cargar_preguntas(tuple(str(r) for r in rutas))}
    tema = {b[1]: cod for cod, lista in _bolsas().items() for b in lista}
    preguntas = [dict(banco[i], tema=tema.get(i, banco[i]["tema"])) for i in ids if i in banco]
    return [str(r) for r in rutas], [p["id"] for p in preguntas], preguntas


def _tema_de(p):
    """Tema de la pregunta: el banco propio lo lleva en el nombre; el examen oficial, en su columna."""
    cod = p.get("tema", "")
    if cod.startswith("EX"):
        cod = ""
    return cod


# ---------------------------------------------------------------- PDF
class _Pdf(FPDF):
    def __init__(self, codigo):
        super().__init__(format="A4")
        self.codigo = codigo
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, 18)
        for estilo, fichero in (("", "Inter-400-normal.ttf"), ("B", "Inter-700-normal.ttf"),
                                ("I", "Inter-400-italic.ttf")):
            self.add_font("Inter", estilo, str(FUENTES / fichero))
        self.seccion = ""
        self.set_author("Uri Ros")
        self.set_keywords("CC BY-NC-SA 4.0 https://creativecommons.org/licenses/by-nc-sa/4.0/deed.es")
        try:  # el correo vive en los secretos, nunca en el repositorio
            import streamlit as st
            correo = str(st.secrets.get("CONTACTO_EMAIL", "")).strip()
        except Exception:
            correo = ""
        self.correo = f" · {correo}" if correo else ""

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Inter", "B", 7.5)
        self.set_text_color(*GRIS)
        self.cell(0, 5, f"SIMULACRO {self.codigo} · PRIMER EJERCICIO", new_x="LMARGIN", new_y="TOP")
        self.cell(0, 5, self.seccion.upper(), align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*AZUL)
        self.set_line_width(0.4)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-12)
        self.set_font("Inter", "", 7)
        self.set_text_color(*GRIS)
        self.set_font("Inter", "", 6.5)
        self.cell(0, 5, f"Simulacro de práctica, no oficial · © 2026 Uri Ros{self.correo} · CC BY-NC-SA 4.0 "
                        "(preguntas propias; las de exámenes oficiales son del tribunal)", new_x="LMARGIN", new_y="TOP")
        self.set_font("Inter", "", 7)
        self.cell(0, 5, f"{self.page_no()}", align="R")

    def titulo(self, texto, sub=""):
        self.set_font("Inter", "B", 15)
        self.set_text_color(*AZUL)
        self.multi_cell(0, 8, texto, new_x="LMARGIN", new_y="NEXT")
        if sub:
            self.set_font("Inter", "", 9)
            self.set_text_color(*GRIS)
            self.multi_cell(0, 5, sub, new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*OCRE)
        self.set_line_width(0.8)
        self.line(self.l_margin, self.get_y() + 1.5, self.l_margin + 30, self.get_y() + 1.5)
        self.ln(6)


def _portada(pdf, codigo, n_com, n_esp):
    pdf.add_page()
    pdf.set_fill_color(*AZUL)
    pdf.rect(0, 0, pdf.w, 62, "F")
    pdf.set_xy(18, 16)
    pdf.set_font("Inter", "B", 9)
    pdf.set_text_color(*OCRE)
    pdf.cell(0, 5, "CUERPO ESPECIAL FACULTATIVO DE MARINA CIVIL · SIMULACRO", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(18)
    pdf.set_font("Inter", "B", 24)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 13, "Primer ejercicio · cuestionario tipo test", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(18)
    pdf.set_font("Inter", "", 11)
    pdf.cell(0, 7, f"Código del simulacro: {codigo} · generado el {date.today().strftime('%d/%m/%Y')}",
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(74)
    pdf.set_text_color(23, 32, 44)
    pdf.set_font("Inter", "B", 12)
    pdf.cell(0, 7, "Instrucciones", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    pdf.set_font("Inter", "", 10.5)
    instrucciones = [
        f"El cuestionario tiene 100 preguntas: {n_com} de Materias comunes (1 a {n_com}) y {n_esp} de "
        f"Materias específicas ({n_com + 1} a 100).",
        "Cada pregunta tiene cuatro respuestas alternativas y solo una es correcta.",
        "Todas las preguntas valen lo mismo. Cada respuesta errónea resta un tercio del valor de una "
        "correcta; las respuestas en blanco no penalizan.",
        "Tiempo: 3 horas. Marca tus respuestas en la hoja de respuestas del final.",
        "Calificación: de 0 a 20 puntos; para superar el ejercicio hacen falta 10.",
        "Corrige con la plantilla de soluciones, que va después de la hoja de respuestas, e incluye "
        "el tema de cada pregunta y su explicación.",
    ]
    for t in instrucciones:
        pdf.set_x(22)
        pdf.cell(5, 6.2, "•")
        pdf.multi_cell(0, 6.2, t, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
    pdf.ln(4)
    pdf.set_font("Inter", "I", 9)
    pdf.set_text_color(*GRIS)
    pdf.multi_cell(0, 5, "Formato según la base 6.4 de la convocatoria (BOE-A-2026-26057). El reparto de preguntas "
                         "por temas sigue la frecuencia de los exámenes oficiales desde 2017. Las preguntas son de los "
                         "bancos de la plataforma y del examen oficial del temario vigente. Material de práctica: no "
                         "procede del órgano de selección.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("Inter", "", 10)
    pdf.set_text_color(23, 32, 44)
    for etiqueta in ("Nombre y apellidos", "Fecha", "Hora de inicio y de fin"):
        pdf.cell(55, 9, etiqueta)
        y = pdf.get_y() + 7
        pdf.set_draw_color(*GRIS)
        pdf.set_line_width(0.2)
        pdf.line(pdf.l_margin + 55, y, pdf.w - pdf.r_margin, y)
        pdf.ln(11)


def _cuestionario(pdf, preguntas, n_com):
    pdf.seccion = "Cuestionario"
    pdf.add_page()
    for n, p in enumerate(preguntas, 1):
        if n == 1 or n == n_com + 1:
            if n == n_com + 1 and pdf.get_y() > pdf.h - 60:
                pdf.add_page()
            pdf.ln(1)
            pdf.set_font("Inter", "B", 10)
            pdf.set_text_color(*OCRE)
            pdf.cell(0, 6, "MATERIAS COMUNES" if n == 1 else "MATERIAS ESPECÍFICAS", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        # que la pregunta no se parta entre páginas
        alto = 6 + 5 * (len(p["pregunta"]) // 95 + 1) + sum(5 * (len(p["opciones"][l]) // 90 + 1) for l in LETRAS)
        if pdf.get_y() + alto > pdf.h - pdf.b_margin:
            pdf.add_page()
        pdf.set_text_color(23, 32, 44)
        pdf.set_font("Inter", "B", 9.5)
        pdf.cell(9, 5.2, f"{n}.")
        pdf.multi_cell(0, 5.2, p["pregunta"], new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Inter", "", 9.5)
        for l in LETRAS:
            pdf.set_x(pdf.l_margin + 9)
            pdf.cell(7, 5, f"{l.lower()})")
            pdf.multi_cell(0, 5, p["opciones"][l], new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2.2)


def _hoja_respuestas(pdf):
    pdf.seccion = "Hoja de respuestas"
    pdf.add_page()
    pdf.set_auto_page_break(False)
    pdf.titulo("Hoja de respuestas", "Rellena una sola casilla por pregunta. Deja en blanco las que no sepas: no restan.")
    x0, y0 = pdf.l_margin, pdf.get_y() + 2
    ancho_col = (pdf.w - pdf.l_margin - pdf.r_margin) / 4
    fila = 8.0
    for col in range(4):
        x = x0 + col * ancho_col
        pdf.set_font("Inter", "B", 8)
        pdf.set_text_color(*GRIS)
        for k, l in enumerate(LETRAS):
            pdf.set_xy(x + 10 + k * 8.5, y0)
            pdf.cell(6, 5, l, align="C")
        for r in range(25):
            n = col * 25 + r + 1
            y = y0 + 6 + r * fila
            pdf.set_xy(x, y)
            pdf.set_font("Inter", "B", 9)
            pdf.set_text_color(*(AZUL if n <= 25 else (23, 32, 44)))
            pdf.cell(9, 6, str(n), align="R")
            pdf.set_draw_color(*GRIS)
            pdf.set_line_width(0.25)
            for k in range(4):
                pdf.ellipse(x + 10.8 + k * 8.5, y + 0.8, 4.4, 4.4)
    pdf.set_y(y0 + 6 + 25 * fila + 4)
    pdf.set_font("Inter", "", 8.5)
    pdf.set_text_color(*GRIS)
    pdf.multi_cell(0, 4.6, "Preguntas 1 a 25: Materias comunes · 26 a 100: Materias específicas.\n"
                           "Nota = (aciertos − fallos / 3) / 100 × 20. Aprobado: 10 sobre 20.",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    pdf.set_font("Inter", "B", 10)
    pdf.set_text_color(23, 32, 44)
    for etiqueta in ("Aciertos", "Fallos", "En blanco", "Nota / 20"):
        pdf.cell(21, 9, etiqueta)
        pdf.set_draw_color(*GRIS)
        pdf.rect(pdf.get_x(), pdf.get_y() + 1, 16, 7)
        pdf.cell(22.5, 9, "")
    pdf.ln(10)
    pdf.set_auto_page_break(True, 18)


def _plantilla(pdf, preguntas, codigo):
    pdf.seccion = "Plantilla de soluciones"
    pdf.add_page()
    pdf.titulo("Plantilla de soluciones", f"Simulacro {codigo}. Al lado de cada respuesta, el tema del que sale la pregunta.")
    x0, y0 = pdf.l_margin, pdf.get_y()
    ancho_col = (pdf.w - pdf.l_margin - pdf.r_margin) / 4
    for i, p in enumerate(preguntas):
        col, r = divmod(i, 25)
        pdf.set_xy(x0 + col * ancho_col, y0 + r * 6.2)
        pdf.set_font("Inter", "B", 9.5)
        pdf.set_text_color(23, 32, 44)
        pdf.cell(9, 6, f"{i + 1}.", align="R")
        pdf.set_text_color(*AZUL)
        pdf.cell(7, 6, p["correcta"], align="C")
        pdf.set_font("Inter", "", 7.5)
        pdf.set_text_color(*GRIS)
        pdf.cell(0, 6, _tema_de(p) or "oficial")
    pdf.set_y(y0 + 25 * 6.2 + 6)

    pdf.set_font("Inter", "B", 12)
    pdf.set_text_color(*AZUL)
    pdf.cell(0, 8, "Explicaciones", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    for i, p in enumerate(preguntas, 1):
        expl = p.get("explicacion") or "Sin explicación propia: consulta el resumen del tema."
        cod = _tema_de(p)
        tipo, num = tema_desde_codigo(cod) if cod else (None, None)
        tema = f"{cod} · {titulo_corto(tipo, num, 60)}" if tipo else "Examen oficial del temario vigente"
        alto = 5 + 4.4 * (len(expl) // 110 + 1)
        if pdf.get_y() + alto > pdf.h - pdf.b_margin:
            pdf.add_page()
        pdf.set_font("Inter", "B", 8.5)
        pdf.set_text_color(23, 32, 44)
        pdf.cell(9, 4.6, f"{i}.")
        pdf.set_text_color(*AZUL)
        pdf.cell(6, 4.6, p["correcta"])
        pdf.set_font("Inter", "", 7.5)
        pdf.set_text_color(*GRIS)
        pdf.cell(0, 4.6, tema, new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(pdf.l_margin + 15)
        pdf.set_font("Inter", "", 8.5)
        pdf.set_text_color(23, 32, 44)
        pdf.multi_cell(0, 4.4, expl, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1.6)


@st.cache_data(ttl=3600, show_spinner=False)
def pdf_simulacro(semilla, _firma):
    _, _, preguntas = _examen(semilla, _firma)
    codigo = _codigo(semilla)
    n_com = sum(1 for p in preguntas if _tema_de(p).startswith("C"))
    pdf = _Pdf(codigo)
    _portada(pdf, codigo, n_com, len(preguntas) - n_com)
    _cuestionario(pdf, preguntas, n_com)
    _hoja_respuestas(pdf)
    _plantilla(pdf, preguntas, codigo)
    return bytes(pdf.output())


# ---------------------------------------------------------------- interfaz
def renderizar_simulacro():
    st.markdown(
        "Un examen como el del **primer ejercicio** (base 6.4 de la convocatoria): **100 preguntas, 25 de Materias "
        "comunes y 75 de Materias específicas**, 3 horas, cada error resta 1/3 y se aprueba con **10 sobre 20**. "
        "Las preguntas se reparten por el temario con **más peso en los temas que más pregunta el Tribunal**.")
    clave = "simexamen_semilla"
    c1, c2 = st.columns([1, 1], vertical_alignment="bottom")
    if c1.button("Generar un examen nuevo", type="primary", icon=":material/casino:", width="stretch"):
        st.session_state[clave] = random.randrange(36 ** 6)
        st.session_state.pop("simexamen_codigo", None)
    pedido = c2.text_input("¿Tienes un código? Recupera el mismo examen", placeholder="S-4K2Q9Z",
                           key="simexamen_codigo")
    if pedido:
        s = _semilla(pedido)
        if s is None:
            st.warning("Ese código no es válido: tiene la forma S-XXXXXX.")
        else:
            st.session_state[clave] = s
    semilla = st.session_state.get(clave)
    if semilla is None:
        return

    firma = firma_examenes()
    rutas, ids, preguntas = _examen(semilla, firma)
    if len(ids) < 100:
        st.info("Todavía no hay preguntas suficientes para un examen completo.")
        if not ids:
            return
    codigo = _codigo(semilla)
    with st.container(border=True):
        a, b = st.columns([3, 2], vertical_alignment="center")
        a.markdown(f"**Examen {codigo}** · {len(ids)} preguntas · "
                   f"{sum(1 for p in preguntas if _tema_de(p).startswith('C'))} comunes. "
                   "Guarda el código para repetirlo o compartirlo.")
        with b:
            with st.spinner("Preparando el PDF…"):
                datos = pdf_simulacro(semilla, firma)
            st.download_button("Descargar en PDF para imprimir", datos, file_name=f"Simulacro_{codigo}.pdf",
                               mime="application/pdf", icon=":material/print:", width="stretch")
        st.caption("El PDF lleva el cuestionario, una hoja de respuestas y la plantilla con el tema y la explicación "
                   "de cada pregunta. O hazlo aquí abajo: se corrige solo al entregar.")
    renderizar_test(rutas, key=f"simexamen_{semilla}", etiqueta=ETIQUETA_SIMULACRO, orden_fijo=ids)
