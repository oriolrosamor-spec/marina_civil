from usuarios import renderizar_barra_sesion
from sorteo import renderizar_sorteo_bolas
from progreso import guardar_resultado_test, renderizar_panel_progreso, obtener_ultima_actualizacion
import streamlit as st
import pandas as pd
import base64
import json
import os
from datetime import datetime
from pathlib import Path

# 1. CONFIGURACIÓN DE PÁGINA
st.set_page_config(
    page_title="Oposiciones Marina Civil 2027",
    layout="wide"
)

# 2. RUTAS BASE Y CREACIÓN AUTOMÁTICA DE DIRECTORIOS
BASE_DIR = Path(__file__).parent
MAT_DIR = BASE_DIR / "materiales"

for sub in [
    "convocatoria",
    "comunes/pdfs", "comunes/resumenes", "comunes/diagramas", "comunes/tests", "comunes/audios",
    "especificas/pdfs", "especificas/resumenes", "especificas/diagramas", "especificas/tests", "especificas/audios",
    "ingles/textos", "supuestos_practicos"
]:
    (MAT_DIR / sub).mkdir(parents=True, exist_ok=True)

# 3. CARGA DE TIPOGRAFÍA PERSONALIZADA (BOURRASQUE REGULAR)
def cargar_fuente_personalizada():
    ruta_fuente = BASE_DIR / "assets" / "Bourrasque-Regular.otf"
    if ruta_fuente.exists():
        with open(ruta_fuente, "rb") as f:
            b64_font = base64.b64encode(f.read()).decode("utf-8")
        return f"""
            @font-face {{
                font-family: 'BourrasqueCustom';
                src: url(data:font/otf;charset=utf-8;base64,{b64_font}) format('opentype');
                font-weight: normal;
                font-style: normal;
            }}
        """
    return ""

font_face_css = cargar_fuente_personalizada()

st.markdown(f"""
    <style>
        {font_face_css}

        html, body, [class*="css"], .stApp, p, li, label, input, textarea, select, button, div, span {{
            font-family: 'BourrasqueCustom', Georgia, serif !important;
            color: #111111;
        }}

        h1, h2, h3, h4, .stSubheader {{
            font-family: 'BourrasqueCustom', Georgia, serif !important;
            color: #0b2e59 !important;
            font-weight: normal !important;
        }}

        .block-container {{
            padding-top: 1.2rem;
            padding-bottom: 2.5rem;
            max-width: 1200px;
        }}

        div[data-baseweb="tab-list"] button {{
            font-family: 'BourrasqueCustom', Georgia, serif !important;
            font-size: 0.95rem !important;
        }}

        div[data-baseweb="tab-list"] button[aria-selected="true"] {{
            border-bottom: 2px solid #0b2e59 !important;
            color: #0b2e59 !important;
        }}

        .fecha-actualizacion {{
            font-family: 'BourrasqueCustom', Georgia, serif !important;
            font-size: 0.88rem;
            color: #444444;
            border-bottom: 1px solid #cccccc;
            padding-bottom: 0.4rem;
            margin-top: 0.3rem;
            margin-bottom: 1.0rem;
            text-align: right;
        }}

        iframe.visor-pdf {{
            border: 1px solid #cccccc;
            margin-top: 0.5rem;
        }}
    
[data-testid="stExpander"] summary span[data-testid="stIconMaterial"] {{
    font-family: "Material Symbols Rounded", sans-serif !important;
    font-size: 1.15rem !important;
    width: 1.4rem !important;
    overflow: hidden !important;
    display: inline-flex !important;
    vertical-align: middle !important;
    margin-right: 0.35rem !important;
}}
</style>
""", unsafe_allow_html=True)

# 4. CARGA DEL ÍNDICE OFICIAL DEL TEMARIO
temario_path = BASE_DIR / "data" / "temario.json"
if temario_path.exists():
    with open(temario_path, "r", encoding="utf-8") as f:
        TEMARIO = json.load(f)
else:
    TEMARIO = {"comunes": {}, "especificas": {}}

def obtener_fecha_actualizacion():
    timestamps = []
    for root, _, files in os.walk(BASE_DIR):
        if ".git" in root:
            continue
        for file in files:
            try:
                timestamps.append(os.path.getmtime(os.path.join(root, file)))
            except OSError:
                pass
    if timestamps:
        dt = datetime.fromtimestamp(max(timestamps))
        return dt.strftime("%d/%m/%Y a las %H:%M")
    return datetime.now().strftime("%d/%m/%Y")

def calcular_estadisticas_temario():
    resumen_bloques = []
    detalle_filas = []

    config_bloques = [
        ("comunes", "C", 17, ["pdfs", "resumenes", "tests", "audios", "diagramas"]),
        ("especificas", "E", 101, ["pdfs", "resumenes", "tests", "diagramas"])
    ]

    for tipo, prefijo, total, cats_req in config_bloques:
        carpeta = MAT_DIR / tipo
        iniciados = 0
        completos = 0

        for i in range(1, total + 1):
            cod = f"{prefijo}{i:03d}"
            estado_cats = {}
            for cat in ["pdfs", "resumenes", "tests", "audios", "diagramas"]:
                archivos = list((carpeta / cat).glob(f"{cod}_*"))
                estado_cats[cat] = len(archivos)

            tiene_algo = any(estado_cats[c] > 0 for c in cats_req)
            esta_completo = all(estado_cats[c] > 0 for c in cats_req)

            if tiene_algo:
                iniciados += 1
            if esta_completo:
                completos += 1

            detalle_filas.append({
                "Bloque": "Comunes" if tipo == "comunes" else "Específicas",
                "Tema": cod,
                "Título": TEMARIO.get(tipo, {}).get(str(i), f"Tema {i}"),
                "Estado": "Completo" if esta_completo else ("Iniciado" if tiene_algo else "Pendiente"),
                "Normativa": estado_cats["pdfs"],
                "Resumen": estado_cats["resumenes"],
                "Tests": estado_cats["tests"],
                "Audio": estado_cats["audios"] if tipo == "comunes" else "-",
                "Esquemas": estado_cats["diagramas"]
            })

        resumen_bloques.append({
            "tipo": tipo,
            "nombre": "Materias Comunes (17)" if tipo == "comunes" else "Materias Específicas (101)",
            "total": total,
            "iniciados": iniciados,
            "completos": completos,
            "pendientes": total - iniciados
        })

    return resumen_bloques, pd.DataFrame(detalle_filas)
# 5. FUNCIONES AUXILIARES DE VISUALIZACIÓN Y TEST
def mostrar_documento(ruta_archivo):
    if not ruta_archivo.exists():
        st.warning(f"No se encontró el archivo: {ruta_archivo.name}")
        return
    
    ext = ruta_archivo.suffix.lower()
    if ext in [".png", ".jpg", ".jpeg", ".webp"]:
        st.image(str(ruta_archivo), use_container_width=True)
        return

    with open(ruta_archivo, "rb") as f:
        file_bytes = f.read()
    
    if ext == ".pdf":
        st.download_button(
            label=f"Descargar PDF ({ruta_archivo.name})",
            data=file_bytes,
            file_name=ruta_archivo.name,
            mime="application/pdf",
            key=f"dl_{ruta_archivo.stem}_{ruta_archivo.parent.name}"
        )
        base64_pdf = base64.b64encode(file_bytes).decode("utf-8")
        pdf_display = f'<iframe class="visor-pdf" src="data:application/pdf;base64,{base64_pdf}" width="100%" height="520" type="application/pdf"></iframe>'
        st.markdown(pdf_display, unsafe_allow_html=True)
    else:
        st.markdown(ruta_archivo.read_text(encoding="utf-8"))

def ejecutar_test(ruta_csv, key_prefix):
    columnas_req = {"pregunta", "opcion_a", "opcion_b", "opcion_c", "opcion_d", "correcta"}
    df = None
    for sep_prueba in [",", ";"]:
        try:
            df_temp = pd.read_csv(ruta_csv, sep=sep_prueba, encoding="utf-8-sig")
            df_temp.columns = [str(c).strip().lower() for c in df_temp.columns]
            if columnas_req.issubset(set(df_temp.columns)):
                df = df_temp
                break
        except Exception:
            continue

    if df is None:
        st.error(f"El CSV debe contener las columnas: {', '.join(sorted(columnas_req))}")
        return

    st.info("Criterio oficial BOE (Base 6.4): Cada respuesta errónea penaliza 1/3 del valor de un acierto. Las respuestas en blanco no penalizan.")
    
    respuestas_usuario = {}
    with st.form(key=f"form_{key_prefix}"):
        for idx, row in df.iterrows():
            st.markdown(f"**{idx + 1}. {row['pregunta']}**")
            opciones = [
                f"A) {row['opcion_a']}",
                f"B) {row['opcion_b']}",
                f"C) {row['opcion_c']}",
                f"D) {row['opcion_d']}"
            ]
            respuestas_usuario[idx] = st.radio(
                "Seleccione una respuesta:",
                opciones,
                index=None,
                key=f"{key_prefix}_q_{idx}",
                label_visibility="collapsed"
            )
            st.divider()
        
        enviado = st.form_submit_button("Corregir ejercicio")

    if enviado:
        aciertos = sum(1 for i, r in df.iterrows() if respuestas_usuario[i] and respuestas_usuario[i].startswith(str(r["correcta"]).strip().upper()))
        blancos = sum(1 for i in range(len(df)) if respuestas_usuario[i] is None)
        fallos = len(df) - aciertos - blancos

        puntuacion_neta = aciertos - (fallos / 3.0)
        nota_sobre_20 = max(0.0, (puntuacion_neta / len(df)) * 20)

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Aciertos", aciertos)
        col2.metric("Fallos", fallos)
        col3.metric("En blanco", blancos)
        col4.metric("Calificación (sobre 20)", f"{nota_sobre_20:.2f}")

        if nota_sobre_20 >= 10:
            st.success("Ejercicio superado (mínimo oficial: 10,00 puntos sobre 20).")
        else:
            st.error("No se ha alcanzado la calificación mínima de 10,00 puntos.")

        if guardar_resultado_test(key_prefix, aciertos, fallos, blancos, nota_sobre_20):
            st.toast(f"Nota ({nota_sobre_20:.2f}/20) guardada en tu historial.")
        elif not st.session_state.get("usuario_activo"):
            st.info("Inicia sesión con tu clave gratuita arriba si quieres que tus calificaciones se guarden en tu historial.")

        with st.expander("Ver revisión y fundamentación normativa"):
            for idx, row in df.iterrows():
                explicacion = row.get("explicacion", "")
                explicacion_txt = f" — *{explicacion}*" if pd.notna(explicacion) and str(explicacion).strip() else ""
                st.write(f"**{idx + 1}. {row['pregunta']}**")
                st.write(f"Respuesta correcta: **{row['correcta']}**{explicacion_txt}")

# 6. GESTIÓN DE SECCIONES DE TEMARIO (COMUNES CON AUDIO / ESPECÍFICAS SIN AUDIO)
def obtener_subtemas_disponibles(carpeta, codigo_tema):
    subtemas = set()
    for sub in ["pdfs", "resumenes", "diagramas", "tests", "audios"]:
        for f in (carpeta / sub).glob(f"{codigo_tema}_*"):
            partes = f.stem.split("_")
            if len(partes) >= 3 and partes[1].isdigit() and partes[1] != "00":
                etiqueta = " ".join(partes[2:-1]) if len(partes) > 3 else partes[2]
                subtemas.add(f"{partes[1]} - {etiqueta}")
    return sorted(list(subtemas))

def render_seccion_temario(tipo, total_temas, prefijo):
    carpeta = MAT_DIR / tipo
    es_comun = (tipo == "comunes")
    titulo_seccion = "Materias Comunes" if es_comun else "Materias Específicas"
    st.subheader(f"{titulo_seccion} ({total_temas} temas)")

    opciones_temas = []
    for i in range(1, total_temas + 1):
        titulo = TEMARIO.get(tipo, {}).get(str(i), f"Tema {i}")
        opciones_temas.append(f"{prefijo}{i:03d} - {titulo}")

    tema_sel = st.selectbox("Seleccione un tema del programa:", opciones_temas, key=f"sel_{tipo}")
    codigo_tema = tema_sel.split(" - ")[0]

    subtemas = obtener_subtemas_disponibles(carpeta, codigo_tema)
    patron_busqueda = f"{codigo_tema}*"
    if subtemas:
        opciones_sub = ["Todos los subtemas"] + subtemas
        sub_sel = st.selectbox("Filtrar por subtema o disposición normativa:", opciones_sub, key=f"sub_{codigo_tema}")
        if sub_sel != "Todos los subtemas":
            num_sub = sub_sel.split(" - ")[0]
            patron_busqueda = f"{codigo_tema}_{num_sub}*"

    def render_normativa(tab):
        with tab:
            pdfs = sorted(list((carpeta / "pdfs").glob(f"{patron_busqueda}.pdf")))
            if pdfs:
                pdf_elegido = st.selectbox("Seleccione normativa:", pdfs, format_func=lambda x: x.name, key=f"pdf_{codigo_tema}") if len(pdfs) > 1 else pdfs[0]
                mostrar_documento(pdf_elegido)
            else:
                st.info(f"No hay normativa cargada para el tema {codigo_tema}.")

    def render_resumen(tab):
        with tab:
            resumenes = sorted(list((carpeta / "resumenes").glob(patron_busqueda)))
            if resumenes:
                res_elegido = st.selectbox("Seleccione resumen de estudio:", resumenes, format_func=lambda x: x.name, key=f"res_{codigo_tema}") if len(resumenes) > 1 else resumenes[0]
                mostrar_documento(res_elegido)
            else:
                st.info(f"No hay resúmenes cargados para el tema {codigo_tema}.")

    def render_tests(tab):
        with tab:
            tests = sorted(list((carpeta / "tests").glob(f"{patron_busqueda}.csv")))
            if tests:
                test_elegido = st.selectbox("Seleccione cuestionario:", tests, format_func=lambda x: x.name, key=f"test_{codigo_tema}") if len(tests) > 1 else tests[0]
                ejecutar_test(test_elegido, f"test_{test_elegido.stem}")
            else:
                st.info(f"No hay cuestionarios cargados para el tema {codigo_tema}.")

    def render_esquemas(tab):
        with tab:
            diagramas = sorted(list((carpeta / "diagramas").glob(patron_busqueda)))
            if diagramas:
                diag_elegido = st.selectbox("Seleccione esquema o mapa mental:", diagramas, format_func=lambda x: x.name, key=f"diag_{codigo_tema}") if len(diagramas) > 1 else diagramas[0]
                mostrar_documento(diag_elegido)
            else:
                st.info(f"No hay esquemas ni mapas mentales cargados para el tema {codigo_tema}.")

    if es_comun:
        t1, t2, t3, t4, t5 = st.tabs([
            "Normativa", "Resumen de Estudio", "Cuestionarios Test", "Locutado (10 min MP3)", "Esquemas y Mapas Mentales"
        ])
        render_normativa(t1)
        render_resumen(t2)
        render_tests(t3)
        with t4:
            audios = sorted(list((carpeta / "audios").glob(patron_busqueda)))
            if audios:
                for audio in audios:
                    with st.container(border=True):
                        st.write(f"**{audio.name}**")
                        st.audio(str(audio))
            else:
                st.info(f"No hay locución en MP3 cargada para el tema {codigo_tema}.")
        render_esquemas(t5)
    else:
        t1, t2, t3, t4 = st.tabs([
            "Normativa", "Resumen de Estudio", "Cuestionarios Test", "Esquemas y Mapas Mentales"
        ])
        render_normativa(t1)
        render_resumen(t2)
        render_tests(t3)
        render_esquemas(t4)
# 7. CABECERA Y FECHA DE ACTUALIZACIÓN
banner_path = BASE_DIR / "assets" / "banner.png"
if banner_path.exists():
    st.image(str(banner_path), use_container_width=True)
else:
    st.title("Cuerpo Especial Facultativo de Marina Civil — Convocatoria 2027")
    st.caption("Plataforma no oficial de preparación • Ministerio de Transportes y Movilidad Sostenible")

fecha_act = obtener_fecha_actualizacion()
st.markdown(f'<div class="fecha-actualizacion">Última actualización del repositorio: {fecha_act}</div>', unsafe_allow_html=True)

# 8. PANEL DE COBERTURA Y ESTADO DEL TEMARIO ON-LINE
resumen_bloques, df_detalle = calcular_estadisticas_temario()
tot_temas = sum(b["total"] for b in resumen_bloques)
tot_iniciados = sum(b["iniciados"] for b in resumen_bloques)
tot_completos = sum(b["completos"] for b in resumen_bloques)
tot_pendientes = sum(b["pendientes"] for b in resumen_bloques)

with st.expander(f"Estado de disponibilidad del temario: {tot_completos} completos · {tot_iniciados} iniciados · {tot_pendientes} pendientes (de {tot_temas} temas)", expanded=False):
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Temas Completos", f"{tot_completos} / {tot_temas}")
    c2.metric("Temas Iniciados", f"{tot_iniciados} / {tot_temas}")
    c3.metric("Temas Pendientes", f"{tot_pendientes} / {tot_temas}")
    c4.metric("Cobertura Global", f"{(tot_iniciados / tot_temas * 100):.1f} %")

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        filtro_bloque = st.selectbox("Filtrar por bloque:", ["Todos", "Comunes", "Específicas"], key="flt_blq")
    with col_f2:
        filtro_estado = st.selectbox("Filtrar por estado:", ["Todos", "Completo", "Iniciado", "Pendiente"], key="flt_est")

    df_filtrado = df_detalle.copy()
    if filtro_bloque != "Todos":
        df_filtrado = df_filtrado[df_filtrado["Bloque"] == filtro_bloque]
    if filtro_estado != "Todos":
        df_filtrado = df_filtrado[df_filtrado["Estado"] == filtro_estado]

    st.dataframe(df_filtrado, use_container_width=True, hide_index=True)

# 9. PESTAÑAS PRINCIPALES
# Indicador de última actualización y acceso directo a Mi Progreso en segunda fila
st.caption(f"Última actualización del repositorio: **{obtener_ultima_actualizacion()}**")
renderizar_barra_sesion()
vista_activa = st.radio(
    "Modo de trabajo:",
    ["Estudio y Temario", "Mi Progreso y Notas", "Simulacro de Bolas (3er Ejercicio)"],
    horizontal=True,
    label_visibility="collapsed"
)

if vista_activa == "Mi Progreso y Notas":
    renderizar_panel_progreso()
    st.stop()
elif vista_activa == "Simulacro de Bolas (3er Ejercicio)":
    renderizar_sorteo_bolas()
    st.stop()

tab_boe, tab_comunes, tab_especificas, tab_ingles, tab_practico, tab_audios = st.tabs([
    "Convocatoria BOE",
    "Materias Comunes (17)",
    "Materias Específicas (101)",
    "Idioma Inglés (2º Ejercicio)",
    "Supuesto Práctico (4º Ejercicio)",
    "Locuciones Comunes (MP3)"
])

with tab_boe:
    st.markdown("<h3 style=\"text-align: center;\">Resolución de 2 de diciembre de 2026 (BOE núm. 307)</h3>", unsafe_allow_html=True)
    _, col_a, col_b, _ = st.columns([1.5, 1.5, 1.5, 1.5])
    with col_a:
        st.markdown("<div style=\"text-align: center; padding: 12px; border: 1px solid #d0d7de; border-radius: 10px; background: #f8fafc;\"><div style=\"font-size: 14px; color: #475569;\">Plazas Turno Libre</div><div style=\"font-size: 32px; font-weight: 800; color: #1b365d;\">25</div></div>", unsafe_allow_html=True)
    with col_b:
        st.markdown("<div style=\"text-align: center; padding: 12px; border: 1px solid #d0d7de; border-radius: 10px; background: #f8fafc;\"><div style=\"font-size: 14px; color: #475569;\">Promoción Interna</div><div style=\"font-size: 32px; font-weight: 800; color: #1b365d;\">5</div></div>", unsafe_allow_html=True)

    st.divider()
    st.markdown("<h4 style=\"text-align: center;\">Expediente y Cronología Oficial del Proceso Selectivo (OEP 2025 / Conv. 2026)</h4>", unsafe_allow_html=True)
    st.markdown(
        "<div style=\"text-align: center; margin-bottom: 14px; font-size: 14px;\">"
        "<a href=\"https://boe.es\" target=\"_blank\">Ver Resolución en el BOE (BOE-A-2026-26057)</a> &nbsp;·&nbsp; "
        "<a href=\"https://transportes.gob.es\" target=\"_blank\">Ficha Oficial Ministerio de Transportes</a>"
        "</div>",
        unsafe_allow_html=True
    )

    fases_oficiales = [
        ("00_convocatoria", "0. Convocatoria y Bases Oficiales (BOE)", "Resolución de 2 de diciembre de 2026 (BOE núm. 307, de 11 de diciembre). Plazo de presentación de instancias: 20 días hábiles."),
        ("01_admitidos", "1. Listas Provisionales y Definitivas de Admitidos y Excluidos", "Relación provisional de aspirantes admitidos y excluidos (10 días hábiles para subsanación) y resolución definitiva con sede y fecha del primer ejercicio."),
        ("02_primer_ejercicio", "2. Primer Ejercicio (Cuestionario Tipo Test)", "Cuadernillo de preguntas, plantilla provisional de respuestas, plantilla definitiva tras alegaciones y relación de aspirantes aprobados."),
        ("03_segundo_ejercicio", "3. Segundo Ejercicio (Idioma Inglés)", "Acreditación de exenciones (Anexo V), convocatoria de prueba escrita/oral y relación de aspirantes aptos."),
        ("04_tercer_ejercicio", "4. Tercer Ejercicio (Desarrollo de Temas — DGMM)", "Cronograma de llamamientos en la sede de la DGMM (2ª planta), lecturas públicas ante el Tribunal y relación de aprobados."),
        ("05_cuarto_y_final", "5. Cuarto Ejercicio (Supuesto Práctico) y Resolución Final", "Enunciado del supuesto práctico, relación de aprobados de la fase de oposición, nombramiento de funcionarios en prácticas y curso selectivo.")
    ]

    ahora_ts = datetime.now().timestamp()
    for carpeta_fase, titulo_fase, desc_fase in fases_oficiales:
        ruta_fase = MAT_DIR / "seguimiento" / carpeta_fase
        ruta_fase.mkdir(parents=True, exist_ok=True)
        pdfs_fase = sorted(ruta_fase.glob("*.pdf"))
        es_nuevo = any((ahora_ts - p.stat().st_mtime) < (7 * 86400) for p in pdfs_fase)
        badge_new = " 🆕 ¡NEW!" if es_nuevo else ""
        etiqueta_estado = f" ({len(pdfs_fase)} doc.){badge_new}" if pdfs_fase else " (Pendiente)"
        with st.expander(f"{titulo_fase}{etiqueta_estado}", expanded=False):
            st.caption(desc_fase)
            if not pdfs_fase:
                st.info("Sin documentos oficiales publicados todavía en esta fase.")
            else:
                for p_doc in pdfs_fase:
                    doc_nuevo = " 🆕 **NEW!**" if (ahora_ts - p_doc.stat().st_mtime) < (7 * 86400) else ""
                    st.markdown(f"**Documento oficial:** `{p_doc.name}`{doc_nuevo}")
                    mostrar_documento(p_doc)

with tab_comunes:
    render_seccion_temario("comunes", 17, "C")

with tab_especificas:
    render_seccion_temario("especificas", 101, "E")

with tab_ingles:
    st.subheader("Segundo Ejercicio: Traducción Directa e Inversa y Prueba Oral (Nivel B2+)")
    st.markdown("""
    * **Parte A (Prueba escrita — 90 minutos):** Dos traducciones (lengua inglesa y española), sin diccionario, sobre textos relativos a las materias del Anexo I.
    * **Parte B (Prueba oral — máximo 10 minutos):** Lectura de las traducciones realizadas y diálogo en lengua inglesa con el órgano de selección.
    * *Exención:* Acreditación mediante titulación oficial (nivel B2 o superior del Anexo V) obtenida en los cinco años anteriores al fin del plazo de solicitudes.
    """)
    
    col_ing1, col_ing2 = st.columns(2)
    with col_ing1:
        st.markdown("### Textos Técnicos de Práctica")
        textos_ing = sorted(list((MAT_DIR / "ingles" / "textos").glob("*.pdf")))
        if textos_ing:
            txt_sel = st.selectbox("Seleccione un texto:", textos_ing, format_func=lambda x: x.name)
            mostrar_documento(txt_sel)
        else:
            st.info("No hay textos cargados en materiales/ingles/textos/.")

    with col_ing2:
        st.markdown("### Glosario Técnico Marítimo")
        glosario_path = MAT_DIR / "ingles" / "glosario.csv"
        if glosario_path.exists():
            df_glos = pd.read_csv(glosario_path, sep=",", encoding="utf-8-sig")
            busqueda = st.text_input("Buscar término en inglés o español:")
            if busqueda:
                df_glos = df_glos[df_glos.apply(lambda r: busqueda.lower() in str(r).lower(), axis=1)]
            st.dataframe(df_glos, use_container_width=True)
        else:
            st.info("No hay glosario cargado en materiales/ingles/glosario.csv.")

with tab_practico:
    st.subheader("Cuarto Ejercicio: Resolución de Supuesto Práctico (3 horas)")
    st.markdown("Resolución por escrito de un supuesto práctico sobre las Materias específicas del Anexo I, a elegir entre tres propuestos por el órgano de selección (**Náutica**, **Máquinas** o **Radioelectrónica**).")
    supuestos = sorted(list((MAT_DIR / "supuestos_practicos").glob("*.pdf")))
    if supuestos:
        sup_sel = st.selectbox("Seleccione un supuesto práctico:", supuestos, format_func=lambda x: x.name)
        mostrar_documento(sup_sel)
    else:
        st.info("No hay supuestos prácticos cargados en materiales/supuestos_practicos/.")

with tab_audios:
    st.subheader("Archivo de Locuciones — Materias Comunes (17 temas)")
    todos_audios = sorted(list((MAT_DIR / "comunes" / "audios").glob("*.*")))
    if todos_audios:
        for audio in todos_audios:
            with st.container(border=True):
                st.write(f"**{audio.stem}**")
                st.audio(str(audio))
    else:
        st.info("No hay grabaciones de audio cargadas en materiales/comunes/audios/.")
