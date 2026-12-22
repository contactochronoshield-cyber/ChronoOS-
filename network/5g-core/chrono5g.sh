#!/usr/bin/env bash
# ChronoOS - núcleo 5G privado de LABORATORIO (Open5GS + UERANSIM)
# Ubuntu Server 22.04 o 24.04, x86_64. Usar primero en una máquina dedicada.
set -euo pipefail

DBCTL_URL="https://raw.githubusercontent.com/open5gs/open5gs/main/misc/db/open5gs-dbctl"
UERANSIM_DIR=/opt/chrono/UERANSIM
# SIM de PRUEBA pública (la que trae UERANSIM). Nunca usarla con un cliente.
TEST_IMSI=999700000000001
TEST_KEY=465B5CE8B199B49FAA5F0A2EE238A6BC
TEST_OPC=E8ED289DEBA952E4283B54E88E6183CA

morir() { echo "ERROR: $*" >&2; exit 1; }
es_root() { [ "$(id -u)" -eq 0 ] || morir "ejecuta con sudo"; }

revisar() {
  es_root
  . /etc/os-release
  [ "$ID" = ubuntu ] || morir "se necesita Ubuntu"
  case "$VERSION_CODENAME" in jammy|noble) ;; *) morir "usa Ubuntu 22.04 o 24.04" ;; esac
  [ "$(uname -m)" = x86_64 ] || morir "se necesita un equipo x86_64"
  grep -qw avx /proc/cpuinfo || morir "la CPU no tiene AVX (MongoDB 8 lo exige)"
}

instalar_dbctl() {
  command -v open5gs-dbctl >/dev/null && return
  curl -fsSL "$DBCTL_URL" -o /usr/local/bin/open5gs-dbctl
  chmod 755 /usr/local/bin/open5gs-dbctl
}

configurar_red() {
  cat >/usr/local/sbin/chrono5g-nat <<'EOF'
#!/bin/sh
sysctl -w net.ipv4.ip_forward=1
iptables -t nat -C POSTROUTING -s 10.45.0.0/16 ! -o ogstun -j MASQUERADE 2>/dev/null ||
iptables -t nat -A POSTROUTING -s 10.45.0.0/16 ! -o ogstun -j MASQUERADE
iptables -C FORWARD -i ogstun -j ACCEPT 2>/dev/null || iptables -I FORWARD -i ogstun -j ACCEPT
iptables -C FORWARD -o ogstun -j ACCEPT 2>/dev/null || iptables -I FORWARD -o ogstun -j ACCEPT
EOF
  chmod 755 /usr/local/sbin/chrono5g-nat
  cat >/etc/systemd/system/chrono5g-nat.service <<'EOF'
[Unit]
Description=NAT para el 5G privado
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/chrono5g-nat
[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --now chrono5g-nat
}

instalar() {
  revisar
  apt-get update
  apt-get install -y curl gnupg software-properties-common iptables
  curl -fsSL https://pgp.mongodb.com/server-8.0.asc |
    gpg --dearmor --yes -o /usr/share/keyrings/mongodb-server-8.0.gpg
  echo "deb [ arch=amd64 signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg ] https://repo.mongodb.org/apt/ubuntu $VERSION_CODENAME/mongodb-org/8.0 multiverse" \
    >/etc/apt/sources.list.d/mongodb-org-8.0.list
  apt-get update
  apt-get install -y mongodb-org
  systemctl enable --now mongod
  add-apt-repository -y ppa:open5gs/latest
  apt-get update
  apt-get install -y open5gs
  instalar_dbctl
  configurar_red
  echo "Núcleo instalado. Siguiente: sudo $0 simulador"
}

simulador() {
  revisar
  apt-get install -y git make gcc g++ cmake libsctp-dev lksctp-tools iproute2
  [ -d "$UERANSIM_DIR" ] || git clone https://github.com/aligungr/UERANSIM "$UERANSIM_DIR"
  make -C "$UERANSIM_DIR"
  open5gs-dbctl add "$TEST_IMSI" "$TEST_KEY" "$TEST_OPC" || echo "La SIM de prueba quizá ya existe"
  cat <<EOF

Listo. Abre dos terminales:
  1) sudo $UERANSIM_DIR/build/nr-gnb -c $UERANSIM_DIR/config/open5gs-gnb.yaml
  2) sudo $UERANSIM_DIR/build/nr-ue  -c $UERANSIM_DIR/config/open5gs-ue.yaml
En una tercera:  ping -I uesimtun0 -c 4 8.8.8.8
EOF
}

estado() {
  systemctl is-active mongod open5gs-amfd open5gs-smfd open5gs-upfd open5gs-udmd open5gs-udrd open5gs-ausfd || true
}

sim_alta() {
  es_root
  local imsi=${1:-} k opc
  [[ $imsi =~ ^[0-9]{15}$ ]] || morir "uso: $0 sim-alta IMSI (15 dígitos)"
  read -rsp "Clave K: " k; echo
  read -rsp "OPc: " opc; echo
  [[ $k =~ ^[0-9A-Fa-f]{32}$ && $opc =~ ^[0-9A-Fa-f]{32}$ ]] || morir "K y OPc son 32 caracteres hex"
  open5gs-dbctl add "$imsi" "$k" "$opc"
}

sim_baja() {
  es_root
  [[ ${1:-} =~ ^[0-9]{15}$ ]] || morir "uso: $0 sim-baja IMSI"
  open5gs-dbctl remove "$1"
}

sim_lista() {
  mongosh open5gs --quiet --eval 'db.subscribers.find().forEach(s => print(s.imsi))'
}

case "${1:-}" in
  instalar)  instalar ;;
  simulador) simulador ;;
  estado)    estado ;;
  sim-alta)  sim_alta "${2:-}" ;;
  sim-baja)  sim_baja "${2:-}" ;;
  sim-lista) sim_lista ;;
  *) echo "uso: sudo $0 {instalar|simulador|estado|sim-alta IMSI|sim-baja IMSI|sim-lista}" ;;
esac
