"""App de la Arduino UNO Q: recibe avisos de la Mac por HTTP y los manda al microcontrolador (STM32).

Endpoints (puerto 7000 del brick WebUI):
    GET /asistencia   -> LED verde
    GET /retardo      -> LED amarillo
    GET /aviso        -> LED rojo (fuera de horario / sin clase)
    GET /ping         -> prueba de conexión
"""
from arduino.app_utils import App, Bridge
from arduino.app_bricks.web_ui import WebUI

ui = WebUI()


def crear_manejador(funcion_sketch: str):
    def manejador():
        try:
            Bridge.call(funcion_sketch)
            return {"ok": True, "senal": funcion_sketch}
        except Exception as error:
            return {"ok": False, "error": str(error)}
    return manejador


ui.expose_api("GET", "/asistencia", crear_manejador("asistencia"))
ui.expose_api("GET", "/retardo", crear_manejador("retardo"))
ui.expose_api("GET", "/aviso", crear_manejador("aviso"))
ui.expose_api("GET", "/ping", lambda: {"ok": True})

App.run()
