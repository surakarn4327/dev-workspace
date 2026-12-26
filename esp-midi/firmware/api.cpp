#include "api.h"

#include "buttons.h"
#include "controller.h"
#include "gp50_link.h"
#include "log.h"

namespace api {
namespace {

Result ok() { return {200, "{\"ok\":true}"}; }

Result fail(int code, const char* why) {
  return {code, String("{\"ok\":false,\"error\":") + jsonStr(why) + "}"};
}

// ok/fail depending on whether the MIDI write reached the GP-50.
Result sent(bool s) { return s ? ok() : fail(409, "not connected"); }

Result status(bool withLog) {
  String j = "{\"state\":";
  j += jsonStr(gp50::stateName());
  j += ",\"device\":" + jsonStr(gp50::deviceName());
  j += ",\"patch\":" + String(controller::patch());
  j += ",\"channel\":" + String(controller::channel());
  j += ",\"scan\":" + jsonStr(gp50::scanList());
  j += ",\"services\":" + jsonStr(gp50::serviceList());
  j += ",\"pins\":" + jsonStr(buttons::pinLevels()) + ",\"buttons\":" + (buttons::isEnabled() ? "true" : "false");
  j += ",\"uptime\":" + String(millis() / 1000) + ",\"polls\":" + String(buttons::pollCount());
  if (withLog) j += ",\"log\":" + logJson();
  return {200, j + "}"};
}

}  // namespace

String jsonStr(const String& s) {
  String out = "\"";
  for (char c : s) {
    if (c == '"' || c == '\\') out += '\\';
    if ((uint8_t)c < 0x20) continue;
    out += c;
  }
  return out + "\"";
}

Result call(const String& name, const ArgFn& arg, bool withLog) {
  if (name == "status") return status(withLog);
  if (name == "patch") return sent(controller::patchStep(arg("d").toInt()));
  if (name == "select") {
    String n = arg("n");
    if (n.isEmpty()) return fail(400, "missing n");
    return sent(controller::selectPatch(n.toInt()));
  }
  if (name == "cc") {
    String c = arg("c"), v = arg("v");
    if (c.isEmpty() || v.isEmpty()) return fail(400, "missing c/v");
    return sent(controller::sendCC(c.toInt(), v.toInt()));
  }
  if (name == "tap") return sent(controller::tapTempo());
  if (name == "channel") {
    controller::setChannel(arg("ch").toInt());
    logLinef("MIDI channel = %d", controller::channel());
    return ok();
  }
  if (name == "rescan") {
    gp50::rescan();
    return ok();
  }
  return fail(404, "unknown command");
}

}  // namespace api
