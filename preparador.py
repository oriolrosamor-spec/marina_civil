"""«Mi preparador»: plan personal hasta el examen, metas diarias y semanales,
cómo vamos (nota estimada frente a los cortes reales), sugerencias y simulacros.

Todo se calcula a partir de lo que ya guarda la plataforma (notas y fallos de cada
usuario) más un pequeño archivo de plan por usuario: datos/plan_<usuario>.json.
"""

import json
import random
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

import almacen
from comun import BASE_DIR, cabecera, barra_progreso, BLOQUES, MAT_DIR, ZONA, inventario, tema_desde_codigo, titulo_corto
from estadisticas import _firma as firma_examenes
from estadisticas import _tabla_temas
from motor_test import id_pregunta, renderizar_test
from progreso import cargar_fallos, cargar_historial, usuario_id
from sinceridad import NIVELES, POR_DEFECTO, frase, img as img_personaje, nivel_valido

try:  # la del cronograma de la página Convocatoria, que el administrador fija cuando es oficial
    from cronograma import fecha_primer_ejercicio
    FECHA_EXAMEN_ESTIMADA = fecha_primer_ejercicio() or date(2027, 3, 27)
except Exception:
    FECHA_EXAMEN_ESTIMADA = date(2027, 3, 27)  # convocatoria publicada el 11/12/2026; máximo legal, 11/04/2027
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
REPARTO_FASES = {"cero": (0.60, 0.25), "repaso": (0.40, 0.40)}  # 1.ª vuelta, 2.ª vuelta; el resto, simulacros
NOTA_TEMA_OK = 12  # sobre 20, para dar por bueno el test de un tema en el día
ETIQUETA_SIMULACRO = "Simulacro"
ETIQUETA_OFICIALES = "Preguntas del día"


# ====================================================================== capitanito (pixel art, a juego con el avatar del autor)
CAPITAN_SVG = """
<svg class="capi" viewBox="0 0 32 32" shape-rendering="crispEdges" xmlns="http://www.w3.org/2000/svg" aria-label="Capitanito con gafas y prismáticos">
  <rect x="10" y="1" width="12" height="1" fill="#f4f5f0"/>
  <rect x="8" y="2" width="16" height="1" fill="#f4f5f0"/>
  <rect x="7" y="3" width="8" height="1" fill="#f4f5f0"/>
  <rect x="15" y="3" width="2" height="1" fill="#c8962e"/>
  <rect x="17" y="3" width="8" height="1" fill="#f4f5f0"/>
  <rect x="7" y="4" width="7" height="1" fill="#f4f5f0"/>
  <rect x="14" y="4" width="1" height="1" fill="#c8962e"/>
  <rect x="15" y="4" width="2" height="1" fill="#f4f5f0"/>
  <rect x="17" y="4" width="1" height="1" fill="#c8962e"/>
  <rect x="18" y="4" width="7" height="1" fill="#f4f5f0"/>
  <rect x="7" y="5" width="8" height="1" fill="#f4f5f0"/>
  <rect x="15" y="5" width="2" height="1" fill="#c8962e"/>
  <rect x="17" y="5" width="8" height="1" fill="#f4f5f0"/>
  <rect x="7" y="6" width="7" height="1" fill="#f4f5f0"/>
  <rect x="14" y="6" width="4" height="1" fill="#c8962e"/>
  <rect x="18" y="6" width="7" height="1" fill="#f4f5f0"/>
  <rect x="7" y="7" width="8" height="1" fill="#d6dbe0"/>
  <rect x="15" y="7" width="2" height="1" fill="#c8962e"/>
  <rect x="17" y="7" width="8" height="1" fill="#d6dbe0"/>
  <rect x="7" y="8" width="18" height="1" fill="#0b2e59"/>
  <rect x="7" y="9" width="18" height="1" fill="#0b2e59"/>
  <rect x="6" y="10" width="20" height="1" fill="#1a1a1a"/>
  <rect x="8" y="11" width="2" height="1" fill="#6b3e26"/>
  <rect x="10" y="11" width="12" height="1" fill="#f6c9a0"/>
  <rect x="22" y="11" width="2" height="1" fill="#6b3e26"/>
  <rect x="8" y="12" width="1" height="1" fill="#6b3e26"/>
  <rect x="9" y="12" width="14" height="1" fill="#f6c9a0"/>
  <rect x="23" y="12" width="1" height="1" fill="#6b3e26"/>
  <rect x="8" y="13" width="1" height="1" fill="#6b3e26"/>
  <rect x="9" y="13" width="14" height="1" fill="#1a1a1a"/>
  <rect x="23" y="13" width="1" height="1" fill="#6b3e26"/>
  <rect x="8" y="14" width="1" height="1" fill="#f6c9a0"/>
  <rect x="9" y="14" width="1" height="1" fill="#1a1a1a"/>
  <rect x="10" y="14" width="4" height="1" fill="#cfe6f5"/>
  <rect x="14" y="14" width="1" height="1" fill="#1a1a1a"/>
  <rect x="15" y="14" width="2" height="1" fill="#f6c9a0"/>
  <rect x="17" y="14" width="1" height="1" fill="#1a1a1a"/>
  <rect x="18" y="14" width="4" height="1" fill="#cfe6f5"/>
  <rect x="22" y="14" width="1" height="1" fill="#1a1a1a"/>
  <rect x="23" y="14" width="1" height="1" fill="#f6c9a0"/>
  <rect x="8" y="15" width="1" height="1" fill="#f6c9a0"/>
  <rect x="9" y="15" width="1" height="1" fill="#1a1a1a"/>
  <rect x="10" y="15" width="4" height="1" fill="#cfe6f5"/>
  <rect x="14" y="15" width="1" height="1" fill="#1a1a1a"/>
  <rect x="15" y="15" width="2" height="1" fill="#f6c9a0"/>
  <rect x="17" y="15" width="1" height="1" fill="#1a1a1a"/>
  <rect x="18" y="15" width="4" height="1" fill="#cfe6f5"/>
  <rect x="22" y="15" width="1" height="1" fill="#1a1a1a"/>
  <rect x="23" y="15" width="1" height="1" fill="#f6c9a0"/>
  <rect x="8" y="16" width="1" height="1" fill="#f6c9a0"/>
  <rect x="9" y="16" width="6" height="1" fill="#1a1a1a"/>
  <rect x="15" y="16" width="2" height="1" fill="#f6c9a0"/>
  <rect x="17" y="16" width="6" height="1" fill="#1a1a1a"/>
  <rect x="23" y="16" width="1" height="1" fill="#f6c9a0"/>
  <rect x="8" y="17" width="1" height="1" fill="#f6c9a0"/>
  <rect x="9" y="17" width="1" height="1" fill="#f4a3a3"/>
  <rect x="10" y="17" width="12" height="1" fill="#f6c9a0"/>
  <rect x="22" y="17" width="1" height="1" fill="#f4a3a3"/>
  <rect x="23" y="17" width="1" height="1" fill="#f6c9a0"/>
  <rect x="8" y="18" width="5" height="1" fill="#f6c9a0"/>
  <rect x="13" y="18" width="6" height="1" fill="#c0605a"/>
  <rect x="19" y="18" width="5" height="1" fill="#f6c9a0"/>
  <rect x="9" y="19" width="6" height="1" fill="#f6c9a0"/>
  <rect x="15" y="19" width="2" height="1" fill="#c0605a"/>
  <rect x="17" y="19" width="6" height="1" fill="#f6c9a0"/>
  <rect x="10" y="20" width="2" height="1" fill="#e3ad84"/>
  <rect x="12" y="20" width="8" height="1" fill="#f6c9a0"/>
  <rect x="20" y="20" width="2" height="1" fill="#e3ad84"/>
  <rect x="9" y="21" width="5" height="1" fill="#0b2e59"/>
  <rect x="14" y="21" width="4" height="1" fill="#ffffff"/>
  <rect x="18" y="21" width="5" height="1" fill="#0b2e59"/>
  <rect x="7" y="22" width="8" height="1" fill="#0b2e59"/>
  <rect x="15" y="22" width="2" height="1" fill="#ffffff"/>
  <rect x="17" y="22" width="8" height="1" fill="#0b2e59"/>
  <rect x="6" y="23" width="20" height="1" fill="#0b2e59"/>
  <rect x="6" y="24" width="9" height="1" fill="#0b2e59"/>
  <rect x="15" y="24" width="2" height="1" fill="#f2b705"/>
  <rect x="17" y="24" width="9" height="1" fill="#0b2e59"/>
  <rect x="6" y="25" width="20" height="1" fill="#0b2e59"/>
  <rect x="6" y="26" width="9" height="1" fill="#0b2e59"/>
  <rect x="15" y="26" width="2" height="1" fill="#f2b705"/>
  <rect x="17" y="26" width="9" height="1" fill="#0b2e59"/>
  <rect x="6" y="27" width="20" height="1" fill="#0b2e59"/>
  <rect x="6" y="28" width="20" height="1" fill="#0b2e59"/>
  <rect x="6" y="29" width="20" height="1" fill="#0b2e59"/>
  <rect x="6" y="30" width="20" height="1" fill="#0b2e59"/>
  <rect x="6" y="31" width="20" height="1" fill="#0b2e59"/>
  <rect x="9" y="12" width="6" height="1" fill="#26303b"/>
  <rect x="17" y="12" width="6" height="1" fill="#26303b"/>
  <rect x="8" y="13" width="2" height="1" fill="#26303b"/>
  <rect x="10" y="13" width="4" height="1" fill="#60a5fa"/>
  <rect x="14" y="13" width="4" height="1" fill="#26303b"/>
  <rect x="18" y="13" width="4" height="1" fill="#60a5fa"/>
  <rect x="22" y="13" width="2" height="1" fill="#26303b"/>
  <rect x="8" y="14" width="2" height="1" fill="#26303b"/>
  <rect x="10" y="14" width="1" height="1" fill="#60a5fa"/>
  <rect x="11" y="14" width="1" height="1" fill="#ffffff"/>
  <rect x="12" y="14" width="2" height="1" fill="#60a5fa"/>
  <rect x="14" y="14" width="4" height="1" fill="#26303b"/>
  <rect x="18" y="14" width="1" height="1" fill="#60a5fa"/>
  <rect x="19" y="14" width="1" height="1" fill="#ffffff"/>
  <rect x="20" y="14" width="2" height="1" fill="#60a5fa"/>
  <rect x="22" y="14" width="2" height="1" fill="#26303b"/>
  <rect x="8" y="15" width="2" height="1" fill="#26303b"/>
  <rect x="10" y="15" width="4" height="1" fill="#60a5fa"/>
  <rect x="14" y="15" width="4" height="1" fill="#26303b"/>
  <rect x="18" y="15" width="4" height="1" fill="#60a5fa"/>
  <rect x="22" y="15" width="2" height="1" fill="#26303b"/>
  <rect x="9" y="16" width="6" height="1" fill="#26303b"/>
  <rect x="17" y="16" width="6" height="1" fill="#26303b"/>
  <rect x="4" y="18" width="3" height="11" fill="#0b2e59"/>
  <rect x="25" y="18" width="3" height="11" fill="#0b2e59"/>
  <rect x="6" y="15" width="3" height="3" fill="#f6c9a0"/>
  <rect x="23" y="15" width="3" height="3" fill="#f6c9a0"/>
  <g class="brillo">
  <rect x="11" y="14" width="1" height="1" fill="#ffffff"/>
  <rect x="21" y="14" width="1" height="1" fill="#ffffff"/>
  </g>
</svg>
"""

ESTILO_CAPITAN = """
<style>
.capi-wrap{display:flex;gap:14px;align-items:flex-start;margin:4px 0 14px 0}
.capi{width:96px;min-width:96px;height:auto;animation:capi-bob 3.2s ease-in-out infinite}
.capi .brillo{animation:capi-brillo 2.6s ease-in-out infinite}
@keyframes capi-bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}
@keyframes capi-brillo{0%,70%,100%{opacity:1}80%{opacity:.15}}
.capi-bocadillo{position:relative;background:#f1f5fb;border:1px solid #d6e2f2;border-radius:14px;padding:12px 16px;
  color:#0b2e59;font-size:.97rem;line-height:1.45;flex:1}
.capi-bocadillo:before{content:"";position:absolute;left:-9px;top:26px;border-width:8px 9px 8px 0;border-style:solid;
  border-color:transparent #d6e2f2 transparent transparent}
.capi-bocadillo b.capi-nombre{display:block;font-size:.8rem;letter-spacing:.04em;text-transform:uppercase;color:#1b64be;margin-bottom:4px}
.capi-bocadillo ul{margin:.3rem 0 0 1.1rem;padding:0}
@media (prefers-reduced-motion: reduce){.capi,.capi .brillo{animation:none}}
</style>
"""


def capitan(frases, saludo=None, nivel=None):
    """El personaje del preparador con su bocadillo. Sin nivel (sin plan aún), el capitanito de siempre."""
    cuerpo = f"<p style='margin:0'>{saludo}</p>" if saludo else ""
    if frases:
        cuerpo += "<ul>" + "".join(f"<li>{f}</li>" for f in frases) + "</ul>"
    if nivel:
        nivel = nivel_valido(nivel)
        figura = f'<div class="capi">{img_personaje(nivel, 96)}</div>'
        nombre = f'{NIVELES[nivel]["nombre"]} <span style="color:#8a93a0;font-weight:600">· {NIVELES[nivel]["nivel"].lower()}</span>'
    else:
        figura, nombre = CAPITAN_SVG, "El capitán"
    st.markdown(
        ESTILO_CAPITAN + f'<div class="capi-wrap">{figura}<div class="capi-bocadillo">'
        f'<b class="capi-nombre">{nombre}</b>{cuerpo}</div></div>',
        unsafe_allow_html=True,
    )


def _nivel(plan):
    return nivel_valido((plan or {}).get("sinceridad"))


def selector_sinceridad(actual, key):
    """Las tres fichas de personaje y el selector. Devuelve el nivel elegido."""
    cols = st.columns(3)
    for col, (nv, p) in zip(cols, (("baja", NIVELES["baja"]), ("media", NIVELES["media"]), ("alta", NIVELES["alta"]))):
        marco = "2px solid #b8892d" if nv == actual else "1px solid #e1e4e8"
        col.markdown(f'<div style="text-align:center;border:{marco};border-radius:14px;padding:.7rem .5rem;'
                     f'background:#fbfcfe;min-height:15rem">{img_personaje(nv, 92)}<br><b style="color:#0b2e59">'
                     f'{p["nombre"]}</b><br><small style="color:#b8892d;font-weight:700;letter-spacing:.06em;'
                     f'text-transform:uppercase">{p["nivel"]}</small><br><small>{p["lema"]}</small></div>',
                     unsafe_allow_html=True)
    return st.segmented_control("¿Quién te prepara?", ["baja", "media", "alta"], default=actual, key=key,
                                format_func=lambda n: NIVELES[n]["nombre"], label_visibility="collapsed") or actual


# ====================================================================== datos
def _hoy():
    return datetime.now(ZONA).date()


def _ruta_plan(uid):
    return f"datos/plan_{uid}.json"


def cargar_plan():
    uid = usuario_id()
    if not uid:
        return None
    if "cache_plan" not in st.session_state:
        datos, _ = almacen.leer_json(_ruta_plan(uid), {})
        st.session_state["cache_plan"] = datos or {}
    return st.session_state["cache_plan"] or None


def _guardar_plan(mutar):
    uid = usuario_id()
    ok = almacen.actualizar_json(_ruta_plan(uid), mutar, "Plan del preparador", {})
    st.session_state.pop("cache_plan", None)
    return ok


def _fecha_registro(r):
    try:
        return datetime.strptime(r["fecha"], "%d/%m/%Y %H:%M").date()
    except (KeyError, ValueError):
        return None


def _temas_orden():
    """Temario en orden de estudio: específicas en orden, con un común intercalado cada ~6."""
    esp = [f"E{n:03d}" for n in range(1, BLOQUES["especificas"]["total"] + 1)]
    com = [f"C{n:03d}" for n in range(1, BLOQUES["comunes"]["total"] + 1)]
    cada = max(1, round(len(esp) / len(com)))
    orden, ic = [], 0
    for i, cod in enumerate(esp, 1):
        orden.append(cod)
        if i % cada == 0 and ic < len(com):
            orden.append(com[ic])
            ic += 1
    return orden + com[ic:]


@st.cache_data
def _pesos_examen(_firma):
    """Frecuencia de cada tema en el test oficial: {codigo: (preguntas, convocatorias, n_convocatorias)}."""
    df = _tabla_temas(_firma)
    n = int(df["Convocatorias"].max() or 1)
    return {r["Código"]: (int(r["Preguntas"]), int(r["Convocatorias"]), n) for _, r in df.iterrows()}


def _dias_estudio(plan):
    inicio = date.fromisoformat(plan["inicio"])
    examen = date.fromisoformat(plan["fecha_examen"])
    dias = set(plan.get("dias", list(range(6))))
    d, salida = inicio, []
    while d < examen:
        if d.weekday() in dias:
            salida.append(d)
        d += timedelta(days=1)
    return salida


@st.cache_data
def _calendario(plan_json, _firma):
    """Reparte el temario en los días de estudio. Devuelve {fecha_iso: [(fase, codigo, parte, partes)]}."""
    plan = json.loads(plan_json)
    dias = _dias_estudio(plan)
    if not dias:
        return {}, {}
    pesos = _pesos_examen(_firma)
    f1, f2 = REPARTO_FASES.get(plan.get("nivel", "cero"), REPARTO_FASES["cero"])
    n1 = max(1, round(len(dias) * f1))
    n2 = max(1, round(len(dias) * f2)) if len(dias) - n1 > 1 else 0
    fases = [("1.ª vuelta", dias[:n1]), ("2.ª vuelta", dias[n1:n1 + n2]), ("Simulacros", dias[n1 + n2:])]
    orden = _temas_orden()
    peso = {c: 0.8 + 0.6 * (pesos.get(c, (0, 0, 1))[1] / pesos.get(c, (0, 0, 1))[2]) for c in orden}
    agenda, limites = {}, {}
    for fase, dias_fase in fases[:2]:
        if not dias_fase:
            continue
        total = sum(peso.values())
        escala = len(dias_fase) / total
        acum = 0.0
        for cod in orden:
            a, b = acum * escala, (acum + peso[cod]) * escala
            acum += peso[cod]
            primeros = int(a)
            ultimos = max(primeros, int(b - 1e-9))
            partes = ultimos - primeros + 1
            for k, idx in enumerate(range(primeros, min(ultimos, len(dias_fase) - 1) + 1), 1):
                agenda.setdefault(dias_fase[idx].isoformat(), []).append((fase, cod, k, partes))
            limites.setdefault(fase, {})[cod] = dias_fase[min(ultimos, len(dias_fase) - 1)].isoformat()
    for d in fases[2][1]:
        agenda.setdefault(d.isoformat(), []).append(("Simulacros", "", 1, 1))
    return agenda, {f: [d.isoformat() for d in ds] for f, ds in fases} | {"_limites": limites}


def _estado_temas(historial, plan):
    """{codigo: {"notas": [..], "ultima": fecha, "estudiado": fecha}} a partir del historial y el plan."""
    estado = {}
    for r in historial:
        cod = r.get("tema", "")
        if not tema_desde_codigo(cod)[0]:
            continue
        e = estado.setdefault(cod, {"notas": [], "ultima": None, "estudiado": None})
        e["notas"].append(float(r.get("nota", 0)))
        f = _fecha_registro(r)
        if f and (not e["ultima"] or f > e["ultima"]):
            e["ultima"] = f
    for cod, f in (plan or {}).get("estudiados", {}).items():
        e = estado.setdefault(cod, {"notas": [], "ultima": None, "estudiado": None})
        e["estudiado"] = date.fromisoformat(f)
    return estado


def _dominio(e):
    if not e or (not e["notas"] and not e["estudiado"]):
        return "Sin empezar", 0.0
    if not e["notas"]:
        return "Estudiado, sin test", 0.0
    media = sum(e["notas"][-3:]) / len(e["notas"][-3:])
    if media >= 15:
        return "Dominado", media
    if media >= 10:
        return "Aprobado", media
    return "A reforzar", media


def _nota_estimada(estado, pesos):
    """Nota directa estimada sobre 100 en el test (25 comunes + 75 específicas), ponderando cada tema
    por lo que pregunta el Tribunal. Un tema sin test cuenta como dejado en blanco (0)."""
    total = 0.0
    for prefijo, n_preg in (("C", 25), ("E", 75)):
        temas = [c for c in pesos if c.startswith(prefijo)]
        w = {c: pesos[c][0] + 1 for c in temas}
        sw = sum(w.values())
        for c in temas:
            e = estado.get(c)
            s = (sum(e["notas"][-3:]) / len(e["notas"][-3:]) / 20) if e and e["notas"] else 0.0
            total += n_preg * w[c] / sw * s
    return total


def _cortes():
    ruta = BASE_DIR / "data" / "examenes.json"
    meta = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    cortes = {a: m["primer_ejercicio"]["nota_minima"] for a, m in meta.items()
              if m.get("primer_ejercicio", {}).get("nota_minima")}
    return dict(sorted(cortes.items(), reverse=True))


def _racha(historial, plan, hoy):
    activos = ({_fecha_registro(r) for r in historial}
               | {date.fromisoformat(f) for f in (plan or {}).get("estudiados", {}).values()}
               | {date.fromisoformat(f) for _, f in (plan or {}).get("lecturas", [])})
    activos.discard(None)
    d = hoy if hoy in activos else hoy - timedelta(days=1)
    n = 0
    while d in activos:
        n += 1
        d -= timedelta(days=1)
    return n, (max(activos) if activos else None)


def _nombre(cod):
    tipo, num = tema_desde_codigo(cod)
    return f"{cod} · {titulo_corto(tipo, num, 55)}" if tipo else cod


# ====================================================================== simulacros
def _anios_temario_actual():
    """Convocatorias cuyo examen es del temario vigente (las demás solo cuentan para estadísticas)."""
    ruta = BASE_DIR / "data" / "examenes.json"
    meta = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    return {a for a, m in meta.items() if m.get("temario_actual")}


@st.cache_data(ttl=600)
def _bolsas():
    """Preguntas para practicar por tema: {codigo: [(ruta_csv, id, origen), ...]}.

    Solo material del temario vigente: nuestros bancos (hechos sobre la norma actual) y los
    exámenes oficiales del mismo temario. Los exámenes antiguos solo sirven para estadísticas.
    """
    bolsas = {}
    vigentes = _anios_temario_actual()
    for (tipo, cod), mats in inventario().items():
        for ruta in mats.get("tests", []):
            try:
                df = pd.read_csv(ruta, encoding="utf-8-sig", dtype=str)
            except Exception:
                continue
            for texto in df.get("pregunta", []):
                if isinstance(texto, str):
                    bolsas.setdefault(cod, []).append((str(ruta), id_pregunta(texto), "propia"))
    for ruta in sorted((MAT_DIR / "examenes").glob("*/EX*_1_Test.csv")):
        if ruta.parent.name not in vigentes:
            continue
        df = pd.read_csv(ruta, encoding="utf-8-sig", dtype=str)
        for _, f in df.iterrows():
            if isinstance(f.get("tema"), str) and f["tema"]:
                bolsas.setdefault(f["tema"], []).append((str(ruta), id_pregunta(f["pregunta"]), "oficial"))
    return bolsas


def _generar_simulacro(semilla, pesos):
    """25 comunes + 75 específicas, como mucho una o dos por tema y en el orden del temario.
    Cuando el tema tiene preguntas del examen oficial del temario vigente, la mitad aproximada sale de ahí."""
    rnd = random.Random(semilla)
    bolsas = _bolsas()
    elegidas = []
    for prefijo, n in (("C", 25), ("E", 75)):
        temas = [c for c in sorted(pesos) if c.startswith(prefijo) and bolsas.get(c)]
        if not temas:
            continue
        cupo = {c: 0 for c in temas}
        if len(temas) >= n:  # específicas: muestreo ponderado sin repetición
            pool = temas[:]
            while sum(cupo.values()) < n and pool:
                w = [pesos[c][0] + 1 for c in pool]
                c = rnd.choices(pool, weights=w)[0]
                cupo[c] = 1
                pool.remove(c)
        else:  # comunes: uno de cada tema y el resto, a los más preguntados
            for c in temas:
                cupo[c] = 1
            extra = sorted(temas, key=lambda c: -(pesos[c][0] + rnd.random()))
            i = 0
            while sum(cupo.values()) < n:
                cupo[extra[i % len(extra)]] += 1
                i += 1
        for c in temas:
            if not cupo[c]:
                continue
            ofi = [b for b in bolsas[c] if b[2] == "oficial"]
            pro = [b for b in bolsas[c] if b[2] == "propia"]
            usados = set()
            for _ in range(cupo[c]):
                fuente = ofi if ofi and (rnd.random() < 0.5 or not pro) else pro
                candidatos = [b for b in fuente if b[1] not in usados] or [b for b in bolsas[c] if b[1] not in usados]
                if candidatos:
                    b = rnd.choice(candidatos)
                    usados.add(b[1])
                    elegidas.append(b)
    rutas = sorted({b[0] for b in elegidas})
    return rutas, [b[1] for b in elegidas]


def _oficiales_del_dia(estado, hoy, n=10):
    """Preguntas tipo examen de los temas ya trabajados (o, si no hay, de los que más caen):
    primero las del examen oficial del temario vigente y después de nuestros bancos."""
    bolsas = _bolsas()
    trabajados = [c for c, e in estado.items() if e["notas"] or e["estudiado"]]
    base = trabajados or ["C001", "C004", "E001", "E003", "E004", "E046"]
    rnd = random.Random(hoy.isoformat())
    ofi = [b for c in base for b in bolsas.get(c, []) if b[2] == "oficial"]
    pro = [b for c in base for b in bolsas.get(c, []) if b[2] == "propia"]
    pool = rnd.sample(ofi, len(ofi))[: n // 2] + rnd.sample(pro, len(pro))
    vistos, salida = set(), []
    for b in pool:
        if b[1] not in vistos:
            vistos.add(b[1])
            salida.append(b)
        if len(salida) == n:
            break
    return sorted({b[0] for b in salida}), [b[1] for b in salida]


# ====================================================================== interfaz
def _formulario_plan(plan=None):
    plan = plan or {}
    with st.form("form_plan"):
        c1, c2 = st.columns(2)
        fecha = c1.date_input(
            "Fecha del examen (1.er ejercicio)",
            value=date.fromisoformat(plan["fecha_examen"]) if plan.get("fecha_examen") else FECHA_EXAMEN_ESTIMADA,
            min_value=_hoy() + timedelta(days=7), format="DD/MM/YYYY",
            help="Si aún no se conoce, deja la estimación (unos 3-4 meses después de la convocatoria) y cámbiala cuando se publique.",
        )
        horas = c2.slider("Horas de estudio al día", 1.0, 10.0, float(plan.get("horas", 4)), 0.5)
        dias = st.multiselect("Días que estudias", list(range(7)), default=plan.get("dias", list(range(6))),
                              format_func=lambda d: DIAS[d])
        nivel = st.radio("¿Desde dónde partes?", ["cero", "repaso"], horizontal=True,
                         index=0 if plan.get("nivel", "cero") == "cero" else 1,
                         format_func=lambda n: "Empiezo de cero" if n == "cero" else "Ya he estudiado el temario: toca repasar")
        st.markdown("**¿Cuánta sinceridad quieres?** Elige quién te prepara: te dirá lo mismo, pero con más o "
                    "menos rodeos. Lo puedes cambiar cuando quieras.")
        sinc = selector_sinceridad(_nivel(plan), "plan_sinceridad")
        enviar = st.form_submit_button("Trazar mi rumbo", type="primary", icon=":material/explore:")
    if enviar:
        if not dias:
            st.error("Elige al menos un día de estudio.")
            return False
        nuevo = {"fecha_examen": fecha.isoformat(), "horas": horas, "dias": sorted(dias), "nivel": nivel,
                 "inicio": plan.get("inicio") or _hoy().isoformat(), "estudiados": plan.get("estudiados", {}),
                 "lecturas": plan.get("lecturas", []), "sinceridad": sinc}
        if _guardar_plan(lambda _: nuevo):
            st.toast("Rumbo trazado. ¡Avante toda!", icon="⚓")
            st.rerun()
        else:
            st.error("No se ha podido guardar el plan. Inténtalo de nuevo.")
    return False


def _meta(hecho, texto, detalle=""):
    icono = "✅" if hecho else "⬜"
    estilo = "color:#6b7280;text-decoration:line-through" if hecho else ""
    st.markdown(f"{icono} <span style='{estilo}'>{texto}</span>" + (f"  \n<small>{detalle}</small>" if detalle else ""),
                unsafe_allow_html=True)


def _marcar_estudiado(cod):
    hoy = _hoy().isoformat()

    def mutar(p):
        p.setdefault("estudiados", {})[cod] = hoy
        p.setdefault("lecturas", []).append([cod, hoy])
        return p

    _guardar_plan(mutar)
    st.rerun()


def boton_leido(cod, texto="He leído el resumen"):
    """Botón para la ficha del tema: anota en el plan que hoy se ha estudiado el tema."""
    if not usuario_id():
        st.caption("⚓ Accede con tu usuario y el capitán irá anotando lo que estudias.")
        return
    plan = cargar_plan() or {}
    ultima = plan.get("estudiados", {}).get(cod)
    if ultima == _hoy().isoformat():
        st.success(f"⚓ Anotado en tu plan: hoy has estudiado {cod}. Ahora, a por su test.", icon=":material/check_circle:")
        return
    detalle = f" · la última vez fue el {date.fromisoformat(ultima).strftime('%d/%m')}" if ultima else ""
    st.caption(f"Cuando termines, márcalo y el capitán lo apuntará en tu plan{detalle}.")
    if st.button(f"✅ {texto}", key=f"leido_{cod}_{texto}", type="primary"):
        _marcar_estudiado(cod)


def renderizar_preparador(ir_a_tema=None):
    cabecera("Mi preparador", "Tu plan")
    uid = usuario_id()
    if not uid:
        capitan(["Te preparo un <b>plan día a día hasta el examen</b>, con metas diarias y semanales.",
                 "Te digo <b>cómo vas</b>: tu nota estimada frente a los cortes reales de otros años.",
                 "Y te propongo <b>simulacros</b> como el del Tribunal: 25 comunes + 75 específicas."],
                saludo="¡Ah del barco! Soy tu capitán de preparación.")
        st.info("Accede con tu usuario desde la barra lateral para que pueda trazarte el rumbo. La clave es gratuita.")
        return

    plan = cargar_plan()
    if not plan or not plan.get("fecha_examen"):
        capitan(["Dime cuándo es el examen y cuánto tiempo puedes dedicarle.",
                 "Con eso reparto los 118 temas, dejo semanas de repaso y simulacros al final, "
                 "y cada día te digo qué toca."],
                saludo="¡Bienvenido a bordo! Antes de zarpar, tracemos el rumbo.")
        _formulario_plan()
        return

    hoy = _hoy()
    firma = firma_examenes()
    pesos = _pesos_examen(firma)
    historial = cargar_historial()
    fallos = cargar_fallos()
    estado = _estado_temas(historial, plan)
    agenda, fases = _calendario(json.dumps(plan, sort_keys=True), firma)
    examen = date.fromisoformat(plan["fecha_examen"])
    quedan = (examen - hoy).days
    hoy_iso = hoy.isoformat()
    tareas_hoy = agenda.get(hoy_iso, [])
    fase_hoy = tareas_hoy[0][0] if tareas_hoy else next(
        (f for f in ("1.ª vuelta", "2.ª vuelta", "Simulacros") if any(d >= hoy_iso for d in fases.get(f, []))), "Simulacros")
    tests_hoy = [r for r in historial if _fecha_registro(r) == hoy]
    racha, ultimo_dia = _racha(historial, plan, hoy)

    # ritmo: temas previstos hasta ayer en la fase actual frente a temas trabajados
    limites = fases.get("_limites", {})
    if fase_hoy in limites:
        previstos = [c for c, d in limites[fase_hoy].items() if d < hoy_iso]
    else:
        previstos = list(limites.get("1.ª vuelta", {}))
    inicio_fase = (fases.get(fase_hoy) or [plan["inicio"]])[0]
    hechos = [c for c, e in estado.items()
              if (e["estudiado"] and e["estudiado"].isoformat() >= inicio_fase)
              or (e["ultima"] and e["ultima"].isoformat() >= inicio_fase)]
    desfase = len(hechos) - len(previstos)
    nota_est = _nota_estimada(estado, pesos)
    cortes = _cortes()

    # --- el capitán
    nivel = _nivel(plan)
    frases = _sugerencias(hoy, quedan, estado, pesos, fallos, desfase, racha, ultimo_dia, nota_est, cortes, historial,
                          fase_hoy, nivel)
    capitan(frases, saludo=_saludo(hoy, quedan, fase_hoy, nivel), nivel=nivel)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Días para el examen", max(0, quedan), help=f"Examen previsto el {examen.strftime('%d/%m/%Y')}.")
    c2.metric("Fase", fase_hoy)
    c3.metric("Racha", f"{racha} día{'s' if racha != 1 else ''}", help="Días seguidos con algún test o tema estudiado.")
    c4.metric("Ritmo", "Al día" if desfase == 0 else f"{desfase:+d} tema{'s' if abs(desfase) != 1 else ''}",
              delta=None if desfase == 0 else ("adelantado" if desfase > 0 else "retrasado"),
              delta_color="normal" if desfase >= 0 else "inverse")

    t_hoy, t_semana, t_como, t_sim, t_plan = st.tabs(
        ["🧭 Hoy", "📅 Esta semana", "📈 Cómo vamos", "📝 Simulacros", "⚙️ Mi plan"])

    with t_hoy:
        _pestana_hoy(hoy, tareas_hoy, estado, tests_hoy, fallos, plan, ir_a_tema)
    with t_semana:
        _pestana_semana(hoy, agenda, estado, historial, plan)
    with t_como:
        _pestana_como_vamos(estado, pesos, nota_est, cortes, historial, fallos)
    with t_sim:
        _pestana_simulacros(hoy, pesos, historial)
    with t_plan:
        st.markdown(f"**Rumbo actual:** examen el **{examen.strftime('%d/%m/%Y')}**, {plan['horas']:g} h/día, "
                    f"{', '.join(DIAS[d].lower() for d in plan['dias'])}.")
        for f in ("1.ª vuelta", "2.ª vuelta", "Simulacros"):
            ds = fases.get(f, [])
            if ds:
                st.markdown(f"- **{f}:** del {date.fromisoformat(ds[0]).strftime('%d/%m')} al "
                            f"{date.fromisoformat(ds[-1]).strftime('%d/%m/%Y')} ({len(ds)} días de estudio)")
        st.caption("La 1.ª vuelta recorre todo el temario dando más tiempo a los temas que más pregunta el Tribunal; "
                   "la 2.ª vuelta es de repaso; la última fase es de simulacros y temas flojos.")
        st.markdown("**Quién te prepara**")
        actual = _nivel(plan)
        nuevo = selector_sinceridad(actual, "sinc_rapida")
        if nuevo != actual:
            _guardar_plan(lambda p: {**p, "sinceridad": nuevo})
            st.toast(f"Ahora te prepara {NIVELES[nuevo]['nombre'].lower()}.", icon="⚓")
            st.rerun()
        with st.expander("Cambiar mi plan"):
            _formulario_plan(plan)
        if st.button("Borrar el plan y empezar de nuevo", icon=":material/restart_alt:"):
            _guardar_plan(lambda _: {})
            st.rerun()


def _saludo(hoy, quedan, fase, nivel=POR_DEFECTO):
    hora = datetime.now(ZONA).hour
    franja = "Buenos días" if hora < 14 else ("Buenas tardes" if hora < 21 else "Buenas noches")
    if quedan <= 0:
        return frase("dia_examen", nivel)
    return frase("saludo", nivel, franja=franja, quedan=quedan, fase=fase.lower())


def _sugerencias(hoy, quedan, estado, pesos, fallos, desfase, racha, ultimo_dia, nota_est, cortes, historial, fase,
                 nivel=POR_DEFECTO):
    frases = []

    def di(clave, **datos):
        frases.append(frase(clave, nivel, **datos))

    try:  # la inscripción, lo primero: sin ella no hay examen
        from cronograma import dias_para_cerrar_inscripcion
        from documentos import apuntado
        quedan_insc = dias_para_cerrar_inscripcion()
        if quedan_insc is not None and quedan_insc <= 20 and not apuntado(usuario_id()):
            di("inscripcion", dias=quedan_insc)
    except Exception:
        pass

    if ultimo_dia and (hoy - ultimo_dia).days >= 3:
        di("sin_abrir", dias=(hoy - ultimo_dia).days)
    elif racha >= 3:
        di("racha", racha=racha)
    if desfase < -2:
        di("retraso", n=-desfase)
    elif desfase > 3:
        di("adelanto", n=desfase)
    # temas flojos que caen mucho
    flojos = sorted(
        [c for c, e in estado.items() if e["notas"] and _dominio(e)[1] < 10],
        key=lambda c: -pesos.get(c, (0, 0, 1))[1])
    if flojos:
        c = flojos[0]
        p = pesos.get(c, (0, 0, 1))
        di("flojo", cod=c, sale=p[1], conv=p[2], media=f"{_dominio(estado[c])[1]:.1f}".replace(".", ","))
    # repaso espaciado
    olvidados = [c for c, e in estado.items() if e["ultima"] and (hoy - e["ultima"]).days >= 21 and _dominio(e)[0] != "Dominado"]
    if olvidados:
        di("olvidados", temas=", ".join(sorted(olvidados)[:3]))
    estudiados_sin_test = [c for c, e in estado.items() if e["estudiado"] and not e["notas"]]
    if estudiados_sin_test:
        di("sin_test", temas=", ".join(sorted(estudiados_sin_test)[:3]))
    if len(fallos) >= 30:
        di("fallos", n=len(fallos))
    ult_sim = max((_fecha_registro(r) for r in historial if r.get("tema") == ETIQUETA_SIMULACRO), default=None)
    if fase != "1.ª vuelta" and (not ult_sim or (hoy - ult_sim).days > 10):
        di("simulacro")
    if cortes and any(e["notas"] for e in estado.values()):
        corte = list(cortes.values())[0]
        di("supera_corte" if nota_est >= corte else "bajo_corte", nota=nota_est, corte=corte)
    if not frases:
        di("nada")
    return frases[:4]


def _pestana_hoy(hoy, tareas, estado, tests_hoy, fallos, plan, ir_a_tema):
    if not tareas:
        st.success(frase("descanso", _nivel(plan)))
        return
    st.markdown(f"#### Metas de hoy · {DIAS[hoy.weekday()].lower()} {hoy.strftime('%d/%m')}")
    temas_hoy_test = {r.get("tema") for r in tests_hoy if float(r.get("nota", 0)) >= NOTA_TEMA_OK}
    for fase, cod, parte, partes in tareas:
        if not cod:
            hecho = any(r.get("tema") == ETIQUETA_SIMULACRO for r in tests_hoy)
            _meta(hecho, "Simulacro completo o test de tus temas flojos", "Pestaña «Simulacros».")
            continue
        e = estado.get(cod, {})
        trozo = f" (parte {parte} de {partes})" if partes > 1 else ""
        verbo = "Estudia" if fase == "1.ª vuelta" else "Repasa"
        estudiado_hoy = bool(e and e.get("estudiado") == hoy)
        c1, c2, c3 = st.columns([6, 2, 2])
        with c1:
            _meta(estudiado_hoy, f"{verbo} <b>{_nombre(cod)}</b>{trozo}",
                  "Abre la ficha del tema y, al acabar el resumen, pulsa «He leído el resumen» (o «Hecho» aquí).")
        if ir_a_tema and c2.button("Abrir tema", key=f"hoy_ir_{cod}_{parte}", icon=":material/menu_book:"):
            ir_a_tema(cod)
        if not estudiado_hoy and c3.button("Hecho", key=f"hoy_ok_{cod}_{parte}", icon=":material/check:"):
            _marcar_estudiado(cod)
        if parte == partes:
            _meta(cod in temas_hoy_test, f"Test de {cod} con {NOTA_TEMA_OK}/20 o más",
                  "Desde la pestaña «Test» del tema (cuenta el mejor intento de hoy).")
    if fallos:
        hecho = any(r.get("tema") == "Repaso de fallos" for r in tests_hoy)
        _meta(hecho, f"Repasa tus fallos ({len(fallos)} pendientes)", "En «Tests y repaso» → «Repasar mis fallos».")
    hecho_of = any(r.get("tema") == ETIQUETA_OFICIALES for r in tests_hoy)
    _meta(hecho_of, "10 preguntas tipo examen de tus temas",
          "Aquí debajo: del examen oficial de 2026 (mismo temario) y de nuestros bancos. Cambian cada día.")
    with st.expander("Preguntas del día", expanded=not hecho_of):
        rutas, ids = _oficiales_del_dia(estado, hoy)
        if ids:
            renderizar_test(rutas, key=f"ofi_{hoy.isoformat()}", etiqueta=ETIQUETA_OFICIALES, orden_fijo=ids)


def _pestana_semana(hoy, agenda, estado, historial, plan):
    lunes = hoy - timedelta(days=hoy.weekday())
    semana = [lunes + timedelta(days=i) for i in range(7)]
    temas = []
    for d in semana:
        for fase, cod, parte, partes in agenda.get(d.isoformat(), []):
            if cod and cod not in temas:
                temas.append(cod)
    tests_semana = [r for r in historial if (f := _fecha_registro(r)) and lunes <= f <= semana[-1]]
    hechos = [c for c in temas if (e := estado.get(c)) and (
        (e["estudiado"] and e["estudiado"] >= lunes) or (e["ultima"] and e["ultima"] >= lunes))]
    sim = any(r.get("tema") == ETIQUETA_SIMULACRO for r in tests_semana)
    c1, c2, c3 = st.columns(3)
    c1.metric("Temas de la semana", f"{len(hechos)} de {len(temas)}")
    c2.metric("Tests esta semana", len(tests_semana))
    c3.metric("Nota media semanal", f"{sum(r['nota'] for r in tests_semana) / len(tests_semana):.1f}" if tests_semana else "—")
    if temas:
        barra_progreso(len(hechos) / len(temas), "Objetivo semanal de temas")
    st.markdown("#### Objetivos de la semana")
    _meta(len(hechos) >= len(temas) and bool(temas), f"Trabajar los {len(temas)} temas previstos")
    _meta(len(tests_semana) >= 5, "Hacer al menos 5 tests", f"Llevas {len(tests_semana)}.")
    _meta(sim, "Un simulacro (o un examen oficial completo)" if any(
        c == "" for d in semana for _, c, _, _ in agenda.get(d.isoformat(), [])) else "Un examen oficial o simulacro (opcional en 1.ª vuelta)")
    st.markdown("#### Calendario")
    filas = []
    for d in semana:
        tareas = agenda.get(d.isoformat(), [])
        texto = " · ".join((f"{c}" + (f" ({p}/{n})" if n > 1 else "")) if c else "Simulacro" for _, c, p, n in tareas) or "Descanso"
        hechos_dia = sum(1 for r in historial if _fecha_registro(r) == d)
        filas.append({"Día": f"{DIAS[d.weekday()]} {d.strftime('%d/%m')}", "Toca": texto,
                      "Tests hechos": hechos_dia, "Hoy": "👉" if d == hoy else ""})
    st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")


def _pestana_como_vamos(estado, pesos, nota_est, cortes, historial, fallos):
    st.markdown("#### Nota estimada en el test")
    c1, c2 = st.columns([2, 3])
    c1.metric("Nota directa estimada", f"{nota_est:.1f} / 100",
              help="Con tus últimas notas por tema, ponderadas por lo que pregunta el Tribunal. "
                   "Los temas sin test cuentan como dejados en blanco.")
    with c2:
        for anio, corte in list(cortes.items())[:3]:
            falta = corte - nota_est
            st.markdown(f"- Corte **{anio}**: {corte:g} → " + ("✅ lo superarías" if falta <= 0 else f"te faltan **{falta:.1f}** puntos"))
    barra_progreso(min(1.0, nota_est / 100), "Camino hasta el aprobado (el corte suele estar entre 50 y 55)")

    st.markdown("#### Dominio del temario")
    filas = []
    for cod in _temas_orden():
        e = estado.get(cod)
        est, media = _dominio(e)
        p = pesos.get(cod, (0, 0, 1))
        filas.append({"Tema": _nombre(cod), "Estado": est, "Media (últimos 3)": round(media, 2) if e and e["notas"] else None,
                      "Tests": len(e["notas"]) if e else 0, "En examen": f"{p[1]} de {p[2]}",
                      "Última vez": e["ultima"].strftime("%d/%m") if e and e["ultima"] else ""})
    df = pd.DataFrame(filas)
    cuenta = df["Estado"].value_counts()
    cols = st.columns(5)
    for col, est in zip(cols, ["Dominado", "Aprobado", "A reforzar", "Estudiado, sin test", "Sin empezar"]):
        col.metric(est, int(cuenta.get(est, 0)))
    filtro = st.segmented_control("Ver", ["Todos", "A reforzar", "Sin empezar", "Dominado"], default="Todos",
                                  key="prep_filtro") or "Todos"
    vista = df if filtro == "Todos" else df[df["Estado"] == filtro]
    st.dataframe(vista, hide_index=True, width="stretch", height=380,
                 column_config={"Media (últimos 3)": st.column_config.ProgressColumn(
                     "Media (últimos 3)", min_value=0, max_value=20, format="%.1f")})
    st.caption(f"Preguntas falladas pendientes de repaso: {len(fallos)}.")


def _pestana_simulacros(hoy, pesos, historial):
    st.markdown("Simulacro con el formato real del 1.er ejercicio: **25 preguntas comunes y 75 específicas**, "
                "repartidas por el temario como hace el Tribunal (más peso a los temas que más pregunta), en orden "
                "de temario. Solo material del temario vigente: nuestros bancos y el examen oficial de 2026. "
                "3 horas; cada error resta 1/3.")
    clave = "prep_sim_semilla"
    if st.button("Generar un simulacro nuevo", type="primary", icon=":material/casino:"):
        st.session_state[clave] = random.randrange(10**9)
        for k in [k for k in st.session_state if k.startswith("test_simulacro")]:
            del st.session_state[k]
    sims = [r for r in historial if r.get("tema") == ETIQUETA_SIMULACRO]
    if sims:
        st.caption("Tus simulacros: " + " · ".join(f"{r['fecha'][:5]} → {r['nota'] * 5:.1f}/100" for r in sims[-6:]))
    semilla = st.session_state.get(clave)
    if semilla is None:
        return
    rutas, ids = _generar_simulacro(semilla, pesos)
    if not ids:
        st.info("Todavía no hay suficientes preguntas para generar un simulacro.")
        return
    renderizar_test(rutas, key=f"simulacro_{semilla}", etiqueta=ETIQUETA_SIMULACRO, orden_fijo=ids)
