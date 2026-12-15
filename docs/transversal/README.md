# Rama `transversal` · qué se agregó para la Evaluación Final Transversal

Base: `evaluacion-3` (`f7c5472`). No toca `main` ni `evaluacion-3`. La EP3 queda tal cual.

## Qué hay nuevo

| Tema | Archivos |
|---|---|
| Informe final (9 apartados + anexos) | `docs/transversal/INFORME_EFT.md` |
| C4 nivel 4 (código) | `docs/transversal/C4_NIVEL_4.md` |
| Guion del video 5–8 min | `docs/transversal/GUION_VIDEO.md` |
| Métricas Prometheus en la API | `backend/metricas.py`, `backend/main.py` (`/metrics`) |
| Prometheus + Grafana | `deployment/monitorizacion/`, servicios nuevos en `deployment/ec2/compose.yaml` |
| CI/CD (build, test, deploy) | `.github/workflows/ci.yml`, `deployment/ec2/desplegar-ci.sh` |
| Prueba de integración | `tests/verificar_integracion.py` |
| Nginx bloquea `/metrics` | `deployment/ec2/nginx.conf` |
| Contraseña de Grafana | `deployment/ec2/iniciar.sh` (se genera en `.env`) |

## Servicios nuevos en Compose

- **prometheus** (`prom/prometheus:v2.55.1`): scraper cada 5 s sobre `api:8000/metrics`, retención 7 días.
- **grafana** (`grafana/grafana:11.3.0`): tablero provisionado **MediFlow AI · operación** (7 paneles),
  escucha solo en `127.0.0.1:3000`.

Ninguno queda expuesto a internet: `/metrics` devuelve 404 por Nginx y Grafana solo escucha en
loopback. En la demo se ve por túnel SSH o por un `cloudflared tunnel --url http://127.0.0.1:3000`
dentro de la instancia.

## Cómo correrlo

```bash
cd deployment/ec2
bash iniciar.sh          # genera .env (incluye GRAFANA_PASSWORD) y levanta Compose
docker compose ps
```

- CRM: `http://127.0.0.1:8080/crm`
- Grafana: `http://127.0.0.1:3000` (usuario `admin`, clave `GRAFANA_PASSWORD` con `grep GRAFANA_PASSWORD .env`)
- Métricas crudas: `curl http://127.0.0.1:8080/metrics` → **404** (correcto); dentro de la red:
  `docker compose exec api python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/metrics').read(200).decode())"`

## CI/CD

`.github/workflows/ci.yml`:

| Job | Qué valida |
|---|---|
| `unitarias` | 37 pruebas (RUT, agenda, reservas, inferencia) |
| `integracion` | PostgreSQL 17 real + `init.sql` + API levantada + `tests/verificar_integracion.py` |
| `imagen` | `docker build` de la API |
| `desplegar` | manual (`workflow_dispatch` con `desplegar=true`), por SSH a la EC2 |

Secretos que necesita el deploy (Settings → Secrets and variables → Actions):

| Secreto | Valor |
|---|---|
| `EC2_HOST` | IP o DNS público de la instancia |
| `EC2_USER` | `ec2-user` |
| `EC2_SSH_KEY` | clave privada PEM (contenido completo) |
| `EC2_PORT` | opcional, 22 por defecto |

El deploy corre `deployment/ec2/desplegar-ci.sh` por SSH: actualiza el código en `/opt/mediflow`
(crea el repo si venía de un ZIP), ejecuta `iniciar.sh` y espera a que `/api/health` responda.

## Pendientes que dependen de AWS

1. Encender el laboratorio y confirmar que la instancia `mediflow-ep3` existe y arranca.
2. Copiar esta rama a la instancia (el `preparar-proyector.sh` empaqueta la rama `evaluacion-3`;
   sirve el deploy del pipeline, o cambiar la rama en el script).
3. Grabar el video con `docs/transversal/GUION_VIDEO.md`.
4. Completar el Anexo A del informe con la retroalimentación literal del docente.

## Cómo levantar la demo desde cero (y qué corregir si falla)

```bash
# 1. En AWS Academy, lab activo y CloudShell en us-east-1:
curl -fsSL https://raw.githubusercontent.com/colapso05/MediFlow-AI/transversal/deployment/ec2/preparar-proyector.sh -o ~/preparar-mediflow.sh
RAMA=transversal bash ~/preparar-mediflow.sh

# 2. Si los contenedores quedaron arriba pero faltó `entrada` (Nginx), dentro de la instancia:
cd /opt/mediflow/deployment/ec2 && sudo docker compose up -d --wait

# 3. Túneles HTTPS del CRM y de Grafana:
sudo bash /opt/mediflow/deployment/ec2/tuneles-servicio.sh abrir
sudo bash /opt/mediflow/deployment/ec2/tuneles-servicio.sh urls
```

Cosas que esta rama corrige respecto a `evaluacion-3` y que hay que tener presentes:

- **El arranque puede abortar por timeout.** El primer `docker compose up --build` en una t3.small
  tarda varios minutos; el healthcheck del API (60 s de gracia, 6 reintentos) y la espera de
  `iniciar.sh` (420 s) están ampliados para que no se rinda a mitad de camino.
- **Métricas coherentes:** la API corre con **un** worker de uvicorn; con varios, cada proceso lleva
  su propio registro y Prometheus ve series inconsistentes.
- **Grafana:** el datasource se provisiona con `uid: prometheus` y `deleteDatasources` para evitar el
  choque con el uid autogenerado; la contraseña del admin solo se aplica al crear el volumen, así que
  si cambia `.env` hay que resetearla:
  `sudo docker exec ec2-grafana-1 grafana cli admin reset-admin-password <clave>`.
- **Túneles:** `cloudflared` se instala como servicio systemd (`mediflow-tunel-crm`,
  `mediflow-tunel-grafana`); si el lab se reinicia, se borran y se vuelven a crear con
  `tuneles-servicio.sh abrir`. Las URLs de Quick Tunnel cambian en cada arranque.
- **Credenciales de la demo:** el CRM usa la clave de `privado/clave-demo`; si se cambia a mano,
  hay que regenerar `privado/usuarios` con `openssl passwd -apr1`.
