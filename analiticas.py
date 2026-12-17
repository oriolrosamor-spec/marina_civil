"""Analíticas de uso para el administrador.

Lee del almacén de datos (repositorio privado ``DATA_REPO``) las cuentas, las
notas de los tests, los fallos pendientes y el plan del preparador de cada
opositor. Solo se muestra a la cuenta de administración: nunca se publica nada.
"""

from datetime import datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st

import almacen
from comun import ZONA, cabecera, tema_desde_codigo, titulo_corto
from usuarios import cargar_usuarios, es_admin, solicitudes_pendientes

AZUL = "#0b2e59"


def _fecha(texto, formato):
    try:
        return datetime.strptime(texto, formato)
    except (TypeError, ValueError):
        return None


@st.cache_data(ttl=300, show_spinner="Leyendo la actividad de los opositores…")
def _datos(uids):
    """{uid: (notas, n_fallos, plan)} leyendo los ficheros de cada usuario."""
    datos = {}
    for uid in uids:
        notas, _ = almacen.leer_json(f"datos/notas_{uid}.json", [])
        fallos, _ = almacen.leer_json(f"datos/fallos_{uid}.json", [])
        plan, _ = almacen.leer_json(f"datos/plan_{uid}.json", {})
        datos[uid] = (notas or [], len(fallos or []), plan or {})
    return datos


def _etiqueta_tema(cod):
    tipo, num = tema_desde_codigo(cod)
    return f"{cod} · {titulo_corto(tipo, num)}" if tipo else cod


def _barras(df, x, y, titulo_x, titulo_y, orden="-x", alto=None):
    return (alt.Chart(df).mark_bar(color=AZUL, cornerRadiusEnd=4)
            .encode(x=alt.X(f"{x}:Q", title=titulo_x), y=alt.Y(f"{y}:N", sort=orden, title=titulo_y),
                    tooltip=[alt.Tooltip(f"{y}:N", title=titulo_y), alt.Tooltip(f"{x}:Q", title=titulo_x)])
            .properties(height=alto or max(120, 24 * len(df))))


def pagina_analiticas():
    cabecera("Analíticas de usuarios", "Administración")
    if not es_admin():
        st.info("Esta sección es solo para la cuenta de administración.")
        return
    if almacen.configuracion()[0] == "local":
        st.warning("Sin `GITHUB_TOKEN`: se muestran solo los datos locales de prueba.")

    usuarios = cargar_usuarios()
    if st.button("Actualizar datos", icon=":material/refresh:"):
        _datos.clear()
    datos = _datos(tuple(sorted(usuarios)))
    ahora = datetime.now(ZONA).replace(tzinfo=None)

    filas, tests = [], []
    for uid, info in usuarios.items():
        notas, n_fallos, plan = datos.get(uid, ([], 0, {}))
        for r in notas:
            f = _fecha(r.get("fecha"), "%d/%m/%Y %H:%M")
            if f:
                tests.append({"usuario": uid, "fecha": f, "tema": r.get("tema", ""), "nota": r.get("nota")})
        fechas_test = [t["fecha"] for t in tests if t["usuario"] == uid]
        acceso = _fecha(info.get("ultimo_acceso"), "%d/%m/%Y %H:%M")
        actividad = max([d for d in fechas_test + [acceso] if d], default=None)
        notas_val = [r["nota"] for r in notas if isinstance(r.get("nota"), (int, float))]
        filas.append({
            "Opositor": info.get("nombre", uid),
            "Usuario": uid,
            "Alta": _fecha(info.get("alta"), "%d/%m/%Y"),
            "Último acceso": acceso,
            "Accesos": info.get("accesos", 0),
            "Última actividad": actividad,
            "Tests": len(notas),
            "Nota media": round(sum(notas_val) / len(notas_val), 2) if notas_val else None,
            "Temas practicados": len({r.get("tema") for r in notas}),
            "Temas estudiados": len(plan.get("estudiados", {})),
            "Fallos pendientes": n_fallos,
            "Examen": plan.get("fecha_examen", ""),
        })
    df = pd.DataFrame(filas)
    for col in ("Alta", "Último acceso", "Última actividad"):
        if col in df:
            df[col] = pd.to_datetime(df[col])
    dt = pd.DataFrame(tests)

    def activos(dias):
        limite = ahora - timedelta(days=dias)
        return int(sum(1 for f in filas if f["Última actividad"] and f["Última actividad"] >= limite))

    c = st.columns(6)
    c[0].metric("Registrados", len(usuarios))
    c[1].metric("Activos 7 días", activos(7))
    c[2].metric("Activos 30 días", activos(30))
    c[3].metric("Tests hechos", len(dt))
    c[4].metric("Nota media", f"{dt['nota'].mean():.2f}" if len(dt) else "–")
    c[5].metric("Solicitudes pendientes", len(solicitudes_pendientes()))
    st.caption("«Activo» = ha entrado o ha hecho algún test en ese periodo. El último acceso se registra desde esta versión.")

    if df.empty:
        st.info("Todavía no hay opositores registrados.")
        return

    t_users, t_act, t_temas = st.tabs([":material/group: Opositores", ":material/trending_up: Actividad", ":material/menu_book: Temas"])

    with t_users:
        st.dataframe(
            df.sort_values("Última actividad", ascending=False, na_position="last"),
            hide_index=True, use_container_width=True,
            column_config={
                "Alta": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "Último acceso": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm"),
                "Última actividad": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm"),
                "Nota media": st.column_config.NumberColumn(format="%.2f"),
            })
        uid = st.selectbox("Ver la evolución de un opositor", df["Usuario"],
                           format_func=lambda u: f"{usuarios[u].get('nombre', u)} ({u})")
        propio = dt[dt["usuario"] == uid] if len(dt) else dt
        if len(propio):
            st.altair_chart(
                alt.Chart(propio).mark_line(color=AZUL, strokeWidth=2, point=alt.OverlayMarkDef(color=AZUL, size=60))
                .encode(x=alt.X("fecha:T", title=None), y=alt.Y("nota:Q", title="Nota"),
                        tooltip=[alt.Tooltip("fecha:T", title="Fecha", format="%d/%m/%Y %H:%M"),
                                 alt.Tooltip("tema:N", title="Tema"), alt.Tooltip("nota:Q", title="Nota")])
                .properties(height=260), use_container_width=True)
        else:
            st.caption("Este opositor todavía no ha hecho ningún test.")

    with t_act:
        altas = df.dropna(subset=["Alta"]).assign(Mes=lambda d: d["Alta"].dt.strftime("%Y-%m"))
        if len(altas):
            st.markdown("**Altas por mes**")
            st.altair_chart(
                alt.Chart(altas.groupby("Mes").size().reset_index(name="Altas"))
                .mark_bar(color=AZUL, cornerRadiusEnd=4)
                .encode(x=alt.X("Mes:N", title=None), y=alt.Y("Altas:Q", title="Altas"),
                        tooltip=["Mes", "Altas"]).properties(height=220), use_container_width=True)
        if len(dt):
            st.markdown("**Tests realizados por semana**")
            semanal = (dt.assign(Semana=dt["fecha"].dt.to_period("W").dt.start_time)
                       .groupby("Semana").agg(Tests=("nota", "size"), Opositores=("usuario", "nunique")).reset_index())
            st.altair_chart(
                alt.Chart(semanal).mark_bar(color=AZUL, cornerRadiusEnd=4)
                .encode(x=alt.X("Semana:T", title=None, timeUnit="yearmonthdate"), y=alt.Y("Tests:Q", title="Tests"),
                        tooltip=[alt.Tooltip("Semana:T", title="Semana del", format="%d/%m/%Y"), "Tests", "Opositores"])
                .properties(height=220), use_container_width=True)
        else:
            st.caption("Sin tests registrados todavía.")

    with t_temas:
        if not len(dt):
            st.caption("Sin tests registrados todavía.")
            return
        por_tema = (dt.groupby("tema").agg(Tests=("nota", "size"), Media=("nota", "mean"),
                                           Opositores=("usuario", "nunique")).reset_index())
        por_tema["Tema"] = por_tema["tema"].map(_etiqueta_tema)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Temas más practicados**")
            st.altair_chart(_barras(por_tema.nlargest(15, "Tests"), "Tests", "Tema", "Tests", None),
                            use_container_width=True)
        with c2:
            st.markdown("**Temas con peor nota media** (mín. 3 tests)")
            dificiles = por_tema[por_tema["Tests"] >= 3].nsmallest(15, "Media").round({"Media": 2})
            if len(dificiles):
                st.altair_chart(_barras(dificiles, "Media", "Tema", "Nota media", None, orden="x"),
                                use_container_width=True)
            else:
                st.caption("Hace falta más actividad para comparar temas.")
