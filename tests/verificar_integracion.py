"""Verificación de integración contra una API levantada.

Se usa en el pipeline (job ``integracion``) con Postgres real: comprueba que la
API arranca, responde los endpoints de negocio, predice y expone /metrics.

Uso:
    python tests/verificar_integracion.py --url http://127.0.0.1:8000
"""
from __future__ import annotations

import argparse
import sys

import httpx

COMPROBACIONES: list[tuple[str, str]] = []


def comprobar(nombre: str, ok: bool, detalle: str = "") -> None:
    COMPROBACIONES.append((nombre, "OK" if ok else "FALLA"))
    print(f"{'OK   ' if ok else 'FALLA'} {nombre} {detalle}".rstrip())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    url = ap.parse_args().url.rstrip("/")

    with httpx.Client(base_url=url, timeout=20) as cliente:
        r = cliente.get("/api/health")
        comprobar("salud y base de datos", r.status_code == 200 and r.json().get("database") == "connected")

        r = cliente.get("/api/especialidades")
        comprobar("catálogo de especialidades", r.status_code == 200 and len(r.json()) > 0, f"({len(r.json())})")

        r = cliente.get("/api/medicos")
        comprobar("catálogo de médicos", r.status_code == 200 and len(r.json()) > 0, f"({len(r.json())})")

        r = cliente.post("/api/predicciones/inasistencia", json={"dias_anticipacion": 60, "dia_semana": 6, "hora": 8})
        cuerpo = r.json() if r.status_code == 200 else {}
        probabilidad = cuerpo.get("probabilidad")
        comprobar(
            "predicción de inasistencia",
            r.status_code == 200 and isinstance(probabilidad, float) and 0.0 <= probabilidad <= 1.0,
            f"(p={probabilidad})",
        )

        r = cliente.post("/api/predicciones/inasistencia", json={"dias_anticipacion": -1, "dia_semana": 6, "hora": 8})
        comprobar("validación de entrada (422)", r.status_code == 422, f"(HTTP {r.status_code})")

        r = cliente.get("/metrics")
        texto = r.text if r.status_code == 200 else ""
        comprobar(
            "/metrics expone métricas",
            r.status_code == 200 and "mediflow_peticiones_total" in texto and "mediflow_predicciones_total" in texto,
        )

        r = cliente.get("/crm")
        comprobar("CRM servido", r.status_code == 200 and "MediFlow" in r.text)

    fallas = [c for c in COMPROBACIONES if c[1] == "FALLA"]
    print(f"\n{len(COMPROBACIONES) - len(fallas)}/{len(COMPROBACIONES)} comprobaciones OK")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
