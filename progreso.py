"""Historial de notas, registro de preguntas falladas y panel «Mi progreso»."""

from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st

import almacen
from comun import ZONA, cabecera, BLOQUES, tema_desde_codigo, titulo_corto
from usuarios import renderizar_admin_usuarios


def usuario_id():
    u = st.session_state.get("usuario_activo")
    return u["usuario"] if u else None


def _ruta_notas(uid):
    return f"datos/notas_{uid}.json"


def _ruta_fallos(uid):
    return f"datos/fallos_{uid}.json"


# ---------------------------------------------------------------- notas
def cargar_historial():
    uid = usuario_id()
    if not uid:
        return []
    if "cache_historial" not in st.session_state:
        datos, _ = almacen.leer_json(_ruta_notas(uid), [])
        st.session_state["cache_historial"] = datos or []
    return st.session_state["cache_historial"]


def guardar_resultado_test(etiqueta, aciertos, fallos, blancos, nota):
    uid = usuario_id()
    if not uid:
        return False
    tema = etiqueta[:4] if tema_desde_codigo(etiqueta[:4])[0] else etiqueta
    tipo, _ = tema_desde_codigo(tema)
    registro = {
        "id": datetime.now(ZONA).strftime("%Y%m%d%H%M%S%f"),
        "fecha": datetime.now(ZONA).strftime("%d/%m/%Y %H:%M"),
        "bloque": BLOQUES[tipo]["nombre"].replace("Materias ", "") if tipo else "Mixto",
        "tema": tema,
        "aciertos": int(aciertos),
        "fallos": int(fallos),
        "blancos": int(blancos),
        "nota": round(float(nota), 2),
    }
    ok = almacen.actualizar_json(_ruta_notas(uid), lambda h: h + [registro], "Nueva nota", [])
    st.session_state.pop("cache_historial", None)
    return ok


def eliminar_registro(id_registro):
    uid = usuario_id()
    ok = almacen.actualizar_json(
        _ruta_notas(uid), lambda h: [r for r in h if r.get("id") != id_registro], "Borrar nota", []
    )
    st.session_state.pop("cache_historial", None)
    return ok


# ---------------------------------------------------------------- fallos
def cargar_fallos():
    """{id_pregunta: {"origen": ruta_csv, "veces": n, "ultima": fecha}}"""
    uid = usuario_id()
    if not uid:
        return {}
    if "cache_fallos" not in st.session_state:
        datos, _ = almacen.leer_json(_ruta_fallos(uid), {})
        st.session_state["cache_fallos"] = datos or {}
    return st.session_state["cache_fallos"]


def registrar_respuestas(resultados):
    """resultados: lista de (id_pregunta, origen, acertada: bool|None).

    Una pregunta fallada entra en «mis fallos»; si luego se acierta, sale.
    Las preguntas en blanco no cambian nada.
    """
    uid = usuario_id()
    if not uid or not resultados:
        return
    hoy = datetime.now(ZONA).strftime("%d/%m/%Y")

    def mutar(fallos):
        for pid, origen, acertada in resultados:
            if acertada is True:
                fallos.pop(pid, None)
            elif acertada is False:
                previo = fallos.get(pid, {})
                fallos[pid] = {"origen": origen, "veces": previo.get("veces", 0) + 1, "ultima": hoy}
        return fallos

    almacen.actualizar_json(_ruta_fallos(uid), mutar, "Actualizar fallos", {})
    st.session_state.pop("cache_fallos", None)


# ---------------------------------------------------------------- panel
def _nombre_tema(cod):
    tipo, num = tema_desde_codigo(cod)
    return f"{cod} · {titulo_corto(tipo, num, 60)}" if tipo else cod


def renderizar_panel_progreso():
    cabecera("Mi progreso", "Tu cuenta")
    if not usuario_id():
        st.info("Accede con tu usuario desde la barra lateral para guardar y ver tus notas. La clave es gratuita.")
        return

    historial = cargar_historial()
    fallos = cargar_fallos()

    if not historial:
        st.info("Aún no tienes notas. Haz cualquier test y tu resultado aparecerá aquí.")
    else:
        df = pd.DataFrame(historial)
        aprobados = int((df["nota"] >= 10).sum())
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Nota media", f"{df['nota'].mean():.2f} / 20")
        c2.metric("Tests hechos", len(df))
        c3.metric("Aprobados (≥ 10)", f"{aprobados} / {len(df)}")
        c4.metric("Preguntas a repasar", len(fallos))

        st.subheader("Evolución")
        df_g = df.copy()
        df_g["Intento"] = range(1, len(df_g) + 1)
        base = alt.Chart(df_g).encode(
            x=alt.X("Intento:Q", axis=alt.Axis(tickMinStep=1, format="d")),
            y=alt.Y("nota:Q", title="Nota", scale=alt.Scale(domain=[0, 20])),
            tooltip=["fecha", "tema", alt.Tooltip("nota:Q", format=".2f")],
        )
        linea = base.mark_line(color="#0b2e59", point=True)
        aprobado = alt.Chart().mark_rule(color="#dc2626", strokeDash=[4, 4]).encode(y=alt.datum(10))
        st.altair_chart(linea + aprobado, use_container_width=True)
        st.caption("La línea discontinua marca el aprobado (10 sobre 20).")

        st.subheader("Estado por tema")
        resumen = (
            df.groupby("tema", as_index=False)
            .agg(Intentos=("nota", "count"), Media=("nota", "mean"), Mejor=("nota", "max"), Última=("fecha", "last"))
            .sort_values("Media")
        )
        resumen["Estado"] = resumen["Mejor"].apply(
            lambda n: "Dominado" if n >= 15 else ("Aprobado" if n >= 10 else "A reforzar")
        )
        resumen["Tema"] = resumen["tema"].apply(_nombre_tema)
        st.dataframe(
            resumen[["Tema", "Estado", "Intentos", "Media", "Mejor", "Última"]],
            hide_index=True,
            use_container_width=True,
            column_config={
                "Media": st.column_config.ProgressColumn("Media", min_value=0, max_value=20, format="%.2f"),
                "Mejor": st.column_config.NumberColumn("Mejor", format="%.2f"),
            },
        )

        with st.expander("Historial completo"):
            tabla = df[["fecha", "bloque", "tema", "aciertos", "fallos", "blancos", "nota"]].iloc[::-1]
            st.dataframe(tabla, hide_index=True, use_container_width=True)
            col_dl, col_del = st.columns(2)
            col_dl.download_button(
                "Descargar CSV", tabla.to_csv(index=False).encode("utf-8"),
                file_name="mis_notas_marina_civil.csv", mime="text/csv",
            )
            with col_del:
                opciones = {f"{r['fecha']} · {r['tema']} ({r['nota']}/20)": r["id"] for r in reversed(historial)}
                sel = st.selectbox("Borrar un intento", list(opciones), index=None, placeholder="Elige un intento…")
                if sel and st.button("Borrar intento"):
                    if eliminar_registro(opciones[sel]):
                        st.rerun()

    renderizar_admin_usuarios()
