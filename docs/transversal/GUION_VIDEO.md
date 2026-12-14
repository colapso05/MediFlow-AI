# Guion del video demostrativo · EFT ITY1102 · 5–8 minutos

La actividad pide: arquitectura desplegada funcionando en AWS, consumo de APIs, dashboard con datos en
tiempo real, al menos 8 de los 10 pasos de testing, monitoreo operativo con Grafana y pruebas de
seguridad. El guion cubre los seis puntos y dura **≈ 7 minutos**.

## Antes de grabar (10 minutos)

1. AWS Academy → Start Lab → AWS → **us-east-1** → CloudShell. Comprobar la instancia:

   ```bash
   aws ec2 describe-instances --region us-east-1 \
     --filters 'Name=tag:Name,Values=mediflow-ep3' \
     --query 'Reservations[].Instances[].[InstanceId,State.Name]' --output table
   ```

   Si está `stopped`, iniciarla. Si no existe, ejecutar
   `bash ~/preparar-mediflow.sh` (ver `docs/ep3/README.md`).
2. Abrir el enlace del CRM (`https://….trycloudflare.com/crm`), usuario `mediflow` y la clave que
   entrega CloudShell. Dejar una **cita futura confirmada** a mano.
3. Abrir Grafana: en CloudShell, `cloudflared tunnel --url http://127.0.0.1:3000` o túnel SSH
   `ssh -i vockey.pem -N -L 3000:127.0.0.1:3000 ec2-user@<IP>`. Entrar con `admin` y la clave
   `GRAFANA_PASSWORD` del `.env` de la instancia. Dejar el tablero **MediFlow AI · operación**
   abierto.
4. Dejar abiertas las pestañas en este orden: consola EC2 (instancias) → CRM → Grafana → GitHub
   (Actions) → presentación.
5. **No mostrar**: claves, `.env`, archivos `privado/`, ni datos reales. Usar solo las citas ficticias.

## Grabación

### 0:00–0:40 · Qué es el sistema

Pantalla: diapositiva 1 (MediFlow AI).

> "MediFlow AI es el sistema de agendamiento de una clínica. El paciente escribe por WhatsApp, el
> agente consulta la agenda real y registra la cita; recepción la gestiona en un CRM. En la tercera
> evaluación sumamos un predictor de inasistencia. Esto corre hoy en AWS."

### 0:40–1:40 · Arquitectura desplegada

Pantalla: diapositiva 3 (arquitectura) y, si se quiere, `docker compose ps` en la instancia.

> "Sobre una instancia EC2 corre Docker Compose con seis servicios: Nginx como entrada con TLS y
> autenticación, la API FastAPI, PostgreSQL, RabbitMQ con su consumidor, y el servicio de inferencia.
> Agregamos Prometheus y Grafana para observabilidad. El diseño empresarial con EKS y RDS Multi-AZ
> está en el informe de la EP2; este es el despliegue demostrado, autorizado como alternativa a
> SageMaker."

### 1:40–2:20 · AWS funcionando

Pantalla: consola EC2 → instancia `mediflow-ep3` en estado **running**, us-east-1.

> "Esta es la instancia en ejecución en N. Virginia, t3.small, Amazon Linux 2023. El costo estimado
> es de unos 19 dólares al mes incluyendo disco e IPv4."

### 2:20–3:40 · Demo del CRM

Pantalla: CRM → Agenda → cita futura confirmada → botón **Estimar riesgo**.

> "Recepción abre una cita confirmada y pulsa Estimar riesgo. El CRM llama a la API, la API al
> servicio de inferencia, y vuelve una probabilidad con los factores que la explican: anticipación,
> fin de semana, primera hora. El sistema sugiere si conviene priorizar el recordatorio; la decisión
> sigue siendo de recepción."

Hacer **dos** citas: una de riesgo alto y una bajo, y comparar los factores.

### 3:40–4:40 · Consumo de la API (Postman o CloudShell)

Pantalla: CloudShell, con el bloque de `curl` de `docs/ep3/README.md` (pide enlace y clave sin
mostrarlos).

```bash
curl -fsS -u "mediflow:$clave" -H 'Content-Type: application/json' \
  -d '{"dias_anticipacion":60,"dia_semana":6,"hora":8}' \
  "${crm%/crm}/api/predicciones/inasistencia"
```

> "El mismo contrato REST desde fuera: devuelve probabilidad, factores, versión del modelo y la
> recomendación. Y sin credenciales responde 401."

Mostrar el 401:

```bash
curl -s -o /dev/null -w '%{http_code}\n' "${crm%/crm}/api/predicciones/inasistencia"
```

### 4:40–5:40 · Monitoreo con Grafana

Pantalla: Grafana → tablero **MediFlow AI · operación**.

> "Prometheus consulta las métricas de la API cada cinco segundos y Grafana muestra el tablero en
> tiempo real: peticiones por segundo, latencia p95, errores, predicciones por decisión y bloqueos de
> los guardrails del agente. Refresco cada cinco segundos."

Refrescar tras lanzar una predicción para que se vea moverse el panel.

### 5:40–6:40 · Pruebas y CI/CD

Pantalla: GitHub → Actions → último run.

> "El pipeline tiene cuatro jobs: 37 pruebas unitarias, integración con PostgreSQL real levantando la
> API, construcción de la imagen Docker, y un deploy manual por SSH. Del proceso de diez pasos de
> testing quedaron implementados los diez: unitarias, integración, seguridad, rendimiento con 50
> solicitudes y p95 de 1,28 segundos, y la verificación de 11 comprobaciones HTTPS en la instancia."

### 6:40–7:20 · Cierre y límites

Pantalla: diapositiva 6 o el informe.

> "Los datos del predictor son sintéticos: el flujo técnico está demostrado, no la eficacia clínica.
> La demo es una instancia única, sin alta disponibilidad, con TLS autofirmado. Las mejoras son
> datos históricos reales, endpoint gestionado y alta disponibilidad. Gracias."

## Después de grabar

- Guardar el video (`EFT_Equipo[N]_Video.mp4`) y subirlo a AVA o Drive según indique el docente.
- Cerrar el túnel (`bash ~/preparar-mediflow.sh cerrar`) y **detener la EC2**; confirmar que no queden
  recursos pagando (volúmenes, IPv4, S3).
- Si se usó `cloudflared` manual para Grafana, cortarlo con `Ctrl+C` en esa terminal.
