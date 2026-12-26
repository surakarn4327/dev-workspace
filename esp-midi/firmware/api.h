#pragma once

#include <Arduino.h>

#include <functional>

// The control API, shared by the Wi-Fi web server (/api/<name>?k=v) and the USB serial
// bridge (!<name> k=v). Both transports only parse arguments and forward here.
namespace api {

struct Result {
  int code;     // HTTP-style status: 200 ok, 400 bad request, 404 unknown, 409 not sent
  String json;
};

// Returns the value of argument k, or an empty string when it was not given.
using ArgFn = std::function<String(const char* k)>;

Result call(const String& name, const ArgFn& arg, bool withLog);

String jsonStr(const String& s);

}  // namespace api
