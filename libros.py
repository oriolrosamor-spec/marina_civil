"""Libros de Marina Civil: los resúmenes de cada bloque en un solo PDF, con portada, índice y contraportada.

Estilo sobrio de libro de oposiciones: papel blanco, filetes azules y tipografía con serifa.
Los resúmenes se unen tal cual (no se tocan) y se sellan al pie con autor, correo y licencia.
El correo sale de los secretos al generar el libro: nunca se guarda en el repositorio, que es público.
"""
import io
from pathlib import Path

from fpdf import FPDF
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, FloatObject, NameObject, NumberObject

RAIZ = Path(__file__).resolve().parent
FUENTES = RAIZ / "contenidos" / "fuentes"
MAT = RAIZ / "materiales"

AUTOR = "Uri Ros"
VERSION = "Versión 1.0 · diciembre de 2026"
LICENCIA = "CC BY-NC-SA 4.0"
LICENCIA_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/deed.es"
AZUL, AZUL2, GRIS, TINTA, FILETE = (11, 46, 89), (29, 79, 145), (91, 100, 116), (23, 32, 44), (205, 214, 226)

PARTES = {
    "comunes": {"nombre": "Materias Comunes", "prefijo": "C", "uso": "Resúmenes para la exposición oral"},
    "especificas": {"nombre": "Materias Específicas", "prefijo": "E", "uso": "Resúmenes para el desarrollo escrito"},
}
PARA_QUIEN = ("Pensado para quien prepara la oposición al Cuerpo Especial Facultativo de Marina Civil y quiere "
              "aprobarla, y también para quien quiere entender de verdad cómo se ordena el mundo marítimo: la norma, "
              "el buque, el puerto y la mar.")


class _Hoja(FPDF):
    def __init__(self):
        super().__init__(format="A4")
        self.set_auto_page_break(False)
        self.set_margins(24, 20, 24)
        for estilo, f in (("", "SourceSerif4-400-normal.ttf"), ("B", "SourceSerif4-700-normal.ttf"),
                          ("I", "SourceSerif4-400-italic.ttf")):
            self.add_font("Serif", estilo, str(FUENTES / f))
        for estilo, f in (("", "Inter-400-normal.ttf"), ("B", "Inter-700-normal.ttf"), ("I", "Inter-400-italic.ttf")):
            self.add_font("Sans", estilo, str(FUENTES / f))

    def filetes(self, y, invertido=False):
        """Filete doble: grueso y fino (o al revés)."""
        self.set_fill_color(*AZUL)
        gordo, fino = (y, y + 2.2) if not invertido else (y + 1.6, y)
        self.rect(24, gordo, 162, 1.1, "F")
        self.rect(24, fino, 162, 0.3, "F")

    def centrado(self, y, texto, fuente, estilo, tam, color, alto=None, ancho=162):
        self.set_xy((210 - ancho) / 2, y)
        self.set_font(fuente, estilo, tam)
        self.set_text_color(*color)
        self.multi_cell(ancho, alto or tam * 0.48, texto, align="C", new_x="LMARGIN", new_y="NEXT")
        return self.get_y()


def _portada(pdf, titulo, subtitulo, detalle):
    pdf.add_page()
    pdf.set_fill_color(*AZUL)
    pdf.rect(0, 0, 210, 14, "F")
    pdf.filetes(20)
    pdf.centrado(52, "OPOSICIONES 2027", "Sans", "B", 11, AZUL2)
    pdf.set_fill_color(*AZUL2)
    pdf.rect(97, 61, 16, 0.4, "F")
    y = pdf.centrado(72, "Cuerpo Especial Facultativo\nde Marina Civil", "Serif", "B", 28, AZUL, alto=12.5)
    pdf.set_fill_color(*FILETE)
    pdf.rect(60, y + 10, 90, 0.4, "F")
    y = pdf.centrado(y + 20, titulo, "Serif", "I", 22, AZUL2, alto=10)
    pdf.centrado(y + 4, subtitulo, "Sans", "", 10.5, GRIS, alto=5.5)
    pdf.centrado(y + 14, detalle, "Sans", "", 9, GRIS, alto=5)
    pdf.centrado(206, AUTOR, "Serif", "B", 17, AZUL)
    pdf.centrado(216, "Edición propia, de libre uso para el estudio", "Serif", "I", 10.5, GRIS)
    pdf.filetes(248, invertido=True)
    pdf.centrado(256, f"{VERSION} · © 2026 {AUTOR} · Licencia {LICENCIA}", "Sans", "", 8, GRIS)
    pdf.centrado(261, "Material de estudio NO OFICIAL: no sustituye a la normativa ni a las bases de la convocatoria.",
                 "Sans", "", 8, GRIS)
    pdf.set_fill_color(*AZUL)
    pdf.rect(0, 283, 210, 14, "F")


def _portadilla(pdf, titulo, subtitulo):
    pdf.add_page()
    pdf.filetes(20)
    pdf.centrado(110, "OPOSICIONES 2027 · MARINA CIVIL", "Sans", "B", 9.5, AZUL2)
    pdf.centrado(122, titulo, "Serif", "B", 30, AZUL, alto=13)
    pdf.centrado(140, subtitulo, "Serif", "I", 13, GRIS)
    pdf.filetes(262, invertido=True)


def _paginas_indice(entradas):
    """Cuántas páginas ocupa el índice: se maqueta una vez en borrador con números de página ficticios."""
    borrador = _Hoja()
    _indice(borrador, [{**e, "pagina": 999} for e in entradas], [])
    return borrador.page_no()


def _indice(pdf, entradas, enlaces):
    """Índice: código, título y página. Apunta en `enlaces` dónde va cada enlace para añadirlo luego con pypdf."""
    def nueva(primera):
        pdf.add_page()
        pdf.filetes(20)
        if primera:
            pdf.set_xy(24, 32)
            pdf.set_font("Serif", "B", 24)
            pdf.set_text_color(*AZUL)
            pdf.cell(0, 12, "Índice", new_x="LMARGIN", new_y="NEXT")
            pdf.set_xy(24, 46)
            pdf.set_font("Serif", "I", 10)
            pdf.set_text_color(*GRIS)
            pdf.multi_cell(162, 5, PARA_QUIEN, new_x="LMARGIN", new_y="NEXT")
            return pdf.get_y() + 6
        return 32

    y = nueva(True)
    for e in entradas:
        if y > 268:
            y = nueva(False)
        if e["cabecera"]:
            y += 3
            pdf.set_xy(24, y)
            pdf.set_font("Sans", "B", 9.5)
            pdf.set_text_color(*AZUL2)
            pdf.cell(140, 6, e["titulo"].upper())
            pdf.cell(22, 6, str(e["pagina"]), align="R")
            pdf.set_fill_color(*AZUL2)
            pdf.rect(24, y + 6.4, 162, 0.3, "F")
            enlaces.append((pdf.page_no() - 1, (24, y, 186, y + 6), e["pagina"] - 1))
            y += 8.5
            continue
        pdf.set_xy(24, y)
        pdf.set_font("Sans", "B", 8.6)
        pdf.set_text_color(*AZUL)
        pdf.cell(14, 6, e["codigo"])
        pdf.set_font("Serif", "", 9.8)
        pdf.set_text_color(*TINTA)
        titulo = e["titulo"]
        while pdf.get_string_width(titulo) > 132 and len(titulo) > 10:
            titulo = titulo[:-2].rstrip(" ,.;:·") + "…"
        pdf.cell(134, 6, titulo)
        pdf.set_font("Sans", "", 8.6)
        pdf.set_text_color(*GRIS)
        pdf.cell(14, 6, str(e["pagina"]), align="R")
        pdf.set_draw_color(*FILETE)
        pdf.set_line_width(0.15)
        pdf.line(38, y + 6, 186, y + 6)
        enlaces.append((pdf.page_no() - 1, (24, y, 186, y + 6), e["pagina"] - 1))
        y += 6.4
    pdf.set_xy(24, max(y + 6, 250) if y < 250 else y + 6)
    pdf.set_font("Sans", "", 7.6)
    pdf.set_text_color(*GRIS)
    pdf.multi_cell(162, 3.8, "Los números son las páginas del PDF. Pulsa un tema para ir a él; el panel de "
                             "marcadores del lector también lleva a cada uno.", new_x="LMARGIN", new_y="NEXT")


def _contraportada(pdf, correo, web):
    pdf.add_page()
    pdf.set_fill_color(*AZUL)
    pdf.rect(0, 0, 210, 14, "F")
    pdf.filetes(20)
    pdf.centrado(70, "Cuerpo Especial Facultativo de Marina Civil", "Serif", "B", 16, AZUL)
    pdf.centrado(80, "Oposiciones 2027", "Serif", "I", 12, AZUL2)
    pdf.set_fill_color(*FILETE)
    pdf.rect(80, 92, 50, 0.4, "F")
    pdf.centrado(102, "Estos resúmenes nacen de estudiar la oposición tema a tema, con la normativa vigente del BOE y "
                      "de la OMI y con la vista puesta en lo que pregunta el Tribunal. Los reúno aquí en un solo "
                      "volumen para quien prefiere estudiar en papel o sin conexión. " + PARA_QUIEN,
                 "Serif", "", 11, TINTA, alto=6, ancho=140)
    pdf.centrado(168, AUTOR, "Serif", "B", 15, AZUL)
    y = 177
    if correo:
        y = pdf.centrado(y, correo, "Sans", "", 9.5, GRIS) + 1
    if web:
        pdf.centrado(y, web, "Sans", "B", 9.5, AZUL2)
    pdf.filetes(232, invertido=True)
    pdf.centrado(240, f"{VERSION} · © 2026 {AUTOR} · {LICENCIA}", "Sans", "B", 8.5, AZUL)
    pdf.centrado(246, "Puedes estudiar con este libro, guardarlo, imprimirlo, compartirlo y adaptarlo, siempre que "
                      "cites al autor, no lo uses con fines comerciales y compartas lo que hagas con la misma licencia.",
                 "Sans", "", 7.8, GRIS, alto=4, ancho=150)
    pdf.centrado(256, LICENCIA_URL, "Sans", "", 7.8, AZUL2)
    pdf.centrado(264, "Material de estudio NO OFICIAL, de elaboración propia. No está vinculado al Ministerio ni al "
                      "Tribunal; ante una duda, mandan la norma y las bases de la convocatoria.",
                 "Sans", "", 7.5, GRIS, alto=4, ancho=150)
    pdf.set_fill_color(*AZUL)
    pdf.rect(0, 283, 210, 14, "F")


def _sello(correo):
    """Capa con la línea de autoría y licencia, al pie de cada página de los resúmenes."""
    capa = FPDF(unit="pt", format="A4")
    capa.set_auto_page_break(False)
    capa.add_page()
    capa.set_font("Helvetica", "", 5.6)  # tipografía estándar: no se incrusta y el sello no engorda el PDF
    capa.set_text_color(130, 138, 150)
    capa.set_xy(0, capa.h - 11)
    capa.cell(capa.w, 7, f"© 2026 {AUTOR}" + (f" · {correo}" if correo else "") + f" · {LICENCIA} · para estudiar "
              "y compartir, sin fines comerciales · creativecommons.org/licenses/by-nc-sa/4.0", align="C")
    return PdfReader(io.BytesIO(bytes(capa.output()))).pages[0]


def libro(bloques, epigrafes, correo="", web=""):
    """PDF de uno o varios bloques: portada, índice, (portadilla por bloque), resúmenes y contraportada.

    bloques: ["comunes"], ["especificas"] o ambos. epigrafes: {tipo: {num: título corto}}.
    """
    # 1. qué entra y cuántas páginas ocupa cada resumen
    partes = []
    for tipo in bloques:
        temas = []
        for num, titulo in sorted(epigrafes[tipo].items()):
            cod = f"{PARTES[tipo]['prefijo']}{num:03d}"
            ficheros = sorted((MAT / tipo / "resumenes").glob(f"{cod}_*.pdf"),
                              key=lambda f: (not f.name.startswith(f"{cod}_01"), f.name))
            if ficheros:  # la ficha infográfica, delante del resumen (que no se toca)
                ficheros = sorted((MAT / tipo / "fichas").glob(f"{cod}_*.pdf")) + ficheros
            if ficheros:
                temas.append({"codigo": cod, "titulo": titulo, "ficheros": ficheros,
                              "paginas": sum(len(PdfReader(f).pages) for f in ficheros)})
        partes.append((tipo, temas))
    gran_libro = len(bloques) > 1

    # 2. índice: primero se calcula cuántas páginas ocupa, para saber dónde empieza cada tema
    entradas = []
    for tipo, temas in partes:
        if gran_libro:
            entradas.append({"cabecera": True, "titulo": PARTES[tipo]["nombre"]})
        entradas += [{"cabecera": False, **t} for t in temas]
    n_indice = _paginas_indice(entradas)
    pagina = 1 + n_indice + 1  # portada + índice; la siguiente es la primera de contenido
    for e in entradas:
        if e["cabecera"]:
            e["pagina"] = pagina
            pagina += 1  # portadilla
        else:
            e["pagina"] = pagina
            pagina += e["paginas"]

    # 3. portada e índice (fpdf)
    pdf = _Hoja()
    pdf.set_author(AUTOR)
    if gran_libro:
        titulo, sub = "Temario completo", "Materias Comunes y Materias Específicas"
    else:
        titulo, sub = PARTES[bloques[0]]["nombre"], PARTES[bloques[0]]["uso"]
    n_temas = sum(len(t) for _, t in partes)
    n_pags = pagina  # contando la contraportada
    _portada(pdf, titulo, sub, f"{n_temas} temas · {n_pags} páginas")
    enlaces = []
    _indice(pdf, entradas, enlaces)
    while pdf.page_no() < 1 + n_indice:  # si el índice ocupa menos de lo previsto, una página en blanco
        pdf.add_page()
    frente = PdfReader(io.BytesIO(bytes(pdf.output())))
    assert len(frente.pages) == 1 + n_indice, "el índice ha ocupado más páginas de las previstas"

    # 4. el libro: portada, índice, (portadillas) y resúmenes sellados
    sello = _sello(correo)
    w = PdfWriter()
    for p in frente.pages:
        w.add_page(p)
    for tipo, temas in partes:
        padre = None
        if gran_libro:
            hoja = _Hoja()
            _portadilla(hoja, PARTES[tipo]["nombre"], PARTES[tipo]["uso"])
            w.add_page(PdfReader(io.BytesIO(bytes(hoja.output()))).pages[0])
            padre = w.add_outline_item(PARTES[tipo]["nombre"], len(w.pages) - 1)
        for t in temas:
            inicio = len(w.pages)
            for f in t["ficheros"]:
                for p in PdfReader(f).pages:
                    w.add_page(p).merge_page(sello)  # pypdf 7: se sella la página ya dentro del libro
            w.add_outline_item(f"{t['codigo']} · {t['titulo']}", inicio, parent=padre)
    hoja = _Hoja()
    _contraportada(hoja, correo, web)
    w.add_page(PdfReader(io.BytesIO(bytes(hoja.output()))).pages[0])

    # 5. enlaces del índice (coordenadas de fpdf en mm, origen arriba; las de PDF en puntos, origen abajo)
    k = 72 / 25.4
    for pag, (x1, y1, x2, y2), destino in enlaces:
        anot = DictionaryObject({
            NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Link"),
            NameObject("/Rect"): ArrayObject([FloatObject(v) for v in (x1 * k, (297 - y2) * k, x2 * k, (297 - y1) * k)]),
            NameObject("/Border"): ArrayObject([NumberObject(0)] * 3),
            NameObject("/Dest"): ArrayObject([w.pages[destino].indirect_reference, NameObject("/Fit")]),
        })
        pagina = w.pages[pag]
        if "/Annots" not in pagina:
            pagina[NameObject("/Annots")] = ArrayObject()
        pagina["/Annots"].append(w._add_object(anot))
    w.add_metadata({"/Title": f"Marina Civil · Oposiciones 2027 · {titulo}", "/Author": AUTOR,
                    "/Subject": VERSION, "/Keywords": f"{LICENCIA} {LICENCIA_URL}"})
    for p in w.pages:  # al sellar, pypdf deja el contenido sin comprimir: se vuelve a comprimir
        p.compress_content_streams()
    salida = io.BytesIO()
    w.write(salida)
    return salida.getvalue()
