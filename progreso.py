from usuarios import renderizar_admin_usuarios
import json
import base64
import requests
import pandas as pd
import streamlit as st
from datetime import datetime, timezone, timedelta

@st.cache_data(ttl=120)
def obtener_ultima_actualizacion():
    try:
        token, repo, headers, _ = _obtener_config_github()
        if not repo:
            repo = "oriolrosamor-spec/marina_civil"
        url_commits = "https://api." + "github.com" + f"/repos/{repo}/commits?per_page=1"
        r = requests.get(url_commits, headers=headers if token else {}, timeout=5)
        if r.status_code == 200 and r.json():
            fecha_iso = r.json()[0]["commit"]["committer"]["date"]
            dt_utc = datetime.strptime(fecha_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            dt_es = dt_utc.astimezone(timezone(timedelta(hours=1)))
            return dt_es.strftime("%d/%m/%Y a las %H:%M")
    except Exception:
        pass
    return datetime.now().strftime("%d/%m/%Y")


from pathlib import Path

def _titulo_tema_web(codigo_etiqueta):
    try:
        t_file = Path(__file__).parent / "data" / "temario.json"
        if not t_file.exists():
            archivos = list((Path(__file__).parent / "data").glob("*.json"))
            t_file = archivos[0] if archivos else None
        if t_file and t_file.exists():
            data = json.loads(t_file.read_text(encoding="utf-8"))
            pref = codigo_etiqueta[0].upper()
            num_str = str(int(codigo_etiqueta[1:4]))
            clave = "comunes" if pref == "C" else "especificas"
            tit = data.get(clave, {}).get(num_str, "")
            if tit:
                return f"{codigo_etiqueta[:4]} - {tit[:75]}..." if len(tit) > 75 else f"{codigo_etiqueta[:4]} - {tit}"
    except Exception:
        pass
    return codigo_etiqueta

def _ruta_notas_usuario():
    u = st.session_state.get("usuario_activo")
    uid = u["usuario"] if u else "invitado"
    return f"datos/notas_{uid}.json"

def _obtener_config_github():
    token = st.secrets.get("GITHUB_TOKEN", "")
    repo = st.secrets.get("GITHUB_REPO", "")
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }
    url = "https://api." + "github.com" + f"/repos/{repo}/contents/{_ruta_notas_usuario()}"
    return token, repo, headers, url

def cargar_historial_notas():
    token, repo, headers, url = _obtener_config_github()
    if not token or not repo:
        return [], None
    resp = requests.get(url, headers=headers)
    if resp.status_code == 200:
        data = resp.json()
        contenido = base64.b64decode(data["content"]).decode("utf-8")
        return json.loads(contenido), data["sha"]
    return [], None

def guardar_resultado_test(key_prefix, aciertos, fallos, blancos, nota_sobre_20):
    if not st.session_state.get("usuario_activo"):
        return False
    token, repo, headers, url = _obtener_config_github()
    if not token or not repo:
        return False

    etiqueta = str(key_prefix).replace("_Test", "").replace(".csv", "")
    bloque = "Comunes" if etiqueta.startswith("C") else ("Específicas" if etiqueta.startswith("E") else "General")

    historial, sha = cargar_historial_notas()
    nuevo_registro = {
        "id": datetime.now().strftime("%Y%m%d%H%M%S"),
        "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "bloque": bloque,
        "tema": etiqueta,
        "aciertos": int(aciertos),
        "fallos": int(fallos),
        "blancos": int(blancos),
        "nota": round(float(nota_sobre_20), 2)
    }
    historial.append(nuevo_registro)

    contenido_b64 = base64.b64encode(
        json.dumps(historial, indent=2, ensure_ascii=False).encode("utf-8")
    ).decode("utf-8")

    payload = {
        "message": f"Nota test {etiqueta}: {nuevo_registro['nota']}/20",
        "content": contenido_b64
    }
    if sha:
        payload["sha"] = sha

    resp = requests.put(url, headers=headers, json=payload)
    return resp.status_code in (200, 201)

def eliminar_registro_nota(id_registro):
    token, repo, headers, url = _obtener_config_github()
    if not token or not repo:
        return False
    historial, sha = cargar_historial_notas()
    nuevo_hist = [h for h in historial if h.get("id") != id_registro]
    contenido_b64 = base64.b64encode(
        json.dumps(nuevo_hist, indent=2, ensure_ascii=False).encode("utf-8")
    ).decode("utf-8")
    payload = {
        "message": f"Eliminado registro de nota {id_registro}",
        "content": contenido_b64,
        "sha": sha
    }
    resp = requests.put(url, headers=headers, json=payload)
    return resp.status_code in (200, 201)

def renderizar_panel_progreso():
    st.subheader("Mi Progreso y Registro de Notas (Escala Oficial sobre 20)")
    if not st.session_state.get("usuario_activo"):
        st.warning("Inicia sesión arriba en **Acceso Opositores** con tu usuario y clave para ver y guardar tu historial personal de notas.")
        return

    historial, _ = cargar_historial_notas()

    if not historial:
        st.info("Aún no hay notas registradas en el repositorio. Completa cualquier test y pulsa 'Corregir ejercicio' para guardar tu primera puntuación automáticamente.")
        return

    df = pd.DataFrame(historial)
    df["tema"] = df["tema"].apply(_titulo_tema_web)

    c1, c2, c3, c4 = st.columns(4)
    nota_media = df["nota"].mean()
    mejor_nota = df["nota"].max()
    total_tests = len(df)
    aprobados = len(df[df["nota"] >= 10.0])
    tasa_aprobados = (aprobados / total_tests) * 100

    c1.metric("Nota Media Global", f"{nota_media:.2f} / 20")
    c2.metric("Tests Realizados", f"{total_tests}")
    c3.metric("Mejor Calificación", f"{mejor_nota:.2f} / 20")
    c4.metric("Aprobados (≥ 10,00)", f"{tasa_aprobados:.0f}% ({aprobados}/{total_tests})")

    st.divider()

    col_izq, col_der = st.columns([3, 2])
    with col_izq:
        st.markdown("**Evolución temporal de calificaciones (sobre 20)**")
        df_graf = df.copy()
        df_graf["Intento"] = range(1, len(df_graf) + 1)
        st.line_chart(df_graf.set_index("Intento")["nota"], height=260)

    with col_der:
        st.markdown("**Ranking de temas a reforzar (menor nota media)**")
        resumen = (
            df.groupby(["bloque", "tema"], as_index=False)
            .agg(Intentos=("nota", "count"), Media=("nota", "mean"), Mejor=("nota", "max"))
            .sort_values(by="Media", ascending=True)
        )
        resumen["Media"] = resumen["Media"].round(2)
        resumen["Mejor"] = resumen["Mejor"].round(2)
        st.dataframe(resumen, use_container_width=True, hide_index=True, height=260)

    st.divider()
    st.markdown("**Historial completo de ejercicios realizados**")
    df_tabla = df[["fecha", "bloque", "tema", "aciertos", "fallos", "blancos", "nota"]].iloc[::-1]
    st.dataframe(df_tabla, use_container_width=True, hide_index=True)

    col_dl, col_del = st.columns([2, 3])
    with col_dl:
        st.download_button(
            "Descargar historial en CSV",
            data=df_tabla.to_csv(index=False).encode("utf-8"),
            file_name="progreso_notas_marina_civil.csv",
            mime="text/csv"
        )
    with col_del:
        with st.expander("Borrar un intento de prueba del historial"):
            opciones_del = {f"{r['fecha']} - {r['tema']} ({r['nota']}/20)": r["id"] for r in reversed(historial)}
            sel_del = st.selectbox("Selecciona el registro a eliminar:", list(opciones_del.keys()))
            if st.button("Eliminar registro seleccionado"):
                if eliminar_registro_nota(opciones_del[sel_del]):
                    st.success("Registro eliminado.")
                    st.rerun()

    renderizar_admin_usuarios()
