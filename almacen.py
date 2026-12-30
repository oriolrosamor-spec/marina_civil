"""Almacenamiento de datos de usuarios (cuentas, solicitudes, notas y fallos).

Los datos personales NO deben vivir en el repositorio público de la app.
Orden de preferencia del destino:

1. Repositorio privado indicado en el secreto ``DATA_REPO`` (recomendado).
2. Repositorio indicado en ``GITHUB_REPO`` (compatibilidad con la versión
   anterior; se muestra un aviso al administrador porque suele ser público).
3. Sin ``GITHUB_TOKEN``: carpeta local ``datos_local/`` (desarrollo; en
   Streamlit Cloud se pierde al reiniciar).
"""

import base64
import json
from pathlib import Path

import requests
import streamlit as st

API_GITHUB = "https://api." + "github.com"
CARPETA_LOCAL = Path(__file__).parent / "datos_local"
TIMEOUT = 15


def _secreto(nombre, defecto=""):
    try:
        return st.secrets.get(nombre, defecto)
    except Exception:
        # Sin fichero secrets.toml, st.secrets lanza una excepción.
        return defecto


def configuracion():
    """Devuelve (modo, repo, token). modo: 'privado', 'heredado' o 'local'."""
    token = _secreto("GITHUB_TOKEN")
    repo_datos = _secreto("DATA_REPO")
    repo_app = _secreto("GITHUB_REPO")
    if token and repo_datos:
        return "privado", repo_datos, token
    if token and repo_app:
        return "heredado", repo_app, token
    return "local", "", ""


def _cabeceras(token):
    return {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}


def leer_json(ruta, defecto=None):
    """Lee un JSON. Devuelve (objeto, sha). Si no existe devuelve (defecto, None)."""
    modo, repo, token = configuracion()
    if modo == "local":
        fichero = CARPETA_LOCAL / ruta
        if fichero.exists():
            return json.loads(fichero.read_text(encoding="utf-8")), None
        return defecto, None
    try:
        r = requests.get(f"{API_GITHUB}/repos/{repo}/contents/{ruta}", headers=_cabeceras(token), timeout=TIMEOUT)
    except requests.RequestException:
        return defecto, None
    if r.status_code == 200:
        data = r.json()
        return json.loads(base64.b64decode(data["content"]).decode("utf-8")), data["sha"]
    return defecto, None


def _escribir(ruta, objeto, mensaje, sha):
    modo, repo, token = configuracion()
    texto = json.dumps(objeto, indent=2, ensure_ascii=False)
    if modo == "local":
        fichero = CARPETA_LOCAL / ruta
        fichero.parent.mkdir(parents=True, exist_ok=True)
        fichero.write_text(texto, encoding="utf-8")
        return 200
    payload = {"message": mensaje, "content": base64.b64encode(texto.encode("utf-8")).decode("utf-8")}
    if sha:
        payload["sha"] = sha
    try:
        r = requests.put(f"{API_GITHUB}/repos/{repo}/contents/{ruta}", headers=_cabeceras(token), json=payload, timeout=TIMEOUT)
    except requests.RequestException:
        return 0
    return r.status_code


def actualizar_json(ruta, mutar, mensaje, defecto):
    """Lee, aplica ``mutar(objeto) -> objeto`` y guarda.

    Si otra sesión ha escrito a la vez (conflicto de sha), vuelve a leer y
    reintenta, de modo que no se pierden notas ni solicitudes.
    """
    for _ in range(3):
        actual, sha = leer_json(ruta, defecto)
        nuevo = mutar(json.loads(json.dumps(actual if actual is not None else defecto)))
        estado = _escribir(ruta, nuevo, mensaje, sha)
        if estado in (200, 201):
            return True
        if estado not in (409, 422):
            return False
    return False


# ---------------------------------------------------------------- ficheros (documentos de cada usuario)
def admite_ficheros():
    """Solo se guardan ficheros personales en el repositorio privado (o en local, para desarrollo).

    Nunca en el modo «heredado», que suele apuntar al repositorio público de la app."""
    return configuracion()[0] in ("privado", "local")


def _meta(ruta):
    _, repo, token = configuracion()
    try:
        r = requests.get(f"{API_GITHUB}/repos/{repo}/contents/{ruta}", headers=_cabeceras(token), timeout=TIMEOUT)
    except requests.RequestException:
        return None
    return r.json() if r.status_code == 200 else None


def subir_fichero(ruta, datos: bytes, mensaje):
    if not admite_ficheros():
        return False
    modo, repo, token = configuracion()
    if modo == "local":
        fichero = CARPETA_LOCAL / ruta
        fichero.parent.mkdir(parents=True, exist_ok=True)
        fichero.write_bytes(datos)
        return True
    payload = {"message": mensaje, "content": base64.b64encode(datos).decode("ascii")}
    previo = _meta(ruta)
    if previo and previo.get("sha"):
        payload["sha"] = previo["sha"]
    try:
        r = requests.put(f"{API_GITHUB}/repos/{repo}/contents/{ruta}", headers=_cabeceras(token), json=payload,
                         timeout=60)
    except requests.RequestException:
        return False
    return r.status_code in (200, 201)


def leer_fichero(ruta):
    """Bytes del fichero o None. En GitHub se pide en crudo, que vale también para ficheros de más de 1 MB."""
    if not admite_ficheros():
        return None
    modo, repo, token = configuracion()
    if modo == "local":
        fichero = CARPETA_LOCAL / ruta
        return fichero.read_bytes() if fichero.exists() else None
    try:
        r = requests.get(f"{API_GITHUB}/repos/{repo}/contents/{ruta}",
                         headers={**_cabeceras(token), "Accept": "application/vnd.github.raw"}, timeout=60)
    except requests.RequestException:
        return None
    return r.content if r.status_code == 200 else None


def borrar_fichero(ruta, mensaje):
    if not admite_ficheros():
        return False
    modo, repo, token = configuracion()
    if modo == "local":
        fichero = CARPETA_LOCAL / ruta
        if fichero.exists():
            fichero.unlink()
        return True
    previo = _meta(ruta)
    if not previo:
        return True
    try:
        r = requests.delete(f"{API_GITHUB}/repos/{repo}/contents/{ruta}", headers=_cabeceras(token),
                            json={"message": mensaje, "sha": previo["sha"]}, timeout=TIMEOUT)
    except requests.RequestException:
        return False
    return r.status_code == 200
