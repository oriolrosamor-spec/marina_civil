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
            margin-bottom: 1.2rem;
            text-align: right;
        }}

        iframe.visor-pdf {{
            border: 1px solid #cccccc;
            margin-top: 0.5rem;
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
    try:
        df = pd.read_csv(ruta_csv, sep=None, engine="python")
    except Exception as e:
        st.error(f"Error al leer el archivo CSV: {e}")
        return

    columnas_req = {"pregunta", "opcion_a", "opcion_b", "opcion_c", "opcion_d", "correcta"}
    if not columnas_req.issubset(set(df.columns)):
        st.error(f"El CSV debe contener las columnas: {', '.join(columnas_req)}")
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

        with st.expander("Ver revisión y fundamentación normativa"):
            for idx, row in df.iterrows():
                explicacion = row.get("explicacion", "")
                explicacion_txt = f" — *{explicacion}*" if pd.notna(explicacion) and str(explicacion).strip() else ""
                st.write(f"**{idx + 1}. {row['pregunta']}**")
                st.write(f"Respuesta correcta: **{row['correcta']}**{explicacion_txt}")
# 6. GESTIÓN DE SECCIONES DE TEMARIO CON SOPORTE PARA SUBTEMAS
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
    titulo_seccion = "Materias Comunes" if tipo == "comunes" else "Materias Específicas"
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

    subtab1, subtab2, subtab3, subtab4, subtab5 = st.tabs([
        "Normativa y Temario", "Resúmenes", "Diagramas y Esquemas", "Exposición Oral (Audio)", "Cuestionarios Test"
    ])

    with subtab1:
        pdfs = sorted(list((carpeta / "pdfs").glob(f"{patron_busqueda}.pdf")))
        if pdfs:
            pdf_elegido = st.selectbox("Seleccione documento:", pdfs, format_func=lambda x: x.name, key=f"pdf_{codigo_tema}") if len(pdfs) > 1 else pdfs[0]
            mostrar_documento(pdf_elegido)
        else:
            st.info(f"No hay documentos de normativa cargados para el tema {codigo_tema}.")

    with subtab2:
        resumenes = sorted(list((carpeta / "resumenes").glob(patron_busqueda)))
        if resumenes:
            res_elegido = st.selectbox("Seleccione resumen:", resumenes, format_func=lambda x: x.name, key=f"res_{codigo_tema}") if len(resumenes) > 1 else resumenes[0]
            mostrar_documento(res_elegido)
        else:
            st.info(f"No hay resúmenes cargados para el tema {codigo_tema}.")

    with subtab3:
        diagramas = sorted(list((carpeta / "diagramas").glob(patron_busqueda)))
        if diagramas:
            diag_elegido = st.selectbox("Seleccione diagrama:", diagramas, format_func=lambda x: x.name, key=f"diag_{codigo_tema}") if len(diagramas) > 1 else diagramas[0]
            mostrar_documento(diag_elegido)
        else:
            st.info(f"No hay diagramas cargados para el tema {codigo_tema}.")

    with subtab4:
        audios = sorted(list((carpeta / "audios").glob(patron_busqueda)))
        if audios:
            for audio in audios:
                with st.container(border=True):
                    st.write(f"**{audio.name}**")
                    st.audio(str(audio))
        else:
            st.info(f"No hay grabaciones de audio cargadas para el tema {codigo_tema}.")

    with subtab5:
        tests = sorted(list((carpeta / "tests").glob(f"{patron_busqueda}.csv")))
        if tests:
            test_elegido = st.selectbox("Seleccione banco de preguntas:", tests, format_func=lambda x: x.name, key=f"test_{codigo_tema}") if len(tests) > 1 else tests[0]
            ejecutar_test(test_elegido, f"test_{test_elegido.stem}")
        else:
            st.info(f"No hay cuestionarios CSV cargados para el tema {codigo_tema}.")

# 7. CABECERA Y FECHA DE ACTUALIZACIÓN
banner_path = BASE_DIR / "assets" / "banner.png"
if banner_path.exists():
    st.image(str(banner_path), use_container_width=True)
else:
    st.title("Cuerpo Especial Facultativo de Marina Civil — Convocatoria 2027")
    st.caption("Plataforma no oficial de preparación • Ministerio de Transportes y Movilidad Sostenible")

fecha_act = obtener_fecha_actualizacion()
st.markdown(f'<div class="fecha-actualizacion">Última actualización del repositorio: {fecha_act}</div>', unsafe_allow_html=True)

# 8. PESTAÑAS PRINCIPALES (SIN ICONOS)
tab_boe, tab_comunes, tab_especificas, tab_ingles, tab_practico, tab_audios = st.tabs([
    "Convocatoria BOE",
    "Materias Comunes (17)",
    "Materias Específicas (101)",
    "Idioma Inglés (2º Ejercicio)",
    "Supuesto Práctico (4º Ejercicio)",
    "Archivo de Audios"
])

with tab_boe:
    st.subheader("Resolución de 2 de diciembre de 2026 (BOE núm. 307)")
    col_a, col_b, col_c, col_d = st.columns(4)
    col_a.metric("Plazas Turno Libre", "25")
    col_b.metric("Promoción Interna", "5")
    col_c.metric("Tasa Examen (Libre)", "31,10 €")
    col_d.metric("Código Cuerpo", "0006")
    
    pdf_boe = MAT_DIR / "convocatoria" / "convocatoria.pdf"
    mostrar_documento(pdf_boe)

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
            df_glos = pd.read_csv(glosario_path, sep=None, engine="python")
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
    st.subheader("Archivo General de Exposición Oral (Temas Cantados)")
    todos_audios = sorted(
        list((MAT_DIR / "comunes" / "audios").glob("*.*")) +
        list((MAT_DIR / "especificas" / "audios").glob("*.*"))
    )
    if todos_audios:
        for audio in todos_audios:
            with st.container(border=True):
                st.write(f"**{audio.stem}** ({audio.parent.parent.name.capitalize()})")
                st.audio(str(audio))
    else:
        st.info("No hay grabaciones de audio cargadas en el repositorio.")
