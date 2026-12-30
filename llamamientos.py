"""Documentos oficiales que sube el administrador desde la app (llamamientos, listas, plantillas...).

- Se guardan en el almacén de datos, en ``seguimiento/<fase>/``, con un índice en ``seguimiento/indice.json``.
  Son documentos públicos, pero así no hace falta tocar el repositorio de la app (ni redesplegarla).
- Al subir un PDF, se lee el texto y se buscan la fase, el día, la hora y la sede. El administrador lo revisa y,
  al confirmar, la fecha pasa a la cuenta atrás como «oficial», con la sede y su enlace a Google Maps.
"""
import io
import re
import uuid
from datetime import date, datetime, time
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

import streamlit as st

import almacen

ZONA = ZoneInfo("Europe/Madrid")
INDICE = "seguimiento/indice.json"
MAX_MB = 15
MESES = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                     "septiembre", "octubre", "noviembre", "diciembre"], 1)}


# ---------------------------------------------------------------- índice de documentos subidos
@st.cache_data(ttl=300, show_spinner=False)
def _indice():
    datos, _ = almacen.leer_json(INDICE, [])
    return datos or []


def subidos(fase=None):
    """Documentos subidos desde la app (los más recientes primero), de una fase o de todas."""
    return sorted([d for d in _indice() if fase is None or d.get("fase") == fase], key=lambda d: d["fecha"], reverse=True)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=20)
def contenido(ruta):
    return almacen.leer_fichero(ruta)


def es_reciente(doc, dias=7):
    try:
        return (datetime.now(ZONA) - datetime.fromisoformat(doc["fecha"]).replace(tzinfo=ZONA)).days < dias
    except Exception:
        return False


def mostrar(doc, alto=700, key=""):
    """Descarga y vista de un documento subido."""
    datos = contenido(doc["ruta"])
    if not datos:
        st.warning("No se ha podido abrir el documento.")
        return
    st.download_button("Descargar PDF", data=datos, file_name=doc["nombre"], mime="application/pdf",
                       icon=":material/download:", key=f"dl_seg_{doc['id']}{key}")
    try:
        st.pdf(datos, height=alto)
    except Exception:
        pass


# ---------------------------------------------------------------- lectura del PDF
def texto_pdf(datos):
    from pypdf import PdfReader
    try:
        lector = PdfReader(io.BytesIO(datos))
        return "\n".join((p.extract_text() or "") for p in lector.pages[:12])
    except Exception:
        return ""


def _fechas(texto):
    """[(fecha, posición)] en orden de aparición: «27 de marzo de 2027», «sábado, 27 de marzo de 2027», «27/03/2027»."""
    salida = []
    for m in re.finditer(r"(\d{1,2})\s+de\s+(" + "|".join(MESES) + r")\s+(?:de|del)\s+(\d{4})", texto, re.I):
        try:
            salida.append((date(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1))), m.start()))
        except ValueError:
            pass
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", texto):
        try:
            salida.append((date(int(m.group(3)), int(m.group(2)), int(m.group(1))), m.start()))
        except ValueError:
            pass
    return sorted(salida, key=lambda x: x[1])


def _hora(texto, desde=0):
    """La primera hora después de ``desde``: «a las 10:00 horas», «10.30 h», «9 horas»."""
    trozo = texto[desde:desde + 600]
    m = (re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\s*(?:h\b|horas)", trozo, re.I)
         or re.search(r"a\s+las\s+([01]?\d|2[0-3])[:.]([0-5]\d)", trozo, re.I)
         or re.search(r"a\s+las\s+([01]?\d|2[0-3])\s+horas", trozo, re.I))
    if not m:
        return None
    return time(int(m.group(1)), int(m.group(2)) if m.lastindex and m.lastindex >= 2 else 0)


def _sede(texto, desde=0):
    """La dirección del examen: se busca la calle (avenida, paseo…) más cercana después de la fecha y se toma la
    frase desde el «en la…» que la precede hasta el punto."""
    plano = re.sub(r"\s+", " ", texto)
    desde = len(re.sub(r"\s+", " ", texto[:desde]))
    pistas = r"\b(?:calle|c/|avenida|avda\.?|paseo|plaza|pza\.?|ronda|carretera|glorieta|campus|camino|muelle)\b"
    candidatas = [m for m in re.finditer(pistas, plano, re.I)]
    if not candidatas:
        return ""
    m = next((c for c in candidatas if c.start() >= desde), candidatas[0])
    antes = plano[max(0, m.start() - 220):m.start()]
    inicios = list(re.finditer(r"\b(?:en\s+(?:la|el|los|las)\s+|en\s+|sede[:\s]+|lugar[:\s]+)", antes, re.I))
    ini = (m.start() - len(antes) + inicios[-1].end()) if inicios else m.start()
    fin = re.search(r"\.(?:\s+[A-ZÁÉÍÓÚ]|\s*$)|;", plano[m.end():m.end() + 200])
    sede = plano[ini:m.end() + (fin.start() if fin else 160)].strip(" ,:")
    sede = re.sub(r"^(?:de\s+la|del|de)\s+", "", sede, flags=re.I)
    return sede[:220]


def _mas_cercana(bajo, pos, fases, ventana=400):
    """La fase cuya palabra clave aparece más cerca, antes de ``pos``."""
    trozo = bajo[max(0, pos - ventana):pos]
    mejor, donde = None, -1
    for f, claves in fases.items():
        for c in claves:
            i = trozo.rfind(c)
            if i > donde:
                mejor, donde = f, i
    return mejor


def interpretar(texto, fases):
    """Propuesta de {fase, fecha, hora, sede} a partir del texto. ``fases``: {id: [palabras clave]}."""
    texto = re.sub(r"\s+", " ", texto)  # el PDF parte las frases en renglones: «primer\nejercicio»
    bajo = texto.lower()
    puntos = {f: sum(bajo.count(p) for p in claves) for f, claves in fases.items()}
    fase = max(puntos, key=puntos.get) if any(puntos.values()) else None
    fechas = _fechas(texto)
    # la fecha del examen suele ir junto a «se celebrará» / «tendrá lugar» / «convoca»; si no, la más tardía
    elegida = None
    for clave in ("celebrar", "tendrá lugar", "tendra lugar", "convoca", "realizará", "realizara"):
        i = bajo.find(clave)
        if i >= 0:
            despues = [f for f in fechas if f[1] >= i]
            if despues:
                elegida = despues[0]
                break
    if not elegida and fechas:
        elegida = max(fechas, key=lambda f: f[0])
    # ¿de qué es esa fecha? Lo dice lo más cercano antes de ella («…para la realización del segundo ejercicio, el día…»)
    fase_fecha = (_mas_cercana(bajo, elegida[1], fases) or fase) if elegida else fase
    # el documento es de esa misma fase, salvo que sea una lista de admitidos (que anuncia el examen siguiente)
    cabeza = bajo[:350]
    if "admitidos y excluidos" in cabeza or "admitidas y excluidas" in cabeza:
        fase = next((f for f, c in fases.items() if "admitidos" in c), fase)
    elif fase_fecha:
        fase = fase_fecha
    return {"fase": fase, "fase_fecha": fase_fecha, "fecha": elegida[0] if elegida else None,
            "hora": _hora(texto, elegida[1]) if elegida else _hora(texto),
            "sede": _sede(texto, elegida[1] if elegida else 0)}


# ---------------------------------------------------------------- enlaces
def enlace_maps(sede):
    return "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": sede}) if sede else ""


def enlace_calendario(titulo, inicio_iso, sede="", horas=3):
    """Enlace para añadir el examen a Google Calendar (hora de Madrid)."""
    if not inicio_iso:
        return ""
    ini = datetime.fromisoformat(inicio_iso)
    fin = ini.replace(hour=min(23, ini.hour + horas))
    fechas = f"{ini:%Y%m%dT%H%M%S}/{fin:%Y%m%dT%H%M%S}"
    return ("https://calendar.google.com/calendar/render?action=TEMPLATE&text=" + quote(titulo) + "&dates=" + fechas
            + "&ctz=Europe/Madrid" + ("&location=" + quote(sede) if sede else ""))


# ---------------------------------------------------------------- panel del administrador
def _limpio(nombre):
    return (re.sub(r"[^A-Za-z0-9._-]+", "_", nombre).strip("._") or "documento.pdf")[-90:]


def panel_admin(fases, hitos, guardar_hito):
    """Subida de un documento oficial con lectura automática.

    fases: {id_fase: (nombre, [palabras clave], id_hito o None)}
    hitos: {id_hito: nombre}
    guardar_hito(id_hito, {"fecha": iso, "tipo": "oficial", "sede": ..., "doc": nombre}) -> bool
    """
    with st.expander("Subir un documento oficial (administración)", icon=":material/upload_file:"):
        if not almacen.admite_ficheros():
            st.warning("Sin el repositorio privado de datos configurado no se pueden subir documentos.")
            return
        st.caption("Sube el PDF tal cual se publica (llamamiento, lista de admitidos, plantilla, aprobados…). Lo leo y "
                   "te propongo la fase, el día, la hora y la sede; revisa la propuesta antes de guardar.")
        fichero = st.file_uploader("PDF oficial", type=["pdf"], key=f"seg_pdf_{st.session_state.get('seg_n', 0)}")
        if not fichero:
            st.session_state.pop("seg_prop", None)
            return
        datos = fichero.getvalue()
        if len(datos) > MAX_MB * 1024 * 1024:
            st.error(f"El PDF pasa de {MAX_MB} MB.")
            return
        huella = f"{fichero.name}:{len(datos)}"
        if st.session_state.get("seg_prop", {}).get("huella") != huella:
            texto = texto_pdf(datos)
            prop = interpretar(texto, {f: v[1] for f, v in fases.items()})
            st.session_state["seg_prop"] = {"huella": huella, **prop, "leido": bool(texto.strip())}
        prop = st.session_state["seg_prop"]
        if not prop["leido"]:
            st.warning("No he podido leer el texto del PDF (¿es un escaneo?). Rellena tú los datos.")
        else:
            encontrado = [x for x, v in (("la fase", prop["fase"]), ("el día", prop["fecha"]), ("la hora", prop["hora"]),
                                         ("la sede", prop["sede"])) if v]
            st.info("He encontrado " + (", ".join(encontrado) if encontrado else "poca cosa") + ". Revísalo:",
                    icon=":material/auto_awesome:")
        with st.form("form_seg"):
            ids = list(fases)
            fase = st.selectbox("Fase del proceso", ids, format_func=lambda f: fases[f][0],
                                index=ids.index(prop["fase"]) if prop["fase"] in ids else 0)
            con_hito = [f for f in ids if fases[f][2]]
            guia = prop.get("fase_fecha") if prop.get("fase_fecha") in con_hito else (fase if fase in con_hito else None)
            fijar = st.checkbox("Poner una fecha en la cuenta atrás como oficial", value=bool(prop["fecha"]))
            hito = st.selectbox("La fecha es de…", [fases[f][2] for f in con_hito],
                                format_func=lambda h: hitos.get(h, h),
                                index=[fases[f][2] for f in con_hito].index(fases[guia][2]) if guia else 0)
            c1, c2 = st.columns(2)
            dia = c1.date_input("Día", value=prop["fecha"] or date.today(), format="DD/MM/YYYY")
            hora = c2.time_input("Hora", value=prop["hora"] or time(9, 0))
            sede = st.text_input("Sede (dirección)", value=prop["sede"],
                                 help="Lo que se pondrá en Google Maps. Mejor con calle, número y ciudad.")
            if st.form_submit_button("Guardar el documento", type="primary", icon=":material/save:"):
                ident = uuid.uuid4().hex[:8]
                ruta = f"seguimiento/{fase}/{ident}_{_limpio(fichero.name)}"
                ok = almacen.subir_fichero(ruta, datos, "Seguimiento: documento oficial")
                if ok:
                    entrada = {"id": ident, "ruta": ruta, "nombre": fichero.name, "fase": fase,
                               "fecha": datetime.now(ZONA).strftime("%Y-%m-%dT%H:%M")}
                    ok = almacen.actualizar_json(INDICE, lambda l: (l or []) + [entrada], "Seguimiento: índice", [])
                if ok and fijar and hito:
                    ok = guardar_hito(hito, {"fecha": datetime.combine(dia, hora).strftime("%Y-%m-%dT%H:%M"),
                                             "tipo": "oficial", "sede": sede.strip(), "doc": fichero.name})
                if ok:
                    _indice.clear()
                    st.session_state.pop("seg_prop", None)
                    st.session_state["seg_n"] = st.session_state.get("seg_n", 0) + 1  # vacía el selector de fichero
                    st.toast("Documento guardado" + (" y fecha puesta en la cuenta atrás." if fijar and hito else "."),
                             icon="✅")
                    st.rerun()
                else:
                    st.error("No se ha podido guardar. Inténtalo de nuevo.")
        if hitos and prop.get("sede"):
            st.markdown(f"[Comprobar la sede en Google Maps]({enlace_maps(prop['sede'])})")


def gestion_subidos(fases):
    """Lista de lo subido, para borrar lo que se haya subido por error."""
    docs = subidos()
    if not docs:
        return
    with st.expander(f"Documentos subidos desde la app ({len(docs)})", icon=":material/folder_open:"):
        for d in docs:
            c1, c2 = st.columns([5, 1], vertical_alignment="center")
            c1.markdown(f"**{fases.get(d['fase'], (d['fase'],))[0]}** · {d['nombre']}  \n<small>subido el "
                        f"{d['fecha'][8:10]}/{d['fecha'][5:7]} a las {d['fecha'][11:16]}</small>", unsafe_allow_html=True)
            if c2.button("Quitar", key=f"quitar_seg_{d['id']}", width="stretch"):
                st.session_state["seg_quitar"] = d["id"]
            if st.session_state.get("seg_quitar") == d["id"]:
                st.warning(f"¿Quitar «{d['nombre']}»? Dejará de verse en la app.")
                b1, b2, _ = st.columns([1, 1, 3])
                if b1.button("Sí, quitar", key=f"si_seg_{d['id']}", type="primary"):
                    almacen.borrar_fichero(d["ruta"], "Seguimiento: quitar documento")
                    almacen.actualizar_json(INDICE, lambda l, i=d["id"]: [x for x in (l or []) if x.get("id") != i],
                                            "Seguimiento: índice", [])
                    _indice.clear()
                    st.session_state.pop("seg_quitar", None)
                    st.rerun()
                if b2.button("Cancelar", key=f"no_seg_{d['id']}"):
                    st.session_state.pop("seg_quitar", None)
                    st.rerun()
