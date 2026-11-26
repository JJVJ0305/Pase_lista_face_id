# App de la Arduino UNO Q

1. En App Lab: **Apps → +** (crear app nueva), nómbrala `pase-de-lista`.
2. En **Bricks** agrega **WebUI - HTML** (`web_ui`) a la app.
3. Pega el contenido de `python/main.py` en el archivo Python de la app y `sketch/sketch.ino` en el sketch.
4. Conecta los LEDs (cada uno con resistencia de 220 Ω): D2 verde, D3 amarillo, D4 rojo, y opcional buzzer activo en D8.
5. **Run**. En la consola aparece el *Network URL* (IP de la placa y puerto 7000). Pon esa IP en `PLACA_URL` de `config.py` en la Mac.
6. Prueba desde la Mac: `python probar_placa.py asistencia`
