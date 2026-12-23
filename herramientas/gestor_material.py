#!/usr/bin/env python3
"""Gestor de material · Marina Civil 2027

Un «Google Drive» para la carpeta materiales/ del repositorio, que se abre en
el navegador de tu Mac. Sube, descarga, renombra y borra PDFs, tests (CSV),
audios y documentos oficiales. Cada cambio se guarda directamente en GitHub y
la web de Streamlit se actualiza sola en 1-2 minutos.

Incluye un RELATOR: convierte los resúmenes en PDF (y las exposiciones orales)
en audio MP3 con voz española neuronal (Álvaro), ajustado a unos 10 minutos,
y lo sube a la carpeta «Audios» del tema.

Uso:
    python3 gestor_material.py            # abre el gestor en el navegador
    python3 gestor_material.py --token    # cambiar el token guardado

El gestor solo usa la biblioteca estándar de Python. El relator instala por sí
mismo, la primera vez que se usa, edge-tts y pypdf en ~/MarinaCivil/.relator.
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
import queue
import re
import secrets
import ssl
import subprocess
import sys
import tempfile
import threading
import time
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

    def enlaces(self):
        """Normativa enlazada (BOE, EUR-Lex, OMI) por tema, como en la web: data/normativa_enlaces.json y data/enlaces_externos.json."""
        todos = {}
        for nombre in ("normativa_enlaces.json", "enlaces_externos.json"):
            try:
                crudo = self.peticion("GET", f"/repos/{REPO}/contents/data/{nombre}?ref={RAMA}",
                                      aceptar="application/vnd.github.raw")
                for k, v in json.loads(crudo).items():
                    if re.fullmatch(r"[CE]\d{3}", k) and isinstance(v, list):
                        todos.setdefault(k, []).extend(x for x in v if isinstance(x, dict) and x.get("url"))
            except Exception:
                pass
        return todos

    def descargar(self, ruta):
        return self.peticion("GET", f"/repos/{REPO}/contents/{_q(ruta)}?ref={RAMA}",
                             aceptar="application/vnd.github.raw")

    def exposicion(self, codigo, carpeta="exposiciones"):
        """Texto original (markdown) de un tema maquetado, si existe."""
        if not re.fullmatch(r"[CE]\d{3}", codigo) or carpeta not in ("exposiciones", "contenidos"):
            return None
        try:
            return self.peticion("GET", f"/repos/{REPO}/contents/{carpeta}/{codigo}.md?ref={RAMA}",
                                 aceptar="application/vnd.github.raw").decode("utf-8")
        except ErrorGitHub:
            return None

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


# ============================================================== relator (texto → voz)
DIR_LOCAL = Path(os.environ.get("MARINA_DIR", str(Path.home() / "MarinaCivil")))
DIR_RELATOR = DIR_LOCAL / ".relator"
DIR_AUDIOS_LOCAL = DIR_LOCAL / "audios"
VOCES = {
    "alvaro": ("Álvaro (hombre, España)", "es-ES-AlvaroNeural"),
    "elvira": ("Elvira (mujer, España)", "es-ES-ElviraNeural"),
}
DURACION_OBJETIVO = 600   # segundos: 10 minutos de exposición
KBPS = 48                 # edge-tts genera MP3 mono a 48 kbit/s
TIPOS_TEXTO = ("Resumen", "Normativa", "Esquema", "Diagramas")

_SINTETIZAR = r"""
import asyncio, sys, edge_tts
texto = open(sys.argv[1], encoding="utf-8").read()
asyncio.run(edge_tts.Communicate(texto, sys.argv[3], rate=sys.argv[4]).save(sys.argv[2]))
"""
_LEER_PDF = r"""
import sys, pypdf
r = pypdf.PdfReader(sys.argv[1])
sys.stdout.write("\n\n".join((p.extract_text() or "") for p in r.pages))
"""


def _python_relator():
    return DIR_RELATOR / ("Scripts/python.exe" if os.name == "nt" else "bin/python3")


def preparar_relator(avisar):
    """Crea (solo la primera vez) un entorno aislado con edge-tts y pypdf."""
    py = _python_relator()
    if py.exists() and subprocess.run([str(py), "-c", "import edge_tts, pypdf"],
                                      capture_output=True).returncode == 0:
        return py
    avisar("Instalando el relator (solo la primera vez, ~1 minuto)…")
    pasos = [[sys.executable, "-m", "venv", str(DIR_RELATOR)],
             [str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", "--upgrade",
              "edge-tts", "pypdf"]]
    for paso in pasos:
        r = subprocess.run(paso, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("No se pudo instalar el relator: " + (r.stderr or r.stdout)[-400:])
    return py


def ruta_audio(ruta_pdf):
    """materiales/comunes/resumenes/C001_01_Exposicion_Oral_Resumen.pdf
    -> materiales/comunes/audios/C001_01_Exposicion_Oral_Audio.mp3"""
    m = re.match(r"^materiales/(comunes|especificas)/[^/]+/([^/]+)\.pdf$", ruta_pdf, re.I)
    if not m:
        raise ValueError("El relator solo trabaja con PDFs de Materias Comunes o Específicas")
    base = m.group(2)
    partes = base.rsplit("_", 1)
    if len(partes) == 2 and partes[1] in TIPOS_TEXTO:
        base = partes[0]
    return f"materiales/{m.group(1)}/audios/{base}_Audio.mp3"


_ABREVIATURAS = [
    (r"\barts?\.\s*(?=\d)", lambda m: "artículos " if m.group(0).startswith("arts") else "artículo "),
    (r"(?<=\d) CE\b", " de la Constitución"), (r"\bCE\b", "Constitución"), (r"\bRDLeg\b", "Real Decreto Legislativo"),
    (r"\bRD\b", "Real Decreto"), (r"\bLO\b", "Ley Orgánica"), (r"\bUE\b", "Unión Europea"),
    (r"\bnúm\.", "número"), (r"\bpág\.", "página"), (r"\bp\. ej\.", "por ejemplo"),
    (r"\b3\.er\b", "tercer"), (r"\b1\.er\b", "primer"),
    (r"\s*·\s*", ", "), (r"≈", "unos "),
]


def texto_para_voz(texto):
    """Ajusta el texto para que la voz lo lea como en una exposición oral."""
    # «Ley 39/2015» se dice «Ley 39 de 2015»; «Reglamento 2016/679», «2016 barra 679».
    texto = re.sub(r"\b(\d{1,3})/((?:19|20)\d\d)\b", r"\1 de \2", texto)
    texto = re.sub(r"\b(\d{4})/(\d+)\b", r"\1 barra \2", texto)
    for patron, cambio in _ABREVIATURAS:
        texto = re.sub(patron, cambio, texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def texto_de_markdown(md):
    """Exposición oral en markdown -> texto hablado (título, apartados y prosa)."""
    titulo = ""
    if md.startswith("---"):
        cabecera, md = md.split("---", 2)[1:]
        m = re.search(r"^titulo:\s*(.+)$", cabecera, re.M)
        titulo = m.group(1).strip().strip('"') if m else ""
    lineas = []
    for linea in md.splitlines():
        if linea.startswith("#"):
            # «## 3. Principios» -> «Principios.» como frase corta, con pausa.
            t = re.sub(r"^#+\s*(\d+\.\s*)?", "", linea).strip()
            lineas.append(f"\n{t}.\n" if t else "")
        else:
            lineas.append(linea)
    cuerpo = "\n".join(lineas).replace("**", "").replace("__", "")
    cuerpo = re.sub(r"(?<!\w)[*_](\S[^*_]*?)[*_](?!\w)", r"\1", cuerpo)
    return texto_para_voz((titulo + ".\n\n" if titulo else "") + cuerpo)


def texto_de_pdf(py, datos):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "doc.pdf"
        f.write_bytes(datos)
        r = subprocess.run([str(py), "-c", _LEER_PDF, str(f)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("No se pudo leer el PDF: " + r.stderr[-300:])
    texto = r.stdout
    # Fuera cabeceras de nuestras exposiciones y números de página sueltos.
    texto = re.sub(r"^.*(Materias (comunes|específicas) · Tema|palabras · ≈).*$", "", texto, flags=re.M | re.I)
    texto = re.sub(r"^\s*\d{1,3}(\s*/\s*\d{1,3})?\s*$", "", texto, flags=re.M)   # «3» o «3 / 7»
    texto = re.sub(r"[-\u2010\u00ad]\s*\n\s*(?=[a-záéíóúñü])", "", texto)       # palabras partidas
    texto = re.sub(r"(?<![.:;!?])\n(?!\n)", " ", texto)          # líneas del mismo párrafo
    if len(texto.split()) < 30:
        raise ValueError("El PDF no tiene texto legible (¿es un escaneo?). El relator necesita PDFs con texto.")
    return texto_para_voz(texto)


def minutos(seg):
    return f"{int(seg) // 60}:{int(seg) % 60:02d} min"


class Relator:
    """Cola de trabajos: genera los audios de uno en uno, en segundo plano."""

    def __init__(self, gh):
        self.gh = gh
        self.trabajos = []
        self.cola = queue.Queue()
        self.cerrojo = threading.Lock()
        threading.Thread(target=self._bucle, daemon=True).start()

    def encolar(self, ruta, voz, velocidad):
        t = {"id": secrets.token_hex(4), "ruta": ruta, "destino": ruta_audio(ruta),
             "voz": voz, "velocidad": velocidad, "estado": "en cola", "mensaje": "En cola"}
        with self.cerrojo:
            self.trabajos.append(t)
            self.trabajos[:] = self.trabajos[-60:]
        self.cola.put(t)
        return t

    def lista(self):
        with self.cerrojo:
            return [dict(t) for t in self.trabajos]

    def _poner(self, t, **cambios):
        with self.cerrojo:
            t.update(cambios)

    def _bucle(self):
        while True:
            t = self.cola.get()
            try:
                self._hacer(t)
            except Exception as e:  # noqa: BLE001 - se muestra al usuario
                self._poner(t, estado="error", mensaje=str(e))

    def _texto(self, t, py):
        nombre = t["ruta"].rsplit("/", 1)[-1]
        m = re.match(r"^([CE]\d{3})_\d{2}_(Exposicion_Oral|Desarrollo)", nombre)
        if m:  # los temas maquetados tienen su texto original en exposiciones/ o contenidos/
            carpeta = "exposiciones" if m.group(2) == "Exposicion_Oral" else "contenidos"
            md = self.gh.exposicion(m.group(1), carpeta)
            if md:
                return texto_de_markdown(md), True
        return texto_de_pdf(py, self.gh.descargar(t["ruta"])), False

    def _sintetizar(self, py, txt, mp3, voz, velocidad):
        r = subprocess.run([str(py), "-c", _SINTETIZAR, str(txt), str(mp3), VOCES[voz][1], velocidad],
                           capture_output=True, text=True, timeout=900)
        if r.returncode or not mp3.exists() or mp3.stat().st_size < 1000:
            error = (r.stderr or "").strip().splitlines()
            raise RuntimeError("La voz no respondió (¿hay internet?): " + (error[-1] if error else "sin audio"))
        return mp3.stat().st_size * 8 / (KBPS * 1000)

    def _hacer(self, t):
        self._poner(t, estado="trabajando", mensaje="Preparando…")
        py = preparar_relator(lambda m: self._poner(t, mensaje=m))
        self._poner(t, mensaje="Leyendo el texto…")
        texto, exposicion = self._texto(t, py)
        palabras = len(texto.split())
        with tempfile.TemporaryDirectory() as d:
            txt, mp3 = Path(d) / "texto.txt", Path(d) / "audio.mp3"
            txt.write_text(texto, encoding="utf-8")
            velocidad = "+0%" if t["velocidad"] == "auto" else t["velocidad"]
            self._poner(t, mensaje=f"Locutando {palabras} palabras…")
            dur = self._sintetizar(py, txt, mp3, t["voz"], velocidad)
            # «Ajustar a 10 min»: solo para textos del tamaño de una exposición oral.
            if t["velocidad"] == "auto" and 800 <= palabras <= 2000:
                ajuste = max(-25, min(30, round((dur / DURACION_OBJETIVO - 1) * 100)))
                if abs(ajuste) >= 3:
                    velocidad = f"{ajuste:+d}%"
                    self._poner(t, mensaje=f"Ajustando el ritmo a 10 minutos ({velocidad})…")
                    dur = self._sintetizar(py, txt, mp3, t["voz"], velocidad)
            audio = mp3.read_bytes()
        nombre = t["destino"].rsplit("/", 1)[-1]
        DIR_AUDIOS_LOCAL.mkdir(parents=True, exist_ok=True)
        (DIR_AUDIOS_LOCAL / nombre).write_bytes(audio)
        self._poner(t, mensaje="Subiendo a GitHub…")
        self.gh.subir(t["destino"], audio, f"Audio del relator: {nombre}")
        origen = "texto original" if exposicion else "PDF"
        self._poner(t, estado="hecho", duracion=round(dur),
                    mensaje=f"✓ {minutos(dur)} · {palabras} palabras · voz {VOCES[t['voz']][0].split(' ')[0]} {velocidad} · desde {origen}")


# ============================================================== servidor web
class Gestor(BaseHTTPRequestHandler):
    gh: GitHub = None
    relator: Relator = None
    secreto: str = ""
    temario_cache = None
    enlaces_cache = None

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
                if Gestor.temario_cache is None or self._params().get("refrescar") == "1":
                    Gestor.temario_cache = self.gh.temario()
                    Gestor.enlaces_cache = self.gh.enlaces()
                return self._responder(200, {
                    "archivos": [{"ruta": r, "tam": v["size"]} for r, v in sorted(arbol.items())],
                    "carpetas": CARPETAS_FIJAS,
                    "temario": Gestor.temario_cache,
                    "enlaces": Gestor.enlaces_cache or {},
                    "repo": REPO,
                })
            if ruta == "/api/relator":
                return self._responder(200, {"trabajos": self.relator.lista(),
                                             "voces": {k: v[0] for k, v in VOCES.items()}})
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

    def _encolar_audios(self, datos):
        voz = datos.get("voz", "alvaro")
        velocidad = datos.get("velocidad", "auto")
        if voz not in VOCES:
            raise ValueError("Voz no disponible")
        if velocidad != "auto" and not re.fullmatch(r"[+-]\d{1,2}%", velocidad):
            raise ValueError("Velocidad no válida")
        arbol = self.gh.arbol()
        pendientes = {t["ruta"] for t in self.relator.lista() if t["estado"] in ("en cola", "trabajando")}
        encolados, omitidos = [], []
        for r in datos.get("rutas", []):
            r = ruta_valida(r)
            if not r.lower().endswith(".pdf") or r not in arbol:
                raise ValueError(f"No es un PDF del repositorio: {r}")
            nombre = r.rsplit("/", 1)[-1]
            if r in pendientes:
                omitidos.append(f"{nombre} (ya está en la cola)")
            elif ruta_audio(r) in arbol and not datos.get("sobrescribir"):
                omitidos.append(f"{nombre} (ya tiene audio)")
            else:
                encolados.append(self.relator.encolar(r, voz, velocidad)["id"])
        return {"encolados": len(encolados), "omitidos": omitidos}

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
            if ruta == "/api/relator":
                return self._responder(200, self._encolar_audios(datos))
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
.chip.enl{background:#dbeafe;color:#1e40af}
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
#cola{position:fixed;bottom:18px;left:18px;width:420px;max-width:calc(100% - 36px);background:#fff;border:1px solid var(--borde);border-radius:12px;box-shadow:0 6px 24px rgba(0,0,0,.15);z-index:55;display:none}
#cola .cab{display:flex;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--borde);font-weight:600;color:var(--azul)}
#cola .cab button{margin-left:auto;border:none;background:none;cursor:pointer;font-size:16px}
#cola .lista{max-height:260px;overflow:auto}
#cola .trab{padding:8px 14px;border-bottom:1px solid var(--fondo);font-size:13px}
#cola .trab b{display:block;word-break:break-all;font-weight:500}
#cola .trab span{color:var(--gris)}
#cola .trab.error span{color:var(--rojo)}
#cola .trab.hecho span{color:#166534}
select{border:1px solid var(--borde);border-radius:8px;padding:8px 10px;font:inherit;width:100%;background:#fff}
</style></head><body>
<header>
  <h1>⚓ Material · Marina Civil</h1>
  <div class="vistas"><button id="vCarpetas" class="on">Carpetas</button><button id="vTemas">Por temas</button></div>
  <div class="der">
    <button class="btn" id="refrescar" title="Volver a leer de GitHub">↻</button>
    <button class="btn" id="botonRelator" title="Pasar resúmenes a audio con voz">🎙️ Relator</button>
    <button class="btn prim" id="botonSubir">⬆ Subir archivos</button>
  </div>
</header>
<main id="main"></main>
<input type="file" id="selector" multiple hidden>
<div id="soltar">Suelta los archivos para subirlos aquí</div>
<div id="avisos"></div>
<div id="cola"><div class="cab">🎙️ Relator <button id="cerrarCola" title="Ocultar los terminados">✕</button></div><div class="lista"></div></div>
<dialog id="dlgRelator"><form method="dialog">
  <h3 style="margin:0">🎙️ Relator: de texto a audio</h3>
  <p class="nota" style="margin-top:6px">Convierte los resúmenes en MP3 con voz española para escucharlos y memorizarlos.
    El audio se sube a la carpeta «Audios» del tema y se guarda también en tu Mac, en <b>~/MarinaCivil/audios</b>.
    Para cada PDF puedes usar también el botón 🎙️ de su fila.</p>
  <label>Voz <select id="rVoz"></select></label>
  <label>Ritmo <select id="rVel">
    <option value="auto">Ajustar a 10 minutos en los orales (natural en los escritos)</option>
    <option value="-10%">Natural más pausado (−10 %)</option>
    <option value="+0%">Natural</option>
    <option value="+10%">Algo más rápido (+10 %)</option>
    <option value="+25%">Rápido, para repasar (+25 %)</option></select></label>
  <div style="margin-top:10px;font-weight:600;color:#0f172a">Temas a generar</div>
  <div style="display:flex;gap:6px;flex-wrap:wrap;margin:6px 0">
    <button type="button" class="btn" id="rSin">Los que no tienen audio</button>
    <button type="button" class="btn" id="rTodos">Todos</button>
    <button type="button" class="btn" id="rNinguno">Ninguno</button>
  </div>
  <label>Marcar por código <input type="text" id="rCodigos" placeholder="Ej.: C010, E070, E073 (pulsa Intro)"></label>
  <div id="rLista" style="max-height:240px;overflow:auto;border:1px solid #e2e8f0;border-radius:8px;padding:4px 8px;margin-top:6px"></div>
  <div class="prev" id="rInfo"></div>
  <div class="pie"><button class="btn" value="no">Cerrar</button><button class="btn prim" value="todas">Generar los marcados</button></div>
</form></dialog>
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
      <td class="acc">${botonRelator(a.ruta)}<button title="Descargar" data-bajar="${esc(a.ruta)}">⬇️</button><button title="Renombrar" data-ren="${esc(a.ruta)}">✏️</button><button title="Borrar" data-borrar="${esc(a.ruta)}">🗑️</button></td></tr>`;}).join("");
  const vacia = !subs.length && !archivos.length;
  $("#main").innerHTML = `<div class="migas">${migas}</div>
    ${vacia? `<div class="vacio">Carpeta vacía.<br>Arrastra aquí archivos o pulsa «Subir archivos».</div>` :
      `<table><thead><tr><th>Nombre</th><th style="width:90px">Tamaño</th><th style="width:170px"></th></tr></thead><tbody>${filas}</tbody></table>`}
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
    const chips = Object.entries(CATS).map(([c,[nom]])=>{
      const k = datos.archivos.filter(a=>a.ruta.startsWith(`materiales/${bloque}/${c}/${cod}_`)).length;
      const nl = c==="pdfs" ? ((datos.enlaces||{})[cod]||[]).length : 0;
      if(!k && nl) return `<span class="chip enl" title="Normativa enlazada a la fuente oficial (BOE, EUR-Lex u OMI)">🔗 ${nom} ${nl}</span>`;
      return `<span class="chip ${k?"si":""}">${nom}${k?" "+k:""}${k&&nl?` <span title="Además, ${nl} enlace(s) a la fuente oficial">+🔗${nl}</span>`:""}</span>`;}).join(" ");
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
    const arch = datos.archivos.filter(a=>a.ruta.startsWith(`materiales/${b}/${c}/${cod}_`));
    html += `<div class="panel"><h3>${ic} ${nom} <button class="btn" data-subir-cat="materiales/${b}/${c}">+ Subir ${nom.toLowerCase()}</button></h3>`;
    html += arch.length ? `<table><tbody>${arch.map(a=>{const n=a.ruta.split("/").pop(); return `<tr class="fila"><td class="nombre" data-bajar="${esc(a.ruta)}"><span class="ico">${icono(n)}</span>${esc(n)}</td><td style="width:90px">${tam(a.tam)}</td>
      <td class="acc" style="width:170px">${botonRelator(a.ruta)}<button title="Descargar" data-bajar="${esc(a.ruta)}">⬇️</button><button title="Renombrar" data-ren="${esc(a.ruta)}">✏️</button><button title="Borrar" data-borrar="${esc(a.ruta)}">🗑️</button></td></tr>`;}).join("")}</tbody></table>`
      : (c==="pdfs" && ((datos.enlaces||{})[cod]||[]).length ? "" : `<div class="nota" style="margin:0">Sin archivos.</div>`);
    const enl = c==="pdfs" ? ((datos.enlaces||{})[cod]||[]) : [];
    if(enl.length) html += `<div class="nota" style="margin:8px 0 4px;font-weight:600;color:#1e40af">🔗 Enlazada a la fuente oficial</div><table><tbody>${enl.map(e=>`<tr class="fila"><td class="nombre"><a href="${esc(e.url)}" target="_blank" rel="noopener" style="color:#1e40af">🔗 ${esc(e.titulo||e.url)}</a>${e.alcance?`<div class="nota" style="margin:0">${esc(e.alcance)}</div>`:""}</td><td style="width:190px;color:#64748b;white-space:nowrap;font-size:12px">${esc(e.boe||"")}</td></tr>`).join("")}</tbody></table>`;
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
// ---------- relator
const TIPOS_TEXTO = ["Resumen","Normativa","Esquema","Diagramas"];
const esPdfRelatable = r => /^materiales\/(comunes|especificas)\/resumenes\/[^/]+\.pdf$/i.test(r);
function rutaAudio(r){
  const m = r.match(/^materiales\/(comunes|especificas)\/[^/]+\/([^/]+)\.pdf$/i); let b = m[2];
  const p = b.lastIndexOf("_"); if(p>0 && TIPOS_TEXTO.includes(b.slice(p+1))) b = b.slice(0,p);
  return `materiales/${m[1]}/audios/${b}_Audio.mp3`;
}
const existe = r => datos.archivos.some(a=>a.ruta===r);
function botonRelator(r){
  if(!esPdfRelatable(r)) return "";
  const tiene = existe(rutaAudio(r));
  return `<button title="${tiene?"Ya tiene audio: volver a generarlo":"Generar audio con voz"}" data-relator="${esc(r)}">${tiene?"🔁":"🎙️"}</button>`;
}
const ajustes = () => ({voz: localStorage.relVoz||"alvaro", velocidad: localStorage.relVel||"auto"});
async function encolar(rutas, sobrescribir){
  try{
    const j = await api("POST","/api/relator",JSON.stringify({rutas, sobrescribir, ...ajustes()}));
    if(j.encolados) aviso(`🎙️ ${j.encolados} audio(s) en preparación. Cada uno tarda 1–2 minutos.`);
    if(j.omitidos.length) aviso("No se generan:\n"+j.omitidos.slice(0,8).join("\n")+(j.omitidos.length>8?"\n…":""));
    verCola();
  }catch(e){ aviso(e.message,true); }
}
async function relatorUno(r){
  const n = r.split("/").pop(), tiene = existe(rutaAudio(r));
  if(tiene && !confirm(`«${n}» ya tiene audio.\n¿Quieres generarlo de nuevo y reemplazarlo?`)) return;
  await encolar([r], tiene);
}
let vistos = new Set(), ocultos = new Set(), temporizador = null;
async function verCola(){
  clearTimeout(temporizador);
  let j; try{ j = await api("GET","/api/relator"); }catch(e){ return; }
  const ts = j.trabajos.filter(t=>!ocultos.has(t.id));
  const caja = $("#cola");
  caja.style.display = ts.length ? "block" : "none";
  caja.querySelector(".lista").innerHTML = ts.slice().reverse().map(t=>{
    const ic = {"en cola":"⏳", trabajando:"🎙️", hecho:"✅", error:"⚠️"}[t.estado];
    return `<div class="trab ${t.estado}"><b>${ic} ${esc(t.destino.split("/").pop())}</b><span>${esc(t.mensaje)}</span></div>`;}).join("");
  let nuevos = false;
  for(const t of j.trabajos){ if(t.estado==="hecho" && !vistos.has(t.id)){ vistos.add(t.id); nuevos = true; } }
  if(nuevos) cargar();
  if(j.trabajos.some(t=>t.estado==="en cola"||t.estado==="trabajando")) temporizador = setTimeout(verCola, 2000);
}
async function abrirRelator(){
  const dlg = $("#dlgRelator");
  try{ const j = await api("GET","/api/relator");
    $("#rVoz").innerHTML = Object.entries(j.voces).map(([k,v])=>`<option value="${k}">${esc(v)}</option>`).join(""); }catch(e){}
  const a = ajustes(); $("#rVoz").value = a.voz; $("#rVel").value = a.velocidad;
  const expos = datos.archivos.map(a=>a.ruta).filter(r=>esPdfRelatable(r) && /_(Exposicion_Oral|Desarrollo)_/.test(r)).sort();
  const cod = r => r.split("/").pop().slice(0,4).toUpperCase();
  $("#rLista").innerHTML = expos.map(r=>{ const tiene = existe(rutaAudio(r)), c = cod(r);
    return `<label style="display:flex;gap:8px;align-items:center;margin:3px 0;color:#0f172a;font-weight:400">
      <input type="checkbox" data-r="${esc(r)}" style="width:auto" ${tiene?"":"checked"}>
      <b style="min-width:42px">${c}</b><span style="flex:1;color:#475569">${esc(cortar(tituloTema(c),60))}</span>
      <span title="${tiene?"Ya tiene audio":"Sin audio"}">${tiene?"🔊":"—"}</span></label>`; }).join("");
  const cajas = () => [...$("#rLista").querySelectorAll("input[data-r]")];
  const info = ()=>{ const m = cajas().filter(x=>x.checked), rehacer = m.filter(x=>existe(rutaAudio(x.dataset.r))).length;
    $("#rInfo").textContent = `${expos.length} temas maquetados · ${expos.filter(r=>!existe(rutaAudio(r))).length} sin audio · marcados ${m.length}` + (rehacer? ` (${rehacer} se regrabarán)`:""); };
  $("#rLista").onchange = info;
  $("#rSin").onclick = ()=>{ cajas().forEach(x=>x.checked = !existe(rutaAudio(x.dataset.r))); info(); };
  $("#rTodos").onclick = ()=>{ cajas().forEach(x=>x.checked = true); info(); };
  $("#rNinguno").onclick = ()=>{ cajas().forEach(x=>x.checked = false); info(); };
  $("#rCodigos").value = "";
  $("#rCodigos").onkeydown = e=>{ if(e.key!=="Enter") return; e.preventDefault();
    const pedidos = ($("#rCodigos").value.toUpperCase().match(/[CE]\s*0*\d{1,3}/g)||[]).map(x=>{ const n=x.replace(/\s/g,""); return n[0]+String(parseInt(n.slice(1))).padStart(3,"0"); });
    const hallados = new Set();
    cajas().forEach(x=>{ if(pedidos.includes(cod(x.dataset.r))){ x.checked = true; hallados.add(cod(x.dataset.r)); } });
    const faltan = pedidos.filter(p=>!hallados.has(p));
    if(faltan.length) aviso("Sin resumen maquetado: "+faltan.join(", "), true);
    $("#rCodigos").value = ""; info(); };
  info();
  $("#rVoz").onchange = ()=>{ localStorage.relVoz = $("#rVoz").value; };
  $("#rVel").onchange = ()=>{ localStorage.relVel = $("#rVel").value; };
  dlg.onclose = ()=>{ if(dlg.returnValue!=="todas") return;
    const rutas = cajas().filter(x=>x.checked).map(x=>x.dataset.r);
    if(!rutas.length){ aviso("No has marcado ningún tema."); return; }
    const rehacer = rutas.filter(r=>existe(rutaAudio(r)));
    if(rehacer.length && !confirm(`${rehacer.length} de los temas marcados ya tienen audio (${rehacer.slice(0,6).map(cod).join(", ")}${rehacer.length>6?"…":""}).\n¿Generarlos de nuevo y reemplazarlos?`)) return;
    encolar(rutas, rehacer.length>0); };
  dlg.showModal();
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
  const t = e.target.closest("[data-relator],[data-ir],[data-bajar],[data-ren],[data-borrar],[data-tema],[data-volver],[data-bloque],[data-subir-cat]");
  if(!t) return;
  if(t.dataset.relator){ relatorUno(t.dataset.relator); }
  else if(t.dataset.ir){ actual=t.dataset.ir; pintar(); }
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
$("#botonRelator").onclick=()=>{ if(datos) abrirRelator(); };
$("#cerrarCola").onclick=async()=>{ try{ const j=await api("GET","/api/relator");
  j.trabajos.filter(t=>t.estado==="hecho"||t.estado==="error").forEach(t=>ocultos.add(t.id)); }catch(e){} verCola(); };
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
verCola();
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
    Gestor.relator = Relator(gh)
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
