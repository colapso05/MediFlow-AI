# C4 · Nivel 4 (código)

La pauta pide los **cuatro** niveles de C4: contexto, contenedores, componentes y código. Los niveles
1 a 3 están en `docs/EP2_Zuniga_Burgos_Cortez.pdf` (capítulos 3 y 5). Este documento es el nivel 4:
los módulos y clases que implementan los componentes descritos en el nivel 3.

## Diagrama de clases de los módulos centrales

```mermaid
classDiagram
    direction LR

    class API {
        <<module backend.main>>
        +app: FastAPI
        +POST /api/chat
        +POST /api/citas
        +POST /api/citas/{id}/cancelar
        +POST /api/citas/{id}/reagendar
        +GET /api/agenda
        +POST /api/predicciones/inasistencia
        +GET /metrics
        -guardrail_entrada(texto) bool
        -guardrail_salida(respuesta) str
        -medir_peticiones(request, call_next)
    }

    class Reservas {
        <<module backend.reservas>>
        +reservar_cita(...) dict
        +cancelar_cita(...) dict
        +reagendar_cita(...) dict
        -_buscar_reserva_idempotente(...)
        -_obtener_o_crear_paciente(...)
        -_cita_solapada(...)
    }

    class Servicios {
        <<module backend.servicios>>
        +listar_citas(...)
        +resumen_crm(conexion) dict
        +agenda_por_medico(conexion) list
        +agenda_del_dia(...)
        +citas_del_paciente(...)
        +conversaciones_recientes(...)
        +completar_cita(...)
    }

    class Agenda {
        <<module backend.agenda>>
        +consultar_horarios(...)
    }

    class Prediccion {
        <<module backend.prediccion>>
        +DatosPrediccion
        +ResultadoPrediccion
        +cargar_modelo() dict
        +predecir_inasistencia(dias, dia, hora) dict
    }

    class Rut {
        <<module backend.rut>>
        +validar_rut(rut) bool
        +calcular_dv(cuerpo) str
        +formatear_rut(rut) str
    }

    class Metricas {
        <<module backend.metricas>>
        +observar_peticion(metodo, ruta, estado, s)
        +registrar_prediccion(priorizar, p)
        +registrar_turno_chat()
        +registrar_bloqueo_guardrail()
        +renderizar() bytes
    }

    class Agente {
        <<module agente>>
        +agente: CompiledStateGraph
        +responder(state) MessagesState
        +prompt_actual() str
        -obtener_llm() ChatOpenAI
    }

    class Herramientas {
        <<module herramientas>>
        +buscar_especialidades()
        +buscar_medicos(especialidad_id)
        +buscar_horarios(medico_id, fecha)
        +reservar(...)
        +mis_citas()
        +cancelar(cita_id)
        +reagendar(cita_id, nuevo_horario_id)
    }

    class Inferencia {
        <<service deployment.sagemaker.inferencia>>
        +app: FastAPI
        +POST /invocations
        +GET /ping
    }

    class Eventos {
        <<module deployment.sagemaker.eventos>>
        +publicar(evento)
        +consumir()
    }

    class PostgreSQL
    class RabbitMQ

    API --> Reservas : usa
    API --> Servicios : usa
    API --> Prediccion : contrato
    API --> Metricas : observa
    API --> Agente : POST /api/chat
    Agente --> Herramientas : ToolNode
    Herramientas --> Reservas : escribir
    Herramientas --> Agenda : leer
    Herramientas --> Rut : valida
    Reservas --> Rut : valida
    Reservas --> PostgreSQL : transacción
    Servicios --> PostgreSQL : lectura
    Agenda --> PostgreSQL : lectura
    Prediccion --> PostgreSQL : modelo en archivo
    Inferencia --> Prediccion : reutiliza
    Inferencia --> RabbitMQ : publica
    Eventos --> RabbitMQ : consume + ACK
    Eventos --> PostgreSQL : registra
    Prometheus --> API : GET /metrics
```

## Responsabilidad de cada módulo

| Módulo | Responsabilidad | Depende de |
|---|---|---|
| `backend.main` | contratos REST, validación Pydantic, guardrails, middleware de métricas | todos los `backend.*`, `agente`, `herramientas` |
| `backend.reservas` | **escritura** transaccional: bloqueo por cupo (`FOR UPDATE`), índice único parcial, idempotencia, solapamiento | `backend.rut`, PostgreSQL |
| `backend.servicios` | **lectura** para API y CRM (agenda, resumen, conversaciones) | PostgreSQL |
| `backend.agenda` | cálculo de cupos libres por médico y fecha | PostgreSQL |
| `backend.prediccion` | carga del modelo (`modelo_inasistencia.json`), variables y umbral | archivo del modelo |
| `backend.rut` | dígito verificador módulo 11, formato y validación | — |
| `backend.metricas` | contadores e histogramas Prometheus | `prometheus_client` |
| `agente` | grafo LangGraph razonar–actuar, prompt de recepcionista, límite de recursión 12 | `herramientas`, LLM |
| `herramientas` | las 7 herramientas que el agente puede invocar | `backend.reservas`, `backend.agenda`, `backend.servicios` |
| `deployment.sagemaker.inferencia` | servicio de inferencia por HTTP; publica el evento | `backend.prediccion`, `eventos` |
| `deployment.sagemaker.eventos` | publica y consume eventos de la cola; registra y hace ACK | RabbitMQ, PostgreSQL |

## Reglas de dependencia (lo que el diagrama garantiza)

1. **El agente no escribe directo en la base.** Solo puede tocar datos a través de las herramientas;
   el LLM no tiene SQL.
2. **Escritura y lectura están separados** (`reservas` vs `servicios`): el contrato transaccional no
   se mezcla con las consultas del CRM.
3. **La validación del RUT es una sola función** compartida por la API y las herramientas.
4. **La predicción es una función pura** `predecir_inasistencia(dias, dia, hora)` que usan tanto la
   API (degradación local) como el servicio de inferencia: un solo lugar para el umbral.
5. **Las métricas se registran por middleware**, no en cada endpoint: una petición, una observación.

## Trazabilidad con los niveles superiores

| Contenedor (nivel 2) | Componentes (nivel 3) | Módulos (nivel 4) |
|---|---|---|
| API + CRM | endpoints, agente, herramientas | `backend.main`, `agente`, `herramientas`, `backend.servicios`, `backend.reservas` |
| Inferencia | contrato `/invocations`, modelo, publicación del evento | `deployment.sagemaker.inferencia`, `backend.prediccion`, `deployment.sagemaker.eventos` |
| Observabilidad | métricas, tablero | `backend.metricas`, `deployment/monitorizacion/` |
| Datos | agenda, citas, pacientes | `database/init.sql` |
