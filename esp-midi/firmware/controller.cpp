#include "controller.h"

#include "config.h"
#include "gp50_link.h"

namespace controller {
namespace {
int curPatch = 0;
int midiCh = DEFAULT_MIDI_CHANNEL;
bool ccOn[128] = {};  // last on/off this controller sent per CC; the unit does not report it
}  // namespace

bool sendCC(int cc, int value) {
  uint8_t msg[] = {(uint8_t)(0xB0 | (midiCh - 1)), (uint8_t)(cc & 0x7F), (uint8_t)(value & 0x7F)};
  return gp50::send(msg, sizeof msg);
}

bool selectPatch(int p) {
  curPatch = constrain(p, 0, PATCH_COUNT - 1);
  return sendCC(CC_PATCH_SELECT, curPatch);
}

// Uses the GP-50's own Patch -/+ so it steps from whatever patch the unit is on.
bool patchStep(int delta) {
  curPatch = (curPatch + (delta < 0 ? -1 : 1) + PATCH_COUNT) % PATCH_COUNT;
  return sendCC(delta < 0 ? CC_PATCH_DOWN : CC_PATCH_UP, 127);
}

bool tapTempo() { return sendCC(CC_TAP_TEMPO, 127); }

bool toggle(int cc) {
  if (cc < 0 || cc > 127) return false;  // CC_NONE
  ccOn[cc] = !ccOn[cc];
  return sendCC(cc, ccOn[cc] ? 127 : 0);
}

int patch() { return curPatch; }
int channel() { return midiCh; }
void setChannel(int ch) { midiCh = constrain(ch, 1, 16); }

}  // namespace controller
