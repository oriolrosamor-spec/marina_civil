import json
import random
import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path

def _cargar_temario():
    t_file = Path(__file__).parent / "data" / "temario.json"
    if not t_file.exists():
        archivos = list((Path(__file__).parent / "data").glob("*.json"))
        t_file = archivos[0] if archivos else None
    if t_file and t_file.exists():
        return json.loads(t_file.read_text(encoding="utf-8"))
    return {"comunes": {}, "especificas": {}}

def _widget_countdown(segundos_totales, titulo, subtitulo, uid, modo_10_10=False):
    html_code = f"""
    <div style="border:1px solid #d0d7de; border-radius:10px; padding:14px; background:#f8fafc; font-family:sans-serif; text-align:center;">
        <div style="font-size:14px; font-weight:700; color:#1b365d; margin-bottom:4px;">{titulo}</div>
        <div id="sub_{uid}" style="font-size:12px; color:#475569; margin-bottom:10px; min-height:16px;">{subtitulo}</div>
        <div id="disp_{uid}" style="font-size:36px; font-weight:800; font-variant-numeric:tabular-nums; color:#0f172a; letter-spacing:2px; margin:6px 0;">
            {f"{segundos_totales//3600:02d}:{(segundos_totales%3600)//60:02d}:{segundos_totales%60:02d}" if segundos_totales >= 3600 else f"{segundos_totales//60:02d}:{segundos_totales%60:02d}"}
        </div>
        <div style="display:flex; gap:8px; justify-content:center; margin-top:10px;">
            <button onclick="start_{uid}()" style="background:#1b365d; color:white; border:none; border-radius:6px; padding:7px 14px; font-weight:600; cursor:pointer;">Iniciar</button>
            <button onclick="pause_{uid}()" style="background:#e2e8f0; color:#1e293b; border:none; border-radius:6px; padding:7px 14px; font-weight:600; cursor:pointer;">Pausar</button>
            <button onclick="reset_{uid}()" style="background:#fee2e2; color:#991b1b; border:none; border-radius:6px; padding:7px 14px; font-weight:600; cursor:pointer;">Reiniciar</button>
        </div>
    </div>
    <script>
        let total_{uid} = {segundos_totales};
        let rem_{uid} = {segundos_totales};
        let fase_{uid} = 1;
        let timer_{uid} = null;
        const modo1010_{uid} = {"true" if modo_10_10 else "false"};

        function fmt_{uid}(s) {{
            if (s >= 3600 || total_{uid} >= 3600) {{
                let h = Math.floor(s / 3600);
                let m = Math.floor((s % 3600) / 60);
                let sec = s % 60;
                return String(h).padStart(2,'0') + ':' + String(m).padStart(2,'0') + ':' + String(sec).padStart(2,'0');
            }}
            let m = Math.floor(s / 60);
            let sec = s % 60;
            return String(m).padStart(2,'0') + ':' + String(sec).padStart(2,'0');
        }}

        function beep_{uid}() {{
            try {{
                let ctx = new (window.AudioContext || window.webkitAudioContext)();
                let osc = ctx.createOscillator();
                osc.type = 'sine';
                osc.frequency.setValueAtTime(880, ctx.currentTime);
                osc.connect(ctx.destination);
                osc.start();
                osc.stop(ctx.currentTime + 0.4);
            }} catch(e) {{}}
        }}

        function start_{uid}() {{
            if (timer_{uid}) return;
            timer_{uid} = setInterval(() => {{
                if (rem_{uid} > 0) {{
                    rem_{uid}--;
                    let d = document.getElementById('disp_{uid}');
                    d.innerText = fmt_{uid}(rem_{uid});
                    if (rem_{uid} <= 60) d.style.color = '#dc2626';
                }} else {{
                    beep_{uid}();
                    if (modo1010_{uid} && fase_{uid} === 1) {{
                        fase_{uid} = 2;
                        rem_{uid} = 600;
                        document.getElementById('sub_{uid}').innerText = 'FASE 2 DE 2: 10 MIN EXPOSICIÓN ORAL ANTE EL TRIBUNAL';
                        document.getElementById('disp_{uid}').style.color = '#0f172a';
                        document.getElementById('disp_{uid}').innerText = fmt_{uid}(rem_{uid});
                    }} else {{
                        clearInterval(timer_{uid});
                        timer_{uid} = null;
                        document.getElementById('disp_{uid}').innerText = 'TIEMPO AGOTADO';
                    }}
                }}
            }}, 1000);
        }}

        function pause_{uid}() {{
            clearInterval(timer_{uid});
            timer_{uid} = null;
        }}

        function reset_{uid}() {{
            pause_{uid}();
            fase_{uid} = 1;
            rem_{uid} = total_{uid};
            let d = document.getElementById('disp_{uid}');
            d.style.color = '#0f172a';
            d.innerText = fmt_{uid}(rem_{uid});
            if (modo1010_{uid}) {{
                document.getElementById('sub_{uid}').innerText = 'FASE 1 DE 2: 10 MIN PREPARACIÓN / ESQUEMA';
            }}
        }}
    </script>
    """
    components.html(html_code, height=175)

def renderizar_sorteo_bolas():
    st.subheader("Simulacro Oficial de Sorteo de Bolas — DGMM (2ª Planta)")
    st.caption("Biblioteca de la Dirección General de la Marina Mercante: extracción de 2 bolas de Comunes (eliges 1) y 4 bolas de Específicas (eliges 2).")

    temario = _cargar_temario()

    if st.button("Meter la mano en los saquitos y sacar bolas", type="primary"):
        st.session_state["sorteo_c"] = sorted(random.sample(range(1, 18), 2))
        st.session_state["sorteo_e"] = sorted(random.sample(range(1, 102), 4))
        for k in list(st.session_state.keys()):
            if k.startswith("chk_esp_"):
                del st.session_state[k]
        st.toast("¡Bolas extraídas de los saquitos de la DGMM!")

    if "sorteo_c" not in st.session_state:
        st.info("Pulsa el botón superior para extraer tus 2 bolas de Materias Comunes y 4 bolas de Materias Específicas.")
        return

    st.divider()
    c1, c2 = st.columns(2)

    with c1:
        st.markdown("### Saquito 1: Materias Comunes (Elige 1 de 2)")
        opciones_c = []
        for b in st.session_state["sorteo_c"]:
            tit = temario.get("comunes", {}).get(str(b), f"Tema {b}")
            opciones_c.append(f"Bola C{b:03d} — {tit}")

        elegida_c = st.radio("Selecciona tu bola de Comunes:", opciones_c, key="sel_bola_c")
        st.success(f"**Tema elegido (Comunes):** {elegida_c}")

    with c2:
        st.markdown("### Saquito 2: Materias Específicas (Marca 2 de 4)")
        bolas_e = st.session_state["sorteo_e"]
        marcadas_actuales = [b for b in bolas_e if st.session_state.get(f"chk_esp_{b}", False)]

        elegidas_e = []
        for b in bolas_e:
            tit = temario.get("especificas", {}).get(str(b), f"Tema {b}")
            esta_marcada = st.session_state.get(f"chk_esp_{b}", False)
            bloquear = (len(marcadas_actuales) >= 2) and (not esta_marcada)
            if st.checkbox(f"**Bola E{b:03d}** — {tit}", key=f"chk_esp_{b}", disabled=bloquear):
                elegidas_e.append(f"Bola E{b:03d} — {tit}")

        if len(elegidas_e) == 2:
            st.success(f"**2 temas elegidos:**\n\n1. {elegidas_e[0]}\n2. {elegidas_e[1]}")
        else:
            st.warning(f"Llevas {len(elegidas_e)}/2 bolas seleccionadas.")

    st.divider()
    st.markdown("<h3 style=\"text-align: center;\">Cronómetros Cuenta Atrás Oficiales</h3>", unsafe_allow_html=True)
    t_col1, t_col2 = st.columns(2)

    with t_col1:
        _widget_countdown(
            segundos_totales=10 * 60,
            titulo="Bloque Común: 10 + 10 minutos",
            subtitulo="FASE 1 DE 2: 10 MIN PREPARACIÓN / ESQUEMA",
            uid="com_1010",
            modo_10_10=True
        )

    with t_col2:
        sub_e = f"{elegidas_e[0][:40]}... | {elegidas_e[1][:40]}..." if len(elegidas_e) == 2 else "Selecciona 2 bolas específicas arriba"
        _widget_countdown(
            segundos_totales=120 * 60,
            titulo="Bloque Específico: 2 horas (02:00:00)",
            subtitulo=sub_e,
            uid="esp_120",
            modo_10_10=False
        )
