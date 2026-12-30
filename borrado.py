"""Borrado de alumnos desde el panel de Usuarios, siempre con confirmación.

- «Borrar estadísticas» (aviso amarillo): deja la cuenta, pero vacía sus tests, notas y fallos.
- «Borrar cuenta» (botón rojo con símbolo blanco y borde negro): quita la cuenta y todos sus datos, documentos incluidos.
"""
import streamlit as st

import almacen

CSS = """<style>
[class*="st-key-amar_"] button{background:#fff4c2 !important;color:#5b4500 !important;border:1px solid #d4a017 !important}
[class*="st-key-amar_"] button:hover{background:#ffe98a !important}
[class*="st-key-rojo_"] button,[class*="st-key-sirojo_"] button{background:#c62828 !important;color:#fff !important;
  border:2px solid #111 !important;font-weight:700 !important}
[class*="st-key-rojo_"] button:hover,[class*="st-key-sirojo_"] button:hover{background:#a51f1f !important}
[class*="st-key-rojo_"] button *,[class*="st-key-sirojo_"] button *{color:#fff !important}
.aviso-rojo{background:#fdecec;border:2px solid #c62828;border-radius:10px;padding:.7rem .9rem;color:#7a1414;margin:.3rem 0}
</style>"""


def _vaciar(rutas):
    """rutas: [(ruta, valor_vacío o None para borrar el fichero)]."""
    ok = True
    for ruta, vacio in rutas:
        if vacio is None and almacen.admite_ficheros():
            ok &= almacen.borrar_fichero(ruta, "Administración: borrar datos de alumno")
        else:
            ok &= almacen.actualizar_json(ruta, lambda _d, v=vacio: v if v is not None else {},
                                          "Administración: vaciar datos de alumno", {})
    return ok


def _documentos(uid):
    """Ficheros de «Mis documentos» del alumno (para borrarlos con la cuenta)."""
    indice, _ = almacen.leer_json(f"documentos/{uid}/indice.json", [])
    rutas = [(d["ruta"], None) for d in (indice or []) if d.get("ruta")]
    return rutas + [(f"documentos/{uid}/indice.json", None), (f"documentos/{uid}/estado.json", None)]


def botones(uid, col_stats, col_cuenta):
    """Los dos botones de la fila del alumno."""
    if col_stats.button("Estadísticas", key=f"amar_{uid}", icon=":material/restart_alt:", width="stretch",
                        help="Borrar solo sus estadísticas (tests, notas y fallos)"):
        st.session_state["borrar_pend"] = ("stats", uid)
        st.rerun()
    if col_cuenta.button("Cuenta", key=f"rojo_{uid}", icon=":material/delete_forever:", width="stretch",
                         help="Borrar la cuenta y todos sus datos"):
        st.session_state["borrar_pend"] = ("cuenta", uid)
        st.rerun()


def confirmacion(usuarios, rutas_estadisticas, quitar_cuenta):
    """El aviso de confirmación de la acción pendiente, si la hay.

    rutas_estadisticas(uid) -> [(ruta, vacío)]; quitar_cuenta(uid) -> bool."""
    st.markdown(CSS, unsafe_allow_html=True)
    pend = st.session_state.get("borrar_pend")
    if not pend or pend[1] not in usuarios:
        return
    accion, uid = pend
    nombre = usuarios[uid].get("nombre", uid)
    if accion == "stats":
        st.warning(f"**¿Borrar las estadísticas de {nombre}** (`{uid}`)? Se vacían sus tests, notas, fallos y "
                   "progreso. La cuenta sigue activa y puede seguir entrando. No se puede deshacer.",
                   icon=":material/warning:")
        b1, b2, _ = st.columns([2.2, 1, 1.6])
        if b1.button("Sí, borrar estadísticas", key=f"siamar_{uid}", type="primary"):
            ok = _vaciar(rutas_estadisticas(uid))
            st.session_state.pop("borrar_pend", None)
            (st.toast if ok else st.error)("Estadísticas borradas." if ok else "No se han podido borrar todas.")
            st.rerun()
    else:
        st.markdown(f'<div class="aviso-rojo">⛔ <b>¿Borrar la cuenta de {nombre}</b> (<code>{uid}</code>)? Se quitan '
                    "su acceso, sus estadísticas, su plan y todos sus documentos guardados. <b>No se puede "
                    "deshacer.</b></div>", unsafe_allow_html=True)
        b1, b2, _ = st.columns([2.2, 1, 1.6])
        if b1.button("Sí, borrar la cuenta", key=f"sirojo_{uid}", icon=":material/delete_forever:"):
            ok = _vaciar(rutas_estadisticas(uid) + _documentos(uid)) & quitar_cuenta(uid)
            st.session_state.pop("borrar_pend", None)
            st.session_state.pop("admin_ver_progreso", None)
            (st.toast if ok else st.error)("Cuenta borrada." if ok else "La cuenta se ha quitado, pero algún dato no.")
            st.rerun()
    if b2.button("Cancelar", key=f"cancelar_borrar_{uid}"):
        st.session_state.pop("borrar_pend", None)
        st.rerun()
