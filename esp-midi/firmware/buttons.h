#pragma once

#include <Arduino.h>
#include <stddef.h>

// Footswitch input: polls the pins in config.h BUTTONS and fires a controller action on press.
namespace buttons {

void begin();
void loop();
void setEnabled(bool on);  // debug switch, see firmware.ino serial commands
bool isEnabled();
void selfTest();           // debug: logs each pin read with pull-down then pull-up
void scanGrounded();       // debug: logs every free GPIO that is tied to GND from outside
void simulatePress(size_t idx);  // debug: pulls S<idx+1> low from inside the chip for 300 ms
uint32_t pollCount();      // debug: how many times loop() has run
String pinLevels();        // raw level of S1..S8 right now: 'P' = pin pulled to GND (pressed)

}  // namespace buttons
