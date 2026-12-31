"""Índice de temas en tarjetas, línea de situación y «anterior / siguiente» para Materias Comunes y Específicas.

Cada tema es una tarjeta: gris mientras no está hecho y verde cuando está superado. Superado = sesión iniciada,
tema marcado como estudiado en el plan y último test del tema con 16 sobre 20 o más.
"""
import streamlit as st
import streamlit.components.v1 as components

from comun import BLOQUES, _inventario as _inv, codigo_tema, inventario, titulo_corto

CORTE = 16.0  # nota mínima (sobre 20) del último test para dar el tema por superado
DECENA = 10   # en bloques largos, las tarjetas se agrupan de diez en diez

AZUL, OCRE = "#0b2e59", "#b8892d"

MELOCOTON, MELO_BORDE = "#fde7d4", "#ecccb2"

_CSS = f"""<style>
[class*="st-key-tarj"] {{ background:#fdf6f0; border:1px solid {MELO_BORDE}; border-left:5px solid {AZUL}; border-radius:16px;
    padding:.95rem 1.1rem .45rem 1.2rem; min-height:9.4rem; transition: box-shadow .15s, border-color .15s, transform .15s; }}
[class*="st-key-tarj"]:hover {{ border-color:{OCRE}; box-shadow:0 6px 18px rgba(11,46,89,.10); transform:translateY(-1px); }}
[class*="st-key-tarjon_"] {{ background:{MELOCOTON}; border:1.5px solid {OCRE}; border-left:6px solid {AZUL};
    box-shadow:0 4px 14px rgba(184,137,45,.18); }}
[class*="st-key-tarjsup_"] {{ background:#effaf3; border:1px solid #9fdcb5; border-left:5px solid #16a34a; }}
[class*="st-key-tarjsup_"] .tj-n {{ color:#16a34a; }}
[class*="st-key-tarjonsup_"] {{ background:#e3f6ea; border:1.5px solid #16a34a; border-left:6px solid {AZUL}; }}
[class*="st-key-tarjoff_"] {{ background:#f6f7f8; border-color:#e3e6ea; border-left-color:#c3c9d1; opacity:.7; }}
[class*="st-key-tarjoff_"] .tj-n, [class*="st-key-tarjoff_"] .tj-t {{ color:#8a93a0; }}
[class*="st-key-tarj"] button {{ padding-left:0 !important; color:{AZUL} !important; font-size:.98rem; }}
[class*="st-key-tarj"] button:hover {{ color:{OCRE} !important; }}
.tj-n {{ font-weight:800; color:{OCRE}; font-size:1.02rem; margin-right:.5rem; letter-spacing:.01em; }}
.tj-t {{ font-weight:800; color:{AZUL}; font-size:1.02rem; line-height:1.3; letter-spacing:-.01em; }}
.tj-chips {{ margin:.55rem 0 .15rem; min-height:1.6rem; }}
.tj-chip {{ display:inline-block; border-radius:999px; padding:.12rem .62rem; margin:0 .32rem .3rem 0; font-size:.76rem;
    font-weight:600; background:{MELOCOTON}; color:{AZUL}; border:1px solid {MELO_BORDE}; }}
.tj-no {{ background:#f3f4f6; color:#a0a7b1; border:1px dashed #d5d9df; }}
.tj-ok {{ background:#dcfce7; color:#166534; border-color:#a7e3bd; }} .tj-nota {{ background:#e0ecf8; color:{AZUL}; border-color:#c4d7ee; }}
.tj-super {{ background:#16a34a; color:#fff; border-color:#16a34a; letter-spacing:.04em; }}
.tj-aqui {{ background:{OCRE}; color:#fff; border-color:{OCRE}; }}
.tj-leyenda {{ font-size:.8rem; color:#6b7685; margin:.1rem 0 .5rem; }}
[class*="st-key-navtema_"] button:hover {{ background:#e5e7eb !important; border-color:#9ca3af !important; color:{AZUL} !important; }}
.situacion {{ font-size:.9rem; color:#5b6474; margin:.2rem 0 .4rem; }}
.situacion b {{ color:{AZUL}; }}
</style>"""


def _clave(tipo):
    return f"tema_{tipo}"


def _ir(tipo, num=None):
    """Elige el tema (si se da), cierra el índice y baja hasta el tema en la siguiente pasada."""
    if num is not None:
        st.session_state[_clave(tipo)] = num
    st.session_state[f"indice_{tipo}"] = False
    st.session_state[f"bajar_{tipo}"] = st.session_state.get(f"bajar_{tipo}", 0) + 1
    st.rerun()


def _bajar(tipo):
    n = st.session_state.pop(f"bajar_{tipo}", None)
    if n:
        components.html(
            f"<script>/* {tipo} {n} */ let k=0; const ir=()=>{{const e=window.parent.document.querySelector('.situacion');"
            "if(e){e.scrollIntoView({behavior:'smooth',block:'start'});}else if(k++<20){setTimeout(ir,100);}}; setTimeout(ir,150);</script>",
            height=0)


def _estado():
    """(estudiados, notas, superados) por código de tema. Sin sesión iniciada, todo vacío: las tarjetas quedan en gris."""
    from preparador import cargar_plan
    from progreso import cargar_historial, usuario_id
    if not usuario_id():
        return set(), {}, set()
    estudiados = set(((cargar_plan() or {}).get("estudiados") or {}).keys())
    notas = {}
    for r in cargar_historial():  # en orden de realización: el último test manda
        if r.get("tema"):
            notas[r["tema"]] = r.get("nota", 0)
    superados = {c for c in estudiados if notas.get(c, 0) >= CORTE}
    return estudiados, notas, superados


def _con_material(tipo):
    inv = inventario()
    return {n for n in range(1, BLOQUES[tipo]["total"] + 1) if inv.get((tipo, codigo_tema(tipo, n)))}


def elegir_tema(tipo, columnas=2):
    """Línea de situación e índice en tarjetas. Devuelve el número del tema elegido."""
    st.markdown(_CSS, unsafe_allow_html=True)
    total = BLOQUES[tipo]["total"]
    nums = list(range(1, total + 1))
    listos = _con_material(tipo)
    clave = _clave(tipo)

    destino = st.session_state.pop("ir_a_tema", None)
    if destino and destino[0] == tipo:
        st.session_state[clave] = destino[1]
        st.session_state[f"indice_{tipo}"] = False
    if st.session_state.get(clave) not in nums:
        st.session_state[clave] = next((n for n in nums if n in listos), 1)
        st.session_state.setdefault(f"indice_{tipo}", True)
    num = st.session_state[clave]
    abierto = st.session_state.get(f"indice_{tipo}", True)

    c1, c2 = st.columns([5, 1.4], vertical_alignment="center")
    c1.markdown(f'<div class="situacion">{BLOQUES[tipo]["nombre"]} › <b>{codigo_tema(tipo, num)}</b> · '
                f'{titulo_corto(tipo, num)}</div>', unsafe_allow_html=True)
    _bajar(tipo)
    if c2.button("Ocultar el índice" if abierto else "Ver todos los temas", key=f"btn_idx_{tipo}",
                 icon=":material/expand_less:" if abierto else ":material/grid_view:", width="stretch"):
        st.session_state[f"indice_{tipo}"] = not abierto
        st.rerun()

    if abierto:
        estudiados, notas, superados = _estado()
        hechos = sum(1 for n in nums if codigo_tema(tipo, n) in superados)
        from progreso import usuario_id
        if usuario_id():
            st.markdown(f'<div class="tj-leyenda">🟩 <b>{hechos} de {total}</b> temas superados: estudiado y último test '
                        f'con {CORTE:.0f} sobre 20 o más. En gris, los que te quedan.</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="tj-leyenda">Inicia sesión para ver en verde los temas que ya tienes superados.</div>',
                        unsafe_allow_html=True)

        def rejilla(grupo):
            for f in range(0, len(grupo), columnas):
                cols = st.columns(columnas)
                for col, n in zip(cols, grupo[f:f + columnas]):
                    _tarjeta(col, tipo, n, num, n in listos, estudiados, notas, superados)

        if total <= 2 * DECENA:
            rejilla(nums)
        else:
            for ini in range(1, total + 1, DECENA):
                grupo = nums[ini - 1:ini - 1 + DECENA]
                cods = [codigo_tema(tipo, n) for n in grupo]
                ok = sum(1 for c in cods if c in superados)
                marca = f" · {ok}/{len(grupo)} superados" if usuario_id() else ""
                with st.expander(f"{cods[0]} – {cods[-1]}{marca}", expanded=num in grupo):
                    rejilla(grupo)
        st.write("")
    return num


@st.cache_data(ttl=3600, show_spinner=False)
def _cuenta_preguntas(firma):
    """{(tipo, código): número de preguntas de sus tests}."""
    import csv
    cuenta = {}
    for (tipo, cod), mat in _inv(firma).items():
        total = 0
        for ruta in mat.get("tests", []):
            try:
                with open(ruta, encoding="utf-8-sig", newline="") as f:
                    texto = f.read()
                sep = ";" if texto.split("\n", 1)[0].count(";") > texto.split("\n", 1)[0].count(",") else ","
                total += sum(1 for fila in csv.DictReader(texto.splitlines(), delimiter=sep)
                             if (fila.get("pregunta") or "").strip())
            except Exception:
                pass
        cuenta[(tipo, cod)] = total
    return cuenta


def _num_preguntas(tipo, cod):
    from comun import _firma_materiales
    return _cuenta_preguntas(_firma_materiales()).get((tipo, cod), 0)


def _tarjeta(col, tipo, n, actual, listo, estudiados, notas, superados):
    cod = codigo_tema(tipo, n)
    sup = cod in superados
    if n == actual:
        estilo = "tarjonsup" if sup else "tarjon"
    else:
        estilo = "tarjsup" if sup else ("tarj" if listo else "tarjoff")
    with col.container(key=f"{estilo}_{tipo}_{n}"):
        chips = []
        if n == actual:
            chips.append('<span class="tj-chip tj-aqui">estás aquí</span>')
        mat = inventario().get((tipo, cod), {})
        npreg = _num_preguntas(tipo, cod)
        for etiqueta, hay in (("Normativa", "pdfs" in mat), ("Resumen", "resumenes" in mat), ("Ficha", "fichas" in mat), ("Audio", "audios" in mat),
                              ("Esquema", "diagramas" in mat), (f"{npreg} preg." if npreg else "Test", bool(npreg))):
            chips.append(f'<span class="tj-chip{"" if hay else " tj-no"}">{etiqueta}</span>')
        if sup:
            chips.append('<span class="tj-chip tj-super">✓ TEMA SUPERADO</span>')
        elif cod in estudiados:
            chips.append('<span class="tj-chip tj-ok">✓ estudiado</span>')
        if cod in notas:
            chips.append(f'<span class="tj-chip tj-nota">test {notas[cod]:.2f}/20</span>')
        st.markdown(f'<span class="tj-n">{cod}</span><span class="tj-t">{titulo_corto(tipo, n)}</span>'
                    f'<div class="tj-chips">{"".join(chips)}</div>', unsafe_allow_html=True)
        if n == actual:
            if st.button("Empezar aquí", key=f"empezar_{tipo}_{n}", icon=":material/arrow_downward:", type="tertiary"):
                _ir(tipo)
        elif st.button("Abrir el tema", key=f"abrir_{tipo}_{n}", icon=":material/arrow_forward:", type="tertiary"):
            _ir(tipo, n)


def anterior_siguiente(tipo):
    """Botones al pie del tema para pasar al anterior o al siguiente."""
    num = st.session_state.get(_clave(tipo))
    total = BLOQUES[tipo]["total"]
    if not num:
        return
    st.divider()
    c1, c2 = st.columns(2)
    if num > 1 and c1.button(f"{codigo_tema(tipo, num - 1)} · {titulo_corto(tipo, num - 1, 50)}",
                             key=f"navtema_{tipo}_ant", icon=":material/arrow_back:", width="stretch"):
        _ir(tipo, num - 1)
    if num < total and c2.button(f"{codigo_tema(tipo, num + 1)} · {titulo_corto(tipo, num + 1, 50)}",
                                 key=f"navtema_{tipo}_sig", icon=":material/arrow_forward:", width="stretch"):
        _ir(tipo, num + 1)
