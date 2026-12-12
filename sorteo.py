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
    st.subheader("Simulacro Oficial de Sorteo de Bolas — DGMM (2ª Planta)")
    st.caption("Biblioteca de la Dirección General de la Marina Mercante: extracción de 2 bolas de Comunes (eliges 1) y 4 bolas de Específicas (eliges 2).")

    temario = _cargar_temario()

    if st.button("Meter la mano en los saquitos y sacar bolas", type="primary"):
        st.session_state["sorteo_c"] = sorted(random.sample(range(1, 18), 2))
        st.session_state["sorteo_e"] = sorted(random.sample(range(1, 102), 4))
        for k in list(st.session_state.keys()):
            if k.startswith("chk_esp_") or k.startswith("crono_"):
                del st.session_state[k]
        st.toast("¡Bolas extraídas de los saquitos de la DGMM!")

    if "sorteo_c" not in st.session_state:
        st.info("Pulsa el botón superior para extraer tus 2 bolas de Materias Comunes y 4 bolas de Materias Específicas.")
        return

    st.divider()
    c1, c2 = st.columns(2)

    # SAQUITO 1: COMUNES (1 de 2)
    with c1:
        st.markdown("### Saquito 1: Materias Comunes (Elige 1 de 2)")
        opciones_c = []
        for b in st.session_state["sorteo_c"]:
            tit = temario.get("comunes", {}).get(str(b), f"Tema {b}")
            opciones_c.append(f"Bola C{b:03d} — {tit}")

        elegida_c = st.radio(
            "Selecciona tu bola de Comunes:",
            opciones_c,
            key="sel_bola_c"
        )
        st.success(f"**Tema elegido (Comunes):** {elegida_c}")

    # SAQUITO 2: ESPECÍFICAS (2 de 4 con checkboxes limpios)
    with c2:
        st.markdown("### Saquito 2: Materias Específicas (Marca 2 de 4)")
        bolas_e = st.session_state["sorteo_e"]
        marcadas_actuales = [b for b in bolas_e if st.session_state.get(f"chk_esp_{b}", False)]

        elegidas_e = []
        for b in bolas_e:
            tit = temario.get("especificas", {}).get(str(b), f"Tema {b}")
            esta_marcada = st.session_state.get(f"chk_esp_{b}", False)
            bloquear = (len(marcadas_actuales) >= 2) and (not esta_marcada)
            if st.checkbox(
                f"**Bola E{b:03d}** — {tit}",
                key=f"chk_esp_{b}",
                disabled=bloquear
            ):
                elegidas_e.append(f"Bola E{b:03d} — {tit}")

        if len(elegidas_e) == 2:
            st.success(f"**2 temas elegidos:** {elegidas_e[0][:10]} y {elegidas_e[1][:10]}")
        else:
            st.warning(f"Llevas {len(elegidas_e)}/2 bolas seleccionadas.")

    st.divider()
    st.markdown("### Cronómetros Oficiales de Examen")
    col_crono_c, col_crono_e = st.columns(2)

    # CRONÓMETRO 1: COMUNES (10 + 10 MINUTOS)
    with col_crono_c:
        st.markdown("**1. Ejercicio Materias Comunes (10 + 10 min)**")
        fase_c = st.radio(
            "Fase actual:",
            ["10 min Preparación / Esquema", "10 min Exposición Oral", "20 min Completos (10 + 10)"],
            horizontal=True,
            key="fase_c_sel"
        )
        mins_c = 20 if "20" in fase_c else 10

        b_c1, b_c2 = st.columns(2)
        if b_c1.button("Iniciar reloj Comunes", use_container_width=True):
            st.session_state["crono_c_ini"] = time.time()
            st.session_state["crono_c_dur"] = mins_c * 60
        if b_c2.button("Parar / Reiniciar Comunes", use_container_width=True):
            st.session_state["crono_c_ini"] = None

        if st.session_state.get("crono_c_ini"):
            rest_c = max(0, st.session_state["crono_c_dur"] - int(time.time() - st.session_state["crono_c_ini"]))
            mc, sc = divmod(rest_c, 60)
            st.metric(f"Tiempo restante ({fase_c})", f"{mc:02d}:{sc:02d}")
            if st.button("Actualizar reloj Comunes"):
                st.rerun()

    # CRONÓMETRO 2: ESPECÍFICAS (2 HORAS = 120 MINUTOS)
    with col_crono_e:
        st.markdown("**2. Ejercicio Materias Específicas (2 horas)**")
        dur_e = st.radio(
            "Duración del desarrollo:",
            ["2 horas oficiales (120 min)", "1 hora por tema (60 min)", "Ensayo rápido (30 min)"],
            horizontal=True,
            key="dur_e_sel"
        )
        mins_e = 120 if "120" in dur_e else (60 if "60" in dur_e else 30)

        b_e1, b_e2 = st.columns(2)
        if b_e1.button("Iniciar reloj Específicas", use_container_width=True):
            st.session_state["crono_e_ini"] = time.time()
            st.session_state["crono_e_dur"] = mins_e * 60
        if b_e2.button("Parar / Reiniciar Específicas", use_container_width=True):
            st.session_state["crono_e_ini"] = None

        if st.session_state.get("crono_e_ini"):
            rest_e = max(0, st.session_state["crono_e_dur"] - int(time.time() - st.session_state["crono_e_ini"]))
            he, rem = divmod(rest_e, 3600)
            me, se = divmod(rem, 60)
            st.metric(f"Tiempo restante ({dur_e})", f"{he:02d}:{me:02d}:{se:02d}")
            if st.button("Actualizar reloj Específicas"):
                st.rerun()
