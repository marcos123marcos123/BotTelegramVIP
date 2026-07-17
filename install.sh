#!/usr/bin/env bash

set -e

echo "========================================="
echo "     BotTelegramVIP Installer v1.0"
echo "========================================="
echo

# Colores
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

msg() {
    echo -e "${GREEN}[OK]${NC} $1"
}

warn() {
    echo -e "${YELLOW}[INFO]${NC} $1"
}

err() {
    echo -e "${RED}[ERROR]${NC} $1"
}

#########################################
# Detectar sistema
#########################################

if [[ -n "$TERMUX_VERSION" ]]; then
    SISTEMA="termux"
else
    SISTEMA="linux"
fi

msg "Sistema detectado: $SISTEMA"

#########################################
# Instalar dependencias
#########################################

if [[ "$SISTEMA" == "termux" ]]; then

    pkg update -y
    pkg upgrade -y

    pkg install -y \
        python \
        git \
        openssl \
        clang \
        rust

    python -m pip install --upgrade pip

else

    if command -v apt >/dev/null; then

        sudo apt update

        sudo apt install -y \
            python3 \
            python3-pip \
            python3-venv \
            git

    elif command -v dnf >/dev/null; then

        sudo dnf install -y \
            python3 \
            python3-pip \
            git

    elif command -v pacman >/dev/null; then

        sudo pacman -Sy --noconfirm \
            python \
            python-pip \
            git

    else
        err "Distribución no soportada automáticamente."
        exit 1
    fi

fi

#########################################
# Entorno virtual
#########################################

if [[ "$SISTEMA" != "termux" ]]; then

    if [ ! -d venv ]; then
        python3 -m venv venv
    fi

    source venv/bin/activate

fi

#########################################
# Instalar dependencias Python
#########################################

pip install --upgrade pip

if [ -f requirements.txt ]; then
    pip install -r requirements.txt
fi

#########################################
# Crear .env
#########################################

if [ ! -f .env ]; then

cat > .env << EOF
TELEGRAM_BOT_TOKEN=
TELEGRAM_CANAL_ID=
SUPERADMIN_ID=
DATABASE_NAME=bot_gestion.db
LINK_EXPIRATION_TIME=900
LINK_COOLDOWN_TIME=300
CHECK_INTERVAL=3600
PRUEBA_GRATUITA_DIAS=7
VENTANA_ALERTA_RECORDATORIO=3600
MAX_API_RETRIES=3
EOF

warn ".env creado."

fi

#########################################
# Comprobar archivos
#########################################

FILES=(
main.py
config.py
database.py
logger.py
scheduler.py
security.py
)

for f in "${FILES[@]}"
do
    if [ ! -f "$f" ]; then
        err "Falta $f"
        exit 1
    fi
done

#########################################
# Final
#########################################

echo
msg "Instalación completada."

echo
echo "Ahora edita:"
echo

echo ".env"

echo

echo "Después ejecuta:"

if [[ "$SISTEMA" == "termux" ]]; then

    echo
    echo "python main.py"

else

    echo
    echo "source venv/bin/activate"
    echo "python main.py"

fi

echo
echo "¡Disfruta BotTelegramVIP!"