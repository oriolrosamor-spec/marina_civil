"""«Mis documentos»: cada opositor guarda aquí su papeleo del proceso (justificante de la tasa, solicitud de IPS,
título de inglés para la exención...).

Los ficheros van al repositorio PRIVADO de datos (``almacen``), en ``documentos/<usuario>/``, y solo los ve su dueño.
Si la app no tiene configurado el repositorio privado, no se deja subir nada.
"""
import re
import uuid
from datetime import datetime

import streamlit as st

import almacen
from comun import ZONA, cabecera
from progreso import usuario_id

MAX_MB = 5
EXTENSIONES = ["pdf", "jpg", "jpeg", "png"]
CATEGORIAS = {
    "tasa": ("Justificante de pago de la tasa (modelo 790)", ":material/receipt_long:"),
    "solicitud": ("Solicitud registrada en IPS", ":material/how_to_reg:"),
    "ingles": ("Título o certificado de inglés (exención)", ":material/translate:"),
    "titulo": ("Título académico", ":material/school:"),
    "exencion": ("Exención o bonificación de la tasa", ":material/money_off:"),
    "notificacion": ("Notificaciones y resoluciones", ":material/mark_email_read:"),
    "otro": ("Otro documento", ":material/description:"),
}
MIME = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


def _carpeta(uid):
    return f"documentos/{uid}"


def _indice(uid):
    if f"docs_{uid}" not in st.session_state:
        datos, _ = almacen.leer_json(f"{_carpeta(uid)}/indice.json", [])
        st.session_state[f"docs_{uid}"] = datos or []
    return st.session_state[f"docs_{uid}"]


def _guardar_indice(uid, mutar):
    ok = almacen.actualizar_json(f"{_carpeta(uid)}/indice.json", mutar, "Mis documentos", [])
    st.session_state.pop(f"docs_{uid}", None)
    return ok


def con_justificante(uid):
    """True si el opositor ha guardado el justificante de la tasa o la solicitud registrada."""
    return any(d.get("cat") in ("tasa", "solicitud") for d in _indice(uid))


def _estado(uid):
    if f"docest_{uid}" not in st.session_state:
        datos, _ = almacen.leer_json(f"{_carpeta(uid)}/estado.json", {})
        st.session_state[f"docest_{uid}"] = datos or {}
    return st.session_state[f"docest_{uid}"]


def marcado_a_mano(uid):
    return bool(_estado(uid).get("apuntado"))


def marcar_apuntado(uid, si=True):
    fecha = datetime.now(ZONA).strftime("%Y-%m-%d")
    ok = almacen.actualizar_json(f"{_carpeta(uid)}/estado.json", lambda d: {**(d or {}), "apuntado": fecha if si else None},
                                 "Mis documentos: apuntado", {})
    st.session_state.pop(f"docest_{uid}", None)
    return ok


def apuntado(uid):
    """Apuntado: por el justificante subido o porque lo ha marcado a mano."""
    return bool(uid) and (con_justificante(uid) or marcado_a_mano(uid))


def _limpio(nombre):
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", nombre).strip("._") or "documento"
    return base[-80:]


def _subir(uid):
    with st.form("form_doc", clear_on_submit=True):
        c1, c2 = st.columns([2, 3])
        cat = c1.selectbox("Qué es", list(CATEGORIAS), format_func=lambda k: CATEGORIAS[k][0])
        nota = c2.text_input("Nota (opcional)", placeholder="p. ej. pagado el 20/12, NRC …", max_chars=120)
        fichero = st.file_uploader(f"Documento (PDF, JPG o PNG, hasta {MAX_MB} MB)", type=EXTENSIONES)
        enviar = st.form_submit_button("Guardar el documento", type="primary", icon=":material/upload:")
    if not enviar:
        return
    if not fichero:
        st.warning("Elige primero el fichero.")
        return
    datos = fichero.getvalue()
    if len(datos) > MAX_MB * 1024 * 1024:
        st.error(f"El fichero pasa de {MAX_MB} MB. Si es un escaneo, guárdalo con menos resolución.")
        return
    ext = fichero.name.rsplit(".", 1)[-1].lower()
    if ext not in EXTENSIONES:
        st.error("Solo PDF, JPG o PNG.")
        return
    ident = uuid.uuid4().hex[:10]
    ruta = f"{_carpeta(uid)}/{ident}_{_limpio(fichero.name)}"
    with st.spinner("Guardando…"):
        ok = almacen.subir_fichero(ruta, datos, "Mis documentos: nuevo")
        if ok:
            entrada = {"id": ident, "ruta": ruta, "nombre": fichero.name, "ext": ext, "bytes": len(datos), "cat": cat,
                       "nota": nota.strip(), "fecha": datetime.now(ZONA).strftime("%Y-%m-%d %H:%M")}
            ok = _guardar_indice(uid, lambda lista: (lista or []) + [entrada])
    if ok:
        st.toast("Documento guardado.", icon="✅")
        st.rerun()
    else:
        st.error("No se ha podido guardar. Inténtalo de nuevo en un momento.")


def _lista(uid):
    docs = _indice(uid)
    if not docs:
        st.info("Aún no has guardado ningún documento.")
        return
    for cat, (nombre_cat, icono) in CATEGORIAS.items():
        grupo = [d for d in docs if d.get("cat") == cat]
        if not grupo:
            continue
        st.markdown(f"**{nombre_cat}**")
        for d in sorted(grupo, key=lambda x: x["fecha"], reverse=True):
            with st.container(border=True):
                c1, c2, c3 = st.columns([6, 2, 1.3], vertical_alignment="center")
                c1.markdown(f"{d['nombre']}  \n<small>subido el {d['fecha'][8:10]}/{d['fecha'][5:7]}/{d['fecha'][:4]}"
                            f" · {d['bytes'] / 1024:.0f} KB{' · ' + d['nota'] if d.get('nota') else ''}</small>",
                            unsafe_allow_html=True)
                c2.download_button("Descargar", data=lambda r=d["ruta"]: almacen.leer_fichero(r) or b"",
                                   file_name=d["nombre"], mime=MIME.get(d["ext"], "application/octet-stream"),
                                   key=f"dl_doc_{d['id']}", icon=":material/download:", width="stretch")
                if c3.button("Borrar", key=f"del_doc_{d['id']}", width="stretch"):
                    st.session_state["doc_borrar"] = d["id"]
                if st.session_state.get("doc_borrar") == d["id"]:
                    st.warning(f"¿Seguro que quieres borrar «{d['nombre']}»? No se puede deshacer.")
                    b1, b2, _ = st.columns([1, 1, 3])
                    if b1.button("Sí, borrar", key=f"si_del_{d['id']}", type="primary"):
                        almacen.borrar_fichero(d["ruta"], "Mis documentos: borrado")
                        _guardar_indice(uid, lambda lista, i=d["id"]: [x for x in (lista or []) if x.get("id") != i])
                        st.session_state.pop("doc_borrar", None)
                        st.rerun()
                    if b2.button("Cancelar", key=f"no_del_{d['id']}"):
                        st.session_state.pop("doc_borrar", None)
                        st.rerun()


def pagina_documentos():
    cabecera("Mis documentos", "Tu cuenta")
    uid = usuario_id()
    if not uid:
        st.info("Accede con tu usuario (menú lateral) para guardar aquí tu documentación del proceso.",
                icon=":material/lock:")
        return
    if not almacen.admite_ficheros():
        st.warning("La subida de documentos no está disponible ahora mismo.")
        return
    st.markdown("Tu papeleo del proceso selectivo, a mano y en un solo sitio: el **justificante de la tasa**, la "
                "**solicitud registrada en IPS**, tu **título de inglés** para pedir la exención del 2.º ejercicio, "
                "notificaciones… Solo los ves tú.")
    st.caption("Esto es tu archivo personal: **no presenta nada** ante la Administración. La solicitud y sus anexos "
               "se presentan siempre en IPS (ips.redsara.es). No subas documentos que no necesites, como el DNI.")
    _subir(uid)
    st.divider()
    _lista(uid)
