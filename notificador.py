"""Aviso a la placa Arduino UNO Q sin bloquear el video."""
import threading

import requests

import config

# estado de la asistencia -> ruta de la app de la placa
RUTAS = {"asistencia": "asistencia", "manual": "asistencia", "retardo": "retardo",
         "fuera de horario": "aviso"}


def avisar_placa(nombre: str, estado: str = "asistencia", materia: str = "") -> None:
    if not config.PLACA_ACTIVA:
        return
    url = f"{config.PLACA_URL.rstrip('/')}/{RUTAS.get(estado, 'aviso')}"

    def _enviar():
        try:
            requests.get(url, timeout=config.PLACA_TIMEOUT)
        except requests.RequestException as error:
            print(f"[AVISO] No se pudo contactar la placa: {error}")

    threading.Thread(target=_enviar, daemon=True).start()
