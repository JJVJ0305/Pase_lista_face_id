// Pase de lista - Arduino UNO Q (lado STM32)
// Python llama a asistencia(), retardo() o aviso() a través del Bridge.
//
// Conexiones (cada LED con resistencia de 220 ohms en serie hacia GND):
//   D2 -> LED verde     (asistencia)
//   D3 -> LED amarillo  (retardo)
//   D4 -> LED rojo      (aviso / fuera de horario)
//   D8 -> Buzzer ACTIVO (opcional; si no tienes, déjalo sin conectar)

#include <Arduino_RouterBridge.h>

const int LED_VERDE = 2;
const int LED_AMARILLO = 3;
const int LED_ROJO = 4;
const int BUZZER = 8;
const unsigned long DURACION_MS = 3000;   // tiempo que queda encendido el LED

volatile int estado = 0;                  // 0 = apagado, 1 = asistencia, 2 = retardo, 3 = aviso
volatile unsigned long inicio = 0;
volatile bool nuevo = false;

void activar(int e) {
  estado = e;
  inicio = millis();
  nuevo = true;
}

void asistencia() { activar(1); }
void retardo()    { activar(2); }
void aviso()      { activar(3); }

void apagarTodo() {
  digitalWrite(LED_VERDE, LOW);
  digitalWrite(LED_AMARILLO, LOW);
  digitalWrite(LED_ROJO, LOW);
  digitalWrite(BUZZER, LOW);
}

// Patrón del buzzer según el estado: 1 pitido, 2 pitidos o 1 pitido largo.
bool buzzerEncendido(int e, unsigned long t) {
  if (e == 1) return t < 150;
  if (e == 2) return t < 150 || (t >= 300 && t < 450);
  if (e == 3) return t < 600;
  return false;
}

void setup() {
  pinMode(LED_VERDE, OUTPUT);
  pinMode(LED_AMARILLO, OUTPUT);
  pinMode(LED_ROJO, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  apagarTodo();

  Bridge.begin();
  Bridge.provide("asistencia", asistencia);
  Bridge.provide("retardo", retardo);
  Bridge.provide("aviso", aviso);
}

void loop() {
  if (nuevo) {
    nuevo = false;
    apagarTodo();
    if (estado == 1) digitalWrite(LED_VERDE, HIGH);
    if (estado == 2) digitalWrite(LED_AMARILLO, HIGH);
    if (estado == 3) digitalWrite(LED_ROJO, HIGH);
  }

  if (estado != 0) {
    unsigned long t = millis() - inicio;
    digitalWrite(BUZZER, buzzerEncendido(estado, t) ? HIGH : LOW);
    if (t >= DURACION_MS) {
      estado = 0;
      apagarTodo();
    }
  }
}
