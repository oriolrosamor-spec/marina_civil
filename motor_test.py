"""Motor de tests: modo estudio (pregunta a pregunta), modo examen y repaso de fallos.

Formato del CSV (separador «,» o «;», UTF-8):
    pregunta, opcion_a, opcion_b, opcion_c, opcion_d, correcta, explicacion (opcional)
"""

import html
import hashlib
import random
from pathlib import Path

import pandas as pd
import streamlit as st

from comun import BASE_DIR
from progreso import cargar_fallos, guardar_resultado_test, registrar_respuestas, usuario_id

COLUMNAS = {"pregunta", "opcion_a", "opcion_b", "opcion_c", "opcion_d", "correcta"}
LETRAS = ["A", "B", "C", "D"]
PENALIZACION = 1 / 3  # Cada error resta 1/3 de un acierto; en blanco no penaliza.


def id_pregunta(texto):
    return hashlib.sha1(str(texto).strip().encode("utf-8")).hexdigest()[:12]


@st.cache_data(ttl=300, show_spinner=False)
def cargar_preguntas(rutas):
    preguntas = []
    for ruta in rutas:
        df = None
        for sep in (",", ";"):
            try:
                tmp = pd.read_csv(ruta, sep=sep, encoding="utf-8-sig", dtype=str)
            except Exception:
                continue
            tmp.columns = [str(c).strip().lower() for c in tmp.columns]
            if COLUMNAS.issubset(tmp.columns):
                df = tmp
                break
        if df is None:
            continue
        origen = str(Path(ruta).relative_to(BASE_DIR)) if Path(ruta).is_absolute() else str(ruta)
        for _, fila in df.iterrows():
            correcta = str(fila["correcta"]).strip().upper()[:1]
            if correcta not in LETRAS or pd.isna(fila["pregunta"]):
                continue
            expl = fila.get("explicacion", "")
            preguntas.append({
                "id": id_pregunta(fila["pregunta"]),
                "pregunta": str(fila["pregunta"]).strip(),
                "opciones": {l: str(fila[f"opcion_{l.lower()}"]).strip() for l in LETRAS},
                "correcta": correcta,
                "explicacion": "" if pd.isna(expl) else str(expl).strip(),
                "origen": origen,
                "tema": Path(ruta).name[:4],
            })
    return preguntas


def calcular_nota(aciertos, fallos, total):
    if not total:
        return 0.0
    return max(0.0, (aciertos - fallos * PENALIZACION) / total * 20)


# ---------------------------------------------------------------- interfaz
def renderizar_test(rutas, key, etiqueta, solo_fallos=False, oficial=False, tras_resultado=None, orden_fijo=None):
    """Muestra un test sobre las preguntas de ``rutas``.

    etiqueta: código con el que se guarda la nota (p. ej. «C001» o «Mixto»).
    oficial: examen oficial completo (orden del Tribunal y todas las preguntas por defecto).
    tras_resultado: función opcional que recibe la nota (sobre 20) y muestra una comparación.
    orden_fijo: lista de ids de pregunta; si se da, el test empieza directamente en modo examen
        con esas preguntas y en ese orden (simulacros del preparador).
    """
    banco = cargar_preguntas(tuple(str(r) for r in rutas))
    if not banco:
        st.info("No hay preguntas disponibles.")
        return

    estado_key = f"test_{key}"
    estado = st.session_state.get(estado_key)
    if estado is None and orden_fijo:
        validos = {p["id"] for p in banco}
        estado = {"modo": "examen", "orden": [i for i in orden_fijo if i in validos], "i": 0,
                  "resp": {}, "comprobada": False, "terminado": False, "guardado": False}
        st.session_state[estado_key] = estado
    if estado is None:
        _configurar(banco, estado_key, solo_fallos, oficial)
        return

    por_id = {p["id"]: p for p in banco}
    preguntas = [por_id[i] for i in estado["orden"] if i in por_id]
    if estado["terminado"]:
        _resultados(preguntas, estado, estado_key, etiqueta, tras_resultado)
    elif estado["modo"] == "estudio":
        _modo_estudio(preguntas, estado, estado_key)
    else:
        _modo_examen(preguntas, estado, estado_key)


def _configurar(banco, estado_key, solo_fallos, oficial=False):
    fallos = cargar_fallos()
    con_fallo = [p for p in banco if p["id"] in fallos]

    with st.container(border=True):
        c1, c2 = st.columns([3, 2])
        modo = c1.radio(
            "Modo",
            ["estudio", "examen"],
            format_func=lambda m: "Estudio — corrección y explicación en cada pregunta" if m == "estudio" else "Examen — se corrige al final, como el día del examen",
            key=f"{estado_key}_modo",
        )
        opciones_n = [n for n in (10, 20, 50) if n < len(banco)] + [len(banco)]
        n = c2.selectbox(
            "Número de preguntas", opciones_n, index=len(opciones_n) - 1 if oficial else min(1, len(opciones_n) - 1),
            format_func=lambda x: f"Todas ({x})" if x == len(banco) else str(x),
            key=f"{estado_key}_n",
        )
        aleatorio = c2.toggle("Orden aleatorio", value=not oficial, key=f"{estado_key}_rand")
        usar_fallos = solo_fallos
        if not solo_fallos and usuario_id() and con_fallo:
            usar_fallos = c1.toggle(f"Solo mis preguntas falladas ({len(con_fallo)})", key=f"{estado_key}_fallos")

        if st.button("Empezar", type="primary", key=f"{estado_key}_go", icon=":material/play_arrow:"):
            fuente = con_fallo if usar_fallos else banco
            if not fuente:
                st.warning("No tienes preguntas falladas aquí. ¡Bien hecho!")
                return
            orden = [p["id"] for p in fuente]
            if aleatorio:
                random.shuffle(orden)
            st.session_state[estado_key] = {
                "modo": modo, "orden": orden[: min(n, len(orden))], "i": 0,
                "resp": {}, "comprobada": False, "terminado": False, "guardado": False,
            }
            st.rerun()

    st.caption(
        f"{len(banco)} preguntas disponibles. Puntuación oficial: cada error resta 1/3 de un acierto; "
        "las respuestas en blanco no penalizan. Aprobado: 10 sobre 20."
    )


def _cabecera_pregunta(n, total, texto):
    """Pregunta con barra numerada, como las secciones de las infografías."""
    return (f'<div class="preg-bar"><span class="n">{n}</span>Pregunta {n} de {total}</div>'
            f'<div class="preg-txt">{html.escape(texto)}</div>')


def _texto_opcion(p, letra):
    return f"{letra}) {p['opciones'][letra]}"


def _modo_estudio(preguntas, estado, estado_key):
    i = estado["i"]
    p = preguntas[i]
    total = len(preguntas)
    aciertos = sum(1 for q in preguntas[:i] if estado["resp"].get(q["id"]) == q["correcta"])

    st.progress((i) / total, text=f"Pregunta {i + 1} de {total} · {aciertos} aciertos hasta ahora")
    st.markdown(_cabecera_pregunta(i + 1, total, p["pregunta"]), unsafe_allow_html=True)

    bloqueada = estado["comprobada"]
    eleccion = st.radio(
        "Respuesta", LETRAS, index=LETRAS.index(estado["resp"][p["id"]]) if p["id"] in estado["resp"] else None,
        format_func=lambda l: _texto_opcion(p, l), key=f"{estado_key}_r_{p['id']}",
        label_visibility="collapsed", disabled=bloqueada,
    )

    if not bloqueada:
        c1, c2, c3 = st.columns([1, 1, 3])
        if c1.button("Comprobar", type="primary", disabled=eleccion is None, key=f"{estado_key}_chk"):
            estado["resp"][p["id"]] = eleccion
            estado["comprobada"] = True
            st.rerun()
        if c2.button("Dejar en blanco", key=f"{estado_key}_skip"):
            estado["comprobada"] = True
            st.rerun()
        if c3.button("Terminar aquí", key=f"{estado_key}_fin"):
            estado["orden"] = estado["orden"][:i]
            estado["terminado"] = True
            st.rerun()
        return

    respuesta = estado["resp"].get(p["id"])
    if respuesta == p["correcta"]:
        st.success(f"¡Correcto! {_texto_opcion(p, p['correcta'])}")
    elif respuesta is None:
        st.info(f"En blanco. La correcta es la {_texto_opcion(p, p['correcta'])}")
    else:
        st.error(f"Incorrecto. La correcta es la {_texto_opcion(p, p['correcta'])}")
    if p["explicacion"]:
        st.markdown(f"> {p['explicacion']}")

    ultima = i + 1 >= total
    if st.button("Ver resultado" if ultima else "Siguiente pregunta", type="primary", key=f"{estado_key}_next"):
        estado["comprobada"] = False
        if ultima:
            estado["terminado"] = True
        else:
            estado["i"] += 1
        st.rerun()


def _modo_examen(preguntas, estado, estado_key):
    st.caption(f"{len(preguntas)} preguntas · marca solo las que sepas: en blanco no resta.")
    with st.form(f"{estado_key}_form"):
        respuestas = {}
        for n, p in enumerate(preguntas, 1):
            st.markdown(f'<div class="preg-lista"><span class="n">{n}</span>{html.escape(p["pregunta"])}</div>',
                        unsafe_allow_html=True)
            respuestas[p["id"]] = st.radio(
                f"Pregunta {n}", LETRAS, index=None, format_func=lambda l, p=p: _texto_opcion(p, l),
                key=f"{estado_key}_ex_{p['id']}", label_visibility="collapsed",
            )
        if st.form_submit_button("Entregar y corregir", type="primary"):
            estado["resp"] = {k: v for k, v in respuestas.items() if v}
            estado["terminado"] = True
            st.rerun()


def _resultados(preguntas, estado, estado_key, etiqueta, tras_resultado=None):
    resp = estado["resp"]
    aciertos = sum(1 for p in preguntas if resp.get(p["id"]) == p["correcta"])
    blancos = sum(1 for p in preguntas if p["id"] not in resp)
    fallos = len(preguntas) - aciertos - blancos
    nota = calcular_nota(aciertos, fallos, len(preguntas))

    if not estado["guardado"] and preguntas:
        estado["guardado"] = True
        registrar_respuestas([
            (p["id"], p["origen"], (resp[p["id"]] == p["correcta"]) if p["id"] in resp else None)
            for p in preguntas
        ])
        if guardar_resultado_test(etiqueta, aciertos, fallos, blancos, nota):
            st.toast(f"Nota guardada: {nota:.2f}/20")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Nota (sobre 20)", f"{nota:.2f}")
    c2.metric("Aciertos", aciertos)
    c3.metric("Fallos", fallos)
    c4.metric("En blanco", blancos)
    if nota >= 10:
        st.success("Superado: alcanzas el mínimo de 10 puntos sobre 20.")
    else:
        st.error("No alcanzas el mínimo de 10 puntos sobre 20. ¡Repasa los fallos y vuelve a intentarlo!")
    if tras_resultado and preguntas:
        tras_resultado(nota, len(preguntas))
    if not usuario_id():
        st.info("Accede con tu usuario (barra lateral) para guardar tus notas y repasar luego tus fallos.")

    c_a, c_b = st.columns(2)
    if c_a.button("Hacer otro test", type="primary", key=f"{estado_key}_otra", icon=":material/refresh:"):
        for k in [k for k in st.session_state if k.startswith(estado_key)]:
            del st.session_state[k]
        st.rerun()

    if estado["modo"] == "examen" and preguntas:
        st.subheader("Revisión")
        solo_mal = c_b.toggle("Ver solo las falladas y en blanco", value=fallos + blancos > 0, key=f"{estado_key}_solo")
        for n, p in enumerate(preguntas, 1):
            r = resp.get(p["id"])
            if solo_mal and r == p["correcta"]:
                continue
            icono = "✅" if r == p["correcta"] else ("⬜" if r is None else "❌")
            with st.container(border=True):
                st.markdown(f"{icono} **{n}. {p['pregunta']}**")
                if r and r != p["correcta"]:
                    st.markdown(f"Tu respuesta: ~~{_texto_opcion(p, r)}~~")
                st.markdown(f"Correcta: **{_texto_opcion(p, p['correcta'])}**")
                if p["explicacion"]:
                    st.caption(p["explicacion"])
