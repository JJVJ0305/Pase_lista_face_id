# Pase de lista con Face ID

Reconocimiento facial en la Mac (OpenCV + LBPH), base de datos SQLite y aviso por WiFi a la Arduino UNO Q.

## Instalación
    pip install -r requirements.txt

## Uso
1. Registrar alumnos (una vez por persona):
       python registrar_alumno.py "Nombre Apellido"
2. Iniciar el pase de lista:
       python reconocimiento_asistencia.py
   Opciones: `--umbral 55` (más estricto), `--camara 1` (otra cámara).
3. Ver o exportar asistencia:
       python base_datos.py --hoy
       python base_datos.py --exportar            # CSV de hoy en reportes/
       python base_datos.py --limpiar             # quita duplicados de bases antiguas

## Dashboard web
    python dashboard.py        # abre http://localhost:5050
Contraseña por defecto: `admin1234`. Cámbiala antes de usarlo en serio:
    export PASE_LISTA_PASSWORD='tu_clave'
Incluye: panel con resumen del día, registro de asistencia por fecha (exportar CSV, marcar o quitar manualmente),
lista de alumnos con historial, y registro de alumnos nuevos con la cámara desde el navegador.
Corre el dashboard y el reconocimiento en dos terminales distintas. Tras registrar o eliminar un alumno,
reinicia `reconocimiento_asistencia.py` para que reentrene.

## Horario y reglas de asistencia
El horario del grupo 3701 está en `horario.py`. Cada asistencia se guarda con su **materia, bloque y estado**:
- **asistencia**: llega dentro de los primeros 10 min de la clase (`TOLERANCIA_MIN`).
- **retardo**: llega después. Cuenta como presente en los porcentajes.
- **manual**: marcada desde el dashboard.
- **fuera de horario**: reconocido cuando no hay clase (`REGISTRAR_FUERA_DE_HORARIO` en `config.py`).
Horas consecutivas de la misma materia cuentan como **una sola clase** (un registro por alumno por clase por día).
Dashboard: *Consultas* filtra por grupo, materia y fechas (resumen por alumno con % y exportación a CSV); *Horario* muestra la cuadrícula y docentes.

## Pasar lista desde el dashboard
La pantalla **Pasar lista** muestra a todos los alumnos del grupo en la clase elegida (por defecto, la que está en curso).
Marca *Presente*, *Retardo* o *Falta* con un clic; quienes reconoce la cámara aparecen solos (la lista se refresca cada 4 s).
También permite pasar lista de días anteriores y "Marcar todos presentes".

## Arduino UNO Q (LEDs y buzzer)
Sigue `placa_uno_q/LEEME.md`. Verde = asistencia, amarillo = retardo, rojo = fuera de horario.
Prueba sin cámara: `python probar_placa.py asistencia`.

## Ajustes
Todo está en `config.py`: umbral (55 por defecto), `INICIO_SEMESTRE` y `DIAS_SIN_CLASE` (festivos), frames de confirmación, IP/puerto de la placa, etc.

## Notas
- Se registra **una asistencia por alumno por clase (bloque) por día**.
- Las fotos de `dataset/` son datos personales: no las subas a internet y pide consentimiento.
- El sistema puede engañarse con una foto del alumno (no hay detección de persona real).
