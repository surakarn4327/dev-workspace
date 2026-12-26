#pragma once

#include <Arduino.h>

// BLE MIDI link to the GP-50: the ESP32 is the central (client), the GP-50 the peripheral.
namespace gp50 {

enum class State { Idle, Scanning, Connecting, Connected, NoMidiService };

void begin();
void loop();                 // drives scan -> connect; call from Arduino loop()
void rescan();               // drop any connection and scan again
void clearBonds();           // forget every stored pairing key
void togglePairing();        // debug: connect without asking for encryption

State state();
const char* stateName();
String deviceName();         // empty until a device is found
String serviceList();        // comma-separated GATT services seen on the last connection
String scanList();           // names/addresses seen during the last scan

// Sends raw MIDI bytes (status + data) wrapped in a BLE MIDI packet.
bool send(const uint8_t* msg, size_t len);

}  // namespace gp50
