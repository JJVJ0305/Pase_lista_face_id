"""Dashboard web del sistema de pase de lista.

Uso:  python dashboard.py     ->  abre http://localhost:5050
"""
import base64
import datetime
import functools
import hmac
import threading
import time
from urllib.parse import urlparse

import cv2
import numpy as np
from flask import (Flask, flash, jsonify, redirect, render_template, request,
                   send_file, session, url_for)

import base_datos
import config
import horario
import rostros
from notificador import avisar_placa

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True,
                  MAX_CONTENT_LENGTH=5 * 1024 * 1024)
_intentos = {}      # ip -> (fallos, bloqueado_hasta)


@app.before_request
def proteger_csrf():
    """Rechaza POST que no vengan de esta misma página (Origin/Referer del mismo host)."""
    if request.method != "POST":
        return None
    origen = request.headers.get("Origin") or request.headers.get("Referer")
    if not origen or urlparse(origen).netloc != request.host:
        return jsonify(ok=False, mensaje="Solicitud rechazada (origen no válido)."), 403
    return None
app.jinja_env.filters["nombre"] = lambda s: s.title()


def login_required(vista):
    @functools.wraps(vista)
    def envoltura(*args, **kwargs):
        if not session.get("auth"):
            if request.path.startswith("/api/"):
                return jsonify(ok=False, mensaje="Sesión expirada"), 401
            return redirect(url_for("login"))
        return vista(*args, **kwargs)
    return envoltura


def fecha_valida(valor, defecto: datetime.date) -> str:
    try:
        return datetime.date.fromisoformat(valor).isoformat()
    except (TypeError, ValueError):
        return defecto.isoformat()


def bloque_de(clase: dict) -> str:
    return f"{clase['inicio']}-{clase['fin']}"


def filtros_consulta():
    """Lee grupo, materia y rango de fechas de la URL con valores por defecto sensatos."""
    hoy = datetime.date.today()
    grupo = request.args.get("grupo") if request.args.get("grupo") in horario.grupos() else config.GRUPO_DEFAULT
    materia = request.args.get("materia") if request.args.get("materia") in horario.materias_del_grupo(grupo) else ""
    desde = fecha_valida(request.args.get("desde"), hoy - datetime.timedelta(days=30))
    hasta = fecha_valida(request.args.get("hasta"), hoy)
    if desde > hasta:
        desde, hasta = hasta, desde
    return grupo, materia, desde, hasta


# ------------------------------------------------------------------ sesión
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ip = request.remote_addr or "?"
        fallos, hasta = _intentos.get(ip, (0, 0.0))
        if time.time() < hasta:
            flash("Demasiados intentos. Espera un momento e inténtalo de nuevo.", "error")
            return render_template("login.html"), 429
        if hmac.compare_digest(request.form.get("password", "").encode(), config.DASHBOARD_PASSWORD.encode()):
            _intentos.pop(ip, None)
            session["auth"] = True
            return redirect(url_for("inicio"))
        fallos += 1
        _intentos[ip] = (0, time.time() + config.LOGIN_BLOQUEO_SEG) if fallos >= config.LOGIN_MAX_INTENTOS else (fallos, 0.0)
        flash("Contraseña incorrecta.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------------ panel
@app.route("/")
@login_required
def inicio():
    ahora = datetime.datetime.now()
    hoy = ahora.date().isoformat()
    grupo = config.GRUPO_DEFAULT
    alumnos = base_datos.listar_alumnos(grupo)
    registros = base_datos.consultar(hoy, hoy, grupo)
    clase = horario.clase_actual(grupo, ahora)
    presentes, ausentes = [], []
    if clase:
        en_clase = {r["nombre"] for r in registros
                    if r["materia"] == clase["materia"] and r["bloque"] == bloque_de(clase)}
        presentes = sorted(en_clase)
        ausentes = [a["nombre"] for a in alumnos if a["nombre"] not in en_clase]
    porcentaje = round(100 * len(presentes) / len(alumnos)) if alumnos and clase else 0
    grafica = base_datos.asistencia_ultimos_dias(7)
    return render_template("inicio.html", hoy=hoy, grupo=grupo, total=len(alumnos), clase=clase,
                           presentes=presentes, ausentes=ausentes, porcentaje=porcentaje,
                           registros=registros, grafica=grafica, maximo=max([v for _, v in grafica] + [1]))


# ------------------------------------------------------------------ horario
@app.route("/horario")
@login_required
def ver_horario():
    grupo = request.args.get("grupo") if request.args.get("grupo") in horario.grupos() else config.GRUPO_DEFAULT
    actual = horario.clase_actual(grupo)
    return render_template("horario.html", grupo=grupo, carrera=horario.CARRERA, dias=horario.DIAS,
                           tabla=horario.tabla(grupo), docentes=horario.docentes(grupo),
                           actual=actual["materia"] if actual else None,
                           dia_hoy=datetime.date.today().weekday())


# ------------------------------------------------------------------ alumnos
@app.route("/alumnos")
@login_required
def alumnos():
    return render_template("alumnos.html", alumnos=base_datos.listar_alumnos())


@app.route("/alumnos/<nombre>")
@login_required
def alumno(nombre):
    datos = next((a for a in base_datos.listar_alumnos() if a["nombre"] == base_datos.normalizar(nombre)), None)
    if datos is None:
        flash("Alumno no encontrado.", "error")
        return redirect(url_for("alumnos"))
    hoy = datetime.date.today()
    historial = base_datos.consultar("2000-01-01", hoy.isoformat(), nombre=nombre)[::-1]
    desde = (hoy - datetime.timedelta(days=30)).isoformat()
    resumen = next((r for r in base_datos.resumen_por_alumno(desde, hoy.isoformat(), datos["grupo"])
                    if r["nombre"] == datos["nombre"]), None)
    return render_template("alumno.html", a=datos, historial=historial, resumen=resumen)


@app.post("/alumnos/<nombre>/eliminar")
@login_required
def eliminar_alumno(nombre):
    try:
        base_datos.eliminar_alumno(nombre, borrar_historial=request.form.get("historial") == "1")
    except ValueError:
        flash("Nombre de alumno no válido.", "error")
        return redirect(url_for("alumnos"))
    flash(f"Alumno '{nombre.title()}' eliminado. Reinicia el reconocimiento para que deje de reconocerlo.", "ok")
    return redirect(url_for("alumnos"))


@app.route("/registrar")
@login_required
def registrar():
    return render_template("registrar.html", total=config.MUESTRAS_POR_ALUMNO,
                           intervalo=int(config.INTERVALO_MUESTRAS * 1000),
                           grupos=horario.grupos(), grupo=config.GRUPO_DEFAULT)


@app.post("/api/muestra")
@login_required
def api_muestra():
    datos = request.get_json(silent=True) or {}
    nombre = base_datos.normalizar(datos.get("nombre", ""))
    if not base_datos.nombre_valido(nombre):
        return jsonify(ok=False, mensaje="Nombre no válido (solo letras y espacios)."), 400
    try:
        crudo = base64.b64decode(datos["imagen"].split(",", 1)[1])
        frame = cv2.imdecode(np.frombuffer(crudo, np.uint8), cv2.IMREAD_COLOR)
        gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    except Exception:
        return jsonify(ok=False, mensaje="Imagen no válida."), 400

    caras = rostros.detectar_rostros(gris)
    if len(caras) != 1:
        return jsonify(ok=False, mensaje="Debe verse un solo rostro, de frente y con buena luz.")

    carpeta = base_datos.carpeta_alumno(nombre)
    carpeta.mkdir(parents=True, exist_ok=True)
    numero = len(list(carpeta.glob("*.jpg"))) + 1
    cv2.imwrite(str(carpeta / f"face_{numero}.jpg"), rostros.recortar_rostro(gris, caras[0]))
    return jsonify(ok=True, mensaje="Muestra guardada.")


@app.post("/api/finalizar")
@login_required
def api_finalizar():
    datos = request.get_json(silent=True) or {}
    nombre = base_datos.normalizar(datos.get("nombre", ""))
    grupo = datos.get("grupo") if datos.get("grupo") in horario.grupos() else config.GRUPO_DEFAULT
    if not base_datos.nombre_valido(nombre) or base_datos.contar_muestras(nombre) == 0:
        return jsonify(ok=False, mensaje="No hay muestras para ese alumno."), 400
    base_datos.registrar_alumno(nombre, grupo)
    return jsonify(ok=True)


# ------------------------------------------------------------------ pasar lista
def clase_seleccionada(fecha: str, inicio: str):
    """Clase elegida; por defecto la que está en curso (si es hoy) o la primera del día."""
    clases = horario.clases_de_fecha(config.GRUPO_DEFAULT, datetime.date.fromisoformat(fecha))
    elegida = next((c for c in clases if c["inicio"] == inicio), None)
    if elegida is None and fecha == datetime.date.today().isoformat():
        elegida = horario.clase_actual(config.GRUPO_DEFAULT)
    if elegida is None and clases:
        elegida = clases[0]
    return clases, elegida


@app.route("/pasar-lista")
@login_required
def pasar_lista():
    grupo = config.GRUPO_DEFAULT
    fecha = fecha_valida(request.args.get("fecha"), datetime.date.today())
    clases, clase = clase_seleccionada(fecha, request.args.get("clase", ""))
    lista = base_datos.lista_de_clase(fecha, clase, grupo) if clase else []
    return render_template("pasar_lista.html", fecha=fecha, clases=clases, clase=clase, lista=lista, grupo=grupo,
                           es_hoy=fecha == datetime.date.today().isoformat())


@app.get("/api/lista")
@login_required
def api_lista():
    fecha = fecha_valida(request.args.get("fecha"), datetime.date.today())
    _, clase = clase_seleccionada(fecha, request.args.get("clase", ""))
    if clase is None:
        return jsonify(ok=False, lista=[])
    return jsonify(ok=True, lista=base_datos.lista_de_clase(fecha, clase, config.GRUPO_DEFAULT))


@app.post("/api/pasar-lista")
@login_required
def api_pasar_lista():
    datos = request.get_json(silent=True) or {}
    fecha = fecha_valida(datos.get("fecha"), datetime.date.today())
    _, clase = clase_seleccionada(fecha, datos.get("clase", ""))
    estados = {"presente": "manual", "retardo": "retardo", "falta": "falta"}
    estado = estados.get(datos.get("estado"))
    nombres = datos.get("nombres") or [datos.get("nombre", "")]
    validos = {a["nombre"] for a in base_datos.listar_alumnos(config.GRUPO_DEFAULT)}
    if clase is None or estado is None:
        return jsonify(ok=False, mensaje="Clase o estado no válido."), 400
    for nombre in nombres:
        if base_datos.normalizar(nombre) in validos:
            base_datos.fijar_estado(nombre, fecha, clase, estado)
    return jsonify(ok=True, lista=base_datos.lista_de_clase(fecha, clase, config.GRUPO_DEFAULT))


# ------------------------------------------------------------------ reconocimiento facial desde el navegador
_reco = {"modelo": None, "nombres": {}, "firma": None, "revisado": 0.0}
_reco_lock = threading.Lock()
_pred_lock = threading.Lock()
_rachas = {}          # nombre -> frames consecutivos reconocido
_registrados = {}     # nombre -> (fecha, inicio de clase) ya registrado por cámara


def _firma_dataset():
    if not config.DATASET_DIR.exists():
        return None
    archivos = list(config.DATASET_DIR.glob("*/*.jpg"))
    return (len(archivos), max((a.stat().st_mtime for a in archivos), default=0))


def modelo_actual():
    """Modelo LBPH entrenado; se reentrena solo cuando cambian las fotos de dataset/."""
    with _reco_lock:
        if _reco["modelo"] is None or time.time() - _reco["revisado"] > 5:
            _reco["revisado"] = time.time()
            firma = _firma_dataset()
            if _reco["modelo"] is None or firma != _reco["firma"]:
                try:
                    from reconocimiento_asistencia import entrenar
                    _reco["modelo"], _reco["nombres"] = entrenar()
                    _reco["firma"] = firma
                except SystemExit:
                    _reco["modelo"] = None
        return _reco["modelo"], _reco["nombres"]


@app.post("/api/reconocer")
@login_required
def api_reconocer():
    datos = request.get_json(silent=True) or {}
    hoy = datetime.date.today()
    fecha = fecha_valida(datos.get("fecha"), hoy)
    if fecha != hoy.isoformat():
        return jsonify(ok=False, mensaje="El reconocimiento por cámara solo funciona con la fecha de hoy.")
    _, clase = clase_seleccionada(fecha, datos.get("clase", ""))
    try:
        crudo = base64.b64decode(datos["imagen"].split(",", 1)[1])
        frame = cv2.imdecode(np.frombuffer(crudo, np.uint8), cv2.IMREAD_COLOR)
        gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    except Exception:
        return jsonify(ok=False, mensaje="Imagen no válida."), 400

    modelo, nombres = modelo_actual()
    if modelo is None:
        return jsonify(ok=False, mensaje="No hay fotos de alumnos para reconocer. Registra alumnos primero.")

    with _pred_lock:
        cajas = [tuple(int(v) for v in c) for c in rostros.detectar_rostros(gris)]
        pred = [modelo.predict(rostros.normalizar_rostro(rostros.recortar_rostro(gris, c))) for c in cajas]

    ahora = datetime.datetime.now()
    clave = (fecha, clase["inicio"] if clase else "")
    total = config.FRAMES_CONFIRMACION
    caras, eventos, vistos = [], [], set()
    for (x, y, w, h), (etiqueta, confianza) in zip(cajas, pred):
        cara = {"x": x, "y": y, "w": w, "h": h, "confianza": round(confianza), "conocido": False}
        nombre = nombres.get(etiqueta) if confianza < config.UMBRAL_CONFIANZA else None
        if nombre:
            vistos.add(nombre)
            _rachas[nombre] = _rachas.get(nombre, 0) + 1
            cara.update(conocido=True, nombre=nombre.title(), progreso=min(_rachas[nombre], total), total=total)
            if _rachas[nombre] >= total:
                if _registrados.get(nombre) == clave:
                    cara["estado"] = "registrado"
                elif nombre not in {a["nombre"] for a in base_datos.listar_alumnos(config.GRUPO_DEFAULT)}:
                    cara["estado"] = "otro grupo"
                else:
                    res = base_datos.registrar_asistencia(nombre, ahora, clase=clase)
                    _registrados[nombre] = clave
                    if res["ok"]:
                        avisar_placa(nombre, res["estado"], res["materia"])
                        eventos.append({"titulo": nombre.title(), "estado": res["estado"], "hora": res["hora"][11:16]})
                        cara["estado"] = res["estado"]
                    else:
                        cara["estado"] = "registrado" if res["motivo"] == "ya_registrado" else "sin clase"
        caras.append(cara)
    for n in list(_rachas):                     # reinicia la racha de quien no apareció en este cuadro
        if n not in vistos:
            del _rachas[n]

    lista = base_datos.lista_de_clase(fecha, clase, config.GRUPO_DEFAULT) if (eventos and clase) else None
    return jsonify(ok=True, ancho=int(gris.shape[1]), alto=int(gris.shape[0]), caras=caras, eventos=eventos, lista=lista)


# ------------------------------------------------------------------ asistencia por día
@app.route("/asistencia")
@login_required
def asistencia():
    grupo = config.GRUPO_DEFAULT
    fecha = fecha_valida(request.args.get("fecha"), datetime.date.today())
    clases = horario.clases_de_fecha(grupo, datetime.date.fromisoformat(fecha))
    clase = next((c for c in clases if c["inicio"] == request.args.get("clase")), None)
    registros = base_datos.consultar(fecha, fecha)
    if clase:
        registros = [r for r in registros if r["materia"] == clase["materia"] and r["bloque"] == bloque_de(clase)]
    return render_template("asistencia.html", fecha=fecha, clases=clases, clase=clase, registros=registros,
                           ausentes=base_datos.ausentes_de(fecha, grupo, clase), grupo=grupo)


@app.post("/asistencia/marcar")
@login_required
def marcar():
    grupo = config.GRUPO_DEFAULT
    fecha = fecha_valida(request.form.get("fecha"), datetime.date.today())
    inicio = request.form.get("clase", "")
    clases = horario.clases_de_fecha(grupo, datetime.date.fromisoformat(fecha))
    clase = next((c for c in clases if c["inicio"] == inicio), None)
    if clase is None:
        flash("Elige una clase para marcar la asistencia.", "error")
    else:
        momento = datetime.datetime.combine(datetime.date.fromisoformat(fecha),
                                            datetime.time.fromisoformat(clase["inicio"]))
        res = base_datos.registrar_asistencia(request.form.get("nombre", ""), ahora=momento, clase=clase, manual=True)
        flash("Asistencia manual registrada." if res["ok"] else "Ese alumno ya tiene asistencia en esa clase.",
              "ok" if res["ok"] else "error")
    return redirect(url_for("asistencia", fecha=fecha, clase=inicio))


@app.post("/asistencia/<int:registro_id>/eliminar")
@login_required
def eliminar_registro(registro_id):
    base_datos.eliminar_registro(registro_id)
    flash("Registro eliminado.", "ok")
    return redirect(request.referrer or url_for("asistencia"))


# ------------------------------------------------------------------ consultas por grupo / materia / fecha
@app.route("/consultas")
@login_required
def consultas():
    grupo, materia, desde, hasta = filtros_consulta()
    return render_template("consultas.html", grupos=horario.grupos(), grupo=grupo,
                           materias=horario.materias_del_grupo(grupo), materia=materia,
                           desde=desde, hasta=hasta,
                           resumen=base_datos.resumen_por_alumno(desde, hasta, grupo, materia or None),
                           registros=base_datos.consultar(desde, hasta, grupo, materia or None)[::-1])


@app.route("/consultas/exportar")
@login_required
def exportar():
    grupo, materia, desde, hasta = filtros_consulta()
    return send_file(base_datos.exportar_csv(desde, hasta, grupo, materia or None), as_attachment=True)


if __name__ == "__main__":
    base_datos.inicializar_bd()
    base_datos.sincronizar_con_dataset()
    if config.DASHBOARD_PASSWORD == "admin1234":
        print("[AVISO] Estás usando la contraseña por defecto. Cámbiala con: export PASE_LISTA_PASSWORD='tu_clave'")
    print(f"[INFO] Dashboard en http://localhost:{config.DASHBOARD_PORT}")
    app.run(host=config.DASHBOARD_HOST, port=config.DASHBOARD_PORT, debug=False)
