"""Registra el rostro de un alumno nuevo.

Uso:  python registrar_alumno.py "Nombre Apellido" [grupo]
"""
import sys
import time

import cv2

import base_datos
import config
import rostros

INSTRUCCIONES = ["Mira de frente", "Gira un poco a la izquierda",
                 "Gira un poco a la derecha", "Mira de frente, sonrie"]


def main():
    nombre = sys.argv[1] if len(sys.argv) > 1 else input("Nombre del alumno: ")
    grupo = sys.argv[2] if len(sys.argv) > 2 else config.GRUPO_DEFAULT
    nombre = base_datos.normalizar(nombre)
    if not base_datos.nombre_valido(nombre):
        raise SystemExit("[ERROR] Usa solo letras, espacios, guiones o guion bajo.")

    base_datos.inicializar_bd()
    carpeta = base_datos.carpeta_alumno(nombre)
    carpeta.mkdir(parents=True, exist_ok=True)
    existentes = len(list(carpeta.glob("*.jpg")))

    cap = rostros.abrir_camara()
    total = config.MUESTRAS_POR_ALUMNO
    guardadas = 0
    ultima = 0.0
    print(f"[INFO] Registrando a '{nombre}'. Sigue las instrucciones en pantalla. 'q' cancela.")

    while guardadas < total:
        ok, frame = cap.read()
        if not ok:
            break
        gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        caras = rostros.detectar_rostros(gris)

        mensaje = INSTRUCCIONES[min(guardadas * len(INSTRUCCIONES) // total, len(INSTRUCCIONES) - 1)]
        if len(caras) == 1:
            x, y, w, h = caras[0]
            cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)
            if time.time() - ultima >= config.INTERVALO_MUESTRAS:
                guardadas += 1
                ruta = carpeta / f"face_{existentes + guardadas}.jpg"
                cv2.imwrite(str(ruta), rostros.recortar_rostro(gris, caras[0]))
                ultima = time.time()
        else:
            mensaje = "Debe verse UN solo rostro"

        cv2.putText(frame, f"{mensaje}  [{guardadas}/{total}]", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow("Registro de alumno (q para cancelar)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()

    if guardadas > 0:
        base_datos.registrar_alumno(nombre, grupo)
    print(f"[LISTO] {guardadas} muestras guardadas para '{nombre}' (grupo {grupo}) en {carpeta}")


if __name__ == "__main__":
    main()
