#include "log.h"

#include <mutex>
#include <stdarg.h>

namespace {
const int kLines = 30;
String lines[kLines];
int head = 0;
int count = 0;
std::mutex mtx;

String jsonEscape(const String& s) {
  String out;
  for (char c : s) {
    if (c == '"' || c == '\\') out += '\\';
    if ((uint8_t)c < 0x20) continue;
    out += c;
  }
  return out;
}
}  // namespace

void logLine(const char* msg) {
  Serial.print(String(msg) + "\n");  // one write: keeps lines whole for bridge.py
  char stamp[12];
  snprintf(stamp, sizeof stamp, "%7.1f ", millis() / 1000.0);
  std::lock_guard<std::mutex> lk(mtx);
  lines[head] = String(stamp) + msg;
  head = (head + 1) % kLines;
  if (count < kLines) count++;
}

void logLinef(const char* fmt, ...) {
  char buf[256];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(buf, sizeof buf, fmt, ap);
  va_end(ap);
  logLine(buf);
}

String logJson() {
  std::lock_guard<std::mutex> lk(mtx);
  String out = "[";
  for (int i = 0; i < count; i++) {
    int idx = (head - count + i + kLines) % kLines;
    if (i) out += ',';
    out += '"' + jsonEscape(lines[idx]) + '"';
  }
  return out + "]";
}
