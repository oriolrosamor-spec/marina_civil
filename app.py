import streamlit as st
import pandas as pd
import base64
import json
from pathlib import Path

# 1. CONFIGURACIÓN DE PÁGINA Y ESTILOS CORPORATIVOS
st.set_page_config(
    page_title="Oposiciones Marina Civil 2027",
    page_icon="⚓",
    layout="wide"
)

st.markdown("""
    <style>
        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 2rem;
        }
        div[data-baseweb="tab-list"] button[aria-selected="true"] {
            border-bottom-color: #005a9c;
            color: #005a9c;
            font-weight: bold;
        }
    </style>
""", unsafe_allow_html=True)

# 2. RUTAS BASE Y CREACIÓN AUTOMÁTICA DE DIRECTORIOS
BASE_DIR = Path(__file__).parent
MAT_DIR = BASE_DIR / "materiales"

for sub in [
    "convocatoria",
    "comunes/pdfs", "comunes/resumenes", "comunes/tests", "comunes/audios",
    "especificas/pdfs", "especificas/resumenes", "especificas/tests", "especificas/audios",
    "ingles/textos", "supuestos_practicos"
]:
    (MAT_DIR / sub).mkdir(parents=True, exist_ok=True)

# 3. CARGA DEL ÍNDICE OFICIAL DEL TEMARIO
temario_path = BASE_DIR / "data" / "temario.json"
if temario_path.exists():
    with open(temario_path, "r", encoding="utf-8") as f:
        TEMARIO = json.load(f)
else:
    TEMARIO = {"comunes": {}, "especificas": {}}

# 4. FUNCIONES AUXILIARES
def mostrar_pdf(ruta_pdf):
    if not ruta_pdf.exists():
        st.warning(f"No se encontró el archivo: `{ruta_pdf.name}`")
        return
    with open(ruta_pdf, "rb") as f:
        pdf_bytes = f.read()
    base64_pdf = base64.b64encode(pdf_bytes).decode("utf-8")
    pdf_display = f'<iframe src="data:application/pdf;base64,{base64_pdf}" width="100%" height="800" type="application/pdf"></iframe>'
    st.markdown(pdf_display, unsafe_allow_html=True)
    st.download_button(
        label=f"📥 Descargar {ruta_pdf.name}",
        data=pdf_bytes,
        file_name=ruta_pdf.name,
        mime="application/pdf",
        key=f"dl_{ruta_pdf.stem}_{ruta_pdf.parent.name}"
    )

def ejecutar_test(ruta_csv, key_prefix):
    try:
        df = pd.read_csv(ruta_csv, sep=None, engine="python")
    except Exception as e:
        st.error(f"Error al leer el archivo CSV: {e}")
        return

    columnas_req = {"pregunta", "opcion_a", "opcion_b", "opcion_c", "opcion_d", "correcta"}
    if not columnas_req.issubset(set(df.columns)):
        st.error(f"El CSV debe tener las columnas: {', '.join(columnas_req)}")
        return

    st.info("⚖️ **Criterio oficial BOE (Base 6.4):** Cada respuesta errónea penaliza **1/3** del valor de un acierto. Las respuestas en blanco no penalizan.")
    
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
                "Selecciona una respuesta:",
                opciones,
                index=None,
                key=f"{key_prefix}_q_{idx}",
                label_visibility="collapsed"
            )
            st.divider()
        
        enviado = st.form_submit_button("✅ Corregir Test")

    if enviado:
        aciertos = 0
        fallos = 0
        blancos = 0
        total = len(df)

        for idx, row in df.iterrows():
            resp = respuestas_usuario[idx]
            correcta = str(row["correcta"]).strip().upper()
            if resp is None:
                blancos += 1
            elif resp.startswith(correcta):
                aciertos += 1
            else:
                fallos += 1

        puntuacion_neta = aciertos - (fallos / 3.0)
        nota_sobre_20 = max(0.0, (puntuacion_neta / total) * 20)

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Aciertos", aciertos)
        col2.metric("Fallos", fallos)
        col3.metric("En blanco", blancos)
        col4.metric("Nota (sobre 20)", f"{nota_sobre_20:.2f}")

        if nota_sobre_20 >= 10:
            st.success("🎉 ¡Aprobado! (Mínimo oficial: 10,00 puntos sobre 20)")
        else:
            st.error("⚠️ No alcanzado el mínimo de 10,00 puntos.")

        with st.expander("🔍 Ver revisión y explicaciones"):
            for idx, row in df.iterrows():
                explicacion = row.get("explicacion", "")
                explicacion_txt = f" — *{explicacion}*" if pd.notna(explicacion) and str(explicacion).strip() else ""
                st.write(f"**{idx + 1}. {row['pregunta']}**")
                st.write(f"Respuesta correcta: **{row['correcta']}**{explicacion_txt}")
# 5. GESTIÓN DE SECCIONES DE TEMARIO (COMUNES Y ESPECÍFICAS)
def render_seccion_temario(tipo, total_temas, prefijo):
    carpeta = MAT_DIR / tipo
    st.subheader(f"📚 {tipo.capitalize()} ({total_temas} temas)")

    opciones_temas = []
    for i in range(1, total_temas + 1):
        titulo = TEMARIO.get(tipo, {}).get(str(i), f"Tema {i}")
        opciones_temas.append(f"{prefijo}{i:03d} - {titulo}")

    tema_sel = st.selectbox("Selecciona un tema para estudiar:", opciones_temas, key=f"sel_{tipo}")
    codigo_tema = tema_sel.split(" - ")[0]

    subtab1, subtab2, subtab3, subtab4 = st.tabs([
        "📄 Temario y BOEs (PDFs)", "📝 Resúmenes", "🎧 Temas Cantados", "✍️ Tests del Tema"
    ])

    # 1. PDFs (Soporta múltiples archivos por tema)
    with subtab1:
        pdfs = sorted(list((carpeta / "pdfs").glob(f"{codigo_tema}*.pdf")))
        if pdfs:
            if len(pdfs) > 1:
                st.caption(f"📂 {len(pdfs)} documentos disponibles para este tema:")
                pdf_elegido = st.selectbox(
                    "Selecciona el documento o BOE:",
                    pdfs,
                    format_func=lambda x: x.name,
                    key=f"pdf_sel_{codigo_tema}"
                )
            else:
                pdf_elegido = pdfs[0]
            mostrar_pdf(pdf_elegido)
        else:
            st.info(f"Sube uno o varios PDFs empezando por `{codigo_tema}_` (ej. `{codigo_tema}_01_Temario.pdf`, `{codigo_tema}_02_BOE.pdf`) en `materiales/{tipo}/pdfs/`.")

    # 2. Resúmenes (.md o .pdf)
    with subtab2:
        resumenes = sorted(list((carpeta / "resumenes").glob(f"{codigo_tema}*")))
        if resumenes:
            if len(resumenes) > 1:
                res_elegido = st.selectbox(
                    "Selecciona el resumen o esquema:",
                    resumenes,
                    format_func=lambda x: x.name,
                    key=f"res_sel_{codigo_tema}"
                )
            else:
                res_elegido = resumenes[0]

            if res_elegido.suffix.lower() == ".pdf":
                mostrar_pdf(res_elegido)
            else:
                st.markdown(res_elegido.read_text(encoding="utf-8"))
        else:
            st.info(f"Sube `{codigo_tema}_resumen.md` o `.pdf` en `materiales/{tipo}/resumenes/`.")

    # 3. Audios cantados (.mp3 o .wav)
    with subtab3:
        audios = sorted(list((carpeta / "audios").glob(f"{codigo_tema}*")))
        if audios:
            for audio in audios:
                with st.container(border=True):
                    st.write(f"🔊 **{audio.name}**")
                    st.audio(str(audio))
        else:
            st.info(f"Sube `{codigo_tema}_cantado.mp3` o `.wav` en `materiales/{tipo}/audios/`.")

    # 4. Bancos de preguntas (.csv)
    with subtab4:
        tests = sorted(list((carpeta / "tests").glob(f"{codigo_tema}*.csv")))
        if tests:
            if len(tests) > 1:
                test_elegido = st.selectbox(
                    "Selecciona el bloque de preguntas:",
                    tests,
                    format_func=lambda x: x.name,
                    key=f"test_sel_{codigo_tema}"
                )
            else:
                test_elegido = tests[0]
            ejecutar_test(test_elegido, f"test_{test_elegido.stem}")
        else:
            st.info(f"Sube `{codigo_tema}_test.csv` en `materiales/{tipo}/tests/`.")
# 6. CABECERA CORPORATIVA
banner_path = BASE_DIR / "assets" / "banner.png"
if banner_path.exists():
    st.image(str(banner_path), use_container_width=True)
else:
    st.title("⚓ Cuerpo Especial Facultativo de Marina Civil 2027")
    st.caption("Plataforma NO OFICIAL de preparación para el examen • Oposiciones Marina Mercante")

# 7. PESTAÑAS PRINCIPALES
tab_boe, tab_comunes, tab_especificas, tab_ingles, tab_practico, tab_audios = st.tabs([
    "📜 Convocatoria BOE",
    "🏛️ Materias Comunes (17)",
    "🚢 Materias Específicas (101)",
    "🇬🇧 Inglés (2º Ejercicio)",
    "🧭 Supuesto Práctico (4º Ejercicio)",
    "🎧 Reproductor General"
])

with tab_boe:
    st.subheader("Resolución de 2 de diciembre de 2026 (BOE núm. 307)")
    col_a, col_b, col_c, col_d = st.columns(4)
    col_a.metric("Plazas Turno Libre", "25")
    col_b.metric("Promoción Interna", "5")
    col_c.metric("Tasa Examen (Libre)", "31,10 €")
    col_d.metric("Código Cuerpo", "0006")
    
    pdf_boe = MAT_DIR / "convocatoria" / "BOE-A-2026-26057.pdf"
    mostrar_pdf(pdf_boe)

with tab_comunes:
    render_seccion_temario("comunes", 17, "C")

with tab_especificas:
    render_seccion_temario("especificas", 101, "E")

with tab_ingles:
    st.subheader("🇬🇧 Segundo Ejercicio: Traducción Directa/Inversa y Oral (Nivel B2+)")
    st.markdown("""
    * **Parte A (Escrita - 90 min):** Dos traducciones (inglés ↔ español) sin diccionario sobre materias del Anexo I.
    * **Parte B (Oral - máx. 10 min):** Lectura de las traducciones y diálogo en inglés con el tribunal.
    * *(Exento si presentas titulación B2/C1/C2 recogida en el Anexo V obtenida en los 5 años anteriores).*
    """)
    
    col_ing1, col_ing2 = st.columns(2)
    with col_ing1:
        st.markdown("### 📄 Textos de Práctica")
        textos_ing = sorted(list((MAT_DIR / "ingles" / "textos").glob("*.pdf")))
        if textos_ing:
            txt_sel = st.selectbox("Selecciona un texto técnico:", textos_ing, format_func=lambda x: x.name)
            mostrar_pdf(txt_sel)
        else:
            st.info("Sube textos en PDF a `materiales/ingles/textos/`.")

    with col_ing2:
        st.markdown("### 📖 Glosario Técnico Marítimo")
        glosario_path = MAT_DIR / "ingles" / "glosario.csv"
        if glosario_path.exists():
            df_glos = pd.read_csv(glosario_path, sep=None, engine="python")
            busqueda = st.text_input("Buscar término en inglés o español:")
            if busqueda:
                df_glos = df_glos[df_glos.apply(lambda r: busqueda.lower() in str(r).lower(), axis=1)]
            st.dataframe(df_glos, use_container_width=True)
        else:
            st.info("Sube un archivo `materiales/ingles/glosario.csv` con columnas `ingles,espanol,contexto`.")

with tab_practico:
    st.subheader("🧭 Cuarto Ejercicio: Supuesto Práctico (3 horas)")
    st.markdown("A elegir uno entre tres propuestos por el tribunal: **Náutica**, **Máquinas** o **Radioelectrónica**.")
    supuestos = sorted(list((MAT_DIR / "supuestos_practicos").glob("*.pdf")))
    if supuestos:
        sup_sel = st.selectbox("Selecciona un supuesto práctico:", supuestos, format_func=lambda x: x.name)
        mostrar_pdf(sup_sel)
    else:
        st.info("Sube tus supuestos resueltos en PDF a `materiales/supuestos_practicos/`.")

with tab_audios:
    st.subheader("🎧 Lista de Reproducción — Todos los Temas Cantados")
    todos_audios = sorted(
        list((MAT_DIR / "comunes" / "audios").glob("*.*")) +
        list((MAT_DIR / "especificas" / "audios").glob("*.*"))
    )
    if todos_audios:
        for audio in todos_audios:
            with st.container(border=True):
                st.write(f"**{audio.stem}** (`{audio.parent.parent.name.capitalize()}`)")
                st.audio(str(audio))
    else:
        st.info("Aún no hay audios subidos. Sube archivos `.mp3` o `.wav` en `materiales/comunes/audios/` o `materiales/especificas/audios/`.")
