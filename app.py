"""Plataforma (no oficial) de preparación — Cuerpo Especial Facultativo de Marina Civil."""

import hashlib
import json

import pandas as pd
import streamlit as st

from comun import (
    barra_progreso,
    enlaces_normativa,
    BASE_DIR, BLOQUES, MAT_DIR, aplicar_estilos, archivos_carpeta, codigo_tema, epigrafe,
    es_nuevo, estado_temario, fecha_ultimo_commit, formatear_fecha, inventario, materiales_tema,
    mostrar_documento, nombre_legible, selector_documento, tarjeta, tema_desde_codigo, titulo_corto,
)
from estadisticas import renderizar_estadisticas, resumen_tema
from motor_test import renderizar_test
from preparador import boton_leido, renderizar_preparador
from progreso import cargar_fallos, cargar_historial, renderizar_panel_progreso, usuario_id
from sorteo import renderizar_sorteo_bolas
from analiticas import pagina_analiticas
from usuarios import es_admin, renderizar_acceso_lateral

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


def _rel(ruta):
    return str(ruta.relative_to(BASE_DIR))


def ir_a_tema(codigo):
    """Abre la página del bloque con el tema ya seleccionado."""
    tipo, num = tema_desde_codigo(codigo)
    if tipo:
        st.session_state["ir_a_tema"] = (tipo, num)
        st.switch_page(PAGINAS[tipo])


# ====================================================================== INICIO
def pagina_inicio():
    banner = BASE_DIR / "assets" / "banner.png"
    if banner.exists():
        st.image(str(banner), use_container_width=True)
    else:
        st.title("Cuerpo Especial Facultativo de Marina Civil 2027")
    st.caption("Plataforma **no oficial** de preparación · Convocatoria 2026 (OEP 2025)")
    if usuario_id():
        st.page_link(PAGINAS["preparador"], label="🧭 Mi preparador: tus metas de hoy, tu ritmo y tu nota estimada",
                     icon=":material/arrow_forward:")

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
            if tema_desde_codigo(ultimo)[0] and b1.button(f"Seguir con {ultimo}", type="primary", use_container_width=True, icon=":material/play_arrow:"):
                ir_a_tema(ultimo)
        if fallos and b2.button(f"Repasar mis {len(fallos)} fallos", use_container_width=True, icon=":material/replay:"):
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
    st.subheader("Empieza aquí")
    a1, a2, a3, a4 = st.columns(4)
    a1.page_link(PAGINAS["comunes"], label="Materias Comunes", icon=":material/menu_book:")
    a2.page_link(PAGINAS["especificas"], label="Materias Específicas", icon=":material/sailing:")
    a3.page_link(PAGINAS["tests"], label="Tests y repaso", icon=":material/quiz:")
    a4.page_link(PAGINAS["sorteo"], label="Simulacro de bolas", icon=":material/casino:")

    # --- Novedades oficiales
    novedades = []
    for carpeta, titulo, _ in FASES:
        for doc in archivos_carpeta("seguimiento", carpeta, extensiones={".pdf"}):
            if es_nuevo(_rel(doc)):
                novedades.append((titulo, doc))
    if novedades:
        st.subheader("Novedades del proceso selectivo")
        for titulo, doc in novedades:
            st.markdown(f'<span class="nuevo">NUEVO</span> **{titulo}** — {doc.name}', unsafe_allow_html=True)
        st.page_link(PAGINAS["convocatoria"], label="Ver todo el expediente", icon=":material/arrow_forward:")

    # --- Estado del temario
    st.subheader("Material disponible")
    filas = estado_temario()
    df = pd.DataFrame(filas)
    cols = st.columns(2)
    for col, (tipo, cfg) in zip(cols, BLOQUES.items()):
        nombre = cfg["nombre"].replace("Materias ", "")
        sub = df[df["Bloque"] == nombre]
        con_material = int(sub["_tiene"].sum())
        con_test = int((sub["Test"] > 0).sum())
        with col:
            st.markdown(f"**{cfg['nombre']}**")
            barra_progreso(con_material / cfg["total"], f"{con_material} de {cfg['total']} temas con material")
            barra_progreso(con_test / cfg["total"], f"{con_test} de {cfg['total']} temas con test")
    with st.expander("Ver detalle por tema"):
        f1, f2 = st.columns(2)
        bloque = f1.segmented_control("Bloque", ["Comunes", "Específicas"], key="flt_bloque")
        solo = f2.toggle("Solo temas con material", key="flt_mat")
        vista = df
        if bloque:
            vista = vista[vista["Bloque"] == bloque]
        if solo:
            vista = vista[vista["_tiene"]]
        st.dataframe(vista.drop(columns=["_tiene"]), hide_index=True, use_container_width=True)

    # --- Próximamente
    pendientes = [n for n, vacia in (
        ("Inglés (2º ejercicio)", not archivos_carpeta("ingles", "textos") and not (MAT_DIR / "ingles" / "glosario.csv").exists()),
        ("Supuestos prácticos (4º ejercicio)", not archivos_carpeta("supuestos_practicos")),
    ) if vacia]
    if pendientes:
        st.caption("Próximamente: " + " · ".join(pendientes))


# ====================================================================== CONVOCATORIA
def pagina_convocatoria():
    st.title("Convocatoria y expediente")
    st.markdown("Resolución de 2 de diciembre de 2026 · **BOE núm. 307**")
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        tarjeta(25, "plazas turno libre")
    with c2:
        tarjeta(5, "plazas promoción interna")
    with c3:
        st.link_button("Resolución en el BOE", URL_BOE, icon=":material/open_in_new:", use_container_width=True)
        st.link_button("Ficha oficial del Ministerio", URL_MINISTERIO, icon=":material/open_in_new:", use_container_width=True)

    st.subheader("Fases del proceso")
    for carpeta, titulo, desc in FASES:
        docs = archivos_carpeta("seguimiento", carpeta, extensiones={".pdf"})
        nuevos = [d for d in docs if es_nuevo(_rel(d))]
        estado = f"{len(docs)} doc." if docs else "pendiente de publicación"
        marca = " · 🆕 nuevo" if nuevos else ""
        with st.expander(f"{titulo} — {estado}{marca}", icon=":material/check_circle:" if docs else ":material/schedule:"):
            st.caption(desc)
            if not docs:
                st.info("Todavía no se ha publicado nada en esta fase.")
                continue
            doc = selector_documento(docs, "Documento", key=f"fase_{carpeta}")
            if doc in nuevos:
                st.markdown('<span class="nuevo">NUEVO</span>', unsafe_allow_html=True)
            mostrar_documento(doc)


# ====================================================================== TEMARIO
ORDEN_PESTANAS = ["resumenes", "diagramas", "audios", "tests", "pdfs"]
NOMBRE_PESTANA = {
    "resumenes": "Resumen", "diagramas": "Esquemas", "audios": "Audio",
    "tests": "Test", "pdfs": "Normativa",
}


def pagina_bloque(tipo):
    cfg = BLOQUES[tipo]
    st.title(cfg["nombre"])

    destino = st.session_state.pop("ir_a_tema", None)
    if destino and destino[0] == tipo:
        st.session_state[f"tema_{tipo}"] = destino[1]

    inv = inventario()

    def etiqueta(n):
        cod = codigo_tema(tipo, n)
        mats = inv.get((tipo, cod), {})
        marca = "" if mats else "  · sin material"
        return f"{cod} · {titulo_corto(tipo, n)}{marca}"

    c1, c2 = st.columns([4, 1])
    solo_material = c2.toggle("Solo con material", value=False, key=f"solo_{tipo}")
    numeros = [n for n in range(1, cfg["total"] + 1) if not solo_material or inv.get((tipo, codigo_tema(tipo, n)))]
    if st.session_state.get(f"tema_{tipo}") not in numeros:
        st.session_state.pop(f"tema_{tipo}", None)
    num = c1.selectbox("Tema", numeros, format_func=etiqueta, key=f"tema_{tipo}")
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


def pagina_comunes():
    pagina_bloque("comunes")


def pagina_especificas():
    pagina_bloque("especificas")


# ====================================================================== TESTS
def pagina_tests():
    st.title("Tests y repaso")
    inv = inventario()
    con_test = sorted(cod for (tipo, cod), m in inv.items() if m.get("tests"))
    if not con_test:
        st.info("Todavía no hay tests cargados.")
        return

    alcances = ["Por temas", "Repasar mis fallos"] if usuario_id() else ["Por temas"]
    if st.session_state.get("practicar_alcance") not in alcances:
        st.session_state.pop("practicar_alcance", None)
    alcance = st.segmented_control("¿Qué quieres practicar?", alcances, default="Por temas", key="practicar_alcance")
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
    st.title("Inglés · 2º ejercicio")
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
        st.dataframe(df, hide_index=True, use_container_width=True)


def pagina_supuestos():
    st.title("Supuesto práctico · 4º ejercicio")
    st.markdown("Resolución por escrito (3 horas) de un supuesto sobre las materias específicas, a elegir entre tres: **Náutica**, **Máquinas** o **Radioelectrónica**.")
    docs = archivos_carpeta("supuestos_practicos", extensiones={".pdf"})
    mostrar_documento(selector_documento(docs, "Supuesto", key="sup"))


def pagina_audios():
    st.title("Audios")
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
        st.dataframe(pd.DataFrame(filas), hide_index=True, use_container_width=True)


def pagina_preparador():
    renderizar_preparador(ir_a_tema=ir_a_tema)


def pagina_estadisticas():
    renderizar_estadisticas(ir_a_tema=ir_a_tema)


def pagina_examenes():
    st.title("Exámenes oficiales")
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
    "Tu cuenta": [PAGINAS["progreso"]],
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
    if _donativo:
        st.link_button("☕ Invítame a un café", _donativo, use_container_width=True)
        st.caption("Si la plataforma te ayuda, cualquier aportación ayuda a mantenerla.")
    st.caption(f"Actualizado: {formatear_fecha(fecha_ultimo_commit())}  \nPlataforma no oficial de preparación.")

navegacion.run()
