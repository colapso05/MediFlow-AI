#!/usr/bin/env bash
# Túneles HTTPS temporales (cloudflared) para el CRM (8080) y Grafana (3000).
#
#   sudo bash tuneles-servicio.sh abrir     -> instala y arranca los servicios
#   sudo bash tuneles-servicio.sh cerrar    -> los detiene y elimina
#   sudo bash tuneles-servicio.sh urls      -> muestra las URLs activas
#
# Los túneles de Quick Tunnel cambian de URL cada vez que se reinician y duran
# mientras el servicio esté arriba. Grafana queda detrás de su propio login.
set -euo pipefail

accion="${1:-abrir}"
BIN=/usr/local/bin/cloudflared
URL_CLOUDFLARED=https://github.com/cloudflare/cloudflared/releases/download/2026.11.1/cloudflared-linux-amd64

declarar_servicio() {
    local nombre=$1 puerto=$2
    cat > "/etc/systemd/system/mediflow-tunel-${nombre}.service" <<EOF
[Unit]
Description=MediFlow tunel ${nombre} (cloudflared)
After=network-online.target docker.service

[Service]
ExecStart=${BIN} tunnel --url http://127.0.0.1:${puerto} --no-autoupdate
Restart=always
RestartSec=5
StandardOutput=append:/var/log/mediflow-tunel-${nombre}.log
StandardError=append:/var/log/mediflow-tunel-${nombre}.log

[Install]
WantedBy=multi-user.target
EOF
}

case "$accion" in
abrir)
    if [[ ! -x "$BIN" ]]; then
        curl -fsSL -o "$BIN" "$URL_CLOUDFLARED"
        chmod +x "$BIN"
    fi
    declarar_servicio crm 8080
    declarar_servicio grafana 3000
    systemctl daemon-reload
    systemctl enable --now mediflow-tunel-crm mediflow-tunel-grafana
    sleep 20
    for n in crm grafana; do
        printf '%s=%s\n' "$n" \
            "$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "/var/log/mediflow-tunel-$n.log" | tail -1 || true)"
    done
    ;;
cerrar)
    systemctl disable --now mediflow-tunel-crm mediflow-tunel-grafana 2>/dev/null || true
    rm -f /etc/systemd/system/mediflow-tunel-crm.service /etc/systemd/system/mediflow-tunel-grafana.service
    systemctl daemon-reload
    echo "tuneles cerrados"
    ;;
urls)
    for n in crm grafana; do
        printf '%s=%s\n' "$n" \
            "$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "/var/log/mediflow-tunel-$n.log" | tail -1 || true)"
    done
    ;;
*)
    printf 'Uso: bash tuneles-servicio.sh [abrir|cerrar|urls]\n' >&2
    exit 2
    ;;
esac
