import json
import random
import time
import streamlit as st
from pathlib import Path

def _cargar_temario():
    t_file = Path(__file__).parent / "data" / "temario.json"
    if not t_file.exists():
        archivos = list((Path(__file__).parent / "data").glob("*.json"))
        t_file = archivos[0] if archivos else None
    if t_file and t_file.exists():
        return json.loads(t_file.read_text(encoding="utf-8"))
    return {"comunes": {}, "especificas": {}}

def renderizar_sorteo_bolas():
    st.subheader("Simulacro Oficial de Sorteo de Bolas (3er Ejercicio - DGMM, 2ª Planta)")
    st.caption("Protocolo clásico de la Biblioteca de la Dirección General de la Marina Mercante: extracción de 2 bolas de Comunes (eliges 1) y 4 bolas de Específicas (eliges 2).")

    temario = _cargar_temario()

    col_btn, col_info = st.columns([2, 3])
    with col_btn:
        if st.button("Meter la mano en los saquitos y sacar bolas", type="primary", use_container_width=True):
            bolas_c = sorted(random.sample(range(1, 18), 2))
            bolas_e = sorted(random.sample(range(1, 102), 4))
            st.session_state["sorteo_c"] = bolas_c
            st.session_state["sorteo_e"] = bolas_e
            st.session_state["inicio_oral"] = None
            st.toast("¡Bolas extraídas de los saquitos de la DGMM!")

    if "sorteo_c" not in st.session_state:
        st.info("Pulsa el botón para extraer tus 2 bolas de Materias Comunes y 4 bolas de Materias Específicas.")
        return

    st.divider()
    c1, c2 = st.columns(2)

    with c1:
        st.markdown("### Saquito 1: Materias Comunes (Elige 1 de 2)")
        opciones_c = []
        for b in st.session_state["sorteo_c"]:
            tit = temario.get("comunes", {}).get(str(b), f"Tema {b}")
            etiqueta = f"Bola C{b:03d} — {tit}"
            opciones_c.append(etiqueta)
            st.info(f"**Bola nº {b} (C{b:03d}):** {tit}")
        elegida_c = st.radio("Tu elección de Comunes para el Tribunal:", opciones_c, key="sel_bola_c")

    with c2:
        st.markdown("### Saquito 2: Materias Específicas (Elige 2 de 4)")
        opciones_e = []
        for b in st.session_state["sorteo_e"]:
            tit = temario.get("especificas", {}).get(str(b), f"Tema {b}")
            etiqueta = f"Bola E{b:03d} — {tit}"
            opciones_e.append(etiqueta)
            st.warning(f"**Bola nº {b} (E{b:03d}):** {tit}")
        elegidas_e = st.multiselect(
            "Tus 2 elecciones de Específicas para el Tribunal:",
            opciones_e,
            max_selections=2,
            key="sel_bolas_e"
        )

    st.divider()
    st.markdown("### Cronómetro del Tribunal (Exposición Oral)")
    col_t1, col_t2, col_t3 = st.columns([1, 1, 2])
    duracion_min = col_t1.selectbox("Duración del ensayo:", [45, 30, 15], format_func=lambda x: f"{x} minutos ({x//3} min/tema)")
    
    if col_t2.button("Iniciar exposición", use_container_width=True):
        st.session_state["inicio_oral"] = time.time()
        st.session_state["duracion_oral"] = duracion_min * 60

    if st.session_state.get("inicio_oral"):
        transcurrido = int(time.time() - st.session_state["inicio_oral"])
        total_seg = st.session_state.get("duracion_oral", 2700)
        restante = max(0, total_seg - transcurrido)
        mins, segs = divmod(restante, 60)
        col_t3.metric("Tiempo restante de lectura ante el Tribunal", f"{mins:02d}:{segs:02d}")
        if col_t3.button("Actualizar reloj"):
            st.rerun()
