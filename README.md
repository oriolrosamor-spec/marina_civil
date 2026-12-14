# Marina Civil 2027 · Plataforma de preparación (no oficial)

App en [Streamlit](https://streamlit.io) para preparar la oposición al Cuerpo Especial Facultativo de Marina Civil: temario, tests con repaso de fallos, simulacro de sorteo de bolas y seguimiento del proceso selectivo.

## Estructura

| Archivo | Qué hace |
|---|---|
| `app.py` | Páginas y navegación (Inicio, Convocatoria, Comunes, Específicas, Tests, Simulacro, Mi progreso…) |
| `comun.py` | Temario, estilos, visor de documentos, fechas reales de los commits |
| `motor_test.py` | Tests: modo estudio, modo examen, orden aleatorio y repaso de fallos |
| `progreso.py` | Notas, preguntas falladas y panel «Mi progreso» |
| `usuarios.py` | Acceso, solicitudes de alta y panel de administración |
| `almacen.py` | Dónde se guardan los datos de usuarios (repositorio privado) |
| `sorteo.py` | Simulacro del sorteo de bolas del 3er ejercicio |
| `vigilar_ministerio.py` | Vigila la web del Ministerio (GitHub Actions) y abre un issue si cambia |

## Añadir material

Los archivos se nombran `CÓDIGO_SUB_Descripcion_Tipo.ext` y se colocan en su carpeta:

```
materiales/comunes/{pdfs,resumenes,tests,audios,diagramas}/C001_00_Constitucion_Espanola_Normativa.pdf
materiales/especificas/{pdfs,resumenes,tests,diagramas}/E025_00_SOLAS_Cap_I_Normativa.pdf
materiales/seguimiento/<fase>/documento.pdf
materiales/ingles/textos/*.pdf · materiales/ingles/glosario.csv
materiales/supuestos_practicos/*.pdf
```

La app muestra la descripción como título legible («Constitucion Espanola»). Las secciones sin material se ocultan solas.

**Tests (CSV, UTF-8, separador `,` o `;`):**

```
pregunta,opcion_a,opcion_b,opcion_c,opcion_d,correcta,explicacion
"¿…?","…","…","…","…","B","Fundamento legal…"
```

## Temas maquetados (diseño común)

Todos los temas redactados comparten maqueta (Source Serif 4 + Inter, firma «Uri Ros · Marina Civil 2027»):

- `exposiciones/CXXX.md` → `materiales/comunes/resumenes/CXXX_01_Exposicion_Oral_Resumen.pdf` (oral, ~1.300 palabras)
- `contenidos/EXXX.md` → `materiales/especificas/resumenes/EXXX_01_Desarrollo_Resumen.pdf` (desarrollo escrito)

```bash
python3 contenidos/maquetar.py E001 C003     # o: todos
```

### Normativa desde el BOE (mismo diseño)

`contenidos/normativa.json` indica qué tramo de cada norma (bloques del BOE) corresponde a cada tema.
`contenidos/normativa.py` lo descarga de la API de legislación consolidada del BOE, lo maqueta con la
portada común en `materiales/<bloque>/pdfs/` y guarda los enlaces oficiales en `data/normativa_enlaces.json`,
que la web muestra en cada tema.

```bash
python3 contenidos/normativa.py E001 C006            # o: todos
python3 contenidos/normativa.py --buscar "638/2007"  # localizar una norma
python3 contenidos/normativa.py --indice BOE-A-2007-10951
```

## Gestor de material (tu Mac)

Una ventana tipo «Google Drive» en el navegador para subir, descargar, renombrar y borrar
material (PDF, tests CSV, audios, BOE…) sin usar git. Solo puede tocar `materiales/`.

**Instalar** (una vez, en Terminal):

```bash
curl -fsSL https://raw.githubusercontent.com/oriolrosamor-spec/marina_civil/main/herramientas/instalar_mac.sh | bash
```

Crea el icono **«Gestor Marina Civil»** en el Escritorio: doble clic para abrirlo. La primera vez pide un
token de GitHub (*fine-grained*, solo para `marina_civil`, permiso *Contents: Read and write*), que se guarda
en el Llavero de macOS. Para cambiarlo: `python3 ~/MarinaCivil/gestor_material.py --token`.

- **Por temas:** entra en un tema (p. ej. E038) y pulsa «+ Subir resumen / test / …»; el nombre se pone solo.
- **Carpetas:** navega como en Drive y arrastra archivos a la ventana.
- Los tests CSV se validan antes de subirse. Cada cambio es un commit: la web se actualiza en 1–2 minutos.

### Relator (resúmenes → audio)

Botón **🎙️ Relator** del gestor, o el icono 🎙️ junto a cada PDF de *Resúmenes*. Convierte el texto en MP3 con
voz neuronal española (**Álvaro**, `es-ES-AlvaroNeural`, o Elvira) mediante `edge-tts`, y:

- en los temas maquetados lee el texto original (`exposiciones/CXXX.md` o `contenidos/EXXX.md`); en los orales ajusta el ritmo para que dure
  **≈ 10 minutos**; en otros PDFs extrae el texto (no sirve con PDFs escaneados);
- sube el audio a `materiales/<bloque>/audios/CXXX_SS_Descripcion_Audio.mp3` y guarda una copia en
  `~/MarinaCivil/audios`.

La primera vez instala por sí mismo `edge-tts` y `pypdf` en `~/MarinaCivil/.relator` (~1 minuto). Necesita internet.

## Configuración (secretos de Streamlit)

En Streamlit Cloud: *App → Settings → Secrets*. En local: `.streamlit/secrets.toml` (no se sube a git).

```toml
# Cuenta de administración (ya no está en el código)
ADMIN_USUARIO = "oriol"
ADMIN_CLAVE   = "una-clave-larga-y-nueva"

# Token de GitHub con permiso de escritura SOLO sobre el repositorio de datos
GITHUB_TOKEN = "github_pat_..."

# Repositorio PRIVADO donde se guardan usuarios, solicitudes, notas y fallos
DATA_REPO   = "oriolrosamor-spec/marina_civil_datos"

# Repositorio de la app (para la fecha de «Actualizado» y los avisos NUEVO)
GITHUB_REPO = "oriolrosamor-spec/marina_civil"
```

### Puesta en marcha de los datos privados

1. Crea en GitHub un repositorio **privado** vacío, p. ej. `marina_civil_datos` (con un README para que tenga rama principal).
2. Crea un *fine-grained token* (GitHub → Settings → Developer settings) con acceso **solo** a ese repositorio y permiso *Contents: Read and write*.
3. Pon los secretos de arriba en Streamlit Cloud y reinicia la app.

Si falta `DATA_REPO`, la app sigue guardando en `GITHUB_REPO` (como antes) y muestra un aviso al administrador. Sin `GITHUB_TOKEN`, guarda en `datos_local/` (solo para pruebas).

Las claves de los opositores se guardan con PBKDF2-SHA256 y sal. Las cuentas antiguas (SHA-256) siguen funcionando y se actualizan solas al iniciar sesión.

## Ejecutar en local

```bash
pip install -r requirements.txt
streamlit run app.py
```
