"""Simulacro del sorteo del 3.er ejercicio, con bombo de bolas animado.

Según las bases de la convocatoria:
- Parte A (escrito): se extraen 2 bolas del 1 al 50 y 2 del 51 al 101 de Materias
  Específicas; el aspirante elige 1 tema de cada grupo y los desarrolla en 2 horas.
- Parte B (oral): se extraen 2 bolas de los 17 temas de Materias Comunes; el aspirante
  elige 1, dispone de 5 minutos de preparación sin notas y lo expone en 10 minutos
  como máximo, tras lo cual el Tribunal puede preguntar durante 15 minutos.

Después del sorteo: cronómetro con reparto del tiempo (1 hora por tema escrito), grabación de la
exposición oral, preguntas del Tribunal sacadas del banco del tema y autoevaluación con los
criterios de la base 6.6 (70 % conocimiento, 20 % exposición, 10 % argumentación; 3 temas con el
mismo valor, nota sobre 40, mínimo 20 y un 0 en un tema elimina).
"""

import json
import random
import secrets

import streamlit as st
import streamlit.components.v1 as components

from comun import cabecera, codigo_tema, epigrafe, materiales_tema, mostrar_documento, titulo_corto
from motor_test import cargar_preguntas

COLORES = {"C": "#2563eb", "A": "#ea580c", "B": "#16a34a"}


# ====================================================================== bombo
def _bombo(bolas, sorteo_id, prefijo):
    """Bombo de bingo: gira y deja caer las bolas una a una en la bandeja.

    bolas: lista de (numero, grupo) con grupo en C (comunes), A (1-50) o B (51-101).
    """
    datos = json.dumps([{"n": n, "g": g, "c": COLORES[g]} for n, g in bolas])
    etiquetas = json.dumps({"C": "Materias Comunes · elige 1", "A": "Temas 1 a 50 · elige 1",
                            "B": "Temas 51 a 101 · elige 1"})
    html = f"""
<style>
*{{box-sizing:border-box}}
body{{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;overflow:hidden}}
#esc{{position:relative;height:350px;border-radius:14px;background:radial-gradient(ellipse at 50% 20%,#1e3a8a 0%,#0b2e59 55%,#071d3a 100%)}}
#jaula{{position:absolute;left:50%;top:22px;width:190px;height:190px;margin-left:-95px;border-radius:50%;
  border:6px solid #cbd5e1;box-shadow:0 0 0 3px #64748b inset,0 10px 30px rgba(0,0,0,.45);
  background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.18),rgba(255,255,255,.03) 60%)}}
#radios{{position:absolute;inset:0;border-radius:50%}}
#radios i{{position:absolute;left:50%;top:0;width:2px;height:100%;margin-left:-1px;background:rgba(203,213,225,.45)}}
.girando #radios{{animation:gira 1.1s linear infinite}}
@keyframes gira{{to{{transform:rotate(360deg)}}}}
.mini{{position:absolute;width:22px;height:22px;border-radius:50%;
  box-shadow:inset -3px -3px 5px rgba(0,0,0,.3),inset 2px 2px 4px rgba(255,255,255,.5)}}
.girando .mini{{animation:baila var(--d) ease-in-out infinite alternate}}
@keyframes baila{{0%{{transform:translate(0,0)}}25%{{transform:translate(var(--x1),var(--y1))}}
  50%{{transform:translate(var(--x2),var(--y2))}}75%{{transform:translate(var(--x3),var(--y3))}}100%{{transform:translate(0,0)}}}}
#boca{{position:absolute;left:50%;top:206px;width:44px;height:16px;margin-left:-22px;background:#94a3b8;border-radius:0 0 10px 10px}}
#bandeja{{position:absolute;left:4%;right:4%;top:278px;height:12px;border-radius:6px;background:#475569;box-shadow:0 3px 8px rgba(0,0,0,.4)}}
.bola{{position:absolute;left:0;top:0;width:62px;height:62px;border-radius:50%;display:flex;align-items:center;justify-content:center;
  box-shadow:inset -6px -8px 12px rgba(0,0,0,.35),inset 5px 5px 10px rgba(255,255,255,.45),0 6px 10px rgba(0,0,0,.35)}}
.bola b{{width:40px;height:40px;border-radius:50%;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;
  color:#0f172a;font-size:17px;font-weight:800;line-height:1}}
.bola b small{{font-size:9px;font-weight:700;color:#475569}}
.grupo{{position:absolute;top:296px;color:#e2e8f0;font-size:12px;font-weight:600;text-align:center;transform:translateX(-50%);white-space:nowrap}}
#msg{{position:absolute;left:0;right:0;top:322px;text-align:center;color:#94a3b8;font-size:12px}}
#otra{{position:absolute;right:10px;top:10px;background:rgba(255,255,255,.12);color:#e2e8f0;border:1px solid rgba(255,255,255,.25);
  border-radius:8px;padding:4px 10px;font-size:12px;cursor:pointer;display:none}}
</style>
<div id="esc"><div id="jaula"><div id="radios"></div></div><div id="boca"></div><div id="bandeja"></div>
<div id="msg"></div><button id="otra">↻ Ver otra vez</button></div>
<script>
const BOLAS = {datos}, ETIQ = {etiquetas}, ID = "bombo_{prefijo}_{sorteo_id}";
const esc = document.getElementById("esc"), jaula = document.getElementById("jaula"), msg = document.getElementById("msg");
const colores = ["#2563eb","#ea580c","#16a34a","#dc2626","#9333ea","#ca8a04"];
const r = document.getElementById("radios");
for (let i = 0; i < 6; i++) {{ const e = document.createElement("i"); e.style.transform = `rotate(${{i*30}}deg)`; r.appendChild(e); }}
const minis = [];
for (let i = 0; i < 16; i++) {{
  const m = document.createElement("div"); m.className = "mini";
  const a = Math.random() * 6.28, d = 20 + Math.random() * 50;
  m.style.left = (84 + Math.cos(a) * d) + "px"; m.style.top = (84 + Math.sin(a) * d + 18) + "px";
  m.style.background = colores[i % colores.length];
  const v = () => (Math.random() * 90 - 45).toFixed(0) + "px";
  ["--x1","--y1","--x2","--y2","--x3","--y3"].forEach(k => m.style.setProperty(k, v()));
  m.style.setProperty("--d", (0.35 + Math.random() * 0.4).toFixed(2) + "s");
  jaula.appendChild(m); minis.push(m);
}}
let audio = null;
function clac(f) {{
  try {{ audio = audio || new (window.AudioContext || window.webkitAudioContext)();
    const o = audio.createOscillator(), g = audio.createGain(); o.type = "triangle";
    o.frequency.setValueAtTime(f, audio.currentTime); g.gain.setValueAtTime(.25, audio.currentTime);
    g.gain.exponentialRampToValueAtTime(.001, audio.currentTime + .18);
    o.connect(g); g.connect(audio.destination); o.start(); o.stop(audio.currentTime + .2); }} catch (e) {{}}
}}
function posiciones() {{
  const W = esc.clientWidth, n = BOLAS.length, paso = Math.min(110, (W * .9) / Math.max(n, 1));
  // separa los grupos (A | B) con un hueco extra
  const xs = []; let extra = 0;
  BOLAS.forEach((b, i) => {{ if (i && b.g !== BOLAS[i-1].g) extra += paso * .6; xs.push(i * paso + extra); }});
  const ancho = xs[xs.length - 1] || 0;
  return xs.map(x => W / 2 - ancho / 2 + x);
}}
function rotulos(xs) {{
  document.querySelectorAll(".grupo").forEach(e => e.remove());
  const grupos = [...new Set(BOLAS.map(b => b.g))];
  grupos.forEach(g => {{
    const idx = BOLAS.map((b, i) => b.g === g ? i : -1).filter(i => i >= 0);
    const x = (xs[idx[0]] + xs[idx[idx.length - 1]]) / 2;
    const e = document.createElement("div"); e.className = "grupo"; e.textContent = ETIQ[g]; e.style.left = x + "px";
    esc.appendChild(e);
  }});
}}
function crearBola(b) {{
  const e = document.createElement("div"); e.className = "bola"; e.style.background =
    `radial-gradient(circle at 32% 28%, #fff 0, ${{b.c}} 22%, ${{b.c}} 60%, #0f172a 140%)`;
  e.innerHTML = `<b><small>${{b.g === "C" ? "C" : "E"}}</small>${{b.n}}</b>`; esc.appendChild(e); return e;
}}
function finalInmediato() {{
  const xs = posiciones();
  BOLAS.forEach((b, i) => {{ const e = crearBola(b); e.style.transform = `translate(${{xs[i] - 31}}px, ${{278 - 62}}px)`; }});
  rotulos(xs); msg.textContent = BOLAS.length ? "Bolas extraídas" : "";
  document.getElementById("otra").style.display = BOLAS.length ? "block" : "none";
}}
async function animar() {{
  document.querySelectorAll(".bola,.grupo").forEach(e => e.remove());
  document.getElementById("otra").style.display = "none";
  const xs = posiciones(), cx = esc.clientWidth / 2;
  jaula.classList.add("girando"); msg.textContent = "Girando el bombo…";
  await new Promise(res => setTimeout(res, 1500));
  for (let i = 0; i < BOLAS.length; i++) {{
    const b = BOLAS[i], e = crearBola(b);
    msg.textContent = `Sale la bola ${{i + 1}} de ${{BOLAS.length}}…`;
    const x0 = cx - 31, y0 = 170, yS = 278 - 62, x1 = xs[i] - 31, vueltas = (x1 - x0) / 62 * 57;
    clac(520);
    const a = e.animate([
      {{transform: `translate(${{x0}}px,${{y0}}px) scale(.35)`, offset: 0}},
      {{transform: `translate(${{x0}}px,${{y0 + 30}}px) scale(1)`, offset: .18}},
      {{transform: `translate(${{x0}}px,${{yS}}px)`, offset: .45, easing: "ease-out"}},
      {{transform: `translate(${{x0}}px,${{yS - 34}}px)`, offset: .56, easing: "ease-in"}},
      {{transform: `translate(${{x0}}px,${{yS}}px)`, offset: .66}},
      {{transform: `translate(${{x0}}px,${{yS - 10}}px)`, offset: .71}},
      {{transform: `translate(${{x0}}px,${{yS}}px) rotate(0deg)`, offset: .76, easing: "ease-out"}},
      {{transform: `translate(${{x1}}px,${{yS}}px) rotate(${{vueltas}}deg)`, offset: 1}}
    ], {{duration: 1700, easing: "linear", fill: "forwards"}});
    setTimeout(() => clac(260), 760);
    await a.finished;
    e.style.transform = `translate(${{x1}}px,${{yS}}px)`; a.cancel();
    await new Promise(res => setTimeout(res, 350));
  }}
  jaula.classList.remove("girando"); rotulos(xs); clac(880);
  msg.textContent = "¡Bolas extraídas! Elige tus temas abajo.";
  document.getElementById("otra").style.display = "block";
  try {{ sessionStorage.setItem(ID, "1"); }} catch (e) {{}}
}}
document.getElementById("otra").onclick = animar;
let visto = false; try {{ visto = sessionStorage.getItem(ID) === "1"; }} catch (e) {{}}
if (!BOLAS.length) msg.textContent = "Pulsa «Girar el bombo» para extraer las bolas";
else if (visto) finalInmediato(); else animar();
</script>"""
    components.html(html, height=354)


# ====================================================================== cronómetro
def _cronometro(fases, titulo, uid):
    """Cuenta atrás por fases: [(segundos, rótulo), …]. Pita al cambiar de fase."""
    datos = json.dumps(fases)
    html = f"""
<div style="border:1px solid #d0d7de;border-radius:10px;padding:14px;background:#f8fafc;font-family:sans-serif;text-align:center">
  <div style="font-size:14px;font-weight:700;color:#1b365d;margin-bottom:4px">{titulo}</div>
  <div id="sub" style="font-size:12px;color:#475569;margin-bottom:8px;min-height:16px"></div>
  <div id="disp" style="font-size:38px;font-weight:800;font-variant-numeric:tabular-nums;color:#0f172a;letter-spacing:2px"></div>
  <div style="display:flex;gap:8px;justify-content:center;margin-top:10px">
    <button onclick="iniciar()" style="background:#1b365d;color:#fff;border:none;border-radius:6px;padding:7px 14px;font-weight:600;cursor:pointer">Iniciar</button>
    <button onclick="pausar()" style="background:#e2e8f0;color:#1e293b;border:none;border-radius:6px;padding:7px 14px;font-weight:600;cursor:pointer">Pausar</button>
    <button onclick="reiniciar()" style="background:#fee2e2;color:#991b1b;border:none;border-radius:6px;padding:7px 14px;font-weight:600;cursor:pointer">Reiniciar</button>
  </div>
</div>
<script>
const FASES = {datos}; let fase = 0, resto = FASES[0][0], reloj = null;
const fmt = s => (s >= 3600 ? String(Math.floor(s / 3600)).padStart(2, "0") + ":" : "")
  + String(Math.floor(s % 3600 / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
function pintar() {{
  const d = document.getElementById("disp"); d.textContent = fmt(resto);
  d.style.color = resto <= 60 ? "#dc2626" : "#0f172a";
  document.getElementById("sub").textContent = (FASES.length > 1 ? `Fase ${{fase + 1}} de ${{FASES.length}} · ` : "") + FASES[fase][1];
}}
function pitido(f) {{ try {{ const c = new (window.AudioContext || window.webkitAudioContext)(), o = c.createOscillator();
  o.frequency.value = f; o.connect(c.destination); o.start(); o.stop(c.currentTime + .4); }} catch (e) {{}} }}
function iniciar() {{ if (reloj) return; reloj = setInterval(() => {{
  if (resto > 0) {{ resto--; pintar(); return; }}
  pitido(880);
  if (fase < FASES.length - 1) {{ fase++; resto = FASES[fase][0]; pintar(); }}
  else {{ pausar(); document.getElementById("disp").textContent = "TIEMPO"; }}
}}, 1000); }}
function pausar() {{ clearInterval(reloj); reloj = null; }}
function reiniciar() {{ pausar(); fase = 0; resto = FASES[0][0]; pintar(); }}
pintar();
</script>"""
    components.html(html, height=165)


# ====================================================================== después del sorteo
CRITERIOS = (("conocimiento", "Conocimiento del programa: normativa, teorías y conceptos", 0.7),
             ("exposicion", "Exposición con orden y claridad", 0.2),
             ("argumentacion", "Destreza argumentativa", 0.1))


def _repaso_tema(tipo, n, key):
    """Resumen y esquema del tema, para corregirse después de escribir o exponer."""
    mats = materiales_tema(tipo, n)
    docs = [("Resumen", mats.get("resumenes", [])), ("Esquema", mats.get("diagramas", []))]
    docs = [(nombre, rutas) for nombre, rutas in docs if rutas]
    if not docs:
        st.caption("Este tema aún no tiene resumen ni esquema.")
        return
    nombre = st.segmented_control("Comparar con", [d[0] for d in docs], default=docs[0][0], key=f"rep_{key}")
    for d, rutas in docs:
        if d == nombre:
            mostrar_documento(rutas[0], alto=560)


def _puntuar_tema(cod, key):
    """Autoevaluación de un tema con los pesos de la base 6.6 (70 / 20 / 10). Devuelve la nota sobre 10."""
    st.markdown(f"**{cod}**")
    nota = 0.0
    for clave, texto, peso in CRITERIOS:
        v = st.slider(f"{texto} ({peso:.0%})", 0, 10, 5, key=f"ev_{key}_{cod}_{clave}")
        nota += v * peso
    st.caption(f"Nota del tema: **{nota:.1f} / 10**")
    return nota


def _resultado_ejercicio():
    """Nota del 3.er ejercicio (turno libre): 3 temas con el mismo valor, sobre 40 y mínimo 20."""
    notas = {**st.session_state.get("ev_notas_a", {}), **st.session_state.get("ev_notas_b", {})}
    if not notas:
        return
    total = sum(notas.values()) / len(notas) * 4
    faltan = 3 - len(notas)
    if faltan:
        st.caption(f"Con {len(notas)} de 3 temas puntuados, irías a **{total:.1f} / 40**. "
                   f"Puntúa también {'la parte B (oral)' if 'ev_notas_b' not in st.session_state else 'la parte A (escrito)'} "
                   "para tener la nota completa del ejercicio.")
        return
    ceros = [c for c, v in notas.items() if v == 0]
    if ceros:
        st.error(f"Nota estimada: {total:.1f} / 40, pero con un 0 en {', '.join(ceros)} no se supera el ejercicio "
                 "(base 6.6: un 0 en cualquier tema elimina).")
    elif total >= 20:
        st.success(f"Nota estimada del ejercicio: **{total:.1f} / 40**. Superas el mínimo de 20.")
    else:
        st.warning(f"Nota estimada del ejercicio: **{total:.1f} / 40**. El mínimo para pasar es 20.")


def _preguntas_tribunal(tipo, n, key):
    """Hasta 3 preguntas del banco del tema, sin opciones, como las que puede hacer el Tribunal."""
    rutas = materiales_tema(tipo, n).get("tests", [])
    banco = cargar_preguntas(tuple(str(r) for r in rutas)) if rutas else []
    if not banco:
        st.caption("Este tema aún no tiene banco de preguntas.")
        return
    clave = f"trib_{key}"
    if clave not in st.session_state or st.button("Otras preguntas", key=f"{clave}_otra", icon=":material/refresh:"):
        st.session_state[clave] = [p["id"] for p in random.sample(banco, min(3, len(banco)))]
    por_id = {p["id"]: p for p in banco}
    for i, pid in enumerate(st.session_state[clave], 1):
        p = por_id.get(pid)
        if not p:
            continue
        st.markdown(f"**{i}. {p['pregunta']}**")
        with st.expander("Contesta en voz alta y luego mira la respuesta"):
            st.markdown(f"**{p['opciones'][p['correcta']]}**")
            if p["explicacion"]:
                st.caption(p["explicacion"])


# ====================================================================== páginas
def _opcion(tipo, n):
    return f"{codigo_tema(tipo, n)} · {titulo_corto(tipo, n, 90)}"


def _escrito():
    st.caption("**3.er ejercicio, parte A.** Se extraen 2 bolas de los temas 1 a 50 y 2 de los temas 51 a 101 "
               "de Materias Específicas. Eliges 1 tema de cada grupo y los desarrollas por escrito en **2 horas**.")
    if st.button("🎱 Girar el bombo", type="primary", key="girar_e"):
        st.session_state["sorteo_e"] = {"id": secrets.token_hex(4),
                                        "a": sorted(random.sample(range(1, 51), 2)),
                                        "b": sorted(random.sample(range(51, 102), 2))}
        for k in ("elige_a", "elige_b"):
            st.session_state.pop(k, None)
    s = st.session_state.get("sorteo_e")
    bolas = [(n, "A") for n in s["a"]] + [(n, "B") for n in s["b"]] if s else []
    _bombo(bolas, s["id"] if s else "0", "e")
    if not s:
        return

    c1, c2 = st.columns(2)
    elegidos = []
    for col, grupo, nombre in ((c1, "a", "Temas 1 a 50"), (c2, "b", "Temas 51 a 101")):
        with col:
            st.markdown(f"#### {nombre} · elige 1")
            n = st.radio(nombre, s[grupo], index=None, key=f"elige_{grupo}", label_visibility="collapsed",
                         format_func=lambda n: _opcion("especificas", n))
            if n:
                elegidos.append(n)
                with st.expander("Epígrafe completo"):
                    st.write(epigrafe("especificas", n))
    if len(elegidos) == 2:
        st.success("Vas a desarrollar **" + "** y **".join(codigo_tema("especificas", n) for n in elegidos) + "**.")
    else:
        st.info("Elige un tema de cada grupo.")
    st.caption("Los dos temas valen lo mismo y el Tribunal tiene en cuenta cómo repartes el tiempo: "
               "el cronómetro te avisa a la hora para pasar al segundo.")
    _cronometro([(3600, "Primer tema (1 hora)"), (3600, "Segundo tema (1 hora)")], "Parte A · 2 horas", "esc")
    if len(elegidos) < 2:
        return

    st.markdown("#### Al terminar: corrígete")
    st.caption("Compara lo que has escrito con el resumen y el esquema, y puntúa cada tema con los criterios de "
               "la base 6.6. Después, el escrito se lee en sesión pública y el Tribunal puede preguntar (lo tienes "
               "en la parte oral).")
    notas = {}
    for n in elegidos:
        cod = codigo_tema("especificas", n)
        with st.expander(f"📄 {cod} · {titulo_corto('especificas', n, 70)}"):
            _repaso_tema("especificas", n, f"a{n}")
            notas[cod] = _puntuar_tema(cod, "a")
    if st.button("Guardar mi autoevaluación del escrito", key="ev_guardar_a", icon=":material/save:"):
        st.session_state["ev_notas_a"] = notas
    _resultado_ejercicio()


def _oral():
    st.caption("**3.er ejercicio, parte B.** Se extraen 2 bolas de los 17 temas de Materias Comunes y eliges 1. "
               "Tienes **5 minutos de preparación sin notas**, expones **10 minutos como máximo** y después el "
               "Tribunal puede preguntarte durante 15 minutos.")
    if st.button("🎱 Girar el bombo", type="primary", key="girar_c"):
        st.session_state["sorteo_c"] = {"id": secrets.token_hex(4), "c": sorted(random.sample(range(1, 18), 2))}
        st.session_state.pop("elige_c", None)
    s = st.session_state.get("sorteo_c")
    _bombo([(n, "C") for n in s["c"]] if s else [], s["id"] if s else "0", "c")
    if not s:
        return

    n = st.radio("Elige tu tema", s["c"], index=None, key="elige_c",
                 format_func=lambda n: _opcion("comunes", n))
    if n:
        st.info(epigrafe("comunes", n))
    _cronometro([(5 * 60, "Preparación, sin notas"), (10 * 60, "Exposición ante el Tribunal")],
                "Parte B · 5 + 10 minutos", "oral")

    if not n:
        return
    cod = codigo_tema("comunes", n)
    grabacion = st.audio_input("🎙️ Grábate mientras expones (se queda en tu navegador; no se guarda en ningún sitio)",
                               key=f"grab_{s['id']}")
    if grabacion:
        st.caption("Escúchate: ¿se entiende la estructura?, ¿das las cifras y artículos clave?, ¿llegas a los 10 minutos?")

    mats = materiales_tema("comunes", n)
    audios = [a for a in mats.get("audios", []) if "Exposicion_Oral" in a] or mats.get("audios", [])
    with st.expander("🎧 Después de exponer: escucha la exposición modelo"):
        if audios:
            st.caption("Escúchala al terminar, no antes: compara estructura, datos y ritmo con los tuyos.")
            for a in audios:
                st.audio(a)
        else:
            st.caption("Este tema aún no tiene audio.")

    st.markdown("#### Turno de preguntas del Tribunal")
    st.caption("Tras la exposición oral y la lectura de los temas escritos, el Tribunal dispone de hasta 15 minutos "
               "para preguntar. Practica con preguntas del banco del tema, sin opciones.")
    _cronometro([(15 * 60, "Preguntas del Tribunal")], "Preguntas · 15 minutos", "trib")
    _preguntas_tribunal("comunes", n, f"c{s['id']}")

    st.markdown("#### Corrígete")
    with st.expander(f"📄 {cod} · compara con el resumen y puntúa"):
        _repaso_tema("comunes", n, f"c{n}")
        nota = _puntuar_tema(cod, "b")
    if st.button("Guardar mi autoevaluación del oral", key="ev_guardar_b", icon=":material/save:"):
        st.session_state["ev_notas_b"] = {cod: nota}
    _resultado_ejercicio()


def renderizar_sorteo_bolas():
    cabecera("Simulacro de sorteo", "Practicar")
    modo = st.segmented_control("Ejercicio", ["✍️ Escrito · Específicas", "🎤 Oral · Comunes"],
                                default="✍️ Escrito · Específicas", key="sorteo_modo",
                                label_visibility="collapsed")
    if modo and modo.startswith("🎤"):
        _oral()
    else:
        _escrito()
