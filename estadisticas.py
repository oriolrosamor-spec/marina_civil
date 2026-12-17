"""Estadísticas de los exámenes oficiales (primer ejercicio).

Se calculan en vivo a partir de contenidos/examenes/EX<año>.json, así que cualquier
convocatoria nueva que se añada al archivo entra sola en los rankings.
"""

import json
import re
from collections import defaultdict

import altair as alt
import pandas as pd
import streamlit as st

from comun import BASE_DIR, cabecera, BLOQUES, tema_desde_codigo, titulo_corto

FUENTE = BASE_DIR / "contenidos" / "examenes"
UMBRAL_REPETIDA = 0.55  # parecido mínimo (enunciado + respuesta correcta) para contar como repetida
RAMPA = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]  # secuencial, un solo tono


# ====================================================================== datos
def _firma():
    return tuple(sorted((p.name, p.stat().st_mtime_ns) for p in FUENTE.glob("EX*.json")))


@st.cache_data
def _cargar(_firma_archivos):
    preguntas = []
    for ruta in sorted(FUENTE.glob("EX*.json")):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        for p in datos["preguntas"]:
            if p.get("anulada") or not p.get("correcta"):
                continue
            preguntas.append({**p, "anio": int(datos["anio"])})
    return preguntas


def _palabras(texto):
    return {w for w in re.findall(r"\w{4,}", texto.lower())}


@st.cache_data
def _grupos_repetidas(_firma_archivos):
    """Agrupa las preguntas que se repiten (casi literales) en convocatorias distintas."""
    q = _cargar(_firma_archivos)
    firmas = [_palabras(p["enunciado"]) | _palabras(p[p["correcta"].lower()]) for p in q]
    padre = list(range(len(q)))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    for i in range(len(q)):
        for j in range(i):
            if q[i]["anio"] == q[j]["anio"]:
                continue
            a, b = firmas[i], firmas[j]
            if a and len(a & b) / len(a | b) >= UMBRAL_REPETIDA:
                padre[raiz(i)] = raiz(j)
    grupos = defaultdict(list)
    for i in range(len(q)):
        grupos[raiz(i)].append(i)
    salida = []
    for idx in grupos.values():
        anios = sorted({q[i]["anio"] for i in idx})
        if len(anios) > 1:
            salida.append(sorted(idx, key=lambda i: q[i]["anio"]))
    return salida


def _titulo(codigo):
    tipo, num = tema_desde_codigo(codigo or "")
    return titulo_corto(tipo, num, 80) if tipo else "Fuera del temario actual"


@st.cache_data
def _tabla_temas(_firma_archivos):
    q = _cargar(_firma_archivos)
    repetidas = {i for g in _grupos_repetidas(_firma_archivos) for i in g}
    filas = []
    for tipo, cfg in BLOQUES.items():
        for num in range(1, cfg["total"] + 1):
            cod = f"{cfg['prefijo']}{num:03d}"
            idx = [i for i, p in enumerate(q) if p.get("tema") == cod]
            anios = sorted({q[i]["anio"] for i in idx})
            filas.append({
                "Código": cod,
                "Tema": titulo_corto(tipo, num, 80),
                "Bloque": "Comunes" if tipo == "comunes" else "Específicas",
                "Preguntas": len(idx),
                "Convocatorias": len(anios),
                "Última vez": anios[-1] if anios else None,
                "Años": " · ".join(str(a) for a in anios),
                "Repetidas": sum(1 for i in idx if i in repetidas),
            })
    return pd.DataFrame(filas)


# ====================================================================== piezas
def _ver_preguntas(q, indices, clave):
    """Lista de preguntas oficiales con la respuesta correcta marcada."""
    for i in indices:
        p = q[i]
        letra = p["correcta"]
        st.markdown(f"**{p['anio']} · pregunta {p['n']}** — {p['enunciado']}")
        st.markdown(f"&nbsp;&nbsp;✅ **{letra})** {p[letra.lower()]}", unsafe_allow_html=True)


def _filtro_bloque(clave):
    return st.segmented_control("Bloque", ["Todos", "Comunes", "Específicas"], default="Todos",
                                key=clave, label_visibility="collapsed") or "Todos"


def _mapa(df_temas, q, anios, bloque):
    conteo = defaultdict(int)
    for p in q:
        if p.get("tema"):
            conteo[(p["tema"], p["anio"])] += 1
    sub = df_temas if bloque == "Todos" else df_temas[df_temas["Bloque"] == bloque]
    datos = pd.DataFrame([
        {"Código": r["Código"], "Tema": r["Tema"], "Año": str(a), "Preguntas": conteo[(r["Código"], a)]}
        for _, r in sub.iterrows() for a in anios if conteo[(r["Código"], a)]
    ])
    if datos.empty:
        st.info("Sin datos para este filtro.")
        return
    orden = list(sub["Código"])
    maximo = int(datos["Preguntas"].max())
    grafico = (
        alt.Chart(datos)
        .mark_rect(cornerRadius=2, stroke="white", strokeWidth=2)
        .encode(
            x=alt.X("Año:O", title=None, axis=alt.Axis(orient="top", labelAngle=0)),
            y=alt.Y("Código:N", sort=orden, title=None, axis=alt.Axis(labelOverlap=False)),
            color=alt.Color("Preguntas:Q", title="Preguntas",
                            scale=alt.Scale(domain=[1, max(2, maximo)], range=RAMPA[: max(2, min(5, maximo))])),
            tooltip=["Código", "Tema", "Año", "Preguntas"],
        )
        .properties(height=max(200, 18 * len(orden)))
    )
    st.altair_chart(grafico, use_container_width=True)


# ====================================================================== página
def renderizar_estadisticas(ir_a_tema=None):
    cabecera("Estadísticas de examen", "Practicar")
    st.caption(
        "Qué temas pregunta el Tribunal en el primer ejercicio, cuáles casi nunca salen y qué preguntas repite. "
        "Cada pregunta oficial está asignada al tema equivalente del temario actual."
    )
    firma = _firma()
    q = _cargar(firma)
    if not q:
        st.info("Todavía no hay exámenes oficiales en el archivo.")
        return
    df = _tabla_temas(firma)
    grupos = _grupos_repetidas(firma)
    anios = sorted({p["anio"] for p in q})
    n_anios = len(anios)
    ultimo = anios[-1]
    rep_ultimo = sum(1 for g in grupos for i in g if q[i]["anio"] == ultimo and q[g[0]]["anio"] != ultimo)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Convocatorias analizadas", n_anios, help=", ".join(map(str, anios)))
    c2.metric("Preguntas oficiales", len(q))
    c3.metric("Temas que salen casi siempre", int((df["Convocatorias"] >= n_anios - 1).sum()),
              help=f"Preguntados en al menos {n_anios - 1} de {n_anios} convocatorias.")
    c4.metric(f"Repetidas en {ultimo}", rep_ultimo, help="Preguntas que ya habían salido en una convocatoria anterior.")

    t1, t2, t3, t4, t5 = st.tabs([":material/local_fire_department: Más repetidos", ":material/ac_unit: Casi nunca salen",
                                  ":material/calendar_month: Mapa por años", ":material/repeat: Preguntas repetidas",
                                  ":material/trending_up: Tendencias"])

    columnas = {
        "Convocatorias": st.column_config.ProgressColumn(
            "Convocatorias", min_value=0, max_value=n_anios, format=f"%d de {n_anios}"),
        "Última vez": st.column_config.NumberColumn("Última vez", format="%d"),
        "Repetidas": st.column_config.NumberColumn("Repetidas", help="Preguntas de este tema que el Tribunal ha repetido en otra convocatoria."),
    }

    # --- Más repetidos
    with t1:
        st.markdown("Temas ordenados por **en cuántas convocatorias han salido** y, a igualdad, por número de preguntas. "
                    "Son la base segura: hay que llevarlos perfectos.")
        bloque = _filtro_bloque("est_b1")
        vista = df if bloque == "Todos" else df[df["Bloque"] == bloque]
        vista = vista[vista["Preguntas"] > 0].sort_values(["Convocatorias", "Preguntas"], ascending=False)
        st.dataframe(vista.drop(columns=["Bloque"]), hide_index=True, use_container_width=True,
                     column_config=columnas, height=420)
        st.divider()
        opciones = list(vista["Código"])
        if opciones:
            cod = st.selectbox("Ver las preguntas oficiales de un tema", opciones,
                               format_func=lambda c: f"{c} · {_titulo(c)}", key="est_tema")
            idx = sorted((i for i, p in enumerate(q) if p.get("tema") == cod), key=lambda i: (q[i]["anio"], q[i]["n"]))
            if ir_a_tema and st.button(f"Abrir el tema {cod}", icon=":material/arrow_forward:", key="est_ir"):
                ir_a_tema(cod)
            st.caption("Referencia del estilo y de lo que pregunta el Tribunal. Las preguntas de temarios anteriores "
                       "pueden citar normas ya derogadas: para estudiar, usa los tests del tema.")
            _ver_preguntas(q, idx, "t1")

    # --- Casi nunca salen
    with t2:
        st.markdown("Temas con **muy pocas preguntas** en el test. Ojo: que salgan poco en el test no significa que no "
                    "caigan en el 3.er ejercicio (temas por sorteo), y algunos son temas nuevos o actualizados en el "
                    "temario de 2026, sin historial en exámenes antiguos.")
        bloque = _filtro_bloque("est_b2")
        vista = df if bloque == "Todos" else df[df["Bloque"] == bloque]
        raros = vista[vista["Convocatorias"] <= 2].sort_values(["Convocatorias", "Preguntas", "Código"])
        st.metric("Temas con 2 convocatorias o menos", len(raros))
        st.dataframe(raros.drop(columns=["Bloque", "Repetidas"]), hide_index=True, use_container_width=True,
                     column_config=columnas)
        dormidos = vista[(vista["Convocatorias"] >= 2) & (vista["Última vez"] <= anios[-4] if n_anios >= 4 else False)]
        if len(dormidos):
            st.markdown(f"**Temas que no salen desde {anios[-4]} o antes** (pueden «tocar»):")
            st.dataframe(dormidos.drop(columns=["Bloque", "Repetidas"]).sort_values("Última vez"),
                         hide_index=True, use_container_width=True, column_config=columnas)

    # --- Mapa
    with t3:
        st.markdown("Número de preguntas de cada tema en cada convocatoria. Cuanto más oscuro, más preguntas; "
                    "en blanco, ninguna. Pasa el ratón por una celda para ver el tema.")
        bloque = _filtro_bloque("est_b3")
        _mapa(df, q, anios, bloque)

    # --- Preguntas repetidas
    with t4:
        st.markdown(f"**{len(grupos)} preguntas** han salido en más de una convocatoria (casi literales). "
                    "Sirven para ver qué contenidos repite el Tribunal; las de convocatorias antiguas pueden basarse en normas "
                    "ya sustituidas, así que estudia esos contenidos con los tests del tema, que están actualizados.")
        temas_rep = sorted({q[g[-1]].get("tema") or "—" for g in grupos})
        filtro = st.selectbox("Filtrar por tema", ["Todos"] + temas_rep, key="est_rep",
                              format_func=lambda c: c if c in ("Todos", "—") else f"{c} · {_titulo(c)}")
        orden = sorted(grupos, key=lambda g: (-len({q[i]['anio'] for i in g}), q[g[-1]].get("tema") or "Z"))
        for g in orden:
            ult = q[g[-1]]
            if filtro != "Todos" and (ult.get("tema") or "—") != filtro:
                continue
            veces = " · ".join(f"{q[i]['anio']} (n.º {q[i]['n']})" for i in g)
            with st.container(border=True):
                st.caption(f"{ult.get('tema') or 'Sin tema'} · salió en {veces}")
                st.markdown(ult["enunciado"])
                st.markdown(f"✅ **{ult['correcta']})** {ult[ult['correcta'].lower()]}")

    # --- Tendencias
    with t5:
        rep_por_anio = defaultdict(int)
        for g in grupos:
            vistos = set()
            for i in g:
                a = q[i]["anio"]
                if vistos and a not in vistos:
                    rep_por_anio[a] += 1
                vistos.add(a)
        filas = []
        for a in anios:
            s = [p for p in q if p["anio"] == a]
            letras = {L: sum(1 for p in s if p["correcta"] == L) for L in "ABCD"}
            filas.append({
                "Año": str(a),
                "Preguntas": len(s),
                "Repetidas de años anteriores": rep_por_anio[a],
                "% cita artículo o regla": round(100 * sum(1 for p in s if re.search(r"art[íi]culo|regla \d", p["enunciado"], re.I)) / len(s)),
                "% correcta = la más larga": round(100 * sum(1 for p in s if max("abcd", key=lambda k: len(p[k])).upper() == p["correcta"]) / len(s)),
                "% preguntas en negativo": round(100 * sum(1 for p in s if re.search(r"\bNO\b|FALSA|INCORRECTA", p["enunciado"])) / len(s)),
                **{f"Correcta {L}": letras[L] for L in "ABCD"},
            })
        tabla = pd.DataFrame(filas)
        g1, g2 = st.columns(2)
        with g1:
            st.markdown("**Preguntas repetidas de convocatorias anteriores**")
            st.altair_chart(
                alt.Chart(tabla).mark_bar(color="#2370cd", cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=26)
                .encode(x=alt.X("Año:O", axis=alt.Axis(labelAngle=0), title=None),
                        y=alt.Y("Repetidas de años anteriores:Q", title=None),
                        tooltip=["Año", "Repetidas de años anteriores"])
                .properties(height=240), use_container_width=True)
        with g2:
            st.markdown("**% de preguntas que citan artículo o regla**")
            base = alt.Chart(tabla).encode(x=alt.X("Año:O", axis=alt.Axis(labelAngle=0), title=None),
                                           y=alt.Y("% cita artículo o regla:Q", title=None, scale=alt.Scale(domain=[0, 100])),
                                           tooltip=["Año", "% cita artículo o regla"])
            st.altair_chart((base.mark_line(color="#2370cd", strokeWidth=2) + base.mark_point(color="#2370cd", size=70, filled=True))
                            .properties(height=240), use_container_width=True)
        st.dataframe(tabla, hide_index=True, use_container_width=True)
        tot = {L: int(tabla[f"Correcta {L}"].sum()) for L in "ABCD"}
        total = sum(tot.values())
        mas = max(tot, key=tot.get)
        st.markdown(
            f"- **Letra más frecuente:** la {mas} ({100 * tot[mas] / total:.0f} % de las respuestas; el azar daría 25 %). "
            "Es una tendencia, no una regla: úsala solo para desempatar cuando de verdad dudes.\n"
            f"- **La opción más larga** acierta el {100 * sum(1 for p in q if max('abcd', key=lambda k: len(p[k])).upper() == p['correcta']) / len(q):.0f} % de las veces.\n"
            "- **Preguntas en negativo** («NO», «FALSA»): pocas, pero son donde más se falla; léelas dos veces.\n"
            "- El estilo «De acuerdo con el artículo X de…» se ha disparado en las últimas convocatorias: "
            "estudia sabiendo **en qué artículo** está cada dato."
        )


def resumen_tema(codigo):
    """(preguntas, convocatorias en que salió, total de convocatorias, años) de un tema."""
    firma = _firma()
    q = _cargar(firma)
    anios_tot = sorted({p["anio"] for p in q})
    anios = sorted({p["anio"] for p in q if p.get("tema") == codigo})
    n = sum(1 for p in q if p.get("tema") == codigo)
    return n, len(anios), len(anios_tot), anios
