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
    [[ "$ARCH" != amd64 ]] || grep -qw avx /proc/cpuinfo ||
        die "La CPU no tiene AVX (MongoDB 8 lo exige)."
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

install_red() {
    cat > /usr/local/sbin/chrono5g-nat <<'NAT'
#!/bin/sh
sysctl -w net.ipv4.ip_forward=1
iptables -t nat -C POSTROUTING -s 10.45.0.0/16 ! -o ogstun -j MASQUERADE 2>/dev/null ||
iptables -t nat -A POSTROUTING -s 10.45.0.0/16 ! -o ogstun -j MASQUERADE
iptables -C FORWARD -i ogstun -j ACCEPT 2>/dev/null || iptables -I FORWARD -i ogstun -j ACCEPT
iptables -C FORWARD -o ogstun -j ACCEPT 2>/dev/null || iptables -I FORWARD -o ogstun -j ACCEPT
NAT
    chmod 755 /usr/local/sbin/chrono5g-nat
    cat > /etc/systemd/system/chrono5g-nat.service <<'UNIT'
[Unit]
Description=NAT para el 5G privado
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/chrono5g-nat
[Install]
WantedBy=multi-user.target
UNIT
    systemctl daemon-reload
    systemctl enable --now chrono5g-nat
}

install_lab() {
    preflight
    local dir=/opt/chrono/UERANSIM
    DEBIAN_FRONTEND=noninteractive apt-get install -y \
        git make gcc g++ cmake libsctp-dev lksctp-tools iproute2 iptables
    if ! command -v open5gs-dbctl >/dev/null; then
        curl -fsSL https://raw.githubusercontent.com/open5gs/open5gs/main/misc/db/open5gs-dbctl \
            -o /usr/local/bin/open5gs-dbctl
        chmod 755 /usr/local/bin/open5gs-dbctl
    fi
    install_red
    [[ -d "$dir" ]] || git clone https://github.com/aligungr/UERANSIM "$dir"
    make -C "$dir"
    # SIM de prueba publica de UERANSIM: nunca usarla con clientes
    open5gs-dbctl add 999700000000001 465B5CE8B199B49FAA5F0A2EE238A6BC \
        E8ED289DEBA952E4283B54E88E6183CA || echo "[INFO] La SIM de prueba quiza ya existe"
    echo "Terminal 1: sudo $dir/build/nr-gnb -c $dir/config/open5gs-gnb.yaml"
    echo "Terminal 2: sudo $dir/build/nr-ue -c $dir/config/open5gs-ue.yaml"
    echo "Terminal 3: ping -I uesimtun0 -c 4 8.8.8.8"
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
    lab)
        [[ $EUID -eq 0 ]] || die "Ejecutar con sudo."
        install_lab
        ;;
    *)
        echo "Uso: sudo $0 {check|install|status|lab}"
        exit 2
        ;;
esac
