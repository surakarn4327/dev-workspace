#include "web_ui.h"

#include <WebServer.h>
#include <WiFi.h>

#include "api.h"
#include "config.h"
#include "index_html.h"
#include "log.h"

namespace web {
namespace {

WebServer server(80);

// /api/<name>?k=v -> api::call(); GET for status, POST for actions, as the page sends them.
void handleApi() {
  String name = server.uri().substring(5);
  api::Result r = api::call(name, [](const char* k) { return server.arg(k); }, true);
  server.send(r.code, "application/json", r.json);
}

}  // namespace

void begin() {
  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_SSID, AP_PASSWORD);
  logLinef("Wi-Fi AP \"%s\" at http://%s", AP_SSID, WiFi.softAPIP().toString().c_str());

  server.on("/", HTTP_GET, [] { server.send_P(200, "text/html; charset=utf-8", INDEX_HTML); });
  server.onNotFound([] {
    if (server.uri().startsWith("/api/")) return handleApi();
    server.send(404, "text/plain", "not found");
  });
  server.begin();
}

void loop() { server.handleClient(); }

}  // namespace web
