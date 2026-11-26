"""Prueba la comunicación con la UNO Q sin usar la cámara.

Uso:  python probar_placa.py ping|asistencia|retardo|aviso
"""
import sys

import requests

import config

senal = sys.argv[1] if len(sys.argv) > 1 else "ping"
url = f"{config.PLACA_URL.rstrip('/')}/{senal}"
try:
    respuesta = requests.get(url, timeout=3)
    print(f"{url} -> {respuesta.status_code} {respuesta.text}")
except requests.RequestException as error:
    print(f"No se pudo conectar a {url}\n{error}")
