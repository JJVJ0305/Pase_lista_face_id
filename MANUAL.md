# 📘 Manual paso a paso: Pase de lista con Face ID

Sistema que **pasa lista solo**: la cámara reconoce el rostro del alumno, guarda su asistencia en una base de datos según el horario de la clase y prende un **LED + buzzer** en una **Arduino UNO Q** para avisar.

> Repositorio: <https://github.com/JJVJ0305/Pase_lista_face_id>

---

## Índice

1. [¿Qué hace el proyecto?](#1-qué-hace-el-proyecto)
2. [¿Cómo funciona por dentro?](#2-cómo-funciona-por-dentro)
3. [Qué necesitas](#3-qué-necesitas)
4. [Paso a paso: ponerlo a funcionar](#4-paso-a-paso-ponerlo-a-funcionar)
5. [Paso a paso: la placa Arduino UNO Q](#5-paso-a-paso-la-placa-arduino-uno-q)
6. [Reglas de asistencia](#6-reglas-de-asistencia)
7. [Ajustes (`config.py`)](#7-ajustes-configpy)
8. [Estructura del proyecto](#8-estructura-del-proyecto)
9. [Problemas comunes](#9-problemas-comunes)
10. [Privacidad y límites](#10-privacidad-y-límites)
11. [Guion para la exposición](#11-guion-para-la-exposición)

---

## 1. ¿Qué hace el proyecto?

| Función | Cómo |
|---|---|
| Registrar alumnos | Toma 40 fotos del rostro con la cámara |
| Reconocer quién llega | OpenCV con el algoritmo **LBPH** |
| Guardar la asistencia | Base de datos **SQLite** (`asistencias.db`) |
| Saber si es asistencia o retardo | Compara la hora con el horario del grupo |
| Avisar en físico | LED verde / amarillo / rojo y buzzer en la **Arduino UNO Q** |
| Administrar todo | **Dashboard web** hecho con Flask |

---

## 2. ¿Cómo funciona por dentro?

```mermaid
flowchart LR
    A[Cámara de la Mac] --> B[Detectar rostro<br/>Haar Cascade]
    B --> C[Recortar y normalizar<br/>200x200, gris]
    C --> D[LBPH<br/>¿quién es?]
    D -->|confianza menor al umbral<br/>5 frames seguidos| E[Registrar asistencia<br/>SQLite + horario]
    E --> F[Aviso HTTP por WiFi]
    F --> G[Arduino UNO Q<br/>App Python]
    G -->|Bridge| H[Microcontrolador STM32<br/>LED + buzzer]
    E --> I[Dashboard web<br/>Flask]
```

**Explicado en simple:**

1. La cámara ve a la persona y **detecta dónde está la cara**.
2. Se recorta la cara, se pasa a escala de grises y se le ajusta el contraste (siempre igual, para entrenar y para reconocer).
3. El modelo **LBPH** compara esa cara con las fotos guardadas y devuelve un nombre y una **confianza**. En LBPH, **menos es mejor**: 0 sería idéntica.
4. Si la confianza es menor al **umbral (55)** durante **5 frames seguidos**, se da por buena la identificación. Así un solo cuadro raro no registra a nadie.
5. Se busca qué clase toca en ese momento y se guarda: nombre, materia, bloque y estado.
6. La Mac manda una petición HTTP a la placa y esta prende el LED correspondiente.

---

## 3. Qué necesitas

**Hardware**
- Computadora con cámara (el proyecto se hizo en Mac).
- Arduino UNO Q (opcional, solo para los avisos físicos).
- 3 LEDs (verde, amarillo, rojo), 3 resistencias de **220 Ω**, un **buzzer activo** (opcional) y cables.

**Software**
- Python 3 (el proyecto se probó con Python 3.14).
- Git.
- Arduino **App Lab** (para programar la UNO Q).
- Las librerías del `requirements.txt`: `opencv-contrib-python`, `numpy`, `requests`, `flask`.

> ⚠️ Es **`opencv-contrib-python`**, no `opencv-python`. El reconocimiento facial (`cv2.face`) solo viene en la versión *contrib*.

---

## 4. Paso a paso: ponerlo a funcionar

### Paso 1. Descargar el proyecto

```bash
git clone https://github.com/JJVJ0305/Pase_lista_face_id.git
cd Pase_lista_face_id
```

### Paso 2. Crear un entorno virtual (recomendado)

```bash
python3 -m venv venv
source venv/bin/activate        # Mac / Linux
# venv\Scripts\activate         # Windows
```

### Paso 3. Instalar las dependencias

```bash
pip install -r requirements.txt
```

### Paso 4. Dar permiso a la cámara

La primera vez, macOS pide permiso para usar la cámara desde la Terminal (o tu editor). Acepta. Si lo negaste, ve a **Ajustes del Sistema → Privacidad y seguridad → Cámara**.

### Paso 5. Registrar a los alumnos

Se hace **una vez por persona**:

```bash
python registrar_alumno.py "Nombre Apellido"
```

- Debe verse **un solo rostro** en la cámara.
- El programa te guía en pantalla: *mira de frente → gira a la izquierda → gira a la derecha → sonríe*.
- Toma **40 fotos**, una cada 0.3 segundos, y las guarda en `dataset/nombre_apellido/`.
- Para cancelar, presiona `q`.
- El nombre solo puede llevar letras, espacios y guiones.

Para registrar en otro grupo: `python registrar_alumno.py "Nombre Apellido" 3701`

> 💡 **Tip:** registra con buena luz y varias poses. Es lo que más mejora el reconocimiento.

### Paso 6. Iniciar el pase de lista

```bash
python reconocimiento_asistencia.py
```

Al arrancar, el programa **entrena el modelo** con todas las fotos de `dataset/` y abre la cámara.

- Cuadro **verde** con nombre = reconocido.
- Cuadro **rojo** = desconocido.
- Cuando confirma a alguien, en pantalla y en la terminal aparece su asistencia.
- Presiona `q` para salir.

Opciones útiles:

```bash
python reconocimiento_asistencia.py --umbral 45    # más estricto
python reconocimiento_asistencia.py --camara 1     # usar otra cámara
```

> ⚠️ Si registras o eliminas a un alumno, **reinicia** este programa para que vuelva a entrenar.

### Paso 7. Ver y exportar la asistencia desde la terminal

```bash
python base_datos.py --hoy          # asistencia de hoy
python base_datos.py --exportar     # CSV de hoy en la carpeta reportes/
python base_datos.py --limpiar      # quita duplicados de bases antiguas
```

### Paso 8. Abrir el dashboard web

En **otra terminal** (el reconocimiento sigue corriendo en la primera):

```bash
python dashboard.py
```

Abre <http://localhost:5050> e inicia sesión. La contraseña por defecto es `admin1234`. **Cámbiala:**

```bash
export PASE_LISTA_PASSWORD='tu_clave_segura'
python dashboard.py
```

| Pantalla | Para qué sirve |
|---|---|
| **Inicio** | Resumen del día |
| **Pasar lista** | Ver a todo el grupo y marcar *Presente*, *Retardo* o *Falta* con un clic. Los que reconoce la cámara aparecen solos |
| **Asistencia** | Registro por fecha, exportar CSV, marcar o quitar a mano |
| **Alumnos** | Lista de alumnos con su historial |
| **Registrar** | Dar de alta alumnos usando la cámara desde el navegador |
| **Consultas** | Filtrar por grupo, materia y fechas, con porcentaje por alumno y exportación a CSV |
| **Horario** | Cuadrícula de clases y docentes |

El dashboard tiene protección básica: bloquea la IP tras **5 intentos fallidos** de contraseña durante **60 segundos** y valida CSRF en los formularios.

---

## 5. Paso a paso: la placa Arduino UNO Q

Esta parte es opcional. Sin placa el sistema funciona igual; solo no habrá aviso físico (pon `PLACA_ACTIVA = False` en `config.py`).

### Paso 1. Conectar los componentes

Cada LED va con su resistencia de **220 Ω** en serie hacia GND.

| Pin | Componente | Significa |
|---|---|---|
| D2 | LED verde | Asistencia |
| D3 | LED amarillo | Retardo |
| D4 | LED rojo | Aviso / fuera de horario |
| D8 | Buzzer **activo** | Sonido (opcional) |

### Paso 2. Crear la app en App Lab

1. En **App Lab** ve a **Apps → +** y crea una app llamada `pase-de-lista`.
2. En **Bricks** agrega **WebUI - HTML** (`web_ui`).
3. Pega el contenido de `placa_uno_q/python/main.py` en el archivo Python de la app.
4. Pega el contenido de `placa_uno_q/sketch/sketch.ino` en el sketch.

### Paso 3. Ejecutar

Presiona **Run**. En la consola de App Lab aparece el **Network URL** (la IP de la placa con el puerto `7000`).

### Paso 4. Decirle a la Mac dónde está la placa

En `config.py` cambia:

```python
PLACA_URL = "http://IP_DE_TU_PLACA:7000"
```

> La Mac y la placa deben estar en **la misma red WiFi**.

### Paso 5. Probar sin cámara

```bash
python probar_placa.py ping
python probar_placa.py asistencia
python probar_placa.py retardo
python probar_placa.py aviso
```

### ¿Cómo se comunican?

```
Mac (Python)  --HTTP GET /asistencia-->  App Python de la UNO Q (WebUI)
                                              |  Bridge.call("asistencia")
                                              v
                                      Sketch en el STM32  -->  LED + buzzer (3 s)
```

| Ruta | LED | Buzzer |
|---|---|---|
| `/asistencia` | Verde | 1 pitido corto |
| `/retardo` | Amarillo | 2 pitidos cortos |
| `/aviso` | Rojo | 1 pitido largo |
| `/ping` | — | Solo prueba de conexión |

El aviso se manda en un **hilo aparte** (`notificador.py`), así el video de la cámara nunca se congela esperando a la placa.

---

## 6. Reglas de asistencia

El horario del grupo **3701** está en `horario.py`. Horas seguidas de la misma materia cuentan como **una sola clase**.

| Estado | Cuándo |
|---|---|
| **asistencia** | Llega en los primeros **10 min** de la clase |
| **retardo** | Llega después de esos 10 min. Cuenta como presente en los porcentajes |
| **manual** | Marcada a mano desde el dashboard |
| **fuera de horario** | Reconocido cuando no hay clase |

- Se guarda **un registro por alumno, por clase, por día**.
- Se acepta el registro hasta **10 min antes** de que empiece la clase.
- Para agregar otro grupo, añade su cuadrícula en `GRIDS` dentro de `horario.py`.
- Para festivos: `DIAS_SIN_CLASE = ["2026-12-25"]` en `config.py`.

---

## 7. Ajustes (`config.py`)

| Variable | Valor | Para qué |
|---|---|---|
| `UMBRAL_CONFIANZA` | `55.0` | **Súbelo** si no te reconoce, **bájalo** si confunde personas |
| `FRAMES_CONFIRMACION` | `5` | Frames seguidos antes de registrar |
| `MUESTRAS_POR_ALUMNO` | `40` | Fotos por alumno al registrar |
| `INTERVALO_MUESTRAS` | `0.3` | Segundos entre fotos |
| `CAMARA_INDEX` | `0` | Qué cámara usar |
| `PLACA_ACTIVA` / `PLACA_URL` | `True` / IP | Aviso a la Arduino |
| `TOLERANCIA_MIN` | `10` | Minutos antes de que cuente como retardo |
| `REGISTRAR_FUERA_DE_HORARIO` | `True` | `False` para no guardar nada si no hay clase |
| `DASHBOARD_HOST` | `127.0.0.1` | `0.0.0.0` para abrirlo desde otros equipos de la red |
| `DASHBOARD_PORT` | `5050` | El 5000 lo ocupa AirPlay en macOS |

---

## 8. Estructura del proyecto

```
Pase_lista_face_id/
├── reconocimiento_asistencia.py   # Programa principal: entrena y reconoce
├── registrar_alumno.py            # Toma las fotos de un alumno nuevo
├── rostros.py                     # Cámara y procesamiento de rostros
├── base_datos.py                  # SQLite, consultas y reportes
├── horario.py                     # Horario del grupo y reglas de clase
├── notificador.py                 # Aviso a la placa sin bloquear el video
├── probar_placa.py                # Prueba de la placa sin cámara
├── dashboard.py                   # Dashboard web (Flask)
├── config.py                      # Toda la configuración
├── requirements.txt               # Dependencias
├── templates/                     # Páginas HTML del dashboard
├── static/estilos.css             # Estilos
└── placa_uno_q/
    ├── LEEME.md                   # Instrucciones de la placa
    ├── python/main.py             # App Python de la UNO Q
    └── sketch/sketch.ino          # Código del microcontrolador
```

Se crean solos al usar el sistema (y **no** se suben a GitHub): `dataset/`, `asistencias.db`, `.secret_key`.

---

## 9. Problemas comunes

| Problema | Solución |
|---|---|
| `No hay carpeta dataset` | Todavía no registraste a nadie. Haz el **Paso 5** primero |
| `Falta opencv-contrib-python` | `pip uninstall opencv-python` y luego `pip install opencv-contrib-python` |
| `No se pudo abrir la cámara` | Revisa permisos de cámara, cierra otras apps que la usen o prueba `--camara 1` |
| No me reconoce | Sube el umbral (`--umbral 65`), mejora la luz o registra más muestras |
| Confunde a una persona con otra | Baja el umbral (`--umbral 45`) |
| Acabo de registrar a alguien y no sale | Reinicia `reconocimiento_asistencia.py` |
| La placa no responde | Misma red WiFi, IP correcta en `PLACA_URL`, y la app corriendo (**Run**) en App Lab. Prueba `python probar_placa.py ping` |
| El dashboard no abre en el 5000 | Es normal, usa el **5050** (el 5000 lo ocupa AirPlay) |
| Salen `?` en lugar de acentos en el video | OpenCV no dibuja acentos ni ñ; el código ya los quita en pantalla (`texto_seguro`) |

---

## 10. Privacidad y límites

- 🔒 Las fotos de `dataset/` son **datos personales biométricos**. **No las subas a internet** y pide **consentimiento** a cada persona antes de registrarla. Por eso `dataset/`, `*.db` y `.secret_key` están en el `.gitignore`.
- 🔑 Cambia la contraseña `admin1234` antes de usarlo en serio.
- 📄 Los CSV de `reportes/` contienen asistencia con nombres reales. No los subas al repositorio.
- 🖼️ **Limitación:** el sistema puede engañarse con una **foto** del alumno, porque no detecta si es una persona real (no tiene *liveness detection*).
- 💡 LBPH es un método clásico y ligero: funciona bien con poca capacidad de cómputo, pero es menos preciso que las redes neuronales modernas, sobre todo con mala luz.

---

## 11. Guion para la exposición

Duración sugerida: **10 a 12 minutos**.

| Tiempo | Qué hacer |
|---|---|
| 0:00 – 1:30 | **Problema:** pasar lista en papel quita tiempo y se presta a trampa. **Solución:** que la cámara lo haga |
| 1:30 – 4:00 | **Cómo funciona:** muestra el diagrama de la sección 2. Explica el flujo: detectar → normalizar → LBPH → umbral → guardar |
| 4:00 – 5:30 | **Hardware y datos:** la UNO Q, LEDs y SQLite |
| 5:30 – 9:00 | **🎥 Demo en vivo:** (1) registrar a un compañero, (2) reiniciar el reconocimiento, (3) mostrar el LED verde y la asistencia en el dashboard |
| 9:00 – 10:30 | **Retos y límites:** luz, umbral, la foto que engaña al sistema, privacidad |
| 10:30 – 12:00 | **Preguntas** |

**Lista para antes de exponer:**

- [ ] Todo instalado y probado **el día anterior**
- [ ] Cámara con permisos, buena luz en el salón
- [ ] Placa conectada al mismo WiFi y `PLACA_URL` actualizada (la IP puede cambiar entre redes)
- [ ] Al menos un alumno ya registrado por si falla el registro en vivo
- [ ] Un video corto de respaldo de la demo
- [ ] Contraseña del dashboard cambiada

**Preguntas que te pueden hacer:**

- *¿Por qué LBPH y no una red neuronal?* Es ligero, no necesita GPU y se entrena en segundos con pocas fotos.
- *¿Qué significa la confianza?* Es la distancia entre la cara vista y la guardada: entre más baja, más parecidas.
- *¿Por qué 5 frames seguidos?* Para evitar falsos positivos de un solo cuadro.
- *¿Se puede engañar con una foto?* Sí, es una limitación conocida.
- *¿Por qué no subieron las fotos a GitHub?* Son datos personales y requieren consentimiento.

---

**Autor(es):** _(Abraham Eduardo Arizmendi Najera, Jose de Jesus Villegas Jimenez, David Alvarez Zamora, Luis Antonio Ortega Nava)_
**Materia / Grupo:** _(Automatizacion de procesos e industria 4.0 3701)_
