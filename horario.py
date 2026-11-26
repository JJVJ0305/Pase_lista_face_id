"""Horario de clases por grupo y reglas para ubicar la clase en curso.

El horario es el del grupo 3701 de Ingeniería en Sistemas Computacionales (semestre sep 2026 - feb 2027).
Para agregar otro grupo, añade su cuadrícula en GRIDS con el mismo formato.
"""
import datetime

import config

FUERA_DE_HORARIO = "Fuera de horario"
CARRERA = "Ingeniería en Sistemas Computacionales"
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]
HORAS = ["07:00", "08:00", "09:00", "10:00", "11:00", "12:00", "13:00", "14:00"]

# clave -> (materia, docente)
MATERIAS = {
    "LYA": ("Lenguajes y Autómatas II", "I.C. Manco Toro Tomás Martín"),
    "SP":  ("Sistemas Programables", "I.C. Manco Toro Tomás Martín"),
    "CER": ("Conmutación y Enrutamiento de Redes de Datos", "Ing. Terán Martínez Yuridia"),
    "TI":  ("Taller de Investigación I", "Arq. Huitrón Gutiérrez Fernando Jorge"),
    "GPS": ("Gestión de Proyectos de Software", "I.S.C. Hernández López Oscar Manuel"),
    "AUT": ("Automatización de Procesos e Industria 4.0", "I.S.C. Reynoso Elías Juan"),
    "MC":  ("Métodos Cuantitativos Aplicados a las Finanzas", "I.S.C. Reynoso Elías Juan"),
}

# Una fila por hora (07:00 a 14:00); columnas: Lunes..Viernes. None = sin clase.
GRIDS = {
    "3701": [
        ["SP",  "LYA", "GPS", "LYA", "LYA"],   # 07:00 - 08:00
        ["SP",  "LYA", "GPS", "LYA", "SP"],    # 08:00 - 09:00
        ["MC",  "GPS", "CER", "GPS", "CER"],   # 09:00 - 10:00
        ["CER", "GPS", "CER", "GPS", "TI"],    # 10:00 - 11:00
        ["CER", "MC",  "TI",  "MC",  "TI"],    # 11:00 - 12:00
        ["AUT", "MC",  "TI",  "SP",  "MC"],    # 12:00 - 13:00
        ["AUT", None,  "AUT", "AUT", "AUT"],   # 13:00 - 14:00
    ],
}


def _construir(grid):
    """Junta horas consecutivas de la misma materia en un solo bloque de clase."""
    bloques = {d: [] for d in range(5)}
    for d in range(5):
        i = 0
        while i < len(grid):
            clave = grid[i][d]
            if clave is None:
                i += 1
                continue
            j = i
            while j + 1 < len(grid) and grid[j + 1][d] == clave:
                j += 1
            materia, docente = MATERIAS[clave]
            bloques[d].append({"dia": d, "inicio": HORAS[i], "fin": HORAS[j + 1],
                               "materia": materia, "docente": docente})
            i = j + 1
    return bloques


BLOQUES = {g: _construir(grid) for g, grid in GRIDS.items()}


def grupos():
    return sorted(GRIDS)


def clases_de_fecha(grupo, fecha):
    """Bloques de clase de un día (lista vacía en sábado y domingo)."""
    if fecha.isoformat() in config.DIAS_SIN_CLASE:
        return []
    if config.INICIO_SEMESTRE and fecha.isoformat() < config.INICIO_SEMESTRE:
        return []
    return BLOQUES.get(grupo, {}).get(fecha.weekday(), [])


def _momento(fecha, hhmm):
    return datetime.datetime.combine(fecha, datetime.time.fromisoformat(hhmm))


def clase_actual(grupo, ahora=None):
    """Clase en curso, o la que empieza dentro del margen de MARGEN_ANTES_MIN minutos."""
    ahora = ahora or datetime.datetime.now()
    bloques = clases_de_fecha(grupo, ahora.date())
    for b in bloques:
        if _momento(ahora.date(), b["inicio"]) <= ahora < _momento(ahora.date(), b["fin"]):
            return b
    margen = datetime.timedelta(minutes=config.MARGEN_ANTES_MIN)
    for b in bloques:
        inicio = _momento(ahora.date(), b["inicio"])
        if inicio - margen <= ahora < inicio:
            return b
    return None


def estado_llegada(clase, ahora):
    minutos = (ahora - _momento(ahora.date(), clase["inicio"])).total_seconds() / 60
    return "asistencia" if minutos <= config.TOLERANCIA_MIN else "retardo"


def clases_programadas(grupo, desde, hasta, materia=None, ahora=None):
    """Cuántas clases (bloques) hubo programadas entre dos fechas, sin contar las que aún no empiezan."""
    ahora = ahora or datetime.datetime.now()
    total, dia = 0, desde
    while dia <= min(hasta, ahora.date()):
        for b in clases_de_fecha(grupo, dia):
            if materia and b["materia"] != materia:
                continue
            if _momento(dia, b["inicio"]) <= ahora:
                total += 1
        dia += datetime.timedelta(days=1)
    return total


def materias_del_grupo(grupo):
    return sorted({b["materia"] for dia in BLOQUES.get(grupo, {}).values() for b in dia})


def docentes(grupo):
    nombres = materias_del_grupo(grupo)
    por_materia = {m: d for m, d in MATERIAS.values()}
    return [(m, por_materia[m]) for m in nombres]


def tabla(grupo):
    """Filas para mostrar el horario completo: (rango de hora, [materia o None por día])."""
    return [(f"{HORAS[i]} - {HORAS[i + 1]}", [MATERIAS[c][0] if c else None for c in fila])
            for i, fila in enumerate(GRIDS[grupo])]
