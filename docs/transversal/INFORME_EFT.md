# MediFlow AI · Informe técnico final (EFT ITY1102)

**Autores:** Demis Zúñiga · Bruno Burgos · Matías Cortez
**Asignatura:** ITY1102 — Arquitectura de Sistemas de Inteligencia Artificial · Duoc UC
**Entrega:** Evaluación Final Transversal (versión final del proyecto del semestre)
**Repositorio:** `colapso05/MediFlow-AI`, rama `transversal` (base: `evaluacion-3`, commit `f7c5472`)

> Este informe integra el diseño de la Evaluación Parcial 2 (arc42 y C4 en
> `docs/EP2_Zuniga_Burgos_Cortez.pdf`) con el despliegue verificado de la Evaluación Parcial 3
> (`docs/ep3/MediFlow_AI_EP3_Informe_AWS.pdf`) y agrega lo que el transversal exige y aún no estaba:
> pipeline CI/CD, C4 nivel 4, observabilidad con Prometheus y Grafana, justificación AIaaS y la
> retroalimentación incorporada.

---

## Estado de la entrega

| Entregable | Dónde está | Estado |
|---|---|---|
| Informe técnico (este documento) | `docs/transversal/INFORME_EFT.md` | listo |
| arc42 completo | `docs/EP2_Zuniga_Burgos_Cortez.pdf` (12 capítulos) + este informe | integrado |
| Código fuente | rama `transversal` | listo |
| Pipeline CI/CD | `.github/workflows/ci.yml` | listo (build, test, deploy) |
| Observabilidad | `deployment/monitorizacion/` + `/metrics` en la API | listo |
| C4 nivel 4 (código) | `docs/transversal/C4_NIVEL_4.md` | listo |
| Presentación (6 láminas) | `docs/ep3/MediFlow_AI_EP3_Defensa_AWS.pdf` | base lista; ajustar cierre EFT |
| Video demostrativo 5–8 min | guion en `docs/transversal/GUION_VIDEO.md` | **por grabar** |
| Evidencia de pruebas | `docs/ep3/RESULTADOS_EC2.json`, `RESULTADOS_LOCUST_*.csv` | listo |

---

## 1.1 Introducción y objetivos

### a. Caso empresarial y objetivos del sistema de IA

MediFlow AI es el sistema de agendamiento de una clínica ficticia. El paciente conversa por un
simulador de WhatsApp (agente LLM); recepción gestiona la agenda en un CRM web. El sistema
interpreta la intención, consulta disponibilidad real, **registra la cita**, y permite reagendar o
cancelar. No diagnostica ni receta: el agente agenda, el personal decide.

En la EP3 se añadió el segundo componente de IA del proyecto: un **predictor de inasistencia** que
estima, para una cita futura confirmada, la probabilidad de que el paciente no asista y sugiere si
conviene priorizar el recordatorio.

Objetivos:

1. Reservar, reagendar y cancelar horas médicas sin doble agendamiento.
2. Dar a recepción una decisión asistida sobre qué citas recordar primero.
3. Operar en AWS con un costo acotado a un entorno de demostración.

### b. Coherencia entre objetivos de la empresa y solución

| Necesidad de la clínica | Cómo la resuelve el sistema |
|---|---|
| Menos llamadas por agendamiento | agente conversacional + herramientas sobre la agenda real |
| Sin citas duplicadas | transacción en PostgreSQL: bloqueo `FOR UPDATE`, índice único parcial e idempotencia |
| Recepción con control | CRM sobre la misma base, no sobre el texto de la conversación |
| Menos ausencias | predictor de inasistencia con factores explicables y recomendación de recordatorio |

### c. Stakeholders y restricciones

| Stakeholder | Qué espera |
|---|---|
| Paciente | responder rápido, confirmar antes de reservar, horarios reales |
| Recepción | ver y mover la agenda, marcar asistencia, revisar conversaciones |
| Administración | costo predecible, trazabilidad, no exponer datos |
| Proveedor de LLM (DeepSeek) | recibe el prompt con datos personales enmascarados |

Restricciones: entorno de laboratorio AWS Academy con créditos y credenciales temporales; una
instancia para la demo; datos ficticios; presupuesto de la demo ~USD 20/mes (instancia, disco, IPv4);
el equipo tiene tres integrantes y dos semanas de encargo.

---

## 1.2 Contexto y alcance

### a. Diagrama de contexto (C4 nivel 1)

El C4 nivel 1 está en `docs/EP2_Zuniga_Burgos_Cortez.pdf`, capítulo 3 (figura C1). Vecinos: paciente,
personal administrativo, proveedor de LLM (DeepSeek), sistema de ficha clínica (HIS), pasarela de
correo/SMS y pasarela de pagos (fuera de alcance).

### b. Interfaces externas, usuarios y flujo de datos

| Interfaz | Protocolo | Quién la usa |
|---|---|---|
| Simulador de WhatsApp (`/app`, `/demo`) | HTTPS (Nginx) → HTTP interno | paciente |
| CRM (`/crm`) | HTTPS con autenticación básica | recepción |
| API REST (`/api/*`) | HTTPS/JSON, autenticación básica en la demo | CRM, simulador, Postman |
| Predicción (`POST /api/predicciones/inasistencia`) | REST/JSON | CRM |
| Inferencia interna (`POST /invocations`) | HTTP en la red de Docker | API |
| Cola de eventos | AMQP (RabbitMQ) | inferencia → consumidor |
| LLM (DeepSeek) | HTTPS saliente | agente |

Flujo de datos: mensaje del paciente → `POST /api/chat` → agente LangGraph → herramientas →
PostgreSQL → respuesta. Flujo de predicción: CRM → `POST /api/predicciones/inasistencia` → servicio
de inferencia → PostgreSQL/RabbitMQ (evento) → consumidor registra y confirma.

---

## 1.3 Estrategia de solución

### a. Arquitectura seleccionada y justificación

Dos capas de decisión, tal como quedó en las parciales:

- **Diseño objetivo (EP2):** arquitectura empresarial en AWS con EKS, ALB, RDS Multi-AZ, Redis/SQS,
  WAF y CloudFront, dimensionada sobre 72.000 turnos/mes con pico de 5×. Es la evolución propuesta.
- **Despliegue demostrado (EP3):** una instancia EC2 (t3.small, Amazon Linux 2023, 8 GiB gp3) con
  Docker Compose y seis servicios. Es la alternativa a SageMaker autorizada por el docente, según
  registra el informe de la EP3.

La justificación de fondo: el sistema es interactivo y de bajo volumen; el costo dominante en la
arquitectura empresarial es la infraestructura (EKS/RDS), no el modelo. Para una clínica de este
tamaño y un piloto, una instancia con contenedores entrega la misma separación de responsabilidades
(Nginx, API, inferencia, cola, consumidor, base) a una fracción del costo.

### b. Tecnologías, patrones y principios

| Pieza | Tecnología | Motivo |
|---|---|---|
| Agente | Python + LangGraph, LLM DeepSeek | ciclo razonar–actuar con herramientas y límites |
| API | FastAPI | contratos OpenAPI, validación Pydantic, pruebas con TestClient |
| Base | PostgreSQL 17 | transacciones, `FOR UPDATE`, índice único parcial |
| Mensajería | RabbitMQ 4 (AMQP) | desacoplar el evento de predicción del request |
| Inferencia | FastAPI en contenedor | mismo contrato que un endpoint gestionado, portable |
| Entrada | Nginx (auth básica, TLS, rate limit 10 r/s) | seguridad mínima del entorno de demo |
| Observabilidad | Prometheus + Grafana | métricas de la API y tablero operativo |
| Contenedores | Docker Compose | reproducibilidad y separación de servicios |
| CI/CD | GitHub Actions | build, pruebas y deploy por SSH |

Patrones: **microservicios/contenedores** (servicios separados por responsabilidad),
**event-driven** (cola de eventos con consumidor y ACK), **gateway** (Nginx como punto de entrada),
**idempotencia** (clave de reserva + huella de la solicitud), **circuit breaker lógico** (la API
degrada a inferencia local si el servicio de inferencia falla), **guardrails** de entrada y salida en
el agente.

### c. Cumplimiento de principios y alternativas consideradas

| Principio | Cómo se cumple | Evidencia |
|---|---|---|
| Escalabilidad | stateless en API; escala horizontal con réplicas; la cola absorbe el pico | compose; diseño EP2 |
| Flexibilidad | inferencia desacoplada (contenedor, SageMaker opcional) | `deployment/sagemaker/endpoint.yaml` |
| Seguridad | auth + TLS, rate limit, guardrails, RLS no aplica (datos ficticios), sin PII en el modelo | `nginx.conf`, `tests/verificar_agente.py` |
| Observabilidad | `/metrics` + Prometheus + Grafana + logs de errores y eventos | `deployment/monitorizacion/` |
| Confiabilidad | healthchecks, `depends_on: service_healthy`, reintentos, idempotencia | `compose.yaml` |

Alternativas evaluadas: EKS vs EC2/Compose (se documenta el cambio de alcance), SageMaker vs
contenedor propio (se implementan ambos; el contenedor es el demostrado), Nginx vs ALB (Nginx en la
demo, ALB en el diseño), RabbitMQ vs SQS (RabbitMQ local, SQS en el diseño).

---

## 1.4 Bloques de construcción

### a. Diagramas C4

| Nivel | Dónde | Qué muestra |
|---|---|---|
| 1 Contexto | EP2 cap. 3 (C1) | sistema, usuarios y sistemas externos |
| 2 Contenedores | EP2 cap. 5.2 + EP3 informe fig. 1 | servicios desplegados y sus protocolos |
| 3 Componentes | EP2 cap. 5.3 | componentes internos de la API y del agente |
| **4 Código** | **`docs/transversal/C4_NIVEL_4.md`** | **clases y módulos: reservas, predicción, agente, herramientas** |

### b. Relaciones e interrelaciones

- La API es la única que habla con PostgreSQL; el agente lo hace a través de `herramientas.py`.
- La inferencia también escribe en PostgreSQL (registro del evento) y publica en RabbitMQ.
- El consumidor solo lee la cola y confirma (ACK).
- Nginx es el único proceso con puerto publicado; el resto solo es visible en la red de Docker.
- Prometheus consulta `/metrics` de la API por la red interna; Grafana consulta Prometheus.

---

## 1.5 Runtime y despliegue

### a. Flujos principales

**Agendamiento.** `POST /api/chat` → guardrail de entrada → agente LangGraph → herramientas
(`buscar_especialidades`, `buscar_medicos`, `buscar_horarios`, `reservar`, `mis_citas`, `cancelar`,
`reagendar`) → `reservas.py` con transacción y bloqueo → PostgreSQL → respuesta con guardrail de
salida.

**Predicción.** CRM → `POST /api/predicciones/inasistencia` → `INFERENCIA_URL` (servicio de
inferencia) → `predecir_inasistencia()` → evento en RabbitMQ → consumidor lo registra y hace ACK.
Si la inferencia no responde, la API devuelve 502 (no inventa una probabilidad).

**Consumo de API.** Cliente externo con auth básica → Nginx → API; límite de 10 r/s con ráfaga de 20
sobre el endpoint de predicción (responde 429 al excederlo).

### b. Infraestructura en AWS y disponibilidad

EC2 t3.small en us-east-1 (Amazon Linux 2023) con Docker Compose y seis contenedores (API,
inferencia, consumidor, PostgreSQL, RabbitMQ, Nginx) más Prometheus y Grafana en la rama
`transversal`. **Es un entorno de demostración de una instancia: no hay alta disponibilidad**; la
topología Multi-AZ con ALB, RDS y EKS está documentada como diseño en la EP2 y no se presenta como
desplegada.

### c. Estrategia CI/CD y pipeline implementado

`.github/workflows/ci.yml`, cuatro jobs:

| Job | Qué hace | Cuándo |
|---|---|---|
| `unitarias` | instala dependencias y corre 37 pruebas unitarias (RUT, agenda, reservas, inferencia) | push y pull request |
| `integracion` | levanta PostgreSQL 17 como servicio, carga `database/init.sql`, arranca la API y ejecuta `tests/verificar_integracion.py` (salud, catálogos, predicción, 422, `/metrics`, CRM) | push y pull request |
| `imagen` | `docker build` de la imagen de la API | push y pull request |
| `desplegar` | por SSH a la EC2: actualiza el código de la rama y vuelve a levantar Compose (`deployment/ec2/desplegar-ci.sh`) | manual (`workflow_dispatch` con `desplegar=true`) y con secretos `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY` |

El deploy es **manual a propósito**: las credenciales del laboratorio AWS Academy son temporales y la
instancia se apaga al terminar la sesión. El pipeline está completo (build, test, deploy) y el deploy
se ejecuta cuando el entorno está encendido.

---

## 1.6 Recursos y conceptos clave

### a. Infraestructura computacional, frameworks y servicios cloud

No hay GPU ni TPU: el LLM se consume como servicio (DeepSeek API) y el predictor es una regresión
logística que corre en CPU. La inferencia pesa kilobytes; el costo de cómputo está en la API y la
base.

### b. Dimensionamiento, costos y objetivos de rendimiento

- Demo: t3.small, 8 GiB gp3, IPv4 pública → **≈ USD 19,55/mes** a 730 h (excluye S3, transferencias e
  impuestos). Fuente: informe EP3.
- Diseño empresarial (EP2): dimensionado sobre 72.000 turnos/mes con pico de 5×, con costos
  on-demand de sa-east-1 tomados de la lista de precios de AWS.
- Rendimiento medido en EC2: 50/50 solicitudes HTTP 200 con concurrencia 5, p95 1.283 ms, 4,77
  req/s; corrida Locust independiente: 55 solicitudes, 0 fallos, p95 1,8 s. No es una prueba de
  internet público ni de escala de producción.

### c. Seguridad, escalabilidad, monitoreo y resiliencia

- Autenticación básica en Nginx + TLS (certificado autofirmado en la demo; `trycloudflare` para el
  acceso público temporal del proyector).
- 401 verificado sin credenciales; 422 para datos fuera de rango; 429 al exceder el límite de tasa.
- RUT validado con módulo 11 (valida formato, no identidad).
- El contexto de teléfono limita al agente en la demo; no sustituye autenticación real.
- El nombre, RUT y datos clínicos **no** entran al modelo ni al evento de predicción.
- Idempotencia y bloqueo por cupo evitan doble agendamiento.
- Resiliencia: healthchecks de Compose, `depends_on` con condición de salud, reintentos del
  consumidor, degradación de la API a inferencia local si el servicio remoto falla.

### d. Herramientas de observabilidad implementadas (nuevo en el transversal)

- `GET /metrics` en la API (formato Prometheus), protegido de internet: Nginx responde 404 y solo lo
  consulta Prometheus por la red interna de Docker.
- Métricas expuestas: `mediflow_peticiones_total{metodo,ruta,estado}`,
  `mediflow_peticion_segundos` (histograma), `mediflow_predicciones_total{decision}`,
  `mediflow_probabilidad_inasistencia` (histograma), `mediflow_chat_turnos_total`,
  `mediflow_guardrails_bloqueos_total`.
- Prometheus (`prom/prometheus:v2.55.1`) con scrape cada 5 s y retención de 7 días.
- Grafana (`grafana/grafana:11.3.0`) con datasource y **tablero provisionado** de 7 paneles:
  disponibilidad, peticiones por segundo, latencia p95, errores 5xx, predicciones por decisión, chat
  con bloqueos de guardrail y probabilidad mediana.
- Grafana escucha solo en `127.0.0.1:3000`; se ve por túnel SSH o por un túnel temporal de
  `cloudflared`, nunca con el puerto abierto a internet.

---

## 1.7 Decisiones y calidad

### a. Decisiones arquitectónicas clave

1. **La lógica transaccional vive en PostgreSQL, no en el LLM.** El agente propone; la base decide.
   Motivo: el modelo puede alucinar, el índice único no.
2. **Inferencia desacoplada con degradación.** La API llama por HTTP a un servicio de inferencia;
   si falla, responde 502. Alternativa descartada: cargar el modelo en el proceso de la API.
3. **RabbitMQ para el evento de predicción.** El registro del evento no debe bloquear la respuesta
   al recepcionista. Alternativa descartada: escritura síncrona.
4. **EC2 con Compose en lugar de SageMaker/EKS en la demo.** Autorizado por el docente y consistente
   con el presupuesto del laboratorio. El código de inferencia es el mismo que se publicaría como
   imagen en ECR.
5. **Nginx con auth básica y TLS autofirmado en la demo.** Es el mínimo que la pauta pide
   (autenticación y HTTPS) sin abrir puertos ni montar un IdP.
6. **Fusión de la evidencia reproducible:** todo lo que se afirma en la defensa se puede repetir con
   `deployment/ec2/verificar.py` y `tests/verificar_integracion.py`.

### b. Requisitos de calidad

| Requisito | Escenario | Medición |
|---|---|---|
| Disponibilidad | la API responde aunque la inferencia esté lenta | healthchecks + 502 acotado |
| Latencia | predicción desde el CRM < 2 s en la demo | p95 1,28 s (50 solicitudes, concurrencia 5) |
| Seguridad | sin credenciales no se accede | 401 verificado |
| Escalabilidad | más turnos sin cambiar el código | stateless + cola; diseño EP2 dimensionado |

---

## 1.8 Integración y resultados

### a. Despliegue en plataformas AIaaS

El proyecto consume **dos formas de AIaaS**: (1) la API de DeepSeek como LLM gestionado para el
agente; (2) la inferencia del predictor desplegada como servicio propio en contenedor sobre EC2, que
es la **alternativa a AWS SageMaker autorizada por el docente** (informe EP3, p. 3). El repositorio
conserva `deployment/sagemaker/endpoint.yaml` como plantilla Serverless para migrar a un endpoint
gestionado sin cambiar el contrato REST. No se presenta como desplegado un endpoint de SageMaker.

### b. Integración del modelo en la aplicación empresarial

El CRM (`backend/static/crm.html`) tiene el botón **Estimar riesgo** sobre una cita futura
confirmada; muestra probabilidad, factores y recomendación. El resultado no envía nada por sí solo:
la decisión operativa sigue en recepción.

### c. Comunicación entre servicios distribuidos

REST para la API y la inferencia; AMQP para el evento de predicción; SQL para la base; HTTP interno
para Prometheus. Contratos documentados en `/docs` (OpenAPI) y validados con Pydantic.

---

## 1.9 Riesgos y referencias

### a. Riesgos y mitigación

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Datos sintéticos no representan la clínica | el predictor no generaliza | declarado; validar con historial real antes de un piloto |
| LLM alucina una hora o invade datos | cita falsa o fuga | herramientas con datos reales, guardrails, confirmación explícita |
| Credenciales del laboratorio caducan | demo caída | reprovisión con `preparar-proyector.sh`; evidencia guardada |
| Una sola instancia | sin alta disponibilidad | documentado; diseño Multi-AZ en EP2 |
| TLS autofirmado | validación débil en la demo | certificado gestionado (ACM) en la evolución |
| Costo no controlado en AWS | créditos agotados | instancia única, apagado al terminar, costeo documentado |

### b. Referencias (APA)

- Duoc UC. (2025). *Evaluación Final Transversal EFT — ITY1102 Arquitectura de Sistemas de IA*.
- Duoc UC. (2025). *Anexo EFT-EP Caso de Trabajo*.
- Zúñiga, D., Burgos, B., & Cortez, M. (2026). *MediFlow AI — Informe EP2* (arc42). Duoc UC.
- Zúñiga, D., Burgos, B., & Cortez, M. (2026). *MediFlow AI — Informe EP3: predicción de inasistencia
  y despliegue en AWS EC2*. Duoc UC.
- Amazon Web Services. (s. f.). *Amazon EC2 user guide for Linux instances*. AWS.
- Amazon Web Services. (s. f.). *AWS pricing* — tarifas on-demand de sa-east-1 y us-east-1.
- Grafana Labs. (s. f.). *Provisioning Grafana*. Grafana documentation.
- Prometheus Authors. (s. f.). *Configuration*. Prometheus documentation.

---

## Anexo A · Retroalimentación incorporada

> **Completar el punto 1 con la retroalimentación literal del docente** (correo o comentario de AVA).
> Los puntos 2 a 5 son cambios verificables en el repositorio y en los informes.

1. Retroalimentación recibida tras la EP2:
   - [ ] *(pegar aquí la observación del docente)*
   - [ ] *(pegar aquí la observación del docente)*
2. **Del diseño a un despliegue verificable.** La EP2 quedó en arquitectura propuesta; la EP3
   incorporó un despliegue en EC2 con evidencia HTTP (`docs/ep3/RESULTADOS_EC2.json`).
3. **Se agregó un modelo de IA operativo en la aplicación.** El predictor de inasistencia, con
   contrato REST, integración en el CRM y evento en la cola.
4. **Se sustituyó el endpoint de SageMaker por un contenedor de inferencia en EC2**, alternativa
   autorizada por el docente, manteniendo el mismo contrato y dejando la plantilla Serverless como
   opción.
5. **Se cerraron las brechas del transversal:** CI/CD, C4 nivel 4, Prometheus/Grafana y la
   justificación AIaaS (capítulos 1.4 a 1.6 de este informe).

---

## Anexo B · Declaración de uso de IA

Se utilizó un asistente de IA generativa (DeepSeek dentro del producto; herramientas de apoyo para
implementación, pruebas y redacción) para apoyar la implementación del código, la escritura de
pruebas, la configuración de despliegue y la redacción de los materiales. Todo el contenido fue
revisado, ejecutado y validado por los integrantes del equipo; las decisiones técnicas y las
justificaciones son propias. Cualquier uso de IA se documenta en este anexo conforme a la indicación
del docente.

---

## Anexo C · Evidencia de pruebas

- `docs/ep3/RESULTADOS_EC2.json`: 11 comprobaciones HTTPS, dos predicciones (alto 79,24%, bajo
  6,64%), 50 solicitudes HTTP 200 (concurrencia 5, p95 1.283 ms).
- `docs/ep3/RESULTADOS_LOCUST_EC2.csv`: corrida Locust (55 solicitudes, 0 fallos, p95 1,8 s).
- Informe EP3, página 7: proceso de pruebas en diez pasos.
- `tests/verificar_integracion.py`: comprobación automatizada de la API, la base y `/metrics` en CI.
- 37 pruebas unitarias en verde en el job `unitarias`.
