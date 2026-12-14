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
