"""Utilidades compartidas: rutas, temario, estilos, visor de documentos y fechas."""

import base64
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import streamlit as st

import almacen

BASE_DIR = Path(__file__).parent
MAT_DIR = BASE_DIR / "materiales"
ZONA = ZoneInfo("Europe/Madrid")
REPO_APP = "oriolrosamor-spec/marina_civil"

BLOQUES = {
    "comunes": {"prefijo": "C", "total": 17, "nombre": "Materias Comunes"},
    "especificas": {"prefijo": "E", "total": 101, "nombre": "Materias Específicas"},
}
CATEGORIAS = {
    "pdfs": "Normativa",
    "resumenes": "Resumen",
    "tests": "Test",
    "audios": "Audio",
    "diagramas": "Esquemas",
}
SUFIJOS_TIPO = {"Normativa", "Resumen", "Test", "Cantado", "Diagramas", "Esquema", "Audio"}


# ---------------------------------------------------------------- temario
@st.cache_data
def cargar_temario():
    ruta = BASE_DIR / "data" / "temario.json"
    if ruta.exists():
        return json.loads(ruta.read_text(encoding="utf-8"))
    return {"comunes": {}, "especificas": {}}


def codigo_tema(tipo, num):
    return f"{BLOQUES[tipo]['prefijo']}{int(num):03d}"


def epigrafe(tipo, num):
    return cargar_temario().get(tipo, {}).get(str(int(num)), f"Tema {int(num)}")


# Nombres largos de normas que se repiten en muchos epígrafes: se abrevian en los títulos cortos
# para que quepa lo que distingue un tema de otro (capítulo, anexo, parte...).
ABREVIATURAS = [
    ("Texto Refundido de la Ley de Puertos del Estado y de la Marina Mercante, aprobado por Real Decreto Legislativo 2/2011, de 5 de septiembre", "TRLPEMM"),
    ("Ley 14/2014, de 24 de julio, de Navegación Marítima", "Ley de Navegación Marítima"),
    ("Convenio Internacional para prevenir la contaminación por los buques, 1973 (MARPOL)", "MARPOL"),
    ("Convenio Internacional para la Seguridad de la Vida Humana en el Mar, 1974 (SOLAS)", "SOLAS"),
    ("Convenio SOLAS 1974", "SOLAS"),
]
_SUBDIVISIONES = ("Capítulo", "Anexo", "Parte", "Libro", "Título", "Protocolo")


def _frases(texto):
    for largo, corto in ABREVIATURAS:
        texto = texto.replace(largo, corto)
    return [f.rstrip(".") for f in texto.split(". ") if f.strip()]


@st.cache_data
def _bases_repetidas():
    """Primeras frases (ya abreviadas) que comparten varios temas del mismo bloque."""
    repetidas = set()
    for tipo, temas in cargar_temario().items():
        vistas = {}
        for txt in temas.values():
            base = _frases(txt)[0] if txt else ""
            vistas[base] = vistas.get(base, 0) + 1
        repetidas |= {b for b, n in vistas.items() if n > 1}
    return repetidas


def titulo_corto(tipo, num, maximo=70):
    """Primera frase del epígrafe oficial, recortada. Si varios temas empiezan igual (SOLAS, MARPOL...),
    añade la frase siguiente (capítulo, anexo...) para distinguirlos."""
    frases = _frases(epigrafe(tipo, num))
    texto = frases[0] if frases else f"Tema {int(num)}"
    i = 1
    if len(frases) > 1 and (texto in _bases_repetidas() or frases[1].startswith(_SUBDIVISIONES)):
        texto = f"{texto} · {frases[1]}"
        i = 2
    # «Capítulo V» o «Anexo I» a secas dicen poco: se añade de qué tratan
    while i < len(frases) and len(cola := re.split(r"[:·]", texto)[-1].strip()) < 22 and cola.startswith(_SUBDIVISIONES):
        texto = f"{texto}. {frases[i]}"
        i += 1
    return texto if len(texto) <= maximo else texto[: maximo - 1].rstrip() + "…"


def tema_desde_codigo(codigo):
    """'C001' -> ('comunes', 1). Devuelve (None, None) si no es un código de tema."""
    if len(codigo) >= 4 and codigo[1:4].isdigit():
        for tipo, cfg in BLOQUES.items():
            if codigo[0].upper() == cfg["prefijo"]:
                return tipo, int(codigo[1:4])
    return None, None


# ---------------------------------------------------------------- materiales
def _firma_materiales():
    """Cambia en cuanto se añade, borra o renombra un archivo de materiales/."""
    firma = []
    for tipo in BLOQUES:
        for cat in CATEGORIAS:
            carpeta = MAT_DIR / tipo / cat
            firma.append(carpeta.stat().st_mtime_ns if carpeta.exists() else 0)
    return tuple(firma)


def inventario():
    """{(tipo, codigo): {categoria: [rutas]}} para todos los temas."""
    return _inventario(_firma_materiales())


@st.cache_data(ttl=3600)
def _inventario(firma):  # sin guion bajo: Streamlit no cachearía por él
    inv = {}
    for tipo, cfg in BLOQUES.items():
        for cat in CATEGORIAS:
            carpeta = MAT_DIR / tipo / cat
            if not carpeta.exists():
                continue
            for f in sorted(carpeta.iterdir()):
                if f.name.startswith(".") or not f.is_file():
                    continue
                cod = f.name[:4]
                inv.setdefault((tipo, cod), {}).setdefault(cat, []).append(str(f))
    return inv


@st.cache_data(ttl=600)
def _enlaces_normativa():
    enlaces = {}
    # BOE (generado por contenidos/normativa.py) + fuentes no BOE (UE, OMI…), mantenidas a mano
    for nombre in ("normativa_enlaces.json", "enlaces_externos.json"):
        ruta = BASE_DIR / "data" / nombre
        if ruta.exists():
            for cod, lista in json.loads(ruta.read_text(encoding="utf-8")).items():
                enlaces.setdefault(cod, []).extend(lista)
    return enlaces


def enlaces_normativa(codigo):
    """Normas del tema con su enlace al texto consolidado del BOE."""
    return _enlaces_normativa().get(codigo, [])


def materiales_tema(tipo, num):
    return inventario().get((tipo, codigo_tema(tipo, num)), {})


def archivos_carpeta(*partes, extensiones=None):
    carpeta = MAT_DIR.joinpath(*partes)
    if not carpeta.exists():
        return []
    return sorted(
        f for f in carpeta.iterdir()
        if f.is_file() and not f.name.startswith(".") and (extensiones is None or f.suffix.lower() in extensiones)
    )


def nombre_legible(ruta):
    """'C001_00_Constitucion_Espanola_1978_Completa_Normativa.pdf' -> 'Constitucion Espanola 1978 Completa'."""
    partes = Path(ruta).stem.split("_")
    if len(partes) >= 2 and len(partes[0]) == 4 and partes[0][1:].isdigit():
        partes = partes[1:]
        if partes and partes[0].isdigit():
            partes = partes[1:]
    while len(partes) > 1 and partes[-1] in SUFIJOS_TIPO:
        partes = partes[:-1]
    texto = " ".join(partes).strip()
    if not texto or texto == "General":
        return "Tema completo"
    return texto


def estado_temario():
    """Resumen de cobertura por bloque."""
    inv = inventario()
    filas = []
    for tipo, cfg in BLOQUES.items():
        for n in range(1, cfg["total"] + 1):
            mats = inv.get((tipo, codigo_tema(tipo, n)), {})
            filas.append({
                "Bloque": cfg["nombre"].replace("Materias ", ""),
                "Tema": codigo_tema(tipo, n),
                "Título": titulo_corto(tipo, n, 90),
                **{nombre: len(mats.get(cat, [])) for cat, nombre in CATEGORIAS.items()},
                "_tiene": bool(mats),
            })
    return filas


# ---------------------------------------------------------------- estilos
@st.cache_resource
def _css_fuente():
    ruta = BASE_DIR / "assets" / "Bourrasque-Regular.otf"
    if not ruta.exists():
        return ""
    b64 = base64.b64encode(ruta.read_bytes()).decode("utf-8")
    return f"@font-face {{ font-family: 'Bourrasque'; src: url(data:font/otf;base64,{b64}) format('opentype'); }}"


def aplicar_estilos():
    st.markdown(
        f"""
        <style>
        {_css_fuente()}
        /* Títulos de estilo editorial: azul de marca, gruesos y apretados (misma línea que la portada). */
        h1, h2, h3 {{ color: #0b2e59 !important; font-weight: 800 !important; letter-spacing: -.03em; }}
        h1 {{ font-size: 2.5rem !important; line-height: 1.08 !important; padding-top: .2rem !important; }}
        h2 {{ font-size: 1.75rem !important; letter-spacing: -.025em; }}
        h3 {{ font-size: 1.3rem !important; letter-spacing: -.02em; }}
        /* Botones en píldora, como en la portada. */
        .stButton button, .stDownloadButton button, .stLinkButton a, .stFormSubmitButton button,
        [data-testid="stPopover"] button {{ border-radius: 999px !important; font-weight: 600; }}
        /* Pestañas, desplegables y contenedores. */
        .stTabs [data-baseweb="tab"] p {{ font-weight: 600; }}
        .stTabs [aria-selected="true"] p {{ color: #0b2e59; }}
        [data-testid="stExpander"] details {{ border-radius: 12px !important; }}
        [data-testid="stVerticalBlockBorderWrapper"] {{ border-radius: 14px !important; }}
        [data-testid="stMetricValue"] {{ color: #0b2e59; font-weight: 800; letter-spacing: -.02em; }}
        [data-testid="stMetricLabel"] p {{ font-weight: 600; font-size: .72rem !important; letter-spacing: .1em;
                                           text-transform: uppercase; color: #b8892d; }}
        /* Menú lateral: cabeceras de sección como antetítulos en ocre. */
        [data-testid="stNavSectionHeader"], [data-testid="stNavSectionHeader"] * {{
            font-weight: 700 !important; font-size: .7rem !important; letter-spacing: .14em; text-transform: uppercase;
            color: #b8892d !important; }}
        .block-container {{ padding-top: 2rem; padding-bottom: 3rem; max-width: 1150px; }}
        .tarjeta {{
            border: 1px solid #dbe3ec; border-radius: 12px; padding: 1rem 1.1rem;
            background: #f8fafc; height: 100%;
        }}
        .tarjeta .cifra {{ font-size: 2rem; font-weight: 700; color: #0b2e59; line-height: 1.1; }}
        .tarjeta .etq {{ font-size: .85rem; color: #475569; }}
        .barra-prog {{ margin: .15rem 0 .7rem; }}
        .barra-txt {{ font-size: .88rem; color: #334155; margin-bottom: .25rem; }}
        .barra-fondo {{ height: 10px; border-radius: 6px; background: #e8edf3; overflow: hidden; }}
        .barra-relleno {{ height: 100%; border-radius: 6px; }}
        .epigrafe {{ color: #475569; font-size: .95rem; border-left: 3px solid #b8892d; padding-left: .8rem; margin: .3rem 0 1rem; }}
        .nuevo {{ background: #dc2626; color: white; border-radius: 6px; padding: 1px 7px; font-size: .75rem; font-weight: 700; }}
        /* ---------- portada (estilo editorial, azul y ocre) ---------- */
        .aviso-portada {{ background: #f6efe0; border: 1px solid #ead9b5; border-radius: 10px; padding: .7rem 1.1rem;
                          display: flex; gap: .9rem; flex-wrap: wrap; align-items: baseline; margin-bottom: 1.6rem; }}
        .aviso-portada b {{ color: #0b2e59; font-size: 1.05rem; letter-spacing: -.01em; }}
        .aviso-portada span {{ color: #8a6a26; font-weight: 600; font-size: .92rem; }}
        .banda-pag {{ background-color: #1f2a5e; background-size: cover; background-position: center; color: #fff;
                      padding: 1.25rem 1.5rem 1.2rem; margin: .2rem 0 1.1rem; border-left: 6px solid #e27022; }}
        .banda-pag .kick {{ font-weight: 700; font-size: .74rem; letter-spacing: .12em; text-transform: uppercase; color: #f6a86e; }}
        .banda-pag .tit {{ font-weight: 800; font-size: 2.1rem; line-height: 1.1; letter-spacing: -.025em; margin-top: .25rem; }}
        .preg-bar {{ display: flex; align-items: baseline; gap: .7rem; background: #1f2a5e; color: #fff; border-left: 5px solid #e27022;
                     padding: .45rem .9rem; font-weight: 700; font-size: .78rem; letter-spacing: .08em; text-transform: uppercase; }}
        .preg-bar .n {{ color: #f6a86e; font-size: 1.15rem; font-weight: 800; letter-spacing: 0; }}
        .preg-txt {{ background: #f2f3f7; padding: .8rem 1rem; font-weight: 650; font-size: 1.08rem; line-height: 1.45;
                     color: #11172a; margin-bottom: .6rem; }}
        .preg-lista {{ border-left: 4px solid #e27022; background: #f2f3f7; padding: .45rem .8rem; font-weight: 650; margin: .4rem 0 .3rem; }}
        .preg-lista .n {{ color: #e27022; font-weight: 800; margin-right: .35rem; }}
        .ante {{ font-weight: 700; font-size: .76rem; letter-spacing: .16em; text-transform: uppercase; color: #b8892d; margin-top: .4rem; }}
        .hero-titulo {{ font-weight: 800; font-size: clamp(1.9rem, 3.3vw, 3.05rem); line-height: 1.05; letter-spacing: -.035em;
                        color: #0b2e59; margin: .55rem 0 .7rem; }}
        .hero-titulo span {{ display: block; white-space: nowrap; }}
        .hero-sub {{ font-weight: 700; font-size: 1.4rem; color: #b8892d; letter-spacing: -.01em; margin-bottom: .6rem; }}
        .hero-lead {{ font-size: 1.08rem; line-height: 1.55; color: #5b6474; max-width: 560px; }}
        .st-key-hero, .st-key-cierre {{ margin-bottom: 1.2rem; }}
        .st-key-hero button, .st-key-cierre button {{ border-radius: 999px !important; font-weight: 600; }}
        .st-key-hero img {{ border-radius: 0; box-shadow: none; transform: scale(1.12); transform-origin: center; }}
        .franja-cifras {{ display: grid; grid-template-columns: repeat(4, 1fr); background: rgba(11,46,89,.06);
                          border: 1px solid rgba(11,46,89,.08); border-radius: 14px; padding: 1.6rem 1.8rem; margin: .6rem 0 2.6rem; }}
        .franja-cifras div + div {{ border-left: 1px solid rgba(11,46,89,.12); padding-left: 1.6rem; }}
        .franja-cifras b {{ display: block; font-size: 2.4rem; font-weight: 800; letter-spacing: -.03em; line-height: 1; color: #0b2e59; }}
        .franja-cifras span {{ display: block; margin-top: .45rem; font-weight: 600; font-size: .74rem; letter-spacing: .12em;
                               text-transform: uppercase; color: #b8892d; }}
        .seccion {{ font-weight: 800; font-size: 1.85rem; letter-spacing: -.025em; line-height: 1.15; color: #0b2e59; margin: .35rem 0 1.1rem; }}
        .acceso .icono {{ display: inline-flex; width: 46px; height: 46px; border-radius: 12px; background: #eef2f7; align-items: center; justify-content: center; }}
        .acceso svg {{ width: 26px; height: 26px; stroke: #0b2e59; fill: none; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }}
        .acceso svg .oro {{ fill: #b8892d; stroke: #b8892d; }}
        .gratis {{ display: inline-block; margin-left: .6rem; background: #b8892d; color: #fff; border-radius: 999px; padding: .12rem .6rem; letter-spacing: .08em; vertical-align: 1px; }}
        .acceso .t {{ font-weight: 800; font-size: 1.3rem; letter-spacing: -.02em; color: #0b2e59;
                      line-height: 1.15; margin: .7rem 0 .45rem; }}
        .acceso p {{ font-size: .9rem; line-height: 1.5; color: #5b6474; min-height: 6em; margin: 0; }}
        [class*="st-key-acceso_"] {{ border-radius: 14px !important; }}
        [class*="st-key-acceso_"] a p {{ color: #b8892d !important; font-weight: 600; }}
        .pasos {{ display: grid; grid-template-columns: repeat(4, 1fr); border-top: 1px solid #e3e7ee; margin-bottom: 2.4rem; }}
        .pasos div {{ padding: 1.1rem 1.2rem 0 0; }}
        .pasos i {{ font-style: normal; font-weight: 800; font-size: .8rem; letter-spacing: .1em; color: #b8892d; }}
        .pasos b {{ display: block; color: #0b2e59; font-size: 1.08rem; margin: .35rem 0 .3rem; }}
        .pasos p {{ font-size: .9rem; color: #5b6474; line-height: 1.5; margin: 0; }}
        .bloque-estado h4 {{ font-family: inherit !important; font-weight: 700 !important; font-size: 1rem; color: #0b2e59; margin: 0 0 .6rem; padding: 0; }}
        .fila-estado {{ display: flex; align-items: center; gap: .8rem; font-size: .88rem; margin: .5rem 0; }}
        .fila-estado .l {{ width: 6.2rem; color: #5b6474; }}
        .fila-estado .b {{ flex: 1; height: 6px; background: #e3e7ee; border-radius: 3px; overflow: hidden; }}
        .fila-estado .b i {{ display: block; height: 100%; border-radius: 3px; }}
        .fila-estado .v {{ width: 4rem; text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }}
        .st-key-cierre {{ background: rgba(11,46,89,.06); border: 1px solid rgba(11,46,89,.08); border-radius: 14px;
                          padding: 1.6rem 1.8rem; margin-top: 2rem; }}
        .autor {{ background: #fff; border: 1px solid #e3e7ee; border-radius: 12px; padding: .8rem; margin-top: .6rem; }}
        .autor .cab {{ display: flex; gap: .7rem; align-items: center; }}
        .autor img {{ width: 64px; height: 64px; border-radius: 10px; background: #cfe0f2; padding: 3px; image-rendering: pixelated; }}
        .autor small {{ font-weight: 700; font-size: .62rem; letter-spacing: .12em; text-transform: uppercase; color: #b8892d; display: block; }}
        .autor b {{ color: #0b2e59; font-size: .92rem; }}
        .autor p {{ font-size: .78rem; line-height: 1.5; color: #5b6474; margin: .6rem 0 0; }}
        .st-key-cafe {{ margin-top: .5rem; }}
        .st-key-cafe a {{ background: #b8892d !important; border-color: #b8892d !important; color: #fff !important;
                             border-radius: 999px !important; font-weight: 600; }}
        .st-key-cafe a:hover {{ background: #a07624 !important; }}
        .st-key-cafe a p {{ color: #fff !important; }}
        .autor .gratis-nota {{ border-top: 1px solid #e3e7ee; padding-top: .55rem; }}
        .autor .gratis-nota b {{ color: #b8892d; font-size: .78rem; }}
        .autor a {{ color: #b8892d; font-weight: 600; text-decoration: none; }}
        @media (max-width: 900px) {{
            .franja-cifras {{ grid-template-columns: repeat(2, 1fr); row-gap: 1.2rem; }}
            .franja-cifras div:nth-child(3) {{ border-left: none; padding-left: 0; }}
            .pasos {{ grid-template-columns: repeat(2, 1fr); }}
            .hero-titulo span {{ white-space: normal; }}
        }}
        @media (max-width: 640px) {{
            .block-container {{ padding-left: .8rem; padding-right: .8rem; padding-top: 3.5rem; }}
            h1 {{ font-size: 1.6rem !important; }}
            h2 {{ font-size: 1.35rem !important; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


_SEMAFORO = [(0.0, (211, 47, 47)), (0.35, (245, 124, 0)), (0.6, (251, 192, 45)), (0.8, (156, 204, 60)), (1.0, (46, 125, 50))]


def _color_semaforo(v):
    """Color único según el avance: rojo al empezar, naranja, amarillo y verde al llegar al 100 %."""
    for (x0, c0), (x1, c1) in zip(_SEMAFORO, _SEMAFORO[1:]):
        if v <= x1:
            k = (v - x0) / (x1 - x0)
            return "#%02x%02x%02x" % tuple(round(a + (b - a) * k) for a, b in zip(c0, c1))
    return "#2e7d32"


def barra_progreso(valor, texto=""):
    """Barra de progreso de un solo color, que pasa de rojo a verde a medida que se acerca al 100 %."""
    import html as _html
    v = max(0.0, min(1.0, float(valor or 0)))
    st.markdown(
        f'<div class="barra-prog"><div class="barra-txt">{_html.escape(texto)}</div>'
        f'<div class="barra-fondo"><div class="barra-relleno" style="width:{v * 100:.1f}%;background:{_color_semaforo(v)}">'
        f'</div></div></div>',
        unsafe_allow_html=True,
    )


@st.cache_resource
def _autor_b64():
    ruta = BASE_DIR / "assets" / "autor.svg"
    return base64.b64encode(ruta.read_bytes()).decode("ascii") if ruta.exists() else ""


def renderizar_autor():
    """Tarjeta del autor al pie de la barra lateral. El correo vive en los secretos (CONTACTO_EMAIL), nunca en el repo."""
    import html as _html
    try:
        correo = str(st.secrets.get("CONTACTO_EMAIL", "")).strip()
    except Exception:
        correo = ""
    frase = "mándame un e-mail para decirme que me odias"
    enlace = (f'<a href="mailto:{_html.escape(correo)}?subject=Marina%20Civil%202027">{frase}</a>' if correo else frase)
    img = f'<img src="data:image/svg+xml;base64,{_autor_b64()}" alt="Avatar del autor">' if _autor_b64() else ""
    st.markdown(
        f'<div class="autor"><div class="cab">{img}<div><small>Autor</small><b>Uri Ros</b></div></div>'
        "<p>Gracias por pasarte. He montado esto tema a tema, comprobando cada norma en el BOE, para que estudiar "
        f"te cueste un poco menos. Si te sirve, ya ha merecido la pena. Y si un tema se te atraganta, {enlace} 😄</p>"
        "<p class=\"gratis-nota\"><b>Todo es gratis.</b> Si quieres invitarme a un café, te lo agradezco: el internet no se paga solo ☕</p></div>",
        unsafe_allow_html=True,
    )


def _banda_svg(semilla=7, w=600, h=90):
    """Curvas de nivel inventadas y círculos discontinuos naranjas (el estilo de las infografías), en data URI."""
    import base64
    import math
    import random
    rnd = random.Random(semilla)
    trazos = []
    for cx, cy, base in ((w * .84, h * .05, 26), (w * .05, h * 1.1, 34), (w * .55, h * .95, 16)):
        f = [rnd.uniform(0, 6.28) for _ in range(3)]
        for k in range(10):
            r = base + k * 9
            pts = " ".join(f"{cx + r * (1 + .13 * math.sin(3 * a + f[0]) + .08 * math.sin(5 * a + f[1])) * math.cos(a):.0f},"
                           f"{cy + r * .75 * (1 + .13 * math.sin(3 * a + f[0]) + .08 * math.sin(5 * a + f[1])) * math.sin(a):.0f}"
                           for a in (i / 72 * 2 * math.pi for i in range(73)))
            trazos.append(f'<polyline points="{pts}"/>')
    cx, cy = w * .72, h * .5
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice">'
           f'<g fill="none" stroke="rgba(255,255,255,.2)" stroke-width=".7">{"".join(trazos)}</g>'
           f'<g fill="none" stroke="#e27022" stroke-width="1" stroke-dasharray="4 4"><circle cx="{cx}" cy="{cy}" r="16"/>'
           f'<circle cx="{cx}" cy="{cy}" r="34"/></g><circle cx="{cx}" cy="{cy}" r="3" fill="#e27022"/></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def cabecera(titulo, ante="", texto=""):
    """Cabecera de página como las infografías: banda azul con curvas de nivel, antetítulo naranja y título blanco."""
    import html as _html
    st.markdown(f'<div class="banda-pag" style="background-image:url({_banda_svg(sum(map(ord, titulo)))})">'
                + (f'<div class="kick">{_html.escape(ante)}</div>' if ante else "")
                + f'<div class="tit">{_html.escape(titulo)}</div></div>', unsafe_allow_html=True)
    if texto:
        st.markdown(f'<p class="hero-lead" style="margin-top:-.4rem">{texto}</p>', unsafe_allow_html=True)


def tarjeta(cifra, etiqueta):
    st.markdown(f'<div class="tarjeta"><div class="cifra">{cifra}</div><div class="etq">{etiqueta}</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- documentos
LICENCIA = "CC BY-NC-SA 4.0"
LICENCIA_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/deed.es"


def _sello(ruta):
    """Texto del sello de autoría según el tipo de documento; None si el documento no es nuestro (BOE, exámenes)."""
    partes = Path(ruta).parts
    if "resumenes" in partes or "diagramas" in partes:
        return f"© 2026 Uri Ros{{correo}} · {LICENCIA} · para estudiar y compartir, sin fines comerciales · creativecommons.org/licenses/by-nc-sa/4.0"
    if "pdfs" in partes:
        return "Texto legal del BOE, sin derechos de autor (art. 13 LPI) · maquetación © 2026 Uri Ros{correo}"
    return None


@st.cache_data(max_entries=20, show_spinner=False)
def _pdf_sellado(ruta, _mtime, correo):
    """El PDF con una línea discreta al pie de cada página: autor, correo (de los secretos) y licencia.

    El correo no puede ir en el repositorio (es público), así que se añade al descargar."""
    datos = Path(ruta).read_bytes()
    plantilla = _sello(ruta)
    if not plantilla:
        return datos
    try:
        import io
        from fpdf import FPDF
        from pypdf import PdfReader, PdfWriter
        texto = plantilla.format(correo=f" · {correo}" if correo else "")
        lector = PdfReader(io.BytesIO(datos))
        sellos = {}
        escritor = PdfWriter()
        for pagina in lector.pages:
            ancho, alto = float(pagina.mediabox.width), float(pagina.mediabox.height)
            clave = (round(ancho), round(alto))
            if clave not in sellos:
                capa = FPDF(unit="pt", format=(ancho, alto))
                capa.set_auto_page_break(False)
                capa.add_page()
                capa.set_font("Helvetica", "", 5.6)
                capa.set_text_color(130, 138, 150)
                capa.set_xy(0, alto - 11)
                capa.cell(ancho, 7, texto, align="C", link=LICENCIA_URL if "creativecommons" in texto else "")
                sellos[clave] = PdfReader(io.BytesIO(bytes(capa.output()))).pages[0]
            escritor.add_page(pagina).merge_page(sellos[clave])  # pypdf 7: se sella ya dentro del escritor
        escritor.add_metadata({**(lector.metadata or {}), "/Author": "Uri Ros",
                               "/Keywords": f"{LICENCIA} {LICENCIA_URL}" if "creativecommons" in texto else "BOE"})
        salida = io.BytesIO()
        escritor.write(salida)
        return salida.getvalue()
    except Exception:
        return datos


def mostrar_documento(ruta, alto=700):
    ruta = Path(ruta)
    if not ruta.exists():
        st.warning("No se encontró el documento.")
        return
    ext = ruta.suffix.lower()
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        st.image(str(ruta), width="stretch")
        return
    if ext in (".mp3", ".m4a", ".wav", ".ogg"):
        st.audio(str(ruta))
        return
    if ext in (".md", ".txt"):
        st.markdown(ruta.read_text(encoding="utf-8"))
        return

    try:
        correo = str(st.secrets.get("CONTACTO_EMAIL", "")).strip()
    except Exception:
        correo = ""
    datos = _pdf_sellado(str(ruta), ruta.stat().st_mtime, correo)
    st.download_button(
        "Descargar PDF",
        data=datos,
        file_name=ruta.name,
        mime="application/pdf",
        key=f"dl_{ruta.parent.name}_{ruta.stem}",
        icon=":material/download:",
    )
    try:
        st.pdf(datos, height=alto)
    except Exception:
        st.info("Tu navegador no puede mostrar el PDF aquí. Usa el botón de descarga.")


def selector_documento(rutas, etiqueta, key):
    """Selector con nombres legibles. Devuelve la ruta elegida (o la única)."""
    if len(rutas) == 1:
        return rutas[0]
    return st.selectbox(etiqueta, rutas, format_func=nombre_legible, key=key)


# ---------------------------------------------------------------- fechas (GitHub)
def _get_github(url):
    token = almacen._secreto("GITHUB_TOKEN")
    cab = {"Accept": "application/vnd.github.v3+json"}
    if token:
        cab["Authorization"] = f"token {token}"
    return requests.get(url, headers=cab, timeout=6)


def _repo_app():
    return almacen._secreto("GITHUB_REPO", "") or REPO_APP


@st.cache_data(ttl=600, show_spinner=False)
def fecha_ultimo_commit(ruta=None):
    """Fecha (Europe/Madrid) del último commit del repositorio o de un archivo concreto.

    Se usa en lugar de la fecha de modificación del archivo, que en
    Streamlit Cloud cambia con cada despliegue.
    """
    url = f"https://api.github.com/repos/{_repo_app()}/commits?per_page=1"
    if ruta:
        url += f"&path={ruta}"
    try:
        r = _get_github(url)
        if r.status_code == 200 and r.json():
            iso = r.json()[0]["commit"]["committer"]["date"]
            return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(ZONA)
    except Exception:
        pass
    return None


def es_nuevo(ruta_relativa, dias=7):
    fecha = fecha_ultimo_commit(ruta_relativa)
    return bool(fecha and (datetime.now(ZONA) - fecha).days < dias)


def formatear_fecha(dt):
    return dt.strftime("%d/%m/%Y a las %H:%M") if dt else "—"
