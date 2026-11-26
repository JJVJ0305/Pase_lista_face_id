"""Funciones compartidas de cámara y procesamiento de rostros."""
import unicodedata

import cv2

import config

_detector = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def abrir_camara():
    cap = cv2.VideoCapture(config.CAMARA_INDEX)
    if not cap.isOpened():
        raise SystemExit("[ERROR] No se pudo abrir la cámara. Revisa permisos y CAMARA_INDEX en config.py")
    return cap


def detectar_rostros(gris):
    return _detector.detectMultiScale(gris, scaleFactor=1.1, minNeighbors=6, minSize=(80, 80))


def recortar_rostro(gris, caja):
    x, y, w, h = caja
    return cv2.resize(gris[y:y + h, x:x + w], config.TAM_ROSTRO)


def normalizar_rostro(imagen_gris):
    """Mismo tamaño y contraste para entrenar y para reconocer."""
    return cv2.equalizeHist(cv2.resize(imagen_gris, config.TAM_ROSTRO))


def texto_seguro(texto: str) -> str:
    """cv2.putText no dibuja acentos ni ñ: los quita para que no salgan signos de interrogación."""
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
