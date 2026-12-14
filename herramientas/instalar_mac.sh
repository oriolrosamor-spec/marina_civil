#!/bin/bash
# Instala el Gestor de material de Marina Civil en tu Mac y crea un icono en el Escritorio.
# Uso (en Terminal):
#   curl -fsSL https://raw.githubusercontent.com/oriolrosamor-spec/marina_civil/main/herramientas/instalar_mac.sh | bash
set -e

DIR="$HOME/MarinaCivil"
URL="https://raw.githubusercontent.com/oriolrosamor-spec/marina_civil/main/herramientas/gestor_material.py"
LANZADOR="$HOME/Desktop/Gestor Marina Civil.command"

echo "⚓ Instalando el Gestor de material de Marina Civil…"

if ! python3 -c "import sys; assert sys.version_info >= (3, 8)" 2>/dev/null; then
  echo "✗ Falta Python 3. Ejecuta:  xcode-select --install   y vuelve a lanzar este instalador."
  exit 1
fi

mkdir -p "$DIR"
curl -fsSL "$URL" -o "$DIR/gestor_material.py"

cat > "$LANZADOR" <<'LANZ'
#!/bin/bash
# Doble clic para abrir el Gestor de material de Marina Civil.
DIR="$HOME/MarinaCivil"
URL="https://raw.githubusercontent.com/oriolrosamor-spec/marina_civil/main/herramientas/gestor_material.py"
clear
# Se actualiza solo a la última versión publicada (si hay conexión).
if curl -fsSL --max-time 10 "$URL" -o "$DIR/.gestor_nuevo.py" 2>/dev/null; then
  mv "$DIR/.gestor_nuevo.py" "$DIR/gestor_material.py"
fi
cd "$DIR" && python3 gestor_material.py "$@"
LANZ
chmod +x "$LANZADOR"

echo "✓ Gestor instalado en $DIR"
echo "✓ Icono creado en el Escritorio: «Gestor Marina Civil»"
echo ""
echo "Ahora se abrirá por primera vez y te pedirá el token de GitHub."
echo ""
cd "$DIR" && python3 gestor_material.py < /dev/tty
