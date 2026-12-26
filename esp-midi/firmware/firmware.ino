// esp-midi: BLE MIDI controller for the Valeton GP-50 on an ESP32-WROOM-32.
// Controlled by footswitches (tactile switches for now) and a web page, served either over the
// ESP32's own Wi-Fi or on the PC through bridge/bridge.py over USB serial.

#include "buttons.h"
#include "gp50_link.h"
#include "log.h"
#include "serial_cmd.h"
#include "web_ui.h"

void setup() {
  Serial.begin(115200);
  delay(200);
  logLine("esp-midi starting");
  buttons::begin();
  web::begin();
  gp50::begin();
}

void loop() {
  serial_cmd::loop();
  buttons::loop();
  web::loop();
  gp50::loop();
  delay(2);
}
