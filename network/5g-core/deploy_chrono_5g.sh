#!/usr/bin/env bash
set -Eeuo pipefail

SERVICES=(
  mongod
  open5gs-nrfd
  open5gs-scpd
  open5gs-amfd
  open5gs-smfd
  open5gs-upfd
  open5gs-ausfd
  open5gs-udmd
  open5gs-udrd
  open5gs-pcfd
  open5gs-nssfd
)

die() {
    echo "[ERROR] $*" >&2
    exit 1
}

preflight() {
    if [[ -n "${PREFIX:-}" && -d "$PREFIX/etc" ]]; then
        die "Entorno Termux/Android detectado. El núcleo Open5GS debe desplegarse en un servidor Ubuntu compatible; Termux puede ejecutar la API de Chrono."
    fi

    [[ -f /etc/os-release ]] || die "Sistema no identificado: se requiere Ubuntu 22.04 o 24.04."

    . /etc/os-release

    [[ "$ID" == ubuntu ]] || die "Solo Ubuntu compatible."
    [[ "$VERSION_CODENAME" == jammy ||
       "$VERSION_CODENAME" == noble ]] ||
       die "Ubuntu 22.04 o 24.04 requerido."

    command -v systemctl >/dev/null ||
        die "Se requiere systemd."

    SYSTEMD_PID1="$(ps -p 1 -o comm= 2>/dev/null | tr -d "[:space:]")"
    [[ "$SYSTEMD_PID1" == "systemd" ]] ||
        die "Se requiere systemd real como PID 1. PRoot y Termux no son compatibles."

    command -v apt-get >/dev/null ||
        die "Se requiere apt."

    ARCH="$(dpkg --print-architecture)"
    [[ "$ARCH" == amd64 || "$ARCH" == arm64 ]] ||
        die "Arquitectura no admitida: $ARCH"

    echo "[OK] Ubuntu: $VERSION_CODENAME"
    echo "[OK] Arquitectura: $ARCH"
    echo "[OK] systemd disponible"
}

install_core() {
    preflight

    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y \
        ca-certificates curl gnupg software-properties-common

    install -d -m 0755 /usr/share/keyrings

    curl -fsSL https://pgp.mongodb.com/server-8.0.asc |
        gpg --dearmor --yes \
        -o /usr/share/keyrings/mongodb-server-8.0.gpg

    chmod 0644 /usr/share/keyrings/mongodb-server-8.0.gpg

    cat > /etc/apt/sources.list.d/mongodb-org-8.0.list <<REPO
deb [ arch=$ARCH signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg ] https://repo.mongodb.org/apt/ubuntu $VERSION_CODENAME/mongodb-org/8.0 multiverse
REPO

    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y mongodb-org

    systemctl enable --now mongod
    systemctl is-active --quiet mongod ||
        die "MongoDB no inició correctamente."

    add-apt-repository -y ppa:open5gs/latest
    apt-get update

    DEBIAN_FRONTEND=noninteractive apt-get install -y open5gs

    echo
    echo "===== VERIFICACIÓN DE SERVICIOS ====="
    status

    echo
    echo "[OK] Paquetes Open5GS instalados."
    echo "[INFO] La configuración de RAN, PLMN, interfaces y radio requiere datos del despliegue."
}

status() {
    local failures=0
    local service load_state

    [[ "$(ps -p 1 -o comm= 2>/dev/null | tr -d "[:space:]")" == "systemd" ]] ||
        die "systemd no es PID 1. No se pueden verificar servicios reales en este entorno."

    for service in "${SERVICES[@]}"; do
        if systemctl is-active --quiet "$service.service"; then
            echo "[ACTIVE] $service"
            continue
        fi

        load_state="$(systemctl show "$service.service" --property=LoadState --value 2>/dev/null || true)"

        if [[ "$load_state" == "loaded" ]]; then
            echo "[INACTIVE] $service"
        else
            echo "[NOT INSTALLED] $service"
        fi
        ((failures+=1))
    done

    echo "Servicios no operativos: $failures de ${#SERVICES[@]}"
    (( failures == 0 ))
}

case "${1:-check}" in
    check)
        preflight
        ;;
    install)
        [[ $EUID -eq 0 ]] || die "Ejecutar con sudo."
        install_core
        ;;
    status)
        [[ $EUID -eq 0 ]] || die "Ejecutar con sudo."
        status
        ;;
    *)
        echo "Uso: sudo $0 {check|install|status}"
        exit 2
        ;;
esac
