#include "serial_cmd.h"

#include <Arduino.h>
#include <WiFi.h>

#include "api.h"
#include "buttons.h"
#include "gp50_link.h"
#include "log.h"

namespace serial_cmd {
namespace {

String line;

// Value of "k=v" in a space-separated argument list, or "" when absent.
String argOf(const String& args, const char* k) {
  String key = String(" ") + k + "=";
  int at = (" " + args).indexOf(key);
  if (at < 0) return "";
  int start = at + key.length() - 1;  // -1: the leading space we prepended
  int end = args.indexOf(' ', start);
  return args.substring(start, end < 0 ? args.length() : end);
}

void runApi(const String& cmd) {
  int sp = cmd.indexOf(' ');
  String name = sp < 0 ? cmd : cmd.substring(0, sp);
  String args = sp < 0 ? "" : cmd.substring(sp + 1);
  api::Result r = api::call(name, [&](const char* k) { return argOf(args, k); }, false);
  // One write call so a log line from the BLE task cannot land in the middle of the reply.
  Serial.print(String("@") + r.json + "\n");
}

void runDebug(char c) {
  switch (c) {
    case 'b': buttons::setEnabled(!buttons::isEnabled()); break;
    case 'c': gp50::clearBonds(); gp50::rescan(); break;
    case 'w': WiFi.softAPdisconnect(true); WiFi.mode(WIFI_OFF); logLine("Wi-Fi OFF"); break;
    case 'r': gp50::rescan(); break;
    case 'p': gp50::togglePairing(); gp50::rescan(); break;
    case 't': buttons::selfTest(); break;
    case 'g': buttons::scanGrounded(); break;
    case 'v': buttons::simulatePress(0); break;
  }
}

}  // namespace

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') {
      if (line.length() < 128) line += c;
      continue;
    }
    if (line.startsWith("!")) {
      runApi(line.substring(1));
    } else if (line.length() == 1) {
      runDebug(line[0]);
    }
    line = "";
  }
}

}  // namespace serial_cmd
