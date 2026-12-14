"""Métricas de MediFlow para Prometheus.

Se exponen en ``GET /metrics`` (formato de texto de Prometheus). El endpoint no
pasa por Nginx: Prometheus lo consulta directamente contra el contenedor ``api``
por la red interna de Docker, y Nginx responde 404 a cualquier petición externa
a esa ruta.

Qué se mide y para qué:
- peticiones, latencia y errores HTTP: disponibilidad y rendimiento (IE15).
- predicciones por nivel de riesgo: uso real del modelo en el CRM (IE17/IE18).
- turnos de chat y bloqueos de guardrail: uso del agente (IE21).
"""
from __future__ import annotations

import re
import time

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

# Métricas HTTP
PETICIONES = Counter(
    "mediflow_peticiones_total",
    "Peticiones HTTP atendidas por la API",
    ["metodo", "ruta", "estado"],
)
LATENCIA = Histogram(
    "mediflow_peticion_segundos",
    "Tiempo de respuesta de la API en segundos",
    ["ruta"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0),
)

# Métricas de negocio
PREDICCIONES = Counter(
    "mediflow_predicciones_total",
    "Predicciones de inasistencia servidas",
    ["decision"],
)
PROBABILIDAD = Histogram(
    "mediflow_probabilidad_inasistencia",
    "Probabilidad estimada de inasistencia",
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9, 1.0),
)
CHAT = Counter(
    "mediflow_chat_turnos_total",
    "Turnos de conversación procesados por el agente",
)
GUARDRAILS = Counter(
    "mediflow_guardrails_bloqueos_total",
    "Mensajes rechazados por los guardrails de entrada o salida",
)

_ID = re.compile(r"/\d+(?=/|$)")


def normalizar_ruta(ruta: str) -> str:
    """Colapsa los identificadores numéricos para no crear una serie por cita."""
    return _ID.sub("/{id}", ruta)


def observar_peticion(metodo: str, ruta: str, estado: int, segundos: float) -> None:
    ruta = normalizar_ruta(ruta)
    PETICIONES.labels(metodo=metodo, ruta=ruta, estado=str(estado)).inc()
    LATENCIA.labels(ruta=ruta).observe(segundos)


def registrar_prediccion(priorizar: bool, probabilidad: float) -> None:
    PREDICCIONES.labels(decision="priorizar" if priorizar else "no_priorizar").inc()
    PROBABILIDAD.observe(max(0.0, min(1.0, float(probabilidad))))


def registrar_turno_chat() -> None:
    CHAT.inc()


def registrar_bloqueo_guardrail() -> None:
    GUARDRAILS.inc()


def renderizar() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST


class _Cronometro:
    """Context manager mínimo para medir una sección de código."""

    def __init__(self) -> None:
        self.inicio = time.perf_counter()

    @property
    def segundos(self) -> float:
        return time.perf_counter() - self.inicio
