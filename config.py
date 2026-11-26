"""Configuración central del sistema de pase de lista con Face ID."""
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "asistencias.db"
DATASET_DIR = BASE_DIR / "dataset"
REPORTES_DIR = BASE_DIR / "reportes"

# --- Cámara ---
CAMARA_INDEX = 0

# --- Reconocimiento ---
TAM_ROSTRO = (200, 200)       # tamaño al que se normalizan todos los rostros
UMBRAL_CONFIANZA = 55.0       # LBPH: menor = mejor coincidencia. Súbelo si no te reconoce, bájalo si hay falsos positivos
FRAMES_CONFIRMACION = 5       # frames seguidos con el mismo nombre antes de registrar

# --- Registro de alumnos ---
MUESTRAS_POR_ALUMNO = 40
INTERVALO_MUESTRAS = 0.3      # segundos entre fotos, para obtener poses distintas

# --- Placa Arduino UNO Q ---
PLACA_ACTIVA = True
# Dirección de la app de la UNO Q (IP de la placa y puerto 7000 del brick WebUI).
# La IP aparece como "Network URL" en la consola de App Lab al ejecutar la app.
PLACA_URL = "http://192.168.200.190:7000"
PLACA_TIMEOUT = 1.0

# --- Dashboard web ---
DASHBOARD_HOST = "127.0.0.1"   # solo esta computadora. Usa "0.0.0.0" para abrirlo desde otros equipos de la red
DASHBOARD_PORT = 5050          # (el 5000 lo ocupa AirPlay en macOS)
DASHBOARD_PASSWORD = os.environ.get("PASE_LISTA_PASSWORD", "admin1234")   # ¡CÁMBIALA!
def _clave_secreta() -> str:
    """Clave de sesión persistente: así no se cierra la sesión cada vez que reinicias el dashboard."""
    if os.environ.get("PASE_LISTA_SECRET"):
        return os.environ["PASE_LISTA_SECRET"]
    archivo = BASE_DIR / ".secret_key"
    if not archivo.exists():
        archivo.write_text(secrets.token_hex(32))
        try:
            archivo.chmod(0o600)
        except OSError:
            pass
    return archivo.read_text().strip()


SECRET_KEY = _clave_secreta()
LOGIN_MAX_INTENTOS = 5              # intentos fallidos por IP antes de bloquear
LOGIN_BLOQUEO_SEG = 60              # segundos de bloqueo

# --- Horario y reglas de asistencia ---
GRUPO_DEFAULT = "3701"
TOLERANCIA_MIN = 10                 # minutos desde el inicio de la clase para contar como "asistencia"; después es "retardo"
MARGEN_ANTES_MIN = 10               # se acepta registro hasta N minutos antes de que empiece la clase
INICIO_SEMESTRE = None              # "AAAA-MM-DD": antes de esa fecha no se cuentan clases (None = sin límite)
DIAS_SIN_CLASE = []                 # festivos / suspensiones, p. ej. ["2026-11-16", "2026-12-25"]
REGISTRAR_FUERA_DE_HORARIO = True   # True: guarda como "Fuera de horario" (útil para pruebas). False: no registra si no hay clase
