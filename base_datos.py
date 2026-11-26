"""Capa de base de datos (SQLite), consultas y reportes.

Uso desde terminal:
    python base_datos.py --init
    python base_datos.py --limpiar            # normaliza nombres y quita duplicados (misma clase, mismo día)
    python base_datos.py --hoy
    python base_datos.py --exportar [AAAA-MM-DD]
"""
import argparse
import csv
import datetime
import shutil
import sqlite3
from contextlib import contextmanager

import config
import horario

PRESENTE = ("asistencia", "retardo", "manual")     # estados que cuentan como presencia
SIN_CLASE = "Sin clase asignada"                   # registros antiguos, anteriores al horario


def normalizar(nombre: str) -> str:
    return " ".join(nombre.strip().lower().split())


@contextmanager
def conexion():
    conn = sqlite3.connect(config.DB_PATH)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _agregar_columna(conn, tabla, columna, definicion):
    existentes = [c[1] for c in conn.execute(f"PRAGMA table_info({tabla})")]
    if columna not in existentes:
        conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")


def inicializar_bd() -> None:
    """Crea las tablas y migra bases creadas con versiones anteriores."""
    with conexion() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS alumnos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT UNIQUE NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS asistencia (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, fecha_hora TEXT NOT NULL)""")
        _agregar_columna(conn, "alumnos", "fecha_registro", "TEXT")
        _agregar_columna(conn, "alumnos", "grupo", "TEXT")
        for columna in ("grupo", "materia", "bloque", "estado"):
            _agregar_columna(conn, "asistencia", columna, "TEXT")
        conn.execute("UPDATE alumnos SET grupo = ? WHERE grupo IS NULL", (config.GRUPO_DEFAULT,))
        conn.execute("UPDATE asistencia SET estado = 'asistencia' WHERE estado IS NULL")
        conn.execute("""CREATE INDEX IF NOT EXISTS idx_asistencia_nombre_fecha
                        ON asistencia (nombre, fecha_hora)""")


# ---------------------------------------------------------------- alumnos
def nombre_valido(nombre: str) -> bool:
    return bool(nombre) and len(nombre) <= 80 and all(c.isalpha() or c in " -" for c in nombre)


def carpeta_alumno(nombre: str):
    return config.DATASET_DIR / normalizar(nombre).replace(" ", "_")


def contar_muestras(nombre: str) -> int:
    carpeta = carpeta_alumno(nombre)
    return len(list(carpeta.glob("*.jpg"))) if carpeta.exists() else 0


def registrar_alumno(nombre: str, grupo: str = None) -> None:
    nombre = normalizar(nombre)
    ahora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with conexion() as conn:
        conn.execute("INSERT OR IGNORE INTO alumnos (nombre, fecha_registro, grupo) VALUES (?, ?, ?)",
                     (nombre, ahora, grupo or config.GRUPO_DEFAULT))
        if grupo:
            conn.execute("UPDATE alumnos SET grupo = ? WHERE nombre = ?", (grupo, nombre))


def grupo_de(nombre: str) -> str:
    with conexion() as conn:
        fila = conn.execute("SELECT grupo FROM alumnos WHERE nombre = ?", (normalizar(nombre),)).fetchone()
    return (fila[0] if fila and fila[0] else config.GRUPO_DEFAULT)


def sincronizar_con_dataset() -> None:
    """Da de alta en la tabla alumnos a quienes ya tienen carpeta en dataset/."""
    if config.DATASET_DIR.exists():
        for carpeta in config.DATASET_DIR.iterdir():
            if carpeta.is_dir():
                registrar_alumno(carpeta.name.replace("_", " "))


def listar_alumnos(grupo: str = None):
    sql = """
        SELECT a.nombre, a.fecha_registro, COALESCE(a.grupo, ?),
               (SELECT COUNT(*) FROM asistencia s WHERE s.nombre = a.nombre AND s.estado IN ('asistencia','retardo','manual')),
               (SELECT MAX(s.fecha_hora) FROM asistencia s WHERE s.nombre = a.nombre)
        FROM alumnos a"""
    params = [config.GRUPO_DEFAULT]
    if grupo:
        sql += " WHERE COALESCE(a.grupo, ?) = ?"
        params += [config.GRUPO_DEFAULT, grupo]
    sql += " ORDER BY a.nombre"
    with conexion() as conn:
        filas = conn.execute(sql, params).fetchall()
    return [{"nombre": n, "fecha_registro": fr, "grupo": g, "clases": c, "ultima": u,
             "muestras": contar_muestras(n)} for n, fr, g, c, u in filas]


def eliminar_alumno(nombre: str, borrar_historial: bool = False) -> None:
    nombre = normalizar(nombre)
    if not nombre_valido(nombre):
        raise ValueError("Nombre de alumno no válido")
    with conexion() as conn:
        conn.execute("DELETE FROM alumnos WHERE nombre = ?", (nombre,))
        if borrar_historial:
            conn.execute("DELETE FROM asistencia WHERE nombre = ?", (nombre,))
    carpeta = carpeta_alumno(nombre)
    # defensa extra: solo se borra una carpeta que cuelgue directamente de dataset/
    if carpeta.exists() and carpeta.resolve().parent == config.DATASET_DIR.resolve():
        shutil.rmtree(carpeta)


# ---------------------------------------------------------------- asistencia
def registrar_asistencia(nombre: str, ahora=None, clase=None, manual: bool = False) -> dict:
    """Registra la asistencia de un alumno en la clase en curso (o en `clase`, si se indica).

    Devuelve {"ok": True, "materia", "estado", "hora"} o {"ok": False, "motivo": "ya_registrado" | "sin_clase"}.
    Un alumno tiene como máximo un registro por clase (bloque) por día.
    """
    nombre = normalizar(nombre)
    ahora = ahora or datetime.datetime.now()
    grupo = grupo_de(nombre)
    if clase is None:
        clase = horario.clase_actual(grupo, ahora)

    if clase is None:
        if not config.REGISTRAR_FUERA_DE_HORARIO:
            return {"ok": False, "motivo": "sin_clase"}
        materia, bloque, estado = horario.FUERA_DE_HORARIO, "", "fuera de horario"
    else:
        materia, bloque = clase["materia"], f"{clase['inicio']}-{clase['fin']}"
        estado = "manual" if manual else horario.estado_llegada(clase, ahora)

    fecha = ahora.date().isoformat()
    hora = ahora.strftime("%Y-%m-%d %H:%M:%S")
    with conexion() as conn:
        existe = conn.execute(
            """SELECT 1 FROM asistencia WHERE nombre = ? AND substr(fecha_hora, 1, 10) = ?
               AND COALESCE(materia, '') = ? AND COALESCE(bloque, '') = ? LIMIT 1""",
            (nombre, fecha, materia, bloque)).fetchone()
        if existe:
            return {"ok": False, "motivo": "ya_registrado", "materia": materia}
        conn.execute(
            "INSERT INTO asistencia (nombre, fecha_hora, grupo, materia, bloque, estado) VALUES (?, ?, ?, ?, ?, ?)",
            (nombre, hora, grupo, materia, bloque, estado))
    return {"ok": True, "materia": materia, "estado": estado, "hora": hora, "grupo": grupo}


def consultar(desde: str, hasta: str, grupo: str = None, materia: str = None, nombre: str = None):
    sql = """SELECT id, nombre, fecha_hora, COALESCE(grupo, ?), COALESCE(materia, ?),
                    COALESCE(bloque, ''), COALESCE(estado, 'asistencia')
             FROM asistencia WHERE substr(fecha_hora, 1, 10) BETWEEN ? AND ?"""
    params = [config.GRUPO_DEFAULT, SIN_CLASE, desde, hasta]
    if grupo:
        sql += " AND COALESCE(grupo, ?) = ?"
        params += [config.GRUPO_DEFAULT, grupo]
    if materia:
        sql += " AND materia = ?"
        params.append(materia)
    if nombre:
        sql += " AND nombre = ?"
        params.append(normalizar(nombre))
    sql += " ORDER BY fecha_hora"
    with conexion() as conn:
        filas = conn.execute(sql, params).fetchall()
    return [dict(zip(("id", "nombre", "fecha_hora", "grupo", "materia", "bloque", "estado"), f)) for f in filas]


def resumen_por_alumno(desde: str, hasta: str, grupo: str, materia: str = None):
    """Asistencias, retardos, faltas y porcentaje por alumno, según las clases programadas en el rango."""
    d, h = datetime.date.fromisoformat(desde), datetime.date.fromisoformat(hasta)
    registros = [r for r in consultar(desde, hasta, grupo, materia)
                 if r["materia"] not in (horario.FUERA_DE_HORARIO, SIN_CLASE) and r["estado"] in PRESENTE]
    filas = []
    for a in listar_alumnos(grupo):
        mios = [r for r in registros if r["nombre"] == a["nombre"]]
        # un alumno nuevo no acumula faltas de clases anteriores a su registro
        # (salvo que ya tenga asistencias previas, p. ej. bases antiguas)
        desde_alumno = d
        if a["fecha_registro"] and not mios:
            desde_alumno = max(d, datetime.date.fromisoformat(a["fecha_registro"][:10]))
        elif a["fecha_registro"]:
            desde_alumno = max(d, min(datetime.date.fromisoformat(a["fecha_registro"][:10]),
                                      datetime.date.fromisoformat(min(r["fecha_hora"] for r in mios)[:10])))
        programadas = horario.clases_programadas(grupo, desde_alumno, h, materia)
        retardos = sum(r["estado"] == "retardo" for r in mios)
        presentes = len(mios)
        filas.append({"nombre": a["nombre"], "asistencias": presentes - retardos, "retardos": retardos,
                      "faltas": max(programadas - presentes, 0), "programadas": programadas,
                      "porcentaje": round(100 * presentes / programadas) if programadas else None})
    return filas


def ausentes_de(fecha: str, grupo: str, clase: dict = None):
    """Alumnos del grupo sin registro ese día (o sin registro en esa clase, si se indica)."""
    registros = consultar(fecha, fecha, grupo)
    if clase:
        bloque = f"{clase['inicio']}-{clase['fin']}"
        registros = [r for r in registros if r["materia"] == clase["materia"] and r["bloque"] == bloque]
    presentes = {r["nombre"] for r in registros}
    return [a["nombre"] for a in listar_alumnos(grupo) if a["nombre"] not in presentes]


def lista_de_clase(fecha: str, clase: dict, grupo: str):
    """Todos los alumnos del grupo con su estado en una clase concreta (None = sin registro)."""
    bloque = f"{clase['inicio']}-{clase['fin']}"
    registros = {r["nombre"]: r for r in consultar(fecha, fecha, grupo)
                 if r["materia"] == clase["materia"] and r["bloque"] == bloque}
    lista = []
    for a in listar_alumnos(grupo):
        r = registros.get(a["nombre"])
        lista.append({"nombre": a["nombre"], "titulo": a["nombre"].title(),
                      "estado": r["estado"] if r else None, "hora": r["fecha_hora"][11:16] if r else ""})
    return lista


def fijar_estado(nombre: str, fecha: str, clase: dict, estado: str, ahora=None) -> None:
    """Pase de lista manual. estado: 'manual' (presente), 'retardo' o 'falta' (borra el registro)."""
    if estado not in ("manual", "retardo", "falta"):
        raise ValueError("estado no válido")
    nombre = normalizar(nombre)
    materia, bloque = clase["materia"], f"{clase['inicio']}-{clase['fin']}"
    ahora = ahora or datetime.datetime.now()
    if ahora.date().isoformat() != fecha:   # día pasado o futuro: se guarda a la hora de inicio de la clase
        ahora = datetime.datetime.combine(datetime.date.fromisoformat(fecha),
                                          datetime.time.fromisoformat(clase["inicio"]))
    with conexion() as conn:
        fila = conn.execute(
            """SELECT id, estado FROM asistencia WHERE nombre = ? AND substr(fecha_hora, 1, 10) = ?
               AND materia = ? AND bloque = ? LIMIT 1""", (nombre, fecha, materia, bloque)).fetchone()
        if estado == "manual" and fila and fila[1] in ("asistencia", "manual"):
            return                       # ya estaba presente (p. ej. por cámara): se respeta el registro original
        if estado == "falta":
            if fila:
                conn.execute("DELETE FROM asistencia WHERE id = ?", (fila[0],))
        elif fila:
            conn.execute("UPDATE asistencia SET estado = ? WHERE id = ?", (estado, fila[0]))
        else:
            conn.execute(
                "INSERT INTO asistencia (nombre, fecha_hora, grupo, materia, bloque, estado) VALUES (?, ?, ?, ?, ?, ?)",
                (nombre, ahora.strftime("%Y-%m-%d %H:%M:%S"), grupo_de(nombre), materia, bloque, estado))


def eliminar_registro(registro_id: int) -> None:
    with conexion() as conn:
        conn.execute("DELETE FROM asistencia WHERE id = ?", (registro_id,))


def asistencia_ultimos_dias(dias: int = 7):
    hoy = datetime.date.today()
    fechas = [(hoy - datetime.timedelta(days=i)).isoformat() for i in range(dias - 1, -1, -1)]
    with conexion() as conn:
        filas = dict(conn.execute(
            "SELECT substr(fecha_hora, 1, 10), COUNT(DISTINCT nombre) FROM asistencia "
            "WHERE substr(fecha_hora, 1, 10) >= ? GROUP BY 1", (fechas[0],)).fetchall())
    return [(f, filas.get(f, 0)) for f in fechas]


def exportar_csv(desde: str, hasta: str = None, grupo: str = None, materia: str = None):
    hasta = hasta or desde
    config.REPORTES_DIR.mkdir(exist_ok=True)
    nombre_archivo = f"asistencia_{desde}.csv" if desde == hasta else f"asistencia_{desde}_a_{hasta}.csv"
    ruta = config.REPORTES_DIR / nombre_archivo
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.writer(f)
        escritor.writerow(["nombre", "grupo", "materia", "bloque", "estado", "fecha_hora"])
        for r in consultar(desde, hasta, grupo, materia):
            escritor.writerow([r["nombre"], r["grupo"], r["materia"], r["bloque"], r["estado"], r["fecha_hora"]])
    return ruta


def limpiar_duplicados() -> int:
    """Normaliza nombres y deja un solo registro por alumno, clase y día (el primero)."""
    with conexion() as conn:
        conn.execute("UPDATE asistencia SET nombre = lower(trim(nombre))")
        antes = conn.execute("SELECT COUNT(*) FROM asistencia").fetchone()[0]
        conn.execute("""
            DELETE FROM asistencia WHERE id NOT IN (
                SELECT MIN(id) FROM asistencia
                GROUP BY nombre, substr(fecha_hora, 1, 10), COALESCE(materia, ''), COALESCE(bloque, ''))""")
        despues = conn.execute("SELECT COUNT(*) FROM asistencia").fetchone()[0]
        ahora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # solo se da de alta a quien aún tiene carpeta en dataset/ (no se "resucita" a alumnos eliminados)
        for (n,) in conn.execute("SELECT DISTINCT nombre FROM asistencia").fetchall():
            if contar_muestras(n) > 0:
                conn.execute("INSERT OR IGNORE INTO alumnos (nombre, fecha_registro, grupo) VALUES (?, ?, ?)",
                             (n, ahora, config.GRUPO_DEFAULT))
    return antes - despues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Administración de la base de datos de asistencia")
    parser.add_argument("--init", action="store_true", help="crear tablas")
    parser.add_argument("--limpiar", action="store_true", help="quitar duplicados")
    parser.add_argument("--hoy", action="store_true", help="mostrar asistencia de hoy")
    parser.add_argument("--exportar", nargs="?", const=datetime.date.today().isoformat(),
                        metavar="AAAA-MM-DD", help="exportar a CSV (por defecto hoy)")
    args = parser.parse_args()

    inicializar_bd()
    if args.limpiar:
        print(f"Registros duplicados eliminados: {limpiar_duplicados()}")
    if args.hoy:
        hoy = datetime.date.today().isoformat()
        for r in consultar(hoy, hoy):
            print(f"{r['fecha_hora']}  {r['nombre']:<35} {r['materia']}  [{r['estado']}]")
    if args.exportar:
        print(f"Reporte guardado en: {exportar_csv(args.exportar)}")
    if args.init:
        print("Base de datos lista.")
