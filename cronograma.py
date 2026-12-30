"""Cronómetro de plazos del proceso selectivo: inscripción y cada ejercicio, con cuenta atrás en vivo.

Las fechas por defecto salen de las bases (BOE núm. 307, de 11/12/2026). Las que aún no son oficiales se marcan
como estimadas. El administrador puede fijarlas desde la página «Convocatoria» en cuanto se publiquen (se guardan
en el almacén de datos, ``cronograma.json``).
"""
import json
from datetime import date, datetime

import streamlit as st
import streamlit.components.v1 as components

import almacen

URL_IPS = "https://ips.redsara.es/IPSC/secure/buscarConvocatorias"
URL_AYUDA_IPS = "https://centrodeservicios.redsara.es/ayuda/consulta/IPS"
TASA = "31,10 €"

# id, nombre, fecha (ISO, con hora) o None, tipo: oficial · calculada · estimada · pendiente, explicación
HITOS = [
    ("inscripcion", "Fin del plazo de inscripción", "2027-01-13T23:59", "calculada",
     "20 días hábiles desde el día siguiente a la publicación en el BOE (11/12/2026), sin contar sábados, domingos "
     "ni los festivos nacionales del 25/12, 1/1 y 6/1. Compruébalo en IPS: allí manda el plazo real."),
    ("admitidos", "Lista provisional de admitidos", "2027-02-12T09:00", "estimada",
     "Las bases dan al órgano convocante un mes, como máximo, desde el fin del plazo. Luego hay 10 días hábiles para subsanar."),
    ("ej1", "1.er ejercicio · Test", "2027-03-27T09:00", "estimada",
     "Las bases obligan a celebrarlo antes de 4 meses desde la convocatoria: como tarde, el 11/04/2027. La fecha, "
     "el lugar y la hora salen con la lista de admitidos."),
    ("ej2", "2.º ejercicio · Inglés", None, "pendiente", "Se fija en el cronograma orientativo del Tribunal."),
    ("ej3", "3.er ejercicio · Desarrollo de temas", None, "pendiente", "Se fija en el cronograma orientativo del Tribunal."),
    ("ej4", "4.º ejercicio · Supuesto práctico", None, "pendiente", "Se fija en el cronograma orientativo del Tribunal."),
]
ETIQUETAS = {"oficial": "oficial", "calculada": "calculada", "estimada": "estimada", "pendiente": "pendiente"}
RUTA = "cronograma.json"


@st.cache_data(ttl=600, show_spinner=False)
def _ajustes():
    datos, _ = almacen.leer_json(RUTA, {})
    return datos or {}


def hitos():
    """Los hitos con los ajustes del administrador aplicados."""
    aj = _ajustes()
    salida = []
    for ident, nombre, fecha, tipo, texto in HITOS:
        a = aj.get(ident) or {}
        salida.append({"id": ident, "nombre": nombre, "fecha": a.get("fecha", fecha),
                       "tipo": a.get("tipo", tipo), "texto": a.get("texto") or texto,
                       "sede": a.get("sede", ""), "doc": a.get("doc", "")})
    return salida


def guardar_hito(ident, cambios):
    """Fija un hito (lo usa la subida de documentos oficiales)."""
    ok = almacen.actualizar_json(RUTA, lambda d: {**(d or {}), ident: {**((d or {}).get(ident) or {}), **cambios}},
                                 "Cronograma", {})
    _ajustes.clear()
    return ok


def fecha_primer_ejercicio():
    h = next(x for x in hitos() if x["id"] == "ej1")
    return date.fromisoformat(h["fecha"][:10]) if h["fecha"] else None


def cuenta_atras(altura=None):
    """Tarjetas con la cuenta atrás de cada hito, que se actualiza sola cada segundo."""
    hs = hitos()
    from llamamientos import enlace_calendario, enlace_maps
    datos = json.dumps([{"n": h["nombre"], "f": h["fecha"], "t": h["tipo"], "s": h.get("sede", ""),
                         "m": enlace_maps(h.get("sede", "")),
                         "c": enlace_calendario(h["nombre"], h["fecha"], h.get("sede", "")) if h["tipo"] == "oficial" else ""}
                        for h in hs], ensure_ascii=False)
    con_sede = any(h.get("sede") for h in hs)
    filas = (len(hs) + 2) // 3
    components.html(f"""
<style>
*{{box-sizing:border-box;font-family:"Source Sans 3","Source Sans Pro",system-ui,sans-serif}}
body{{margin:0}}
.rej{{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px}}
.h{{background:#fdf6f0;border:1px solid #ecccb2;border-left:5px solid #0b2e59;border-radius:14px;padding:12px 14px 10px}}
.h.prox{{background:#fde7d4;border-color:#b8892d;box-shadow:0 4px 14px rgba(184,137,45,.18)}}
.h.pasado{{background:#f3f4f6;border-color:#e1e4e8;border-left-color:#9aa1ab;opacity:.75}}
.h.pend{{background:#fbfcfe;border-style:dashed;border-left-style:solid;border-left-color:#c3c9d1}}
.n{{font-weight:800;color:#0b2e59;font-size:15px;line-height:1.25;min-height:38px}}
.t{{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;border-radius:999px;
   padding:1px 8px;margin:4px 0 6px;background:#e0ecf8;color:#0b2e59}}
.t.estimada,.t.calculada{{background:#fff3d6;color:#8a6414}} .t.oficial{{background:#dcfce7;color:#166534}}
.t.pendiente{{background:#eef0f3;color:#6b7685}}
.d{{font-size:34px;font-weight:800;color:#0b2e59;line-height:1}} .d small{{font-size:14px;font-weight:700;color:#b8892d;margin-left:4px}}
.r{{font-size:13px;color:#5b6474;margin-top:4px;font-variant-numeric:tabular-nums}}
.f{{font-size:12px;color:#8a93a0;margin-top:6px}}
.s{{font-size:12px;color:#5b6474;margin-top:6px;line-height:1.3}}
.l{{margin-top:6px;display:flex;gap:6px;flex-wrap:wrap}}
.l a{{font-size:12px;font-weight:700;color:#0b2e59;text-decoration:none;background:#fff;border:1px solid #ecccb2;
     border-radius:999px;padding:2px 9px}} .l a:hover{{border-color:#b8892d;color:#b8892d}}
</style>
<div class="rej" id="rej"></div>
<script>
const H={datos};
const dias=["dom","lun","mar","mié","jue","vie","sáb"];
function extra(h){{
  let x = h.s ? `<div class="s">📍 ${{h.s}}</div>` : "";
  const ls = [];
  if (h.m) ls.push(`<a href="${{h.m}}" target="_blank" rel="noopener">Google Maps</a>`);
  if (h.c) ls.push(`<a href="${{h.c}}" target="_blank" rel="noopener">Añadir al calendario</a>`);
  return x + (ls.length ? `<div class="l">${{ls.join("")}}</div>` : "");
}}
function pinta(){{
  const ahora=new Date(); let prox=-1;
  H.forEach((h,i)=>{{ if(h.f && new Date(h.f)>ahora && prox<0) prox=i; }});
  document.getElementById("rej").innerHTML=H.map((h,i)=>{{
    if(!h.f) return `<div class="h pend"><div class="n">${{h.n}}</div><span class="t pendiente">pendiente</span>
      <div class="d" style="font-size:22px;color:#9aa1ab">Sin fecha</div><div class="f">Cuando la publique el Tribunal</div></div>`;
    const f=new Date(h.f), ms=f-ahora;
    const fecha=`${{dias[f.getDay()]}} ${{String(f.getDate()).padStart(2,"0")}}/${{String(f.getMonth()+1).padStart(2,"0")}}/${{f.getFullYear()}}`;
    if(ms<=0) return `<div class="h pasado"><div class="n">${{h.n}}</div><span class="t ${{h.t}}">${{h.t}}</span>
      <div class="d" style="font-size:22px;color:#6b7685">Pasado</div><div class="f">${{fecha}}</div></div>`;
    const d=Math.floor(ms/864e5), hh=Math.floor(ms%864e5/36e5), mm=Math.floor(ms%36e5/6e4), ss=Math.floor(ms%6e4/1e3);
    return `<div class="h ${{i==prox?"prox":""}}"><div class="n">${{h.n}}</div><span class="t ${{h.t}}">${{h.t}}</span>
      <div class="d">${{d}}<small>día${{d==1?"":"s"}}</small></div>
      <div class="r">${{String(hh).padStart(2,"0")}} h ${{String(mm).padStart(2,"0")}} min ${{String(ss).padStart(2,"0")}} s</div>
      <div class="f">${{fecha}}${{h.t=="oficial"&&h.f.slice(11)!="00:00"?" · "+h.f.slice(11,16)+" h":""}}</div>${{extra(h)}}</div>`;
  }}).join("");
}}
pinta(); setInterval(pinta,1000);
</script>""", height=altura or 8 + filas * (210 if con_sede else 148))


def dias_para_cerrar_inscripcion():
    """Días que quedan para el fin del plazo de inscripción (None si ya ha cerrado o no hay fecha)."""
    h = next(x for x in hitos() if x["id"] == "inscripcion")
    if not h["fecha"]:
        return None
    from comun import ZONA
    fin = datetime.fromisoformat(h["fecha"]).replace(tzinfo=ZONA)
    queda = fin - datetime.now(ZONA)
    return queda.days if queda.total_seconds() > 0 else None


def estado_inscripcion():
    """«Ya estás apuntado»: se marca solo al subir el justificante de IPS o de la tasa, o a mano."""
    from documentos import con_justificante, marcado_a_mano, marcar_apuntado
    from progreso import usuario_id
    uid = usuario_id()
    if not uid:
        return
    if con_justificante(uid):
        st.success("**Ya estás apuntado:** tienes el justificante guardado en Mis documentos.", icon=":material/verified:")
        return
    if marcado_a_mano(uid):
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.success("**Ya estás apuntado** (lo has marcado tú). Si quieres, guarda el justificante en Mis documentos.",
                   icon=":material/verified:")
        if c2.button("Desmarcar", key="desmarcar_apuntado", width="stretch"):
            marcar_apuntado(uid, False)
            st.rerun()
        return
    quedan = dias_para_cerrar_inscripcion()
    c1, c2 = st.columns([4, 1.3], vertical_alignment="center")
    texto = ("Aún no consta que te hayas apuntado." + (f" Quedan **{quedan} días** para que cierre la inscripción."
                                                       if quedan is not None else "")
             + " Al subir el justificante de IPS o de la tasa a **Mis documentos** se marca solo; si no, márcalo tú.")
    c1.warning(texto, icon=":material/pending_actions:")
    if c2.button("Ya me he apuntado", key="marcar_apuntado", type="primary", icon=":material/check:", width="stretch"):
        marcar_apuntado(uid, True)
        st.toast("Apuntado. ¡A estudiar!", icon="⚓")
        st.rerun()


def como_apuntarse():
    """Caja con el enlace a la inscripción y lo que hay que tener a mano."""
    st.markdown('<style>.st-key-inscripcion{background:#fdf6f0;border:1px solid #ecccb2;border-left:5px solid #0b2e59;'
                'border-radius:14px;padding:.9rem 1.1rem}</style>', unsafe_allow_html=True)
    with st.container(key="inscripcion"):
        c1, c2 = st.columns([3, 1.3], vertical_alignment="center")
        c1.markdown(
            "**Cómo apuntarse.** La solicitud (modelo 790) se presenta solo por internet, en el servicio **IPS "
            "(Inscripción en Pruebas Selectivas)** del Punto de Acceso General. Allí se busca la convocatoria, se "
            f"rellena, se paga la tasa (**{TASA}**, salvo exención) y se registra. Hace falta Cl@ve, certificado "
            "digital o DNIe.")
        c2.link_button("Apuntarme en IPS", URL_IPS, type="primary", icon=":material/how_to_reg:", width="stretch")
        c2.link_button("Ayuda de IPS (o el 060)", URL_AYUDA_IPS, icon=":material/help:", width="stretch")
        st.caption("Busca «Cuerpo Especial Facultativo de Marina Civil». Si vas a pedir la exención del inglés, ten "
                   "a mano el título. Al terminar, guarda el justificante en **Mis documentos**.")


def editor_admin():
    """El administrador fija las fechas en cuanto son oficiales."""
    with st.expander("Ajustar las fechas (administración)", icon=":material/edit_calendar:"):
        actuales = {h["id"]: h for h in hitos()}
        with st.form("form_cronograma"):
            nuevos = {}
            for ident, nombre, *_ in HITOS:
                h = actuales[ident]
                c1, c2, c3, c4 = st.columns([3, 2, 1.2, 2], vertical_alignment="bottom")
                c1.markdown(f"**{nombre}**")
                sin = c4.checkbox("Sin fecha", value=not h["fecha"], key=f"cr_sin_{ident}")
                f0 = datetime.fromisoformat(h["fecha"]) if h["fecha"] else datetime(2027, 6, 1, 9, 0)
                dia = c2.date_input("Día", value=f0.date(), key=f"cr_d_{ident}", format="DD/MM/YYYY",
                                    label_visibility="collapsed")
                hora = c3.time_input("Hora", value=f0.time(), key=f"cr_h_{ident}", label_visibility="collapsed")
                tipo = c4.selectbox("Tipo", ["oficial", "calculada", "estimada"], key=f"cr_t_{ident}",
                                    index=["oficial", "calculada", "estimada"].index(h["tipo"])
                                    if h["tipo"] in ("oficial", "calculada", "estimada") else 2,
                                    label_visibility="collapsed")
                sede = st.text_input("Sede", value=h.get("sede", ""), key=f"cr_s_{ident}", placeholder="Sede (dirección)",
                                     label_visibility="collapsed")
                nuevos[ident] = ({"fecha": None, "tipo": "pendiente", "sede": ""} if sin else
                                 {"fecha": datetime.combine(dia, hora).strftime("%Y-%m-%dT%H:%M"), "tipo": tipo,
                                  "sede": sede.strip()})
            if st.form_submit_button("Guardar fechas", type="primary"):
                if almacen.actualizar_json(RUTA, lambda d: {**(d or {}), **{k: {**((d or {}).get(k) or {}), **v}
                                                                              for k, v in nuevos.items()}}, "Cronograma", {}):
                    _ajustes.clear()
                    st.toast("Fechas guardadas.", icon="✅")
                    st.rerun()
                else:
                    st.error("No se han podido guardar.")


def pagina_cronograma_bloque(es_admin=False):
    st.subheader("Cuenta atrás")
    cuenta_atras()
    with st.expander("De dónde salen estas fechas"):
        for h in hitos():
            extra = f" Según «{h['doc']}»." if h.get("doc") else ""
            st.markdown(f"- **{h['nombre']}** ({ETIQUETAS.get(h['tipo'], h['tipo'])}): {h['texto']}{extra}")
    if es_admin:
        editor_admin()
