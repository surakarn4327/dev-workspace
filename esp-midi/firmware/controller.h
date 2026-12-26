#pragma once

#include <Arduino.h>

// Controller actions shared by the web page now and by footswitches later.
namespace controller {

// Each action returns true when the MIDI message was written to the GP-50.
bool patchStep(int delta);       // GP-50 Patch -/+ (CC24/CC25)
bool selectPatch(int patch);     // CC0 = patch number 0..99
bool tapTempo();
bool toggle(int cc);             // flips the on/off state this controller last sent for cc
bool sendCC(int cc, int value);

int patch();                     // estimate only: GP-50 does not report its patch, and footswitch changes on the unit are not seen
int channel();                   // 1..16
void setChannel(int ch);

}  // namespace controller
