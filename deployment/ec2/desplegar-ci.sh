#!/usr/bin/env bash
# Deploy desde GitHub Actions: se ejecuta por SSH dentro de la EC2 de la demo.
#
#   ssh usuario@host 'RAMA=transversal sudo -n bash -s' < deployment/ec2/desplegar-ci.sh
#
# Deja el checkout en /opt/mediflow (crea el repo si venía de un ZIP), actualiza
# el código de la rama y vuelve a levantar Docker Compose. No toca .env ni
# privado/: son archivos ignorados por git y conservan las claves de la demo.
set -euo pipefail

RAMA="${RAMA:-transversal}"
REPO="${REPO:-https://github.com/colapso05/MediFlow-AI.git}"
DESTINO="${DESTINO:-/opt/mediflow}"

mkdir -p "$DESTINO"
cd "$DESTINO"

if [[ ! -d .git ]]; then
    git init -q
    git remote add origin "$REPO" 2>/dev/null || git remote set-url origin "$REPO"
fi

git fetch -q --depth 1 origin "$RAMA"
git checkout -q -f -B "$RAMA" FETCH_HEAD
echo "Código actualizado: $(git rev-parse --short HEAD) (rama $RAMA)"

cd deployment/ec2
bash iniciar.sh

for _ in $(seq 1 30); do
    if curl -fsS --max-time 5 http://127.0.0.1:8080/api/health; then
        echo
        echo "Deploy OK: la API responde a través de Nginx."
        exit 0
    fi
    sleep 2
done

echo "La API no respondió después del deploy." >&2
docker compose ps >&2
docker compose logs --no-color --tail 40 api >&2
exit 1
