#include "buttons.h"

#include <Arduino.h>

#include "config.h"
#include "controller.h"
#include "log.h"

namespace buttons {
namespace {

const uint32_t kDebounceMs = 25;
const size_t kCount = sizeof(BUTTONS) / sizeof(BUTTONS[0]);

bool stable[kCount];         // debounced state, true = pressed
bool lastRaw[kCount];
uint32_t changedAt[kCount];
// Debug: raw HIGH->LOW edges seen since boot, S1..S8 then the BOOT button. Unlike a live
// reading this cannot be missed by a lost serial reply.
uint16_t lowEdges[kCount + 1];
bool bootLow = false;

void fire(size_t i) {
  const ButtonDef& b = BUTTONS[i];
  bool sent = false;
  switch (b.action) {
    case Action::PatchDown: sent = controller::patchStep(-1); break;
    case Action::PatchUp: sent = controller::patchStep(1); break;
    case Action::TapTempo: sent = controller::tapTempo(); break;
    case Action::Toggle: sent = controller::toggle(b.cc); break;
  }
  logLinef("S%u (GPIO%u) pressed%s", (unsigned)(i + 1), b.pin, sent ? "" : " - not sent");
}

}  // namespace

bool enabled = true;

void begin() {
  String idle;
  for (size_t i = 0; i < kCount; i++) {
    pinMode(BUTTONS[i].pin, INPUT_PULLUP);
    lastRaw[i] = stable[i] = digitalRead(BUTTONS[i].pin) == LOW;
    changedAt[i] = millis();
    idle += stable[i] ? 'P' : '.';
  }
  pinMode(0, INPUT_PULLUP);  // BOOT button, read only as a reference in pinLevels()
  logLinef("buttons at boot (P = reads pressed): %s", idle.c_str());
}

// Debug: with buttons off the pins float as plain inputs and are not polled.
void setEnabled(bool on) {
  enabled = on;
  for (size_t i = 0; i < kCount; i++) pinMode(BUTTONS[i].pin, on ? INPUT_PULLUP : INPUT);
  logLinef("buttons %s", on ? "ON" : "OFF");
}

bool isEnabled() { return enabled; }

String pinLevels() {
  String s;
  for (size_t i = 0; i < kCount; i++) s += digitalRead(BUTTONS[i].pin) == LOW ? 'P' : '.';
  // Reference: the board's own BOOT button pulls GPIO0 to GND. If this shows 'P' while S1..S8
  // never do, the read path works and the fault is in the external wiring.
  s += " boot=";
  s += digitalRead(0) == LOW ? 'P' : '.';
  s += " edges=";
  for (size_t i = 0; i <= kCount; i++) {
    if (i) s += ',';
    s += lowEdges[i];
  }
  return s;
}

// Debug: reads every button pin with the internal pull-down and then the pull-up. A free pin
// must read 0 then 1; anything else means the pin is driven from outside (or not readable).
void selfTest() {
  String r;
  for (size_t i = 0; i <= kCount; i++) {
    uint8_t pin = i < kCount ? BUTTONS[i].pin : 0;
    pinMode(pin, INPUT_PULLDOWN);
    delay(5);
    int down = digitalRead(pin);
    pinMode(pin, INPUT_PULLUP);
    delay(5);
    int up = digitalRead(pin);
    r += String(" GPIO") + pin + "=" + down + up;
  }
  logLinef("selftest (pulldown,pullup):%s", r.c_str());
}

// Debug: reads every GPIO that has an internal pull-up and is free to touch, and lists the ones
// held LOW, i.e. tied to GND from outside. Finds where a jumper really landed.
void scanGrounded() {
  static const uint8_t kPins[] = {2, 4, 5, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33};
  String low;
  for (uint8_t pin : kPins) {
    pinMode(pin, INPUT_PULLUP);
    delay(3);
    if (digitalRead(pin) == LOW) low += String(" GPIO") + pin;
  }
  logLinef("grounded pins:%s", low.isEmpty() ? " none" : low.c_str());
}

uint32_t polls = 0;
uint32_t pollCount() { return polls; }

// Debug: presses button idx from inside the chip (internal pull-down instead of the pull-up)
// for 300 ms, so the whole path loop() -> debounce -> fire() -> MIDI runs without any wiring.
int simIndex = -1;
uint32_t simUntil = 0;

void simulatePress(size_t idx) {
  if (idx >= kCount) return;
  simIndex = idx;
  simUntil = millis() + 300;
  pinMode(BUTTONS[idx].pin, INPUT_PULLDOWN);
  logLinef("simulating S%u press on GPIO%u", (unsigned)(idx + 1), BUTTONS[idx].pin);
}

void loop() {
  polls++;
  if (simIndex >= 0 && (int32_t)(millis() - simUntil) >= 0) {
    pinMode(BUTTONS[simIndex].pin, INPUT_PULLUP);
    simIndex = -1;
  }
  bool b = digitalRead(0) == LOW;
  if (b && !bootLow) lowEdges[kCount]++;
  bootLow = b;
  if (!enabled) return;
  uint32_t now = millis();
  for (size_t i = 0; i < kCount; i++) {
    bool raw = digitalRead(BUTTONS[i].pin) == LOW;
    if (raw != lastRaw[i]) {
      if (raw) lowEdges[i]++;
      lastRaw[i] = raw;
      changedAt[i] = now;
    } else if (raw != stable[i] && now - changedAt[i] >= kDebounceMs) {
      stable[i] = raw;
      if (raw) fire(i);  // act on press, not release
    }
  }
}

}  // namespace buttons
