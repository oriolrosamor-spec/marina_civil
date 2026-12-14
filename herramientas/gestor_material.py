#!/usr/bin/env python3
"""Gestor de material · Marina Civil 2027

Un «Google Drive» para la carpeta materiales/ del repositorio, que se abre en
el navegador de tu Mac. Sube, descarga, renombra y borra PDFs, tests (CSV),
audios y documentos oficiales. Cada cambio se guarda directamente en GitHub y
la web de Streamlit se actualiza sola en 1-2 minutos.

Uso:
    python3 gestor_material.py            # abre el gestor en el navegador
    python3 gestor_material.py --token    # cambiar el token guardado

Solo usa la biblioteca estándar de Python: no hay que instalar nada.
El token se guarda en el Llavero de macOS (o en ~/.config/marina_civil/token
con permisos 600 si no estás en un Mac).
"""

import argparse
import base64
import csv
import getpass
import io
import json
import os
import re
import secrets
import ssl
import subprocess
import sys
import threading
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = os.environ.get("MARINA_REPO", "oriolrosamor-spec/marina_civil")
RAMA = os.environ.get("MARINA_RAMA", "main")  # cambiar solo para pruebas
RAIZ = "materiales/"
API = os.environ.get("MARINA_API", "https://api.github.com")  # cambiar solo para pruebas
SERVICIO_LLAVERO = "marina_civil_gestor_material"
FICHERO_TOKEN = Path.home() / ".config" / "marina_civil" / "token"
MAX_MB = 50

# Carpetas que siempre se muestran, aunque estén vacías (GitHub no guarda carpetas vacías).
CARPETAS_FIJAS = [
    "materiales/convocatoria",
    *[f"materiales/comunes/{c}" for c in ("pdfs", "resumenes", "tests", "audios", "diagramas")],
    *[f"materiales/especificas/{c}" for c in ("pdfs", "resumenes", "tests", "audios", "diagramas")],
    "materiales/ingles/textos",
    "materiales/supuestos_practicos",
    *[f"materiales/seguimiento/{f}" for f in (
        "00_convocatoria", "01_admitidos", "02_primer_ejercicio",
        "03_segundo_ejercicio", "04_tercer_ejercicio", "05_cuarto_y_final")],
]
COLUMNAS_TEST = {"pregunta", "opcion_a", "opcion_b", "opcion_c", "opcion_d", "correcta"}


# ============================================================== token
def _llavero_leer():
    if sys.platform != "darwin":
        return None
    r = subprocess.run(
        ["security", "find-generic-password", "-s", SERVICIO_LLAVERO, "-w"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return None
    return r.stdout.strip() or None


def _llavero_guardar(token):
    if sys.platform != "darwin":
        return False
    r = subprocess.run(
        ["security", "add-generic-password", "-U", "-a", getpass.getuser(),
         "-s", SERVICIO_LLAVERO, "-w", token],
        capture_output=True, text=True,
    )
    return r.returncode == 0


def leer_token():
    token = os.environ.get("MARINA_GH_TOKEN") or _llavero_leer()
    if not token and FICHERO_TOKEN.exists():
        token = FICHERO_TOKEN.read_text().strip()
    return token or None


def pedir_token():
    print("\nNecesito un token de GitHub con permiso de escritura sobre el repositorio")
    print(f"  {REPO}  (fine-grained token → Contents: Read and write).")
    print("Se guardará en tu Llavero. No se mostrará al escribirlo.\n")
    token = getpass.getpass("Pega el token y pulsa Intro: ").strip()
    if not token:
        sys.exit("No se ha introducido ningún token.")
    gh = GitHub(token)
    try:
        info = gh.json("GET", f"/repos/{REPO}")
    except ErrorGitHub as e:
        sys.exit(f"El token no funciona: {e}")
    if not info.get("permissions", {}).get("push"):
        sys.exit("El token funciona pero NO tiene permiso de escritura sobre el repositorio.")
    if _llavero_guardar(token):
        print("✓ Token guardado en el Llavero de macOS.")
    else:
        FICHERO_TOKEN.parent.mkdir(parents=True, exist_ok=True)
        FICHERO_TOKEN.write_text(token)
        FICHERO_TOKEN.chmod(0o600)
        print(f"✓ Token guardado en {FICHERO_TOKEN}")
    return token


# ============================================================== GitHub
class ErrorGitHub(Exception):
    def __init__(self, estado, mensaje):
        super().__init__(f"{estado}: {mensaje}")
        self.estado = estado


def _contexto_ssl():
    ctx = ssl.create_default_context()
    try:
        import certifi  # algunos Python de python.org no traen certificados
        ctx.load_verify_locations(certifi.where())
    except ImportError:
        pass
    return ctx


class GitHub:
    def __init__(self, token):
        self.token = token
        self.ssl = _contexto_ssl()
        self._arbol = None
        self._cerrojo = threading.Lock()

    def peticion(self, metodo, ruta, cuerpo=None, aceptar="application/vnd.github+json"):
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(API + ruta, data=datos, method=metodo)
        req.add_header("Accept", aceptar)
        req.add_header("User-Agent", "gestor-material")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        if datos is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, context=self.ssl, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("message", "")
            except Exception:
                msg = e.reason
            raise ErrorGitHub(e.code, msg) from None
        except urllib.error.URLError as e:
            raise ErrorGitHub(0, f"sin conexión ({e.reason})") from None

    def json(self, metodo, ruta, cuerpo=None):
        return json.loads(self.peticion(metodo, ruta, cuerpo) or b"null")

    # ---- lectura
    def arbol(self, refrescar=False):
        with self._cerrojo:
            if self._arbol is None or refrescar:
                data = self.json("GET", f"/repos/{REPO}/git/trees/{RAMA}?recursive=1")
                self._arbol = {
                    e["path"]: {"size": e.get("size", 0), "sha": e["sha"]}
                    for e in data["tree"]
                    if e["type"] == "blob" and e["path"].startswith(RAIZ)
                }
            return self._arbol

    def temario(self):
        try:
            crudo = self.peticion("GET", f"/repos/{REPO}/contents/data/temario.json?ref={RAMA}",
                                  aceptar="application/vnd.github.raw")
            return json.loads(crudo)
        except Exception:
            return {"comunes": {}, "especificas": {}}

    def descargar(self, ruta):
        return self.peticion("GET", f"/repos/{REPO}/contents/{_q(ruta)}?ref={RAMA}",
                             aceptar="application/vnd.github.raw")

    # ---- escritura
    def subir(self, ruta, contenido, mensaje):
        cuerpo = {"message": mensaje, "content": base64.b64encode(contenido).decode(), "branch": RAMA}
        actual = self.arbol().get(ruta)
        if actual:
            cuerpo["sha"] = actual["sha"]
        self.json("PUT", f"/repos/{REPO}/contents/{_q(ruta)}", cuerpo)
        self.arbol(refrescar=True)

    def borrar(self, ruta, mensaje):
        actual = self.arbol().get(ruta)
        if not actual:
            raise ErrorGitHub(404, "el archivo no existe")
        self.json("DELETE", f"/repos/{REPO}/contents/{_q(ruta)}",
                  {"message": mensaje, "sha": actual["sha"], "branch": RAMA})
        self.arbol(refrescar=True)


def _q(ruta):
    return urllib.parse.quote(ruta)


# ============================================================== validaciones
def limpiar_nombre(nombre):
    """Quita acentos y caracteres raros: 'Resumen tema 38 (v2).pdf' -> 'Resumen_tema_38_v2.pdf'."""
    base, ext = os.path.splitext(nombre)
    base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9.-]+", "_", base).strip("_.") or "archivo"
    ext = re.sub(r"[^A-Za-z0-9.]", "", ext.lower())
    return base + ext


def ruta_valida(ruta):
    """Solo se permite tocar archivos dentro de materiales/."""
    if not ruta.startswith(RAIZ) or ".." in ruta.split("/") or "//" in ruta or ruta.endswith("/"):
        raise ValueError("Solo se puede trabajar dentro de materiales/")
    return ruta


def validar_csv(contenido):
    """Devuelve una lista de problemas (vacía si el test es correcto)."""
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return ["El CSV no está en UTF-8. En Excel: Guardar como → «CSV UTF-8»."]
    primera = texto.splitlines()[0] if texto.strip() else ""
    sep = ";" if primera.count(";") > primera.count(",") else ","
    filas = list(csv.DictReader(io.StringIO(texto), delimiter=sep))
    if not filas:
        return ["El CSV está vacío."]
    columnas = {c.strip().lower() for c in filas[0].keys() if c}
    faltan = COLUMNAS_TEST - columnas
    if faltan:
        return [f"Faltan columnas: {', '.join(sorted(faltan))}"]
    problemas = []
    for n, f in enumerate(filas, start=2):
        f = {k.strip().lower(): (v or "").strip() for k, v in f.items() if k}
        if not f["pregunta"]:
            problemas.append(f"Fila {n}: pregunta vacía")
        if f["correcta"].upper()[:1] not in ("A", "B", "C", "D"):
            problemas.append(f"Fila {n}: «correcta» debe ser A, B, C o D (pone «{f['correcta']}»)")
        if len(problemas) >= 8:
            problemas.append("…")
            break
    return problemas


# ============================================================== servidor web
class Gestor(BaseHTTPRequestHandler):
    gh: GitHub = None
    secreto: str = ""
    temario_cache = None

    def log_message(self, *args):
        pass

    # ---- utilidades
    def _responder(self, estado, cuerpo, tipo="application/json; charset=utf-8", extra=None):
        datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(datos)

    def _autorizado(self):
        # Solo desde este ordenador y con la clave de sesión: ninguna web externa puede usarlo.
        host = self.headers.get("Host", "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):
            return False
        return secrets.compare_digest(self.headers.get("X-Clave", ""), self.secreto)

    def _params(self):
        return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))

    def _cuerpo(self):
        n = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(n) if n else b""

    def _error(self, e):
        if isinstance(e, ValueError):
            return self._responder(400, {"error": str(e)})
        if isinstance(e, ErrorGitHub):
            return self._responder(502, {"error": f"GitHub respondió {e}"})
        return self._responder(500, {"error": str(e)})

    # ---- rutas
    def do_GET(self):
        ruta = urllib.parse.urlparse(self.path).path
        if ruta == f"/{self.secreto}":
            return self._responder(200, PAGINA.replace("__CLAVE__", self.secreto).encode(), "text/html; charset=utf-8")
        if not self._autorizado() and ruta != "/api/descargar":
            return self._responder(403, {"error": "no autorizado"})
        try:
            if ruta == "/api/arbol":
                arbol = self.gh.arbol(refrescar=self._params().get("refrescar") == "1")
                if Gestor.temario_cache is None:
                    Gestor.temario_cache = self.gh.temario()
                return self._responder(200, {
                    "archivos": [{"ruta": r, "tam": v["size"]} for r, v in sorted(arbol.items())],
                    "carpetas": CARPETAS_FIJAS,
                    "temario": Gestor.temario_cache,
                    "repo": REPO,
                })
            if ruta == "/api/descargar":
                p = self._params()
                if not secrets.compare_digest(p.get("clave", ""), self.secreto):
                    return self._responder(403, {"error": "no autorizado"})
                r = ruta_valida(p["ruta"])
                datos = self.gh.descargar(r)
                nombre = r.rsplit("/", 1)[-1]
                return self._responder(200, datos, "application/octet-stream",
                                       {"Content-Disposition": f'attachment; filename="{nombre}"'})
            return self._responder(404, {"error": "no existe"})
        except Exception as e:
            return self._error(e)

    def do_PUT(self):
        if not self._autorizado():
            return self._responder(403, {"error": "no autorizado"})
        try:
            p = self._params()
            carpeta = p["carpeta"].strip("/")
            nombre = limpiar_nombre(p["nombre"])
            r = ruta_valida(f"{carpeta}/{nombre}")
            datos = self._cuerpo()
            if len(datos) > MAX_MB * 1024 * 1024:
                raise ValueError(f"El archivo supera {MAX_MB} MB")
            if not datos:
                raise ValueError("El archivo está vacío")
            if nombre.lower().endswith(".csv") and "/tests" in carpeta:
                problemas = validar_csv(datos)
                if problemas:
                    return self._responder(422, {"error": "El test tiene errores:\n" + "\n".join(problemas)})
            existe = r in self.gh.arbol()
            if existe and p.get("sobrescribir") != "1":
                return self._responder(409, {"error": "existe", "ruta": r})
            self.gh.subir(r, datos, f"{'Actualizar' if existe else 'Subir'} {nombre}")
            return self._responder(200, {"ok": True, "ruta": r})
        except Exception as e:
            return self._error(e)

    def do_POST(self):
        if not self._autorizado():
            return self._responder(403, {"error": "no autorizado"})
        ruta = urllib.parse.urlparse(self.path).path
        try:
            datos = json.loads(self._cuerpo() or b"{}")
            if ruta == "/api/borrar":
                r = ruta_valida(datos["ruta"])
                self.gh.borrar(r, f"Borrar {r.rsplit('/', 1)[-1]}")
                return self._responder(200, {"ok": True})
            if ruta == "/api/renombrar":
                r = ruta_valida(datos["ruta"])
                carpeta = r.rsplit("/", 1)[0]
                nueva = ruta_valida(f"{carpeta}/{limpiar_nombre(datos['nombre'])}")
                if nueva == r:
                    return self._responder(200, {"ok": True, "ruta": r})
                if nueva in self.gh.arbol():
                    raise ValueError("Ya existe un archivo con ese nombre")
                contenido = self.gh.descargar(r)
                self.gh.subir(nueva, contenido, f"Renombrar {r.rsplit('/', 1)[-1]} → {nueva.rsplit('/', 1)[-1]}")
                self.gh.borrar(r, f"Renombrar (borrar original) {r.rsplit('/', 1)[-1]}")
                return self._responder(200, {"ok": True, "ruta": nueva})
            return self._responder(404, {"error": "no existe"})
        except Exception as e:
            return self._error(e)


# ============================================================== interfaz (HTML)
PAGINA = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Material · Marina Civil</title>
<style>
:root{--azul:#0b2e59;--borde:#e2e8f0;--gris:#64748b;--fondo:#f8fafc;--rojo:#dc2626}
*{box-sizing:border-box}
body{margin:0;font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:#0f172a;background:#fff}
header{display:flex;align-items:center;gap:16px;padding:14px 24px;border-bottom:1px solid var(--borde);position:sticky;top:0;background:#fff;z-index:5}
header h1{font-size:18px;margin:0;color:var(--azul)}
.vistas{display:flex;gap:4px;margin-left:16px}
.vistas button,.btn{border:1px solid var(--borde);background:#fff;border-radius:8px;padding:7px 12px;cursor:pointer;font:inherit}
.vistas button.on{background:var(--azul);color:#fff;border-color:var(--azul)}
.btn.prim{background:var(--azul);color:#fff;border-color:var(--azul)}
.btn:hover{filter:brightness(.96)}
.der{margin-left:auto;display:flex;gap:8px;align-items:center}
main{max-width:1100px;margin:0 auto;padding:18px 24px 80px}
.migas{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:12px;font-size:16px}
.migas a{color:var(--azul);cursor:pointer;text-decoration:none}.migas a:hover{text-decoration:underline}
.migas span{color:var(--gris)}
table{width:100%;border-collapse:collapse}
td,th{padding:9px 10px;border-bottom:1px solid var(--borde);text-align:left}
th{font-weight:600;color:var(--gris);font-size:13px}
tr.fila:hover{background:var(--fondo)}
td.nombre{cursor:pointer;word-break:break-all}
td.acc{white-space:nowrap;text-align:right}
.ico{display:inline-block;width:26px}
.acc button{border:none;background:none;cursor:pointer;font-size:16px;padding:4px 6px;border-radius:6px}
.acc button:hover{background:#e2e8f0}
.vacio{color:var(--gris);padding:30px;text-align:center;border:2px dashed var(--borde);border-radius:12px;margin-top:12px}
#soltar{position:fixed;inset:0;background:rgba(11,46,89,.85);color:#fff;font-size:26px;display:none;align-items:center;justify-content:center;z-index:50}
#avisos{position:fixed;bottom:18px;right:18px;display:flex;flex-direction:column;gap:8px;z-index:60}
.aviso{background:#0f172a;color:#fff;padding:10px 14px;border-radius:8px;max-width:420px;white-space:pre-wrap;box-shadow:0 4px 14px rgba(0,0,0,.2)}
.aviso.err{background:var(--rojo)}
.temas{display:grid;gap:8px}
.tema{border:1px solid var(--borde);border-radius:10px;padding:10px 14px;cursor:pointer;display:flex;gap:12px;align-items:center}
.tema:hover{background:var(--fondo)}
.cod{font-weight:700;color:var(--azul);min-width:48px}
.tit{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.chip{font-size:12px;border-radius:20px;padding:2px 8px;background:#e2e8f0;color:#334155;white-space:nowrap}
.chip.si{background:#dcfce7;color:#166534}
.filtros{display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap}
input[type=search],input[type=text]{border:1px solid var(--borde);border-radius:8px;padding:8px 10px;font:inherit}
.panel{border:1px solid var(--borde);border-radius:12px;padding:14px;margin-bottom:12px}
.panel h3{margin:0 0 8px;font-size:15px;display:flex;align-items:center;gap:8px}
.panel h3 .btn{margin-left:auto;font-size:13px;padding:4px 10px}
.epi{color:var(--gris);border-left:3px solid var(--azul);padding-left:10px;margin:6px 0 16px}
dialog{border:none;border-radius:12px;padding:20px;max-width:520px;width:92%;box-shadow:0 10px 40px rgba(0,0,0,.25)}
dialog label{display:block;font-size:13px;color:var(--gris);margin-top:10px}
dialog input{width:100%}
.prev{background:var(--fondo);border-radius:8px;padding:8px;margin-top:12px;font-family:ui-monospace,monospace;font-size:13px;word-break:break-all}
.pie{display:flex;gap:8px;justify-content:flex-end;margin-top:16px}
.nota{color:var(--gris);font-size:13px;margin-top:18px}
</style></head><body>
<header>
  <h1>⚓ Material · Marina Civil</h1>
  <div class="vistas"><button id="vCarpetas" class="on">Carpetas</button><button id="vTemas">Por temas</button></div>
  <div class="der">
    <button class="btn" id="refrescar" title="Volver a leer de GitHub">↻</button>
    <button class="btn prim" id="botonSubir">⬆ Subir archivos</button>
  </div>
</header>
<main id="main"></main>
<input type="file" id="selector" multiple hidden>
<div id="soltar">Suelta los archivos para subirlos aquí</div>
<div id="avisos"></div>
<dialog id="dlgNombre"><form method="dialog">
  <h3 style="margin:0">Nombre del archivo</h3>
  <div id="dlgOrig" class="nota" style="margin-top:4px"></div>
  <label>Tema <input type="text" id="fTema" placeholder="C038 o E038"></label>
  <label>Subtema / parte <input type="text" id="fSub" value="00"></label>
  <label>Descripción <input type="text" id="fDesc"></label>
  <div class="prev" id="fPrev"></div>
  <div class="pie"><button class="btn" value="no">Cancelar</button><button class="btn prim" value="ok">Subir</button></div>
</form></dialog>

<script>
const CLAVE = "__CLAVE__";
const CATS = {pdfs:["Normativa","📜"], resumenes:["Resumen","📝"], tests:["Test","✅"], audios:["Audio","🎧"], diagramas:["Esquemas","🗺️"]};
const NOMBRE_CARPETA = {materiales:"Material", comunes:"Materias Comunes", especificas:"Materias Específicas",
  pdfs:"Normativa", resumenes:"Resúmenes", tests:"Tests", audios:"Audios", diagramas:"Esquemas",
  seguimiento:"Seguimiento del proceso", convocatoria:"Convocatoria", ingles:"Inglés", textos:"Textos",
  supuestos_practicos:"Supuestos prácticos"};
let datos = null, actual = "materiales", vista = "carpetas", temaAbierto = null, bloque = "comunes", destinoSubida = null;

const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function aviso(t, err){ const d=document.createElement("div"); d.className="aviso"+(err?" err":""); d.textContent=t; $("#avisos").appendChild(d); setTimeout(()=>d.remove(), err?9000:4000); }
const tam = b => b>1048576 ? (b/1048576).toFixed(1)+" MB" : Math.max(1,Math.round(b/1024))+" KB";
const icono = n => /\.pdf$/i.test(n)?"📕":/\.csv$/i.test(n)?"📊":/\.(mp3|m4a|wav)$/i.test(n)?"🎧":/\.(png|jpe?g|webp)$/i.test(n)?"🖼️":"📄";

async function api(metodo, ruta, cuerpo, extra){
  const r = await fetch(ruta, {method:metodo, headers:{"X-Clave":CLAVE, ...(extra||{})}, body:cuerpo});
  const j = await r.json().catch(()=>({error:"respuesta no válida"}));
  if(!r.ok){ const e=new Error(j.error||r.statusText); e.estado=r.status; throw e; }
  return j;
}
async function cargar(refrescar){
  try{ datos = await api("GET", "/api/arbol"+(refrescar?"?refrescar=1":"")); pintar(); }
  catch(e){ $("#main").innerHTML = `<div class="vacio">No se pudo leer el repositorio.<br>${esc(e.message)}</div>`; }
}

// ---------- modelo
function contenido(carpeta){
  const pre = carpeta + "/", subs = new Set(), archivos = [];
  const todas = new Set([...datos.carpetas, ...datos.archivos.map(a=>a.ruta.split("/").slice(0,-1).join("/"))]);
  for(const c of todas){ if(c.startsWith(pre)) subs.add(c.slice(pre.length).split("/")[0]); }
  for(const a of datos.archivos){ const resto=a.ruta.slice(pre.length); if(a.ruta.startsWith(pre) && !resto.includes("/") && !resto.startsWith(".")) archivos.push(a); }
  return {subs:[...subs].sort(), archivos};
}
function codigo(b, n){ return (b==="comunes"?"C":"E")+String(n).padStart(3,"0"); }
function tituloTema(cod){ const b = cod[0]==="C"?"comunes":"especificas"; return (datos.temario[b]||{})[String(parseInt(cod.slice(1)))]||""; }
function cortar(t, n){ t=t.split(". ")[0]; return t.length>n? t.slice(0,n-1)+"…" : t; }

// ---------- vista carpetas
function pintarCarpetas(){
  const {subs, archivos} = contenido(actual);
  const partes = actual.split("/");
  let migas = partes.map((p,i)=>`<a data-ir="${partes.slice(0,i+1).join("/")}">${esc(NOMBRE_CARPETA[p]||p)}</a>`).join("<span>›</span>");
  let filas = subs.map(s=>{ const r=actual+"/"+s; const n=datos.archivos.filter(a=>a.ruta.startsWith(r+"/") && !a.ruta.split("/").pop().startsWith(".")).length;
    return `<tr class="fila"><td class="nombre" data-ir="${esc(r)}"><span class="ico">📁</span>${esc(NOMBRE_CARPETA[s]||s)} <span class="chip">${n}</span></td><td></td><td class="acc"></td></tr>`;}).join("");
  filas += archivos.map(a=>{ const n=a.ruta.split("/").pop(); const t = /^[CE]\d{3}/.test(n)? `<div class="nota" style="margin:0">${esc(cortar(tituloTema(n.slice(0,4)),80))}</div>`:"";
    return `<tr class="fila"><td class="nombre" data-bajar="${esc(a.ruta)}"><span class="ico">${icono(n)}</span>${esc(n)}${t}</td><td>${tam(a.tam)}</td>
      <td class="acc"><button title="Descargar" data-bajar="${esc(a.ruta)}">⬇️</button><button title="Renombrar" data-ren="${esc(a.ruta)}">✏️</button><button title="Borrar" data-borrar="${esc(a.ruta)}">🗑️</button></td></tr>`;}).join("");
  const vacia = !subs.length && !archivos.length;
  $("#main").innerHTML = `<div class="migas">${migas}</div>
    ${vacia? `<div class="vacio">Carpeta vacía.<br>Arrastra aquí archivos o pulsa «Subir archivos».</div>` :
      `<table><thead><tr><th>Nombre</th><th style="width:90px">Tamaño</th><th style="width:130px"></th></tr></thead><tbody>${filas}</tbody></table>`}
    <p class="nota">Arrastra archivos a la ventana para subirlos a esta carpeta. Los cambios aparecen en la web en 1–2 minutos.</p>`;
}

// ---------- vista temas
function pintarTemas(){
  if(temaAbierto) return pintarTema(temaAbierto);
  const total = bloque==="comunes"?17:101, filtro = ($("#buscar")||{}).value||"";
  let html = `<div class="filtros"><button class="btn ${bloque==="comunes"?"prim":""}" data-bloque="comunes">Comunes (17)</button>
    <button class="btn ${bloque==="especificas"?"prim":""}" data-bloque="especificas">Específicas (101)</button>
    <input type="search" id="buscar" placeholder="Buscar tema: 38, SOLAS, MARPOL…" value="${esc(filtro)}" style="flex:1;min-width:200px"></div><div class="temas">`;
  for(let n=1;n<=total;n++){
    const cod = codigo(bloque,n), tit = tituloTema(cod);
    if(filtro && !(cod+" "+n+" "+tit).toLowerCase().includes(filtro.toLowerCase())) continue;
    const chips = Object.entries(CATS).filter(([c])=> bloque==="comunes"||c!=="audios").map(([c,[nom]])=>{
      const k = datos.archivos.filter(a=>a.ruta.startsWith(`materiales/${bloque}/${c}/${cod}_`)).length;
      return `<span class="chip ${k?"si":""}">${nom}${k?" "+k:""}</span>`;}).join(" ");
    html += `<div class="tema" data-tema="${cod}"><span class="cod">${cod}</span><span class="tit">${esc(cortar(tit,90))}</span>${chips}</div>`;
  }
  $("#main").innerHTML = html + "</div>";
  const b=$("#buscar"); b.oninput=()=>{const pos=b.selectionStart; pintarTemas(); const nb=$("#buscar"); nb.focus(); nb.setSelectionRange(pos,pos);};
}
function pintarTema(cod){
  const b = cod[0]==="C"?"comunes":"especificas";
  let html = `<div class="migas"><a data-volver>Por temas</a><span>›</span><b>${cod}</b></div>
    <h2 style="margin:0;color:var(--azul)">${cod} · ${esc(cortar(tituloTema(cod),90))}</h2><div class="epi">${esc(tituloTema(cod))}</div>`;
  for(const [c,[nom,ic]] of Object.entries(CATS)){
    if(c==="audios" && b!=="comunes") continue;
    const arch = datos.archivos.filter(a=>a.ruta.startsWith(`materiales/${b}/${c}/${cod}_`));
    html += `<div class="panel"><h3>${ic} ${nom} <button class="btn" data-subir-cat="materiales/${b}/${c}">+ Subir ${nom.toLowerCase()}</button></h3>`;
    html += arch.length ? `<table><tbody>${arch.map(a=>{const n=a.ruta.split("/").pop(); return `<tr class="fila"><td class="nombre" data-bajar="${esc(a.ruta)}"><span class="ico">${icono(n)}</span>${esc(n)}</td><td style="width:90px">${tam(a.tam)}</td>
      <td class="acc" style="width:130px"><button title="Descargar" data-bajar="${esc(a.ruta)}">⬇️</button><button title="Renombrar" data-ren="${esc(a.ruta)}">✏️</button><button title="Borrar" data-borrar="${esc(a.ruta)}">🗑️</button></td></tr>`;}).join("")}</tbody></table>`
      : `<div class="nota" style="margin:0">Sin archivos.</div>`;
    html += `</div>`;
  }
  $("#main").innerHTML = html;
}
function pintar(){
  $("#vCarpetas").classList.toggle("on", vista==="carpetas"); $("#vTemas").classList.toggle("on", vista==="temas");
  vista==="carpetas" ? pintarCarpetas() : pintarTemas();
}

// ---------- nombres
function limpiar(t){ return t.normalize("NFD").replace(/[̀-ͯ]/g,"").replace(/[^A-Za-z0-9.-]+/g,"_").replace(/^[_.]+|[_.]+$/g,""); }
function carpetaEsDeTema(c){ const m=c.match(/^materiales\/(comunes|especificas)\/(pdfs|resumenes|tests|audios|diagramas)$/); return m? {bloque:m[1], cat:m[2]} : null; }
function pedirNombre(archivo, carpeta, temaSugerido){
  return new Promise(res=>{
    const info = carpetaEsDeTema(carpeta), dlg=$("#dlgNombre");
    const ext = (archivo.name.match(/\.[^.]+$/)||[""])[0].toLowerCase();
    const base = archivo.name.replace(/\.[^.]+$/,"");
    $("#dlgOrig").textContent = "Archivo: "+archivo.name+"  →  "+(NOMBRE_CARPETA[info.cat])+" de "+NOMBRE_CARPETA[info.bloque];
    $("#fTema").value = temaSugerido || "";
    $("#fSub").value = "00";
    $("#fDesc").value = limpiar(base).replace(/_?(resumen|normativa|test|esquema|diagramas?)$/i,"");
    const sufijo = {pdfs:"Normativa",resumenes:"Resumen",tests:"Test",audios:"Audio",diagramas:"Diagramas"}[info.cat];
    const calc = ()=>{ let t=$("#fTema").value.trim().toUpperCase().replace(/\s/g,""); const pref=info.bloque==="comunes"?"C":"E";
      if(/^\d+$/.test(t)) t=pref+t.padStart(3,"0"); if(/^[CE]\d{1,3}$/.test(t)) t=t[0]+t.slice(1).padStart(3,"0");
      const ok = new RegExp("^"+pref+"\\d{3}$").test(t);
      const sub = ($("#fSub").value.trim()||"00").replace(/\D/g,"").padStart(2,"0").slice(-2);
      const nombre = `${t}_${sub}_${limpiar($("#fDesc").value)||"General"}_${sufijo}${ext}`;
      $("#fPrev").textContent = ok? nombre : `Escribe el tema (por ejemplo ${pref}038 o solo 38)`;
      return ok? nombre : null; };
    ["#fTema","#fSub","#fDesc"].forEach(s=>$(s).oninput=calc); calc();
    dlg.onclose = ()=>{ const v=dlg.returnValue; res(v==="ok"? calc() : null); };
    dlg.showModal(); $("#fTema").focus();
  });
}

// ---------- acciones
async function subirArchivos(lista, carpeta, temaSugerido){
  if(!lista.length) return;
  const info = carpetaEsDeTema(carpeta);
  let ok=0;
  for(const [i,f] of [...lista].entries()){
    let nombre = f.name;
    if(info && !/^[CE]\d{3}_/.test(f.name)){ nombre = await pedirNombre(f, carpeta, temaSugerido); if(!nombre) continue; }
    aviso(`Subiendo ${i+1}/${lista.length}: ${nombre}…`);
    const q = `carpeta=${encodeURIComponent(carpeta)}&nombre=${encodeURIComponent(nombre)}`;
    try{ await api("PUT", "/api/subir?"+q, f); ok++; }
    catch(e){
      if(e.estado===409){ if(confirm(`Ya existe «${nombre}» en esta carpeta.\n¿Quieres reemplazarlo?`)){
          try{ await api("PUT", "/api/subir?"+q+"&sobrescribir=1", f); ok++; }catch(e2){ aviso(e2.message,true); } } }
      else aviso(`${nombre}: ${e.message}`, true);
    }
  }
  if(ok){ aviso(`✓ ${ok} archivo(s) subido(s). La web se actualizará en 1–2 minutos.`); await cargar(); }
}
function bajar(ruta){ const a=document.createElement("a"); a.href=`/api/descargar?clave=${CLAVE}&ruta=${encodeURIComponent(ruta)}`; a.click(); }
async function borrar(ruta){
  const n = ruta.split("/").pop();
  if(!confirm(`¿Borrar «${n}»?\n\nSe quitará de la web. (Si te equivocas, se puede recuperar desde el historial de GitHub.)`)) return;
  try{ await api("POST","/api/borrar",JSON.stringify({ruta})); aviso("🗑️ Borrado: "+n); await cargar(); }catch(e){ aviso(e.message,true); }
}
async function renombrar(ruta){
  const n = ruta.split("/").pop(); const nuevo = prompt("Nuevo nombre:", n);
  if(!nuevo || nuevo===n) return;
  try{ await api("POST","/api/renombrar",JSON.stringify({ruta, nombre:nuevo})); aviso("✏️ Renombrado"); await cargar(); }catch(e){ aviso(e.message,true); }
}

// ---------- eventos
document.addEventListener("click", e=>{
  const t = e.target.closest("[data-ir],[data-bajar],[data-ren],[data-borrar],[data-tema],[data-volver],[data-bloque],[data-subir-cat]");
  if(!t) return;
  if(t.dataset.ir){ actual=t.dataset.ir; pintar(); }
  else if(t.dataset.ren){ renombrar(t.dataset.ren); }
  else if(t.dataset.borrar){ borrar(t.dataset.borrar); }
  else if(t.dataset.bajar){ bajar(t.dataset.bajar); }
  else if(t.dataset.tema){ temaAbierto=t.dataset.tema; pintar(); }
  else if(t.dataset.volver!==undefined){ temaAbierto=null; pintar(); }
  else if(t.dataset.bloque){ bloque=t.dataset.bloque; pintar(); }
  else if(t.dataset.subirCat){ destinoSubida={carpeta:t.dataset.subirCat, tema:temaAbierto}; $("#selector").click(); }
});
$("#vCarpetas").onclick=()=>{vista="carpetas";pintar();};
$("#vTemas").onclick=()=>{vista="temas";pintar();};
$("#refrescar").onclick=()=>cargar(true);
$("#botonSubir").onclick=()=>{ destinoSubida=null; $("#selector").click(); };
$("#selector").onchange=async e=>{
  const files=[...e.target.files]; e.target.value="";
  const d = destinoSubida || {carpeta: vista==="temas" && temaAbierto ? null : actual, tema:null};
  if(!d.carpeta){ aviso("Dentro de un tema usa los botones «+ Subir …» de cada apartado.", true); return; }
  if(d.carpeta==="materiales"){ aviso("Entra primero en una carpeta (por ejemplo Materias Comunes › Resúmenes).", true); return; }
  await subirArchivos(files, d.carpeta, d.tema);
};
let cont=0;
addEventListener("dragenter",e=>{e.preventDefault(); if(++cont===1) $("#soltar").style.display="flex";});
addEventListener("dragleave",e=>{ if(--cont<=0){cont=0;$("#soltar").style.display="none";} });
addEventListener("dragover",e=>e.preventDefault());
addEventListener("drop",async e=>{
  e.preventDefault(); cont=0; $("#soltar").style.display="none";
  if(vista!=="carpetas"){ aviso("Para arrastrar, usa la vista «Carpetas» o los botones «+ Subir» del tema.", true); return; }
  if(actual==="materiales"){ aviso("Entra primero en una carpeta (por ejemplo Materias Comunes › Resúmenes).", true); return; }
  await subirArchivos([...e.dataTransfer.files], actual, null);
});
cargar();
</script></body></html>
"""


# ============================================================== main
def main():
    ap = argparse.ArgumentParser(description="Gestor de material · Marina Civil")
    ap.add_argument("--token", action="store_true", help="introducir o cambiar el token de GitHub")
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--no-abrir", action="store_true", help="no abrir el navegador automáticamente")
    args = ap.parse_args()

    token = pedir_token() if args.token else (leer_token() or pedir_token())
    gh = GitHub(token)
    try:
        info = gh.json("GET", f"/repos/{REPO}")
        if not info.get("permissions", {}).get("push"):
            sys.exit("El token guardado no tiene permiso de escritura. Ejecuta:  python3 gestor_material.py --token")
        gh.arbol()
    except ErrorGitHub as e:
        if e.estado == 401:
            sys.exit("El token guardado ya no es válido (¿ha caducado?). Ejecuta:  python3 gestor_material.py --token")
        sys.exit(f"No se pudo conectar con GitHub: {e}")

    Gestor.gh = gh
    Gestor.secreto = secrets.token_urlsafe(24)
    servidor = None
    for puerto in range(args.puerto, args.puerto + 20):
        try:
            servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Gestor)
            break
        except OSError:
            continue  # puerto ocupado (por ejemplo, el gestor ya está abierto en otra ventana)
    if servidor is None:
        sys.exit("No hay ningún puerto libre para abrir el gestor.")
    url = f"http://127.0.0.1:{puerto}/{Gestor.secreto}"
    print(f"\n⚓ Gestor de material abierto en tu navegador:\n   {url}\n\n   Deja esta ventana abierta mientras lo uses. Para cerrar: Ctrl + C\n")
    if not args.no_abrir:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nGestor cerrado. ¡Buen estudio!")


if __name__ == "__main__":
    main()
