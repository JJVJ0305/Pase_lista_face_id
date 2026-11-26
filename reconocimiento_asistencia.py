"""Pase de lista con reconocimiento facial.

Uso:  python reconocimiento_asistencia.py [--umbral 55] [--camara 0]
Teclas: q = salir
"""
import argparse
import datetime
import time

import cv2
import numpy as np

import base_datos
import config
import horario
import rostros
from notificador import avisar_placa


def entrenar():
    if not hasattr(cv2, "face"):
        raise SystemExit("[ERROR] Falta opencv-contrib-python. Instala: pip install opencv-contrib-python")
    if not config.DATASET_DIR.exists():
        raise SystemExit("[ERROR] No hay carpeta dataset. Registra alumnos con registrar_alumno.py")

    imagenes, etiquetas, nombres = [], [], {}
    carpetas = sorted(p for p in config.DATASET_DIR.iterdir() if p.is_dir())
    for idx, carpeta in enumerate(carpetas):
        nombres[idx] = base_datos.normalizar(carpeta.name.replace("_", " "))
        for ruta in carpeta.glob("*.jpg"):
            img = cv2.imread(str(ruta), cv2.IMREAD_GRAYSCALE)
            if img is not None:
                imagenes.append(rostros.normalizar_rostro(img))
                etiquetas.append(idx)

    if not imagenes:
        raise SystemExit("[ERROR] No hay muestras para entrenar.")

    modelo = cv2.face.LBPHFaceRecognizer_create()
    modelo.train(imagenes, np.array(etiquetas))
    print(f"[INFO] Modelo entrenado: {len(set(etiquetas))} alumnos, {len(imagenes)} muestras.")
    return modelo, nombres


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--umbral", type=float, default=config.UMBRAL_CONFIANZA)
    parser.add_argument("--camara", type=int, default=config.CAMARA_INDEX)
    args = parser.parse_args()
    config.CAMARA_INDEX = args.camara

    base_datos.inicializar_bd()
    modelo, nombres = entrenar()
    cap = rostros.abrir_camara()
    print("[INFO] Sistema activo. Presiona 'q' para salir.")

    rachas = {}                # nombre -> frames consecutivos reconocido
    registrados = {}           # nombre -> (fecha, inicio de clase) ya registrado
    grupos = {}                # caché del grupo de cada alumno
    mensaje, mensaje_hasta = "", 0.0

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        vistos = set()

        for caja in rostros.detectar_rostros(gris):
            x, y, w, h = caja
            rostro = rostros.normalizar_rostro(rostros.recortar_rostro(gris, caja))
            etiqueta, confianza = modelo.predict(rostro)

            if confianza < args.umbral:
                nombre = nombres.get(etiqueta, "desconocido")
                vistos.add(nombre)
                rachas[nombre] = rachas.get(nombre, 0) + 1
                color = (0, 200, 0)

                if rachas[nombre] >= config.FRAMES_CONFIRMACION:
                    ahora = datetime.datetime.now()
                    if nombre not in grupos:
                        grupos[nombre] = base_datos.grupo_de(nombre)
                    clase = horario.clase_actual(grupos[nombre], ahora)
                    clave = (ahora.date(), clase["inicio"] if clase else "")

                    if registrados.get(nombre) != clave:
                        registrados[nombre] = clave
                        res = base_datos.registrar_asistencia(nombre, ahora)
                        if res["ok"]:
                            print(f"[ASISTENCIA] {nombre} - {res['hora']} - {res['materia']} ({res['estado']})")
                            avisar_placa(nombre, res["estado"], res["materia"])
                            mensaje = f"{res['estado'].capitalize()}: {nombre}"
                        elif res["motivo"] == "ya_registrado":
                            mensaje = f"{nombre}: ya registrado en esta clase"
                        else:
                            mensaje = "Sin clase en este horario"
                            print(f"[AVISO] {nombre} fue reconocido pero no hay clase en este horario.")
                        mensaje_hasta = time.time() + 3
            else:
                nombre, color = "desconocido", (0, 0, 255)

            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            cv2.putText(frame, rostros.texto_seguro(f"{nombre} ({confianza:.0f})"), (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        for nombre in list(rachas):                 # reinicia rachas de quien no se vio
            if nombre not in vistos:
                del rachas[nombre]

        if time.time() < mensaje_hasta:
            cv2.putText(frame, rostros.texto_seguro(mensaje), (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        cv2.imshow("Pase de lista - Face ID (q para salir)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
