import json
import base64
import hashlib
import urllib.parse
import requests
import streamlit as st
from datetime import datetime

RUTA_USUARIOS = "datos/usuarios.json"
RUTA_SOLICITUDES = "datos/solicitudes_alta.json"
EMAIL_ADMIN = "maui_secrets@proton.me"

def _hash_clave(clave: str) -> str:
    return hashlib.sha256(clave.strip().encode("utf-8")).hexdigest()

def _cfg_gh():
    token = st.secrets.get("GITHUB_TOKEN", "")
    repo = st.secrets.get("GITHUB_REPO", "oriolrosamor-spec/marina_civil")
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }
    base_api = "https://api." + "github.com" + f"/repos/{repo}/contents"
    return token, repo, headers, base_api

def _leer_json_gh(ruta_remota):
    token, _, headers, base_api = _cfg_gh()
    if not token:
        return None, None
    r = requests.get(f"{base_api}/{ruta_remota}", headers=headers)
    if r.status_code == 200:
        data = r.json()
        txt = base64.b64decode(data["content"]).decode("utf-8")
        return json.loads(txt), data["sha"]
    return None, None

def _guardar_json_gh(ruta_remota, contenido_obj, mensaje, sha=None):
    token, _, headers, base_api = _cfg_gh()
    if not token:
        return False
    b64 = base64.b64encode(
        json.dumps(contenido_obj, indent=2, ensure_ascii=False).encode("utf-8")
    ).decode("utf-8")
    payload = {"message": mensaje, "content": b64}
    if sha:
        payload["sha"] = sha
    r = requests.put(f"{base_api}/{ruta_remota}", headers=headers, json=payload)
    return r.status_code in (200, 201)

def asegurar_admin_inicial():
    usuarios, sha = _leer_json_gh(RUTA_USUARIOS)
    if usuarios is None:
        usuarios = {
            "oriol": {
                "nombre": "Oriol (Admin)",
                "email": EMAIL_ADMIN,
                "hash": _hash_clave("opos2027"),
                "rol": "admin",
                "alta": "12/12/2026"
            }
        }
        _guardar_json_gh(RUTA_USUARIOS, usuarios, "Inicializacion cuenta administrador Oriol")
    return usuarios, sha

def autenticar_usuario(identificador: str, clave: str):
    ident = identificador.strip().lower()
    h = _hash_clave(clave)
    if ident in ("oriol", EMAIL_ADMIN.lower()) and h == _hash_clave("opos2027"):
        asegurar_admin_inicial()
        return {"usuario": "oriol", "nombre": "Oriol (Admin)", "email": EMAIL_ADMIN, "rol": "admin"}

    usuarios, _ = asegurar_admin_inicial()
    if not usuarios:
        return None

    for user_id, info in usuarios.items():
        if ident in (user_id.lower(), info.get("email", "").lower()):
            if info.get("hash") == h:
                return {
                    "usuario": user_id,
                    "nombre": info.get("nombre", user_id),
                    "email": info.get("email", ""),
                    "rol": info.get("rol", "opositor")
                }
    return None

def renderizar_barra_sesion():
    user = st.session_state.get("usuario_activo")
    if user:
        c_info, c_btn = st.columns([5, 1])
        c_info.markdown(f"Sesión iniciada como: **{user['nombre']}** (`{user['usuario']}`) — Tus notas se guardan automáticamente.")
        if c_btn.button("Cerrar sesión", use_container_width=True):
            del st.session_state["usuario_activo"]
            st.rerun()
        if user.get("rol") == "admin":
            sols, _ = _leer_json_gh(RUTA_SOLICITUDES)
            pendientes = [s for s in (sols or []) if s.get("estado") == "pendiente"]
            if pendientes:
                nombres = ", ".join(s.get("nombre", "Sin nombre") for s in pendientes)
                st.warning(f"**Aviso Admin:** Tienes **{len(pendientes)}** solicitud(es) pendiente(s) de dar de alta ({nombres}). Ve a **Mi Progreso y Notas** para activarlas.")
        return

    with st.expander("Acceso Opositores (Iniciar sesión para guardar tus notas / Solicitar clave gratuita)", expanded=False):
        col_login, col_req = st.columns(2)

        with col_login:
            st.markdown("**Iniciar sesión**")
            with st.form("form_login_opositores"):
                u_in = st.text_input("Usuario o Email", placeholder="ej. piloto_marina")
                p_in = st.text_input("Clave / PIN", type="password", placeholder="Tu clave de acceso")
                if st.form_submit_button("Entrar", type="primary", use_container_width=True):
                    datos_u = autenticar_usuario(u_in, p_in)
                    if datos_u:
                        st.session_state["usuario_activo"] = datos_u
                        st.toast(f"Bienvenido/a, {datos_u['nombre']}")
                        st.rerun()
                    else:
                        st.error("Usuario o clave incorrectos.")

        with col_req:
            st.markdown("**¿No tienes clave todavía?**")
            st.info("Si quieres tu clave gratuita, pídemela por aquí con tus datos y te doy de alta al momento.")
            with st.form("form_solicitud_alta"):
                s_nombre = st.text_input("Tu nombre y apellidos")
                s_email = st.text_input("Tu correo electrónico")
                s_nota = st.text_input("Turno / Comentario (ej. Turno Libre, Cuerpo Superior...)")
                if st.form_submit_button("Enviar solicitud de clave gratuita", use_container_width=True):
                    if not s_nombre.strip() or not s_email.strip():
                        st.warning("Por favor, indica tu nombre y tu correo electrónico.")
                    else:
                        sols, sha_s = _leer_json_gh(RUTA_SOLICITUDES)
                        if sols is None:
                            sols = []
                        sols.append({
                            "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
                            "nombre": s_nombre.strip(),
                            "email": s_email.strip(),
                            "comentario": s_nota.strip(),
                            "estado": "pendiente"
                        })
                        guardado_ok = _guardar_json_gh(
                            RUTA_SOLICITUDES,
                            sols,
                            f"Solicitud de alta gratuita: {s_nombre.strip()}",
                            sha_s
                        )
                        asunto = urllib.parse.quote(f"Solicitud clave gratuita Marina Civil 2027 - {s_nombre.strip()}")
                        cuerpo = urllib.parse.quote(
                            f"Hola Oriol,\n\nMe gustaría solicitar mi clave gratuita para la plataforma Oposiciones Marina Civil 2027.\n\n"
                            f"- Nombre: {s_nombre.strip()}\n"
                            f"- Email: {s_email.strip()}\n"
                            f"- Comentario: {s_nota.strip()}\n\n¡Muchas gracias!"
                        )
                        mailto_url = f"mailto:{EMAIL_ADMIN}?subject={asunto}&body={cuerpo}"
                        if guardado_ok:
                            st.success("Solicitud enviada correctamente. En cuanto revise tus datos recibirás tu clave de acceso en tu correo.")

def renderizar_admin_usuarios():
    user = st.session_state.get("usuario_activo")
    if not user or user.get("rol") != "admin":
        return

    st.divider()
    st.subheader("Panel de Administración — Altas y Usuarios Registrados")

    usuarios, sha_u = asegurar_admin_inicial()
    if usuarios is None:
        usuarios = {}

    sols, sha_s = _leer_json_gh(RUTA_SOLICITUDES)
    if sols:
        pendientes = [s for s in sols if s.get("estado") == "pendiente"]
        if pendientes:
            st.markdown(f"**Solicitudes pendientes de alta ({len(pendientes)}):**")
            for idx, s in enumerate(pendientes):
                cp1, cp2 = st.columns([4, 1])
                cp1.warning(f"**{s['nombre']}** (`{s['email']}`) — {s['fecha']} | {s.get('comentario', '')}")
                if cp2.button("Descartar", key=f"desc_sol_{idx}_{s['fecha']}", use_container_width=True):
                    for item in sols:
                        if item == s:
                            item["estado"] = "descartada"
                    _guardar_json_gh(RUTA_SOLICITUDES, sols, f"Solicitud descartada: {s['nombre']}", sha_s)
                    st.rerun()

    c_alta, c_lista = st.columns(2)
    with c_alta:
        st.markdown("**Dar de alta a un nuevo opositor**")
        with st.form("form_admin_crear_usuario"):
            nuevo_id = st.text_input("Identificador de usuario (sin espacios, ej. juan_marina)").strip().lower()
            nuevo_nombre = st.text_input("Nombre completo del opositor").strip()
            nuevo_email = st.text_input("Email del opositor").strip()
            nueva_clave = st.text_input("Clave / PIN asignado (ej. mar2027)").strip()
            if st.form_submit_button("Crear cuenta y activar acceso", type="primary"):
                if not nuevo_id or not nueva_clave:
                    st.error("Indica al menos el usuario y la clave.")
                else:
                    usuarios[nuevo_id] = {
                        "nombre": nuevo_nombre or nuevo_id,
                        "email": nuevo_email,
                        "hash": _hash_clave(nueva_clave),
                        "rol": "opositor",
                        "alta": datetime.now().strftime("%d/%m/%Y")
                    }
                    if _guardar_json_gh(RUTA_USUARIOS, usuarios, f"Alta usuario {nuevo_id}", sha_u):
                        if sols and nuevo_email:
                            for item in sols:
                                if item.get("email", "").lower() == nuevo_email.lower():
                                    item["estado"] = "alta_ok"
                            _guardar_json_gh(RUTA_SOLICITUDES, sols, f"Solicitud atendida {nuevo_email}", sha_s)
                        st.success(f"Cuenta creada: Usuario `{nuevo_id}` | Clave `{nueva_clave}`")
                        if nuevo_email:
                            asunto_ok = urllib.parse.quote("Tu clave de acceso - Plataforma Oposiciones Marina Civil 2027")
                            cuerpo_ok = urllib.parse.quote(
                                f"Hola {nuevo_nombre or nuevo_id},\n\nYa tienes activada tu clave gratuita en la plataforma de Oposiciones Marina Civil 2027:\n\n"
                                f"- Usuario: {nuevo_id}\n"
                                f"- Clave: {nueva_clave}\n\n"
                                f"Con estos datos ya puedes iniciar sesión arriba en 'Acceso Opositores' para guardar tus notas y progresos.\n\n¡Mucho ánimo con el estudio!"
                            )
                            st.markdown(f"[Enviar credenciales por email a {nuevo_email}](mailto:{nuevo_email}?subject={asunto_ok}&body={cuerpo_ok})")

    with c_lista:
        st.markdown(f"**Usuarios activos ({len(usuarios)}):**")
        for uid, info in usuarios.items():
            st.write(f"- **{info.get('nombre', uid)}** (`{uid}`) — {info.get('email', '')} [{info.get('rol', 'opositor')}]")
