"""Plataforma (no oficial) de preparación — Cuerpo Especial Facultativo de Marina Civil."""

import hashlib
import json

import pandas as pd
import streamlit as st

from comun import (
    barra_progreso, _color_semaforo, cabecera,
    enlaces_normativa,
    BASE_DIR, BLOQUES, MAT_DIR, aplicar_estilos, archivos_carpeta, codigo_tema, epigrafe,
    es_nuevo, estado_temario, fecha_ultimo_commit, formatear_fecha, inventario, materiales_tema,
    mostrar_documento, nombre_legible, selector_documento, tarjeta, tema_desde_codigo, titulo_corto,
)
from estadisticas import renderizar_estadisticas, resumen_tema
from indice_temas import anterior_siguiente, elegir_tema
from motor_test import renderizar_test
from preparador import boton_leido, renderizar_preparador
from progreso import cargar_fallos, cargar_historial, renderizar_panel_progreso, usuario_id
from sorteo import renderizar_sorteo_bolas
from analiticas import pagina_analiticas
from documentos import pagina_documentos
from usuarios import es_admin, renderizar_acceso_lateral
from comun import renderizar_autor

st.set_page_config(page_title="Marina Civil 2027 · Preparación", page_icon="⚓", layout="wide")
aplicar_estilos()

URL_BOE = "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-26057"
URL_MINISTERIO = (
    "https://www.transportes.gob.es/informacion-para-el-ciudadano/empleo-publico/procesos-selectivos/"
    "convocatorias-2026/personal-funcionario/cuerpo-especial-facultativo-marina-civil-tl-otp-24-25-26-pi-oep-2025"
)

FASES = [
    ("00_convocatoria", "Convocatoria y bases (BOE)", "Resolución de 2 de diciembre de 2026 (BOE núm. 307, de 11 de diciembre). Plazo de solicitudes: 20 días hábiles."),
    ("01_admitidos", "Admitidos y excluidos", "Lista provisional (10 días hábiles para subsanar) y definitiva, con sede y fecha del primer ejercicio."),
    ("02_primer_ejercicio", "1er ejercicio · Test", "Cuadernillo, plantilla provisional y definitiva, y aprobados."),
    ("03_segundo_ejercicio", "2º ejercicio · Inglés", "Exenciones (Anexo V), convocatoria de la prueba y aptos."),
    ("04_tercer_ejercicio", "3er ejercicio · Desarrollo de temas", "Llamamientos en la sede de la DGMM, lecturas ante el Tribunal y aprobados."),
    ("05_cuarto_y_final", "4º ejercicio · Supuesto práctico y final", "Enunciado, aprobados de la fase de oposición, nombramiento en prácticas y curso selectivo."),
]


# Palabras que delatan a qué fase pertenece un documento oficial, y qué hito de la cuenta atrás fija
CLAVES_FASE = {
    "00_convocatoria": ["convoca proceso selectivo", "bases comunes", "anexo i"],
    "01_admitidos": ["admitidos", "excluidos", "subsanar", "subsanación"],
    "02_primer_ejercicio": ["primer ejercicio", "1.er ejercicio", "cuestionario", "plantilla"],
    "03_segundo_ejercicio": ["segundo ejercicio", "2.º ejercicio", "inglés", "ingles"],
    "04_tercer_ejercicio": ["tercer ejercicio", "3.er ejercicio", "desarrollo", "lectura"],
    "05_cuarto_y_final": ["cuarto ejercicio", "4.º ejercicio", "supuesto práctico", "aprobados", "nombramiento"],
}
HITO_FASE = {"01_admitidos": "admitidos", "02_primer_ejercicio": "ej1", "03_segundo_ejercicio": "ej2",
             "04_tercer_ejercicio": "ej3", "05_cuarto_y_final": "ej4"}


def _rel(ruta):
    return str(ruta.relative_to(BASE_DIR))


def ir_a_tema(codigo):
    """Abre la página del bloque con el tema ya seleccionado."""
    tipo, num = tema_desde_codigo(codigo)
    if tipo:
        st.session_state["ir_a_tema"] = (tipo, num)
        st.switch_page(PAGINAS[tipo])


# ====================================================================== INICIO
ICONOS = {
    # Iconos propios de trazo (24 px): azul de marca con un detalle en ocre.
    "balanza": '<path d="M12 4v16M8 20h8M5 7h14"/><circle cx="12" cy="4" r="1.2" class="oro"/>'
               '<path d="M5 7l-2.8 6.5a2.8 2.8 0 0 0 5.6 0z"/><path d="M19 7l-2.8 6.5a2.8 2.8 0 0 0 5.6 0z"/>',
    "ancla": '<circle cx="12" cy="5" r="2"/><path d="M12 7v14M8.5 10.5h7"/>'
             '<path d="M4.5 13.5a7.5 7.5 0 0 0 15 0"/><path d="M3 15l1.5-1.5L6 15M18 15l1.5-1.5L21 15"/>',
    "test": '<rect x="4" y="3" width="16" height="18" rx="2.5"/><circle cx="8.6" cy="8" r="1.4" class="oro"/>'
            '<path d="M12 8h4.5"/><circle cx="8.6" cy="12.2" r="1.4"/><path d="M12 12.2h4.5"/>'
            '<circle cx="8.6" cy="16.4" r="1.4"/><path d="M12 16.4h3"/>',
    "examen": '<path d="M13.5 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h4.5"/><path d="M13.5 3 18 7.5V10"/><path d="M13.5 3v4.5H18"/>'
              '<path d="M8 10h4.5M8 13.5h3"/><circle cx="17" cy="15.5" r="2.8" class="oro"/><path d="m15.6 18 -.6 3.2 2-1 2 1-.6-3.2"/>',
}


@st.cache_data(ttl=3600)
def _cifras_portada():
    """Cifras de la franja de inicio, calculadas a partir del material publicado."""
    import csv
    preguntas = 0
    for tipo in BLOQUES:
        for f in archivos_carpeta(tipo, "tests", extensiones={".csv"}):
            with open(f, encoding="utf-8-sig", newline="") as fh:
                preguntas += max(0, sum(1 for _ in csv.reader(fh)) - 1)
    oficiales = convocatorias = 0
    for f in sorted((BASE_DIR / "contenidos" / "examenes").glob("EX*.json")):
        oficiales += sum(1 for q in json.loads(f.read_text(encoding="utf-8")).get("preguntas", []) if not q.get("anulada"))
        convocatorias += 1
    temas = sum(cfg["total"] for cfg in BLOQUES.values())
    return temas, preguntas, oficiales, convocatorias


def _miles(n):
    return f"{n:,}".replace(",", ".")


def _tarjeta_acceso(icono, titulo, texto, pagina, enlace):
    with st.container(border=True, key=f"acceso_{pagina}"):
        st.markdown(f'<div class="acceso"><span class="icono"><svg viewBox="0 0 24 24">{ICONOS[icono]}</svg></span>'
                    f'<div class="t">{titulo}</div><p>{texto}</p></div>', unsafe_allow_html=True)
        st.page_link(PAGINAS[pagina], label=enlace, icon=":material/arrow_forward:")


# ====================================================================== LIBROS
@st.cache_data(show_spinner=False, max_entries=3)
def _libro_pdf(bloques, correo, _firma):
    import libros
    from comun import titulo_corto
    epigrafes = {t: {n: titulo_corto(t, n) for n in range(1, BLOQUES[t]["total"] + 1)} for t in bloques}
    return libros.libro(list(bloques), epigrafes, correo=correo)


def _boton_libro(bloques, etiqueta, fichero, key, primario=False):
    """Botón que genera el libro al pulsarlo (con el correo de los secretos, que nunca va al repositorio)."""
    from comun import _firma_materiales
    try:
        correo = str(st.secrets.get("CONTACTO_EMAIL", "")).strip()
    except Exception:
        correo = ""
    firma = _firma_materiales()
    st.download_button(etiqueta, data=lambda: _libro_pdf(tuple(bloques), correo, firma), file_name=fichero,
                       mime="application/pdf", icon=":material/menu_book:", key=key, width="stretch",
                       type="primary" if primario else "secondary")


LIBROS = {
    "comunes": ("Libro de Materias Comunes", "Marina_Civil_2027_Materias_Comunes_Uri_Ros.pdf"),
    "especificas": ("Libro de Materias Específicas", "Marina_Civil_2027_Materias_Especificas_Uri_Ros.pdf"),
}


def _biblioteca():
    st.markdown('<div class="ante">Biblioteca</div><div class="seccion">Los resúmenes, en libro</div>'
                '<p class="hero-lead" style="margin-top:-.2rem">Todos los resúmenes de cada bloque en un solo PDF, '
                'con portada, índice enlazado y marcadores, para estudiar en papel o sin conexión. Libre para '
                'estudiar y compartir (CC BY-NC-SA 4.0).</p>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1, st.container(key="libro_tarjeta_c", border=True):
        st.markdown("**Materias Comunes**  \n<small>17 temas · resúmenes para la exposición oral</small>",
                    unsafe_allow_html=True)
        _boton_libro(["comunes"], "Descargar", LIBROS["comunes"][1], "libro_ini_c")
    with c2, st.container(key="libro_tarjeta_e", border=True):
        st.markdown("**Materias Específicas**  \n<small>101 temas · resúmenes para el desarrollo escrito</small>",
                    unsafe_allow_html=True)
        _boton_libro(["especificas"], "Descargar", LIBROS["especificas"][1], "libro_ini_e")
    with c3, st.container(key="libro_tarjeta_g", border=True):
        st.markdown("**El gran libro**  \n<small>Comunes y Específicas · el temario completo</small>",
                    unsafe_allow_html=True)
        _boton_libro(["comunes", "especificas"], "Descargar", "Marina_Civil_2027_Temario_completo_Uri_Ros.pdf",
                     "libro_ini_g", primario=True)
    st.markdown('<style>[data-testid="stColumn"]:has([class*="st-key-libro_tarjeta_"]) [data-testid="stLayoutWrapper"]'
                '{flex:1 1 auto}[class*="st-key-libro_tarjeta_"]{flex:1 1 auto;height:100%;border-left:4px solid #0b2e59 '
                '!important}[class*="st-key-libro_ini_"]{margin-top:auto}</style>', unsafe_allow_html=True)


def pagina_inicio():
    st.markdown('<div class="aviso-portada"><b>¿Quieres ser inspector en una Capitanía Marítima?</b>'
                '<span>Prepárate aquí <u>gratis</u>, sin registro obligatorio y con el material al día.</span></div>', unsafe_allow_html=True)
    with st.container(key="hero"):
        c_txt, c_img = st.columns([1.45, 0.75], vertical_alignment="center", gap="large")
        with c_txt:
            st.markdown(
                '<div class="ante">Oposiciones 2027 <span class="gratis">100 % gratis</span></div>'
                '<div class="hero-titulo"><span>Cuerpo Especial Facultativo</span><span>de Marina Civil</span></div>'
                '<div class="hero-sub">Prepara la oposición con método, tema a tema.</div>'
                '<p class="hero-lead">Resúmenes, audios, esquemas y tests construidos sobre la normativa vigente '
                'del BOE y la OMI, y orientados a lo que pregunta el Tribunal.</p>', unsafe_allow_html=True)
            b1, b2, _ = st.columns([1.25, 1, 0.6])
            if b1.button("Empezar con mi preparador", type="primary", icon=":material/arrow_forward:", width="stretch"):
                st.switch_page(PAGINAS["preparador"])
            if b2.button("Ver el temario", width="stretch"):
                st.switch_page(PAGINAS["especificas"])
            st.caption("Plataforma **no oficial** de preparación · Convocatoria 2026 (OEP 2025)")
        with c_img:
            imagen = BASE_DIR / "assets" / "portada_puerto.png"
            if imagen.exists():
                st.image(str(imagen), width="stretch")

    temas, preguntas, oficiales, convocatorias = _cifras_portada()
    st.markdown(
        '<div class="franja-cifras">'
        f'<div><b>{temas}</b><span>temas del programa</span></div>'
        f'<div><b>{_miles(preguntas)}</b><span>preguntas de test</span></div>'
        f'<div><b>{_miles(oficiales)}</b><span>preguntas oficiales</span></div>'
        f'<div><b>{convocatorias}</b><span>convocatorias analizadas</span></div></div>', unsafe_allow_html=True)

    # --- Continuar estudiando
    if usuario_id():
        historial = cargar_historial()
        fallos = cargar_fallos()
        st.subheader(f"Hola, {st.session_state['usuario_activo']['nombre'].split()[0]}")
        c1, c2, c3 = st.columns(3)
        with c1:
            tarjeta(len(historial), "tests realizados")
        with c2:
            media = sum(h["nota"] for h in historial) / len(historial) if historial else 0
            tarjeta(f"{media:.2f}" if historial else "—", "nota media (sobre 20)")
        with c3:
            tarjeta(len(fallos), "preguntas falladas por repasar")
        st.write("")
        b1, b2, _ = st.columns([1, 1, 1])
        if historial:
            ultimo = historial[-1]["tema"]
            if tema_desde_codigo(ultimo)[0] and b1.button(f"Seguir con {ultimo}", type="primary", width="stretch", icon=":material/play_arrow:"):
                ir_a_tema(ultimo)
        if fallos and b2.button(f"Repasar mis {len(fallos)} fallos", width="stretch", icon=":material/replay:"):
            st.session_state["practicar_alcance"] = "Repasar mis fallos"
            st.switch_page(PAGINAS["tests"])
        if not historial:
            st.info("Empieza por un tema de **Materias Comunes** o lanza un test desde **Tests**.")
    else:
        st.info(
            "Todo el material es de libre acceso. Si **accedes con tu usuario** (menú lateral; en el móvil, botón » arriba a la izquierda) se guardan tus notas, "
            "tu evolución por tema y las preguntas que fallas para repasarlas.",
            icon=":material/lightbulb:",
        )

    # --- Accesos directos
    st.markdown('<div class="ante">Empieza aquí</div><div class="seccion">Todo lo que necesitas, en un solo sitio</div>',
                unsafe_allow_html=True)
    a1, a2, a3, a4 = st.columns(4)
    with a1:
        _tarjeta_acceso("balanza", "Materias comunes", "17 temas de Derecho y Administración, con resumen, audio, test y esquema.", "comunes", "Abrir")
    with a2:
        _tarjeta_acceso("ancla", "Materias específicas", "101 temas: SOLAS, MARPOL, STCW, COLREG, inspección y normativa nacional.", "especificas", "Abrir")
    with a3:
        _tarjeta_acceso("test", "Tests y repaso", "Por tema o mezclados, con la corrección del examen y tus fallos guardados.", "tests", "Practicar")
    with a4:
        _tarjeta_acceso("examen", "Exámenes oficiales", "Las convocatorias de 2017 a 2026, para hacerlas como el día del examen.", "examenes", "Ver exámenes")

    st.markdown(
        '<div class="ante">Cómo estudiar cada tema</div><div class="seccion">Cuatro pasos, siempre el mismo orden</div>'
        '<div class="pasos">'
        '<div><i>01</i><b>Lee el resumen</b><p>Desarrollo con la norma y las novedades desde 2020.</p></div>'
        '<div><i>02</i><b>Escucha el audio</b><p>El mismo tema, para repasar en el coche o paseando.</p></div>'
        '<div><i>03</i><b>Fija el esquema</b><p>Una página con lo que más pregunta el Tribunal (★).</p></div>'
        '<div><i>04</i><b>Haz el test</b><p>Y vuelve a tus fallos hasta que no quede ninguno.</p></div></div>',
        unsafe_allow_html=True)

    _biblioteca()

    # --- Novedades oficiales
    novedades = []
    for carpeta, titulo, _ in FASES:
        for doc in archivos_carpeta("seguimiento", carpeta, extensiones={".pdf"}):
            if es_nuevo(_rel(doc)):
                novedades.append((titulo, doc))
    if novedades:
        st.markdown('<div class="ante">Convocatoria</div><div class="seccion">Novedades del proceso selectivo</div>', unsafe_allow_html=True)
        for titulo, doc in novedades:
            st.markdown(f'<span class="nuevo">NUEVO</span> **{titulo}** — {doc.name}', unsafe_allow_html=True)
        st.page_link(PAGINAS["convocatoria"], label="Ver todo el expediente", icon=":material/arrow_forward:")

    # --- Estado del temario
    st.markdown('<div class="ante">Material disponible</div><div class="seccion">Estado del temario</div>', unsafe_allow_html=True)
    filas = estado_temario()
    df = pd.DataFrame(filas)
    cols = st.columns(2, gap="large")
    for col, (tipo, cfg) in zip(cols, BLOQUES.items()):
        sub = df[df["Bloque"] == cfg["nombre"].replace("Materias ", "")]
        filas_html = ""
        for etiqueta, columna in (("Resúmenes", "Resumen"), ("Tests", "Test"), ("Audios", "Audio"), ("Esquemas", "Esquemas")):
            hechos = int((sub[columna] > 0).sum()) if columna in sub else 0
            v = hechos / cfg["total"]
            filas_html += (f'<div class="fila-estado"><span class="l">{etiqueta}</span><span class="b"><i style="width:{v * 100:.1f}%;'
                           f'background:{_color_semaforo(v)}"></i></span><span class="v">{hechos}/{cfg["total"]}</span></div>')
        col.markdown(f'<div class="bloque-estado"><h4>{cfg["nombre"]}</h4>{filas_html}</div>', unsafe_allow_html=True)
    with st.expander("Ver detalle por tema"):
        f1, f2 = st.columns(2)
        bloque = f1.segmented_control("Bloque", ["Comunes", "Específicas"], key="flt_bloque")
        solo = f2.toggle("Solo temas con material", key="flt_mat")
        vista = df
        if bloque:
            vista = vista[vista["Bloque"] == bloque]
        if solo:
            vista = vista[vista["_tiene"]]
        st.dataframe(vista.drop(columns=["_tiene"]), hide_index=True, width="stretch")

    # --- Próximamente
    pendientes = [n for n, vacia in (
        ("Inglés (2º ejercicio)", not archivos_carpeta("ingles", "textos") and not (MAT_DIR / "ingles" / "glosario.csv").exists()),
        ("Supuestos prácticos (4º ejercicio)", not archivos_carpeta("supuestos_practicos")),
    ) if vacia]
    if pendientes:
        st.caption("Próximamente: " + " · ".join(pendientes))

    with st.container(key="cierre"):
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.markdown('<div class="ante">Mi preparador</div><div class="seccion">Tu camino hasta el examen, día a día</div>'
                    '<p class="hero-lead" style="margin:0">Metas diarias y semanales, tu ritmo y tu nota estimada.</p>',
                    unsafe_allow_html=True)
        if c2.button("Abrir mi preparador", type="primary", icon=":material/arrow_forward:", width="stretch", key="cierre_prep"):
            st.switch_page(PAGINAS["preparador"])


# ====================================================================== CONVOCATORIA
def pagina_convocatoria():
    cabecera("Convocatoria y expediente", "Proceso selectivo")
    st.markdown("Resolución de 2 de diciembre de 2026 · **BOE núm. 307**")
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        tarjeta(25, "plazas turno libre")
    with c2:
        tarjeta(5, "plazas promoción interna")
    with c3:
        st.link_button("Resolución en el BOE", URL_BOE, icon=":material/open_in_new:", width="stretch")
        st.link_button("Ficha oficial del Ministerio", URL_MINISTERIO, icon=":material/open_in_new:", width="stretch")

    import cronograma
    cronograma.como_apuntarse()
    cronograma.estado_inscripcion()
    cronograma.pagina_cronograma_bloque(es_admin=es_admin())

    import llamamientos
    if es_admin():
        fases_admin = {c: (t, CLAVES_FASE.get(c, []), HITO_FASE.get(c)) for c, t, _ in FASES}
        llamamientos.panel_admin(fases_admin, {h["id"]: h["nombre"] for h in cronograma.hitos()},
                                 cronograma.guardar_hito)
        llamamientos.gestion_subidos(fases_admin)

    st.subheader("Fases del proceso")
    for carpeta, titulo, desc in FASES:
        docs = archivos_carpeta("seguimiento", carpeta, extensiones={".pdf"})
        subidos = llamamientos.subidos(carpeta)
        nuevos = [d for d in docs if es_nuevo(_rel(d))]
        recientes = [d for d in subidos if llamamientos.es_reciente(d)]
        total = len(docs) + len(subidos)
        estado = f"{total} doc." if total else "pendiente de publicación"
        marca = " · 🆕 nuevo" if nuevos or recientes else ""
        with st.expander(f"{titulo} — {estado}{marca}", icon=":material/check_circle:" if total else ":material/schedule:"):
            st.caption(desc)
            if not total:
                st.info("Todavía no se ha publicado nada en esta fase.")
                continue
            opciones = [("s", d) for d in subidos] + [("r", d) for d in docs]
            if len(opciones) == 1:
                tipo_doc, doc = opciones[0]
            else:
                tipo_doc, doc = st.selectbox("Documento", opciones, key=f"fase_{carpeta}",
                                             format_func=lambda o: o[1]["nombre"] if o[0] == "s" else nombre_legible(o[1]))
            if (tipo_doc == "r" and doc in nuevos) or (tipo_doc == "s" and doc in recientes):
                st.markdown('<span class="nuevo">NUEVO</span>', unsafe_allow_html=True)
            if tipo_doc == "s":
                llamamientos.mostrar(doc)
            else:
                mostrar_documento(doc)


# ====================================================================== TEMARIO
ORDEN_PESTANAS = ["resumenes", "fichas", "diagramas", "audios", "tests", "pdfs"]
NOMBRE_PESTANA = {
    "resumenes": "Resumen", "fichas": "Ficha", "diagramas": "Esquemas", "audios": "Audio",
    "tests": "Test", "pdfs": "Normativa",
}


def pagina_bloque(tipo):
    cfg = BLOQUES[tipo]
    cabecera(cfg["nombre"], "Estudiar")

    _boton_libro([tipo], f"Descargar el libro completo de {BLOQUES[tipo]['nombre']}", LIBROS[tipo][1], f"libro_{tipo}")
    num = elegir_tema(tipo)
    cod = codigo_tema(tipo, num)
    st.markdown(f'<div class="epigrafe">{epigrafe(tipo, num)}</div>', unsafe_allow_html=True)
    n_of, n_conv, n_tot, anios_of = resumen_tema(cod)
    if n_tot:
        if n_of:
            fuego = " 🔥" if n_conv >= n_tot - 1 else ""
            st.caption(f"📊 En el test oficial: **{n_of} pregunta{'s' if n_of != 1 else ''}** en **{n_conv} de {n_tot}** "
                       f"convocatorias ({', '.join(map(str, anios_of))}){fuego}")
        else:
            st.caption(f"📊 En el test oficial: no ha salido en ninguna de las {n_tot} convocatorias analizadas.")
    enlaces = enlaces_normativa(cod)
    if enlaces:
        with st.expander(f"Normativa oficial ({len(enlaces)})", icon=":material/gavel:"):
            for n in enlaces:
                st.markdown(f"- [{n['titulo']}]({n['url']}) · {n['alcance']}")
            st.caption("Textos oficiales y consolidados (BOE, EUR-Lex y fuentes institucionales).")

    mats = materiales_tema(tipo, num)
    disponibles = [c for c in ORDEN_PESTANAS if mats.get(c)]
    if not disponibles:
        st.info(f"El tema {cod} todavía no tiene material. Mientras tanto puedes practicar con otros temas.")
        anterior_siguiente(tipo)
        return

    pestanas = st.tabs([f"{NOMBRE_PESTANA[c]} ({len(mats[c])})" if len(mats[c]) > 1 else NOMBRE_PESTANA[c] for c in disponibles])
    for pestana, cat in zip(pestanas, disponibles):
        with pestana:
            rutas = mats[cat]
            if cat == "tests":
                renderizar_test(rutas, key=f"{cod}_{hashlib.md5(''.join(rutas).encode()).hexdigest()[:6]}", etiqueta=cod)
            elif cat == "audios":
                for r in rutas:
                    st.markdown(f"**{nombre_legible(r)}**")
                    st.audio(r)
                st.divider()
                boton_leido(cod, "He escuchado el audio")
            else:
                doc = selector_documento(rutas, "Documento", key=f"doc_{cod}_{cat}")
                mostrar_documento(doc)
                if cat == "resumenes":
                    st.divider()
                    boton_leido(cod, "He leído el resumen")
    anterior_siguiente(tipo)


def pagina_comunes():
    pagina_bloque("comunes")


def pagina_especificas():
    pagina_bloque("especificas")


# ====================================================================== TESTS
def pagina_tests():
    cabecera("Tests y repaso", "Practicar")
    inv = inventario()
    con_test = sorted(cod for (tipo, cod), m in inv.items() if m.get("tests"))
    if not con_test:
        st.info("Todavía no hay tests cargados.")
        return

    alcances = ["Por temas", "Simulacro de examen", "Repasar mis fallos"] if usuario_id() else ["Por temas", "Simulacro de examen"]
    if st.session_state.get("practicar_alcance") not in alcances:
        st.session_state.pop("practicar_alcance", None)
    alcance = st.segmented_control("¿Qué quieres practicar?", alcances, default="Por temas", key="practicar_alcance")
    if alcance == "Simulacro de examen":
        from simulacro_examen import renderizar_simulacro
        renderizar_simulacro()
        return
    if alcance == "Repasar mis fallos":
        fallos = cargar_fallos()
        if not fallos:
            st.success("No tienes preguntas falladas pendientes.")
            return
        rutas = sorted({str(BASE_DIR / f["origen"]) for f in fallos.values() if (BASE_DIR / f["origen"]).exists()})
        st.caption("Cada pregunta que aciertes sale de tu lista de fallos.")
        renderizar_test(rutas, key="fallos", etiqueta="Repaso de fallos", solo_fallos=True)
        return

    def etiqueta(cod):
        tipo, num = tema_desde_codigo(cod)
        return f"{cod} · {titulo_corto(tipo, num, 50)}" if tipo else cod

    elegidos = st.multiselect(
        "Temas", con_test, default=con_test[:1], format_func=etiqueta,
        placeholder="Elige uno o varios temas", key="practicar_temas",
    )
    if not elegidos:
        return
    rutas = [r for cod in elegidos for (t, c), m in inv.items() if c == cod for r in m.get("tests", [])]
    clave = hashlib.md5("|".join(sorted(rutas)).encode()).hexdigest()[:8]
    renderizar_test(rutas, key=f"mix_{clave}", etiqueta=elegidos[0] if len(elegidos) == 1 else "Mixto")


# ====================================================================== OTRAS
def pagina_sorteo():
    renderizar_sorteo_bolas()


def pagina_ingles():
    cabecera("Inglés · 2º ejercicio", "Practicar")
    st.markdown(
        "- **Escrito (90 min):** traducción directa e inversa, sin diccionario, de textos sobre las materias del Anexo I.\n"
        "- **Oral (máx. 10 min):** lectura de las traducciones y diálogo en inglés con el Tribunal.\n"
        "- **Exención:** titulación oficial B2 o superior (Anexo V) obtenida en los 5 años anteriores al fin del plazo de solicitudes."
    )
    textos = archivos_carpeta("ingles", "textos", extensiones={".pdf"})
    if textos:
        st.subheader("Textos de práctica")
        mostrar_documento(selector_documento(textos, "Texto", key="txt_ing"))
    glosario = MAT_DIR / "ingles" / "glosario.csv"
    if glosario.exists():
        st.subheader("Glosario marítimo")
        df = pd.read_csv(glosario, encoding="utf-8-sig")
        q = st.text_input("Buscar término", placeholder="inglés o español")
        if q:
            df = df[df.apply(lambda r: q.lower() in " ".join(map(str, r)).lower(), axis=1)]
        st.dataframe(df, hide_index=True, width="stretch")


def pagina_supuestos():
    cabecera("Supuesto práctico · 4º ejercicio", "Practicar")
    st.markdown("Resolución por escrito (3 horas) de un supuesto sobre las materias específicas, a elegir entre tres: **Náutica**, **Máquinas** o **Radioelectrónica**.")
    docs = archivos_carpeta("supuestos_practicos", extensiones={".pdf"})
    mostrar_documento(selector_documento(docs, "Supuesto", key="sup"))


def pagina_audios():
    cabecera("Audios", "Estudiar")
    st.caption("Para repasar en el transporte o haciendo deporte.")
    for tipo, cfg in BLOQUES.items():
        audios = archivos_carpeta(tipo, "audios")
        if not audios:
            continue
        st.subheader(cfg["nombre"])
        for a in audios:
            t, n = tema_desde_codigo(a.name[:4])
            titulo = f"{a.name[:4]} · {titulo_corto(t, n)}" if t else a.stem
            with st.container(border=True):
                st.markdown(f"**{titulo}** — {nombre_legible(a)}")
                st.audio(str(a))


# ====================================================================== EXÁMENES OFICIALES
EJERCICIOS = [
    ("1", "primer_ejercicio", "1º · Test", "Cuestionario de 100 preguntas, 3 horas. Cada error resta 1/3 de un acierto."),
    ("2", "segundo_ejercicio", "2º · Inglés", "Traducción directa e inversa y conversación con el Tribunal (apto / no apto)."),
    ("3", "tercer_ejercicio", "3º · Temas", "Desarrollo por escrito de temas específicos y exposición oral de un tema común."),
    ("4", "cuarto_ejercicio", "4º · Supuesto práctico", "Supuesto de Náutica, Máquinas o Radioelectrónica, con apartados de normativa."),
]


@st.cache_data(ttl=600)
def _meta_examenes():
    ruta = BASE_DIR / "data" / "examenes.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def _comparar_con_cortes(nota20, total):
    if total < 100:
        st.caption("Para compararte con los aprobados reales, haz el examen completo de 100 preguntas.")
        return
    directa = nota20 * 5
    filas = []
    for anio, m in sorted(_meta_examenes().items(), reverse=True):
        pe = m.get("primer_ejercicio", {})
        if pe.get("nota_minima") is None:
            continue
        filas.append({
            "Convocatoria": anio,
            "Último aprobado": pe["nota_minima"],
            "Mediana de aprobados": pe.get("nota_mediana"),
            "Mejor nota": pe.get("nota_maxima"),
            "Con tu nota": "✅ habrías aprobado" if directa >= pe["nota_minima"] else "❌ no llegas",
        })
    st.markdown(f"**Tu nota directa: {directa:.2f} sobre 100** (aciertos − 1/3 de los fallos).")
    if filas:
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")


def pagina_preparador():
    renderizar_preparador(ir_a_tema=ir_a_tema)


def pagina_estadisticas():
    renderizar_estadisticas(ir_a_tema=ir_a_tema)


def pagina_examenes():
    cabecera("Exámenes oficiales", "Practicar")
    st.caption(
        "Exámenes reales de convocatorias anteriores, publicados por el Tribunal, con la plantilla de respuestas oficial. "
        "Muchas preguntas se repiten de un año a otro: cada una cuenta."
    )
    meta = _meta_examenes()
    anios = sorted((p.name for p in (MAT_DIR / "examenes").iterdir() if p.is_dir()), reverse=True) if (MAT_DIR / "examenes").exists() else []
    if not anios:
        st.info("Todavía no hay exámenes cargados.")
        return
    anio = st.segmented_control("Convocatoria", anios, default=anios[0], key="ex_anio") or anios[0]
    m = meta.get(anio, {})
    if m.get("convocatoria"):
        st.markdown(f"**{m['convocatoria']}**")
    if m.get("temario"):
        st.caption(m["temario"])

    docs = archivos_carpeta("examenes", anio)
    pestanas = st.tabs([t for _, _, t, _ in EJERCICIOS])
    for (num, clave, titulo, desc), tab in zip(EJERCICIOS, pestanas):
        with tab:
            info = m.get(clave, {})
            st.caption(desc + (f" · {info['fecha']}" if info.get("fecha") else ""))
            if info.get("nota"):
                st.info(info["nota"])
            pdfs = [d for d in docs if d.name.startswith(f"EX{anio}_{num}_") and d.suffix.lower() == ".pdf"]
            if num == "1":
                _pestana_test(anio, info, docs)
            if pdfs:
                doc = selector_documento(pdfs, "Documento", key=f"ex_{anio}_{num}")
                mostrar_documento(doc)
            elif num != "1":
                st.info("Pendiente de añadir el enunciado de este ejercicio.")


def _pestana_test(anio, info, docs):
    if info.get("aprobados") is not None:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Aprobados", info["aprobados"])
        if info.get("nota_minima") is not None:
            c2.metric("Último aprobado", f"{info['nota_minima']:.2f}")
            c3.metric("Mediana aprobados", f"{info['nota_mediana']:.2f}")
            c4.metric("Mejor nota", f"{info['nota_maxima']:.2f}")
        st.caption("Notas directas sobre 100 (aciertos − 1/3 de los fallos)."
                   + (f" {info['aprobados_nota'][0].upper()}{info['aprobados_nota'][1:]}." if info.get("aprobados_nota") else ""))
    if info.get("plantilla") == "provisional":
        st.warning("Este año solo disponemos de la plantilla provisional del Tribunal: alguna respuesta pudo cambiar tras las alegaciones.")
    if not _meta_examenes().get(str(anio), {}).get("temario_actual"):
        st.info("📜 **Examen de un temario anterior.** Algunas preguntas se basan en normas ya derogadas o sustituidas "
                "(por ejemplo, el RD 973/2009 de titulaciones, hoy RD 269/2022). Úsalo para ver el estilo del Tribunal "
                "y qué materias pregunta; para estudiar, usa los tests de cada tema, que están actualizados.")
    if info.get("anuladas"):
        st.caption("Pregunta(s) anulada(s) por el Tribunal, que no se incluyen en el test: "
                   + ", ".join(str(n) for n in info["anuladas"]) + ".")
    if info.get("nota_ocr"):
        st.caption(info["nota_ocr"])
    csvs = [d for d in docs if d.name == f"EX{anio}_1_Test.csv"]
    if csvs:
        with st.container(border=True):
            st.markdown(f"**Hazlo como el día del examen** · {info.get('comunes', '?')} preguntas comunes + {info.get('especificas', '?')} específicas, en el orden oficial.")
            renderizar_test(csvs, key=f"oficial_{anio}", etiqueta=f"EX{anio}", oficial=True, tras_resultado=_comparar_con_cortes)


# ====================================================================== NAVEGACIÓN
PAGINAS = {
    "inicio": st.Page(pagina_inicio, title="Inicio", icon=":material/home:", default=True),
    "preparador": st.Page(pagina_preparador, title="Mi preparador", icon=":material/explore:", url_path="preparador"),
    "convocatoria": st.Page(pagina_convocatoria, title="Convocatoria", icon=":material/gavel:", url_path="convocatoria"),
    "comunes": st.Page(pagina_comunes, title="Materias Comunes", icon=":material/menu_book:", url_path="comunes"),
    "especificas": st.Page(pagina_especificas, title="Materias Específicas", icon=":material/sailing:", url_path="especificas"),
    "tests": st.Page(pagina_tests, title="Tests y repaso", icon=":material/quiz:", url_path="tests"),
    "examenes": st.Page(pagina_examenes, title="Exámenes oficiales", icon=":material/history_edu:", url_path="examenes"),
    "estadisticas": st.Page(pagina_estadisticas, title="Estadísticas de examen", icon=":material/insights:", url_path="estadisticas"),
    "sorteo": st.Page(pagina_sorteo, title="Simulacro de bolas", icon=":material/casino:", url_path="simulacro"),
    "audios": st.Page(pagina_audios, title="Audios", icon=":material/headphones:", url_path="audios"),
    "ingles": st.Page(pagina_ingles, title="Inglés", icon=":material/translate:", url_path="ingles"),
    "supuestos": st.Page(pagina_supuestos, title="Supuesto práctico", icon=":material/engineering:", url_path="supuestos"),
    "progreso": st.Page(renderizar_panel_progreso, title="Mi progreso", icon=":material/monitoring:", url_path="progreso"),
    "documentos": st.Page(pagina_documentos, title="Mis documentos", icon=":material/folder_shared:", url_path="documentos"),
    "analiticas": st.Page(pagina_analiticas, title="Analíticas", icon=":material/query_stats:", url_path="analiticas"),
}

hay_audios = any(archivos_carpeta(t, "audios") for t in BLOQUES)
hay_ingles = bool(archivos_carpeta("ingles", "textos")) or (MAT_DIR / "ingles" / "glosario.csv").exists()
hay_supuestos = bool(archivos_carpeta("supuestos_practicos", extensiones={".pdf"}))

menu = {
    "": [PAGINAS["inicio"], PAGINAS["preparador"], PAGINAS["convocatoria"]],
    "Estudiar": [PAGINAS["comunes"], PAGINAS["especificas"]]
    + ([PAGINAS["audios"]] if hay_audios else []),
    "Practicar": [PAGINAS["tests"], PAGINAS["examenes"], PAGINAS["estadisticas"], PAGINAS["sorteo"]]
    + ([PAGINAS["ingles"]] if hay_ingles else [])
    + ([PAGINAS["supuestos"]] if hay_supuestos else []),
    "Tu cuenta": [PAGINAS["progreso"], PAGINAS["documentos"]],
}
if es_admin():
    menu["Administración"] = [PAGINAS["analiticas"]]
navegacion = st.navigation(menu)

with st.sidebar:
    renderizar_acceso_lateral()
    st.divider()
    try:
        # El enlace vive en los secrets de Streamlit, no en el repositorio público.
        _donativo = st.secrets.get("DONATIVO_URL", "")
    except Exception:
        _donativo = ""
    renderizar_autor()
    if _donativo:
        with st.container(key="cafe"):
            st.link_button("☕ Invítame a un café", _donativo, width="stretch")
    st.caption(f"Actualizado: {formatear_fecha(fecha_ultimo_commit())}  \nPlataforma no oficial de preparación.")

navegacion.run()
