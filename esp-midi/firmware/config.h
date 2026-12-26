#pragma once

#include <stdint.h>

// Wi-Fi access point the ESP32 creates; open http://192.168.4.1 from a phone on it.
#define AP_SSID "esp-midi"
#define AP_PASSWORD "gp50midi"  // 8+ chars required by WPA2; change before sharing the device

// Which Valeton unit to control: 1 = GP-5, 0 = GP-50.
#define TARGET_GP5 0

// Patches are numbered 0..99 on both units.
#define PATCH_COUNT 100

// Default MIDI channel (1..16); can be changed from the web page at runtime.
#define DEFAULT_MIDI_CHANNEL 1

// A BLE device whose advertised name contains TARGET_NAME is the target, provided the next
// character is not a digit (so "GP-5" does not match "GP-50 BLE").
// Neither unit takes Program Change; patches are selected with CC only.
#define CC_NONE 255  // function not available on the target unit
#if TARGET_GP5
// GP-5 CC map as used by the Chocotone project (Chocotone/GP5Protocol.h); not yet checked against a GP-5 manual.
#define TARGET_NAME "GP-5"
#define CC_PATCH_SELECT 127  // value 0..99 = patch number
#define CC_PATCH_DOWN 116
#define CC_PATCH_UP 117
#define CC_TAP_TEMPO 119     // Chocotone notes the GP-5 docs say tap tempo is not supported
#define CC_TUNER CC_NONE     // not in Chocotone's GP-5 map
#define CC_DST 2
#define CC_MOD 6
#define CC_DLY 7
#define CC_RVB 8
#else
// GP-50 manual V1.0.5, "MIDI Control Information List" p.52-53.
#define TARGET_NAME "GP-50"
#define CC_PATCH_SELECT 0
#define CC_PATCH_DOWN 24
#define CC_PATCH_UP 25
#define CC_TAP_TEMPO 75
#define CC_TUNER 58          // on/off: 0-63 off, 64-127 on (same for the module CCs below)
#define CC_DST 50
#define CC_MOD 55
#define CC_DLY 56
#define CC_RVB 57
#endif

// Footswitches (tactile switches for now). Each switch shorts its pin to GND; the internal
// pull-up is used, so no resistors. Avoid strapping pins 0/2/5/12/15, input-only 34-39,
// and 17 (kept for a TRS MIDI out).
enum class Action { PatchDown, PatchUp, TapTempo, Toggle };
struct ButtonDef {
  uint8_t pin;
  Action action;
  uint8_t cc;  // Toggle only
};
static const ButtonDef BUTTONS[] = {
    {32, Action::PatchDown, 0},       // S1
    {33, Action::PatchUp, 0},         // S2
    {25, Action::TapTempo, 0},        // S3
    {26, Action::Toggle, CC_TUNER},   // S4
    {27, Action::Toggle, CC_DST},     // S5
    {14, Action::Toggle, CC_MOD},     // S6
    {13, Action::Toggle, CC_DLY},     // S7
    {4, Action::Toggle, CC_RVB},      // S8
};
