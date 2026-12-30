"""Módulo de sinceridad del preparador: tres personajes de la Administración marítima, uno por nivel.

- Alta: el Capitán Marítimo. No te pasa ni una.
- Media: el Inspector MOU. Lo revisa todo con su lista, pero es justo.
- Baja: la de Titulaciones. Todo cariño: te anima siempre.

Personajes de pixel art originales y genéricos (cargos, no personas): no retratan a nadie.
"""
import base64

COLORES = {
    "K": "#1a1a1a", "S": "#f1c7a2", "s": "#e3b089", "M": "#c0605a", "T": "#ffffff", "Y": "#d4a017",
    "N": "#0b2e59", "n": "#173f74", "g": "#9aa1ab", "G": "#c9ced6", "W": "#f4f5f0", "w": "#d6dbe0",
    "O": "#f26b1d", "o": "#ffd23f", "B": "#5c4033", "b": "#3b2a1f", "P": "#8e5ea2", "p": "#b48cc8",
    "R": "#c62828", "C": "#e9d8b8", "c": "#a07c4c", "L": "#7fb3e6",
}

# 24 columnas × 28 filas; «.» es transparente
CAPITAN_MARITIMO = [  # sin uniforme: calvo con pelo blanco a los lados, gafas, ceja levantada, media sonrisa de listo; americana gris y corbata
    "........................",
    "........................",
    "........SSSSSSSS........",
    "......SSSSSSSSSSSS......",
    ".....SSSSSSSSSSSSSS.....",
    "....GSSSSSSSSSSSSSSG....",
    "...GGSSSSSSSSSSSSSSGG...",
    "...GGSSSSSSSSSSKKKSGG...",
    "...GGSKKKSSSSSSSSSSGG...",
    "...GGSSSSSSSSSSSSSSGG...",
    "...GGKKKKKKSSKKKKKKGG...",
    "....SKLLKLKKKKLLKLKS....",
    "....SKLLLLKSSKLLLLKS....",
    "....SKKKKKKSSKKKKKKS....",
    "....SSSSSSSssSSSSSSS....",
    "....SSSSSSSssSSSSSSS....",
    "....SSSSSSSSSSSSSKSS....",
    "....SSSKKKKKKKKKKSSS....",
    ".....SSSSSSSSSSSSSS.....",
    "......wSSSSSSSSSSw......",
    "........SSSSSSSS........",
    ".....gggggTTTTggggg.....",
    "...gggggggTRRTggggggg...",
    "..ggggggggTRRTgggggggg..",
    "..gggggggggRRggggggggg..",
    "..ggggggggTRRTgggggggg..",
    "..gggggggggRRggggggggg..",
    "..ggggggggggggggggggggg.",
]

INSPECTOR_MOU = [  # casco blanco, gafas, chaleco naranja reflectante y la lista de comprobación en la mano
    "........................",
    ".......WWWWWWWWWW.......",
    ".....WWWWWWWWWWWWWW.....",
    "....WWWWWWwwWWWWWWWW....",
    "....WWWWWWwwWWWWWWWW....",
    "...WWWWWWWWWWWWWWWWWW...",
    "..wwwwwwwwwwwwwwwwwwww..",
    "....bSSSSSSSSSSSSSSb....",
    "....bSSSSSSSSSSSSSSb....",
    "....SKKKKKSSSSKKKKKS....",
    "....SKLLLKKKKKKLLLKS....",
    "....SKKKKKSSSSKKKKKS....",
    "....SSSSSSSssSSSSSSS....",
    "....SMSSSSSSSSSSSSMS....",
    "....SSSSSSSSSSSSSSSS....",
    "....SSSSKKKKKKKKSSSS....",
    ".....SSSSSSSSSSSSSS.....",
    "......SSSSSSSSSSSS......",
    "........SSSSSSSS........",
    ".....OOOOOLLLLOOOOO.....",
    "...OOOOOOOLLLLOOOOOOO...",
    "..OOOOOOOOLLLLOOOOOcccc.",
    "..ooooooooLLLLooooocCCc.",
    "..OOOOOOOOLLLLOOOOOcCKc.",
    "..ooooooooLLLLooooocCCc.",
    "..OOOOOOOOLLLLOOOOOcCKc.",
    "..OOOOOOOOLLLLOOOOOcCCc.",
    "..OOOOOOOOLLLLOOOOOcccc.",
]

TITULACIONES = [  # moño, gafas de pasta, sonrisa amplia, rebeca lila y un sello de «APTO»
    "........................",
    ".........bbbbbb.........",
    "........bbbbbbbb........",
    ".........bbbbbb.........",
    "......bbbbbbbbbbbb......",
    ".....bbbbbbbbbbbbbb.....",
    "....bbbbbbbbbbbbbbbb....",
    "....bbSSSSSSSSSSSSbb....",
    "...bbSSSSSSSSSSSSSSbb...",
    "...bbSPPPPSSSSPPPPSbb...",
    "...bbSPKKPPPPPPKKPSbb...",
    "...bbSPPPPSSSSPPPPSbb...",
    "...bbSSSSSSssSSSSSSbb...",
    "...bbSMMSSSSSSSSMMSbb...",
    "...bbSSKSSSSSSSSKSSbb...",
    "...bbSSSKTTTTTTKSSSbb...",
    "....bSSSSKMMMMKSSSSb....",
    "......SSSSSSSSSSSS......",
    "........SSSSSSSS........",
    ".....PPPPPTTTTPPPPP.....",
    "...PPPPPPPTTTTPPPPPPP...",
    "..PPPPPPPPpTTpPPPPPPPP..",
    "..PPPPPPPPPppPPPPPPPPP..",
    "..PPPPPPPPPPPPPPP.RRR...",
    "..PPPPPPPPPPPPPP..RRR...",
    "..PPPPPPPPPPPPPP.bbbbb..",
    "..PPPPPPPPPPPPPP.RRRRR..",
    "..PPPPPPPPPPPPPP........",
]

NIVELES = {
    "alta": {"nombre": "El Capitán Marítimo", "nivel": "Sinceridad alta", "dibujo": CAPITAN_MARITIMO,
             "lema": "Viejo zorro de puerto: lo sabe todo y no te pasa ni una. Te lo dice con una sonrisita.",
             "firma": "El Capitán Marítimo"},
    "media": {"nombre": "El Inspector MOU", "nivel": "Sinceridad media", "dibujo": INSPECTOR_MOU,
              "lema": "Lo revisa todo con su lista. Justo y claro: deficiencias, pero con plazo.",
              "firma": "El Inspector MOU"},
    "baja": {"nombre": "La de Titulaciones", "nivel": "Sinceridad baja", "dibujo": TITULACIONES,
             "lema": "Todo cariño: te anima siempre y te pone el sello de «apto» aunque vayas justo.",
             "firma": "La de Titulaciones"},
}
POR_DEFECTO = "media"


def nivel_valido(n):
    return n if n in NIVELES else POR_DEFECTO


def svg(filas):
    s = ""
    for j, fila in enumerate(filas):
        i = 0
        while i < len(fila):
            c, k = fila[i], i
            while k < len(fila) and fila[k] == c:
                k += 1
            if c != ".":
                s += f'<rect x="{i}" y="{j}" width="{k - i}" height="1" fill="{COLORES[c]}"/>'
            i = k
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 28" shape-rendering="crispEdges">{s}</svg>'


def img(nivel, ancho=84, fondo="#e8eef6"):
    nivel = nivel_valido(nivel)
    b64 = base64.b64encode(svg(NIVELES[nivel]["dibujo"]).encode()).decode()
    return (f'<img src="data:image/svg+xml;base64,{b64}" width="{ancho}" alt="{NIVELES[nivel]["nombre"]}" '
            f'style="image-rendering:pixelated;background:{fondo};border-radius:12px;padding:4px">')


# ---------------------------------------------------------------- lo que dice cada uno
# Cada mensaje tiene tres tonos. Los huecos {…} se rellenan con format().
FRASES = {
    "saludo": {
        "alta": "Vaya, por aquí otra vez. Quedan <b>{quedan} días</b> y estamos en la <b>{fase}</b>. El Tribunal no se va a estudiar los temas por ti.",
        "media": "{franja}. Quedan <b>{quedan} días</b> para el examen y estamos en la <b>{fase}</b>. Vamos con la revisión de hoy.",
        "baja": "{franja}, cielo. Quedan <b>{quedan} días</b> y estamos en la <b>{fase}</b>. ¡Lo estás haciendo genial!",
    },
    "dia_examen": {
        "alta": "Hoy es el día. Lo que no sepas ya no lo vas a aprender, así que no me mires a mí. Cabeza fría.",
        "media": "Hoy es el examen. Revisa el DNI, el bolígrafo y la hora. Lo demás ya está hecho.",
        "baja": "¡Hoy es el gran día! Respira, que vas preparadísimo. Te tengo el sello preparado. ⚓",
    },
    "sin_abrir": {
        "alta": "<b>{dias} días</b> sin tocar un tema. Curioso: el examen no se ha movido de fecha. Hoy, uno. Mínimo.",
        "media": "Deficiencia detectada: <b>{dias} días</b> sin estudiar. Plazo para subsanarla: hoy, aunque sea un tema corto.",
        "baja": "Hace <b>{dias} días</b> que no te veo por aquí. Te echaba de menos. ¿Un temita cortito hoy?",
    },
    "racha": {
        "alta": "{racha} días seguidos. Mira tú. No te emociones, que también lo hacía yo y aquí me tienes.",
        "media": "{racha} días seguidos sin faltar. Inspección favorable: mantén el rumbo.",
        "baja": "¡{racha} días seguidos! Qué constancia, de verdad. Estoy orgullosísima.",
    },
    "retraso": {
        "alta": "Vas <b>{n} temas por detrás</b>. Ese plan tuyo, a este ritmo, es papel mojado. Y lo sabes.",
        "media": "Vas <b>{n} temas por detrás</b> del plan. Añade un tema extra un par de días o ajusta la fecha en «Mi plan».",
        "baja": "Vamos <b>{n} temas</b> por detrás, pero nada que no se arregle. Si un día te sobra un ratito, un tema extra.",
    },
    "adelanto": {
        "alta": "<b>{n} temas por delante</b>. Bien. Los que van sobrados son los que se hunden en el último mes. Repasa los flojos.",
        "media": "Vas <b>{n} temas por delante</b>. Aprovecha para repasar los flojos.",
        "baja": "¡Vas <b>{n} temas por delante</b>! Eres una máquina. Date un capricho y luego repasa los flojos.",
    },
    "flojo": {
        "alta": "<b>{cod}</b>: ha caído en {sale} de {conv} convocatorias y tú llevas un {media}/20. El Tribunal te lo va a preguntar, y lo sabes.",
        "media": "<b>{cod}</b> ha salido en {sale} de {conv} convocatorias y tu media es {media}/20: merece otra pasada.",
        "baja": "<b>{cod}</b> sale mucho ({sale} de {conv} convocatorias) y llevas un {media}/20. Con otra vueltecita lo bordas.",
    },
    "olvidados": {
        "alta": "<b>{temas}</b>: hace más de 3 semanas. Crees que te acuerdas. No te acuerdas. Test hoy.",
        "media": "Hace más de 3 semanas que no tocas <b>{temas}</b>: un test rápido para que no se olvide.",
        "baja": "Hace un tiempo que no saludas a <b>{temas}</b>. Un test rapidito y seguro que te acuerdas de todo.",
    },
    "sin_test": {
        "alta": "Has «leído» <b>{temas}</b>. Leer lo hace cualquiera. Haz el test y hablamos.",
        "media": "Has estudiado <b>{temas}</b> pero aún no has hecho su test.",
        "baja": "Ya has leído <b>{temas}</b>, ¡bravo! Cuando quieras, su test, para ver todo lo que ya sabes.",
    },
    "fallos": {
        "alta": "<b>{n} preguntas falladas</b> en la nevera. Cada una es un punto que regalas al de al lado.",
        "media": "Tienes <b>{n} preguntas falladas</b> pendientes: dedica 15 minutos a «Repasar mis fallos».",
        "baja": "Tienes <b>{n} preguntitas</b> por repasar. Quince minutos y verás cómo bajan.",
    },
    "simulacro": {
        "alta": "Sin simulacro no sabes dónde estás; solo crees saberlo. Esta semana, uno completo y con reloj.",
        "media": "Toca <b>simulacro completo</b> esta semana (pestaña «Simulacros»).",
        "baja": "Esta semana, si te apetece, un simulacro completo. ¡Verás qué bien te sale!",
    },
    "supera_corte": {
        "alta": "Nota estimada {nota:.0f}/100, por encima del último corte ({corte:g}). Enhorabuena: ahora mismo no suspenderías. Por los pelos no es aprobar.",
        "media": "Con lo que llevas, tu nota estimada ({nota:.0f}/100) ya supera el último corte ({corte:g}). ¡A consolidar!",
        "baja": "¡Tu nota estimada ({nota:.0f}/100) ya pasa el último corte ({corte:g})! Apto con sello y todo.",
    },
    "bajo_corte": {
        "alta": "Nota estimada {nota:.0f}/100; el último corte fue {corte:g}. Si el examen fuera hoy, nos veríamos el año que viene.",
        "media": "Tu nota estimada ({nota:.0f}/100) está por debajo del último corte ({corte:g}). Hay margen: céntrate en los temas que más caen.",
        "baja": "Aún te faltan unos puntitos para el corte ({nota:.0f} frente a {corte:g}), pero vas por buen camino.",
    },
    "inscripcion": {
        "alta": "Quedan <b>{dias} días</b> para que cierre la inscripción y no veo tu justificante. Estudiar sin estar apuntado es turismo.",
        "media": "Quedan <b>{dias} días</b> para que cierre la inscripción y no tienes justificante en «Mis documentos». Revísalo hoy en IPS.",
        "baja": "Quedan <b>{dias} días</b> para apuntarte. ¿Ya lo has hecho? Si es que sí, sube el justificante y te pongo el sello. 💜",
    },
    "nada": {
        "alta": "Metas del día. Sin florituras, que te conozco.",
        "media": "Hoy, a por las metas del día. Paso a paso se llega a puerto.",
        "baja": "Hoy, a por las metas del día. ¡Tú puedes con todo!",
    },
    "descanso": {
        "alta": "Hoy no toca estudio. Descansa. Mañana no te lo perdono.",
        "media": "Hoy no es día de estudio en tu plan. Descansa, que también cuenta. (Un test de fallos nunca sobra.)",
        "baja": "Hoy toca descansar. Te lo has ganado: sofá, mantita y mañana más.",
    },
}


def frase(clave, nivel, **datos):
    return FRASES[clave][nivel_valido(nivel)].format(**datos)
