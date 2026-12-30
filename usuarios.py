"""Cuentas de opositores, solicitudes de alta y panel de administración.

La cuenta de administrador NO está en el código: se define en los secretos
de Streamlit (``ADMIN_USUARIO`` y ``ADMIN_CLAVE``). Las claves de los
opositores se guardan con PBKDF2-SHA256 y sal aleatoria.
"""

import hashlib
import hmac
import secrets
import string
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

import almacen
import borrado

RUTA_USUARIOS = "datos/usuarios.json"
RUTA_SOLICITUDES = "datos/solicitudes_alta.json"
ITERACIONES = 200_000


# ---------------------------------------------------------------- claves
def hash_clave(clave: str) -> str:
    sal = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", clave.strip().encode("utf-8"), bytes.fromhex(sal), ITERACIONES)
    return f"pbkdf2${ITERACIONES}${sal}${dk.hex()}"


def verificar_clave(clave: str, guardado: str) -> bool:
    clave = clave.strip()
    if guardado.startswith("pbkdf2$"):
        _, iters, sal, esperado = guardado.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(sal), int(iters))
        return hmac.compare_digest(dk.hex(), esperado)
    # Formato antiguo: SHA-256 sin sal. Se acepta y se migra al iniciar sesión.
    return hmac.compare_digest(hashlib.sha256(clave.encode("utf-8")).hexdigest(), guardado)


def generar_clave(longitud=10) -> str:
    alfabeto = string.ascii_lowercase.replace("l", "") + "23456789"
    return "".join(secrets.choice(alfabeto) for _ in range(longitud))


# ---------------------------------------------------------------- admin
def _admin_configurado():
    usuario = str(almacen._secreto("ADMIN_USUARIO", "")).strip().lower()
    clave = str(almacen._secreto("ADMIN_CLAVE", ""))
    return usuario, clave


def es_admin():
    u = st.session_state.get("usuario_activo")
    return bool(u and u.get("rol") == "admin")


# ---------------------------------------------------------------- datos
def cargar_usuarios():
    usuarios, _ = almacen.leer_json(RUTA_USUARIOS, {})
    return usuarios or {}


@st.cache_data(ttl=60, show_spinner=False)
def _solicitudes_cache():
    sols, _ = almacen.leer_json(RUTA_SOLICITUDES, [])
    return sols or []


def solicitudes_pendientes():
    return [s for s in _solicitudes_cache() if s.get("estado") == "pendiente"]


def autenticar_usuario(identificador: str, clave: str):
    ident = identificador.strip().lower()
    if not ident or not clave.strip():
        return None

    admin_usuario, admin_clave = _admin_configurado()
    if admin_usuario and admin_clave and ident == admin_usuario:
        if hmac.compare_digest(clave.strip(), admin_clave.strip()):
            return {"usuario": admin_usuario, "nombre": "Administración", "email": "", "rol": "admin"}
        return None

    for user_id, info in cargar_usuarios().items():
        if ident not in (user_id.lower(), info.get("email", "").lower()):
            continue
        if not verificar_clave(clave, info.get("hash", "")):
            return None
        if not info.get("hash", "").startswith("pbkdf2$"):
            def migrar(us, uid=user_id):
                if uid in us:
                    us[uid]["hash"] = hash_clave(clave)
                return us
            almacen.actualizar_json(RUTA_USUARIOS, migrar, f"Migrar clave de {user_id}", {})
        _registrar_acceso(user_id)
        # El rol de administrador solo se concede desde los secretos.
        return {"usuario": user_id, "nombre": info.get("nombre", user_id), "email": info.get("email", ""), "rol": "opositor"}
    return None


def _registrar_acceso(user_id):
    """Guarda fecha del último acceso y número de accesos (para las analíticas del administrador)."""
    ahora = datetime.now(ZoneInfo("Europe/Madrid")).strftime("%d/%m/%Y %H:%M")

    def marcar(us, uid=user_id):
        if uid in us:
            us[uid]["ultimo_acceso"] = ahora
            us[uid]["accesos"] = int(us[uid].get("accesos", 0)) + 1
        return us
    almacen.actualizar_json(RUTA_USUARIOS, marcar, "Acceso de usuario", {})


# ---------------------------------------------------------------- UI barra lateral
def renderizar_acceso_lateral():
    user = st.session_state.get("usuario_activo")
    if user:
        st.markdown(f"**{user['nombre']}**  \n<small>Tus notas se guardan automáticamente</small>", unsafe_allow_html=True)
        if es_admin():
            n = len(solicitudes_pendientes())
            if n:
                st.warning(f"{n} solicitud(es) de alta pendiente(s). Ve a **Mi progreso**.")
        if st.button("Cerrar sesión", width="stretch"):
            st.session_state.pop("usuario_activo", None)
            st.rerun()
        return

    with st.popover("Acceder / pedir clave", width="stretch"):
        tab_in, tab_alta = st.tabs(["Entrar", "Pedir clave gratuita"])
        with tab_in:
            with st.form("form_login"):
                u_in = st.text_input("Usuario o email")
                p_in = st.text_input("Clave", type="password")
                if st.form_submit_button("Entrar", type="primary", width="stretch"):
                    datos_u = autenticar_usuario(u_in, p_in)
                    if datos_u:
                        st.session_state["usuario_activo"] = datos_u
                        st.rerun()
                    else:
                        st.error("Usuario o clave incorrectos.")
        with tab_alta:
            st.caption("Te doy de alta gratis y te envío la clave por correo.")
            with st.form("form_alta", clear_on_submit=True):
                s_nombre = st.text_input("Nombre y apellidos")
                s_email = st.text_input("Correo electrónico")
                s_nota = st.text_input("Turno / comentario (opcional)")
                acepto = st.checkbox("Acepto que se guarden estos datos solo para gestionar mi acceso.")
                if st.form_submit_button("Enviar solicitud", width="stretch"):
                    if not s_nombre.strip() or "@" not in s_email:
                        st.warning("Indica tu nombre y un correo válido.")
                    elif not acepto:
                        st.warning("Necesito tu consentimiento para guardar los datos.")
                    else:
                        nueva = {
                            "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
                            "nombre": s_nombre.strip(),
                            "email": s_email.strip(),
                            "comentario": s_nota.strip(),
                            "estado": "pendiente",
                        }
                        ok = almacen.actualizar_json(
                            RUTA_SOLICITUDES, lambda sols: sols + [nueva], "Nueva solicitud de alta", []
                        )
                        _solicitudes_cache.clear()
                        if ok:
                            st.success("¡Solicitud enviada! Recibirás tu clave por correo.")
                        else:
                            st.error("No se pudo enviar la solicitud. Inténtalo más tarde.")


# ---------------------------------------------------------------- panel admin
def renderizar_admin_usuarios():
    if not es_admin():
        return

    st.divider()
    st.subheader("Administración de usuarios")

    modo, repo, _ = almacen.configuracion()
    if modo == "heredado":
        st.error(
            f"Los datos de usuarios se están guardando en `{repo}`. Si ese repositorio es público, "
            "cualquiera puede ver nombres, emails y notas. Crea un repositorio **privado** y "
            "configura el secreto `DATA_REPO` (ver README)."
        )
    elif modo == "local":
        st.warning("Sin `GITHUB_TOKEN`: los datos se guardan en local y se perderán al reiniciar la app.")

    usuarios = cargar_usuarios()
    pendientes = solicitudes_pendientes()

    if pendientes:
        st.markdown(f"**Solicitudes pendientes ({len(pendientes)})**")
        for i, s in enumerate(pendientes):
            c1, c2, c3 = st.columns([4, 1, 1])
            c1.markdown(f"**{s['nombre']}** · `{s['email']}` · {s['fecha']}  \n<small>{s.get('comentario', '')}</small>", unsafe_allow_html=True)
            if c2.button("Dar de alta", key=f"alta_{i}", width="stretch"):
                st.session_state["admin_prefill"] = s
                st.rerun()
            if c3.button("Descartar", key=f"desc_{i}", width="stretch"):
                _marcar_solicitud(s["email"], s["fecha"], "descartada")
                st.rerun()

    prefill = st.session_state.get("admin_prefill", {})
    c_alta, c_lista = st.columns(2)
    with c_alta:
        st.markdown("**Nuevo opositor**")
        with st.form("form_admin_crear"):
            sugerido = prefill.get("email", "").split("@")[0].replace(".", "_").lower()
            nuevo_id = st.text_input("Usuario (sin espacios)", value=sugerido).strip().lower()
            nuevo_nombre = st.text_input("Nombre completo", value=prefill.get("nombre", "")).strip()
            nuevo_email = st.text_input("Email", value=prefill.get("email", "")).strip()
            if "admin_clave_sugerida" not in st.session_state:
                st.session_state["admin_clave_sugerida"] = generar_clave()
            nueva_clave = st.text_input("Clave", value=st.session_state["admin_clave_sugerida"]).strip()
            if st.form_submit_button("Crear cuenta", type="primary"):
                if not nuevo_id or " " in nuevo_id or len(nueva_clave) < 8:
                    st.error("Usuario sin espacios y clave de al menos 8 caracteres.")
                elif nuevo_id in usuarios or nuevo_id == _admin_configurado()[0]:
                    st.error("Ese usuario ya existe.")
                else:
                    registro = {
                        "nombre": nuevo_nombre or nuevo_id,
                        "email": nuevo_email,
                        "hash": hash_clave(nueva_clave),
                        "rol": "opositor",
                        "alta": datetime.now().strftime("%d/%m/%Y"),
                    }

                    def anadir(us):
                        us[nuevo_id] = registro
                        return us

                    if almacen.actualizar_json(RUTA_USUARIOS, anadir, "Alta de usuario", {}):
                        if nuevo_email:
                            _marcar_solicitud(nuevo_email, None, "alta_ok")
                        st.session_state.pop("admin_prefill", None)
                        st.session_state.pop("admin_clave_sugerida", None)
                        st.success(f"Cuenta creada: usuario `{nuevo_id}` · clave `{nueva_clave}`")
                        if nuevo_email:
                            import urllib.parse
                            asunto = urllib.parse.quote("Tu acceso a la plataforma Marina Civil 2027")
                            cuerpo = urllib.parse.quote(
                                f"Hola {nuevo_nombre or nuevo_id},\n\nYa tienes acceso:\n\n"
                                f"- Usuario: {nuevo_id}\n- Clave: {nueva_clave}\n\n"
                                "Entra desde el botón «Acceder» de la barra lateral.\n\n¡Mucho ánimo!"
                            )
                            st.markdown(f"[Enviar credenciales por email](mailto:{nuevo_email}?subject={asunto}&body={cuerpo})")
                    else:
                        st.error("No se pudo guardar la cuenta.")

    with c_lista:
        st.markdown(f"**Usuarios ({len(usuarios)})**")
        for uid, info in usuarios.items():
            c1, c4, c5 = st.columns([3, 1.3, 1.3], vertical_alignment="center")
            c1.markdown(f"**{info.get('nombre', uid)}** · `{uid}`  \n<small>{info.get('email', '')} · alta {info.get('alta', '')}</small>", unsafe_allow_html=True)
            borrado.botones(uid, c4, c5)
            if st.session_state.get("borrar_pend", (None, None))[1] == uid:
                borrado.confirmacion(usuarios, _rutas_estadisticas, _quitar_cuenta)


def _rutas_estadisticas(uid):
    """Lo que se vacía al borrar las estadísticas: notas, fallos y lo marcado como estudiado (el plan se queda)."""
    plan, _ = almacen.leer_json(f"datos/plan_{uid}.json", {})
    plan = {**(plan or {}), "estudiados": {}, "lecturas": []} if plan else {}
    return [(f"datos/notas_{uid}.json", []), (f"datos/fallos_{uid}.json", {}), (f"datos/plan_{uid}.json", plan)]


def _quitar_cuenta(uid):
    def quitar(us):
        us.pop(uid, None)
        return us
    ok = almacen.actualizar_json(RUTA_USUARIOS, quitar, "Baja de usuario", {})
    if almacen.admite_ficheros():
        for ruta in (f"datos/notas_{uid}.json", f"datos/fallos_{uid}.json", f"datos/plan_{uid}.json"):
            almacen.borrar_fichero(ruta, "Baja de usuario: datos")
    return ok


def _marcar_solicitud(email, fecha, estado):
    def mutar(sols):
        for s in sols:
            if s.get("email", "").lower() == email.lower() and (fecha is None or s.get("fecha") == fecha):
                if s.get("estado") == "pendiente":
                    s["estado"] = estado
        return sols

    almacen.actualizar_json(RUTA_SOLICITUDES, mutar, "Actualizar solicitud", [])
    _solicitudes_cache.clear()
