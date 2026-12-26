#include "gp50_link.h"

#include <NimBLEDevice.h>
#include <mutex>

#include "config.h"
#include "log.h"

namespace gp50 {
namespace {

const NimBLEUUID kMidiService("03b80e5a-ede8-4b33-a751-6ce34ec4c700");
const NimBLEUUID kMidiChar("7772e5db-3868-4112-a1a9-f2669d106bf3");
const uint32_t kScanMs = 5000;
const uint32_t kScanPauseMs = 3000;  // radio time left to Wi-Fi between scans

std::mutex mtx;
volatile State st = State::Idle;
const NimBLEAdvertisedDevice* found = nullptr;  // set by scan callback, consumed in loop()
NimBLEClient* client = nullptr;
NimBLERemoteCharacteristic* midiChar = nullptr;
String devName;
String services;
String scanned;
bool scanDone = false;
uint32_t scanEndedAt = 0;
bool pairing = true;  // debug switch: 'p' over serial

// Decodes incoming BLE MIDI packets and logs the MIDI messages inside them.
void onNotify(NimBLERemoteCharacteristic*, uint8_t* data, size_t len, bool) {
  String s;
  for (size_t i = 0; i < len; i++) {
    if (i < 2 && (data[i] & 0x80)) continue;  // header + first timestamp
    char b[4];
    snprintf(b, sizeof b, "%02X ", data[i]);
    s += b;
  }
  logLinef("<- GP-50: %s", s.c_str());
}

class ScanCB : public NimBLEScanCallbacks {
  void onResult(const NimBLEAdvertisedDevice* d) override {
    std::string name = d->getName();
    {
      std::lock_guard<std::mutex> lk(mtx);
      if (scanned.length() < 600) {
        scanned += (name.empty() ? String("(no name)") : String(name.c_str())) + " [" +
                   d->getAddress().toString().c_str() + "] " + d->getRSSI() + "dBm; ";
      }
    }
    // Serial-only scan dump, used to find out how the GP-50 advertises itself.
    // Built first and written once so the line cannot interleave with a bridge reply.
    String seen = String("  seen: ") + (name.empty() ? "(no name)" : name.c_str()) + " [" +
                  d->getAddress().toString().c_str() + "] " + d->getRSSI() + "dBm";
    for (int i = 0; i < d->getServiceUUIDCount(); i++) {
      seen += String(" svc=") + d->getServiceUUID(i).toString().c_str();
    }
    if (d->haveManufacturerData()) {
      seen += " mfr=";
      char b[3];
      for (uint8_t c : d->getManufacturerData()) {
        snprintf(b, sizeof b, "%02X", c);
        seen += b;
      }
    }
    Serial.print(seen + "\n");
    // Match by name only: both the GP-5 and GP-50 advertise the MIDI service.
    size_t at = name.find(TARGET_NAME);
    size_t after = at + strlen(TARGET_NAME);
    bool byName = at != std::string::npos && (after >= name.size() || !isdigit((uint8_t)name[after]));
    if (byName) {
      logLinef("found %s", name.c_str());
      found = d;
      NimBLEDevice::getScan()->stop();
    }
  }
  void onScanEnd(const NimBLEScanResults&, int) override {
    scanEndedAt = millis();
    scanDone = true;
  }
} scanCB;

class ClientCB : public NimBLEClientCallbacks {
  void onDisconnect(NimBLEClient*, int reason) override {
    logLinef("disconnected (reason %d)", reason);
    midiChar = nullptr;
    st = State::Idle;
  }
  void onAuthenticationComplete(NimBLEConnInfo& info) override {
    logLinef("auth done: encrypted=%d bonded=%d keysize=%u", info.isEncrypted(), info.isBonded(),
             info.getSecKeySize());
  }
} clientCB;

void startScan() {
  {
    std::lock_guard<std::mutex> lk(mtx);
    scanned = "";
  }
  found = nullptr;
  scanDone = false;
  st = State::Scanning;
  logLine("scanning for " TARGET_NAME "...");
  NimBLEDevice::getScan()->start(kScanMs, false, true);
}

void connectFound() {
  st = State::Connecting;
  devName = found->getName().c_str();
  if (devName.isEmpty()) devName = found->getAddress().toString().c_str();
  logLinef("connecting to %s", devName.c_str());

  if (!client) {
    client = NimBLEDevice::createClient();
    client->setClientCallbacks(&clientCB, false);
  }
  if (!client->connect(found)) {
    logLine("connect failed");
    st = State::Idle;
    return;
  }

  String svc;
  for (auto* s : client->getServices(true)) svc += String(s->getUUID().toString().c_str()) + ", ";
  {
    std::lock_guard<std::mutex> lk(mtx);
    services = svc;
  }
  logLinef("services: %s", svc.c_str());

  // Kept local until the link is ready: onDisconnect() may run on the BLE task at any point
  // during the waits below and clears midiChar/st behind our back.
  NimBLERemoteService* ms = client->getService(kMidiService);
  NimBLERemoteCharacteristic* ch = ms ? ms->getCharacteristic(kMidiChar) : nullptr;
  if (!ch) {
    logLine("no BLE MIDI service on this device");
    st = State::NoMidiService;
    return;
  }
  logLinef("MIDI char: write=%d writeNoRsp=%d notify=%d", ch->canWrite(), ch->canWriteNoResponse(),
           ch->canNotify());
  // Valeton units ignore MIDI written over an unencrypted link (writes "succeed" but do nothing),
  // so ask for legacy Just Works pairing like the Bluedroid-based Chocotone controller does.
  // Async + bounded wait: the blocking call never returned on the GP-50 (see bugs.md).
  NimBLEAddress peer = client->getPeerAddress();
  bool hadBond = NimBLEDevice::isBonded(peer);
  logLinef("bond stored for this unit: %d", hadBond);
  if (pairing) client->secureConnection(true);
  uint32_t t0 = millis();
  while (pairing && !client->getConnInfo().isEncrypted() && client->isConnected() && millis() - t0 < 8000) delay(50);
  if (!client->isConnected()) {
    logLinef("link lost while pairing after %lu ms", (unsigned long)(millis() - t0));
    if (pairing && hadBond) {
      // The GP-50 drops the link (reason 520) when we encrypt with a key it no longer has.
      // Forget ours so the next attempt does a fresh Just Works pairing (see bugs.md).
      logLinef("stale bond - deleted: %d", NimBLEDevice::deleteBond(peer));
    }
    st = State::Idle;
    return;
  }
  if (pairing && !client->getConnInfo().isEncrypted()) {
    // A stale bond (the unit forgot us, e.g. after a firmware update) makes encryption fail
    // every time; drop it so the next attempt pairs from scratch.
    logLine("pairing failed - clearing stored bond and retrying");
    NimBLEDevice::deleteBond(peer);
    client->disconnect();
    st = State::Idle;
    return;
  }
  logLine(pairing ? "link encrypted" : "pairing skipped (debug)");
  if (ch->canNotify() && !ch->subscribe(true, onNotify)) {
    logLinef("subscribe failed (err %d)", client->getLastError());
  }
  if (!client->isConnected()) {
    st = State::Idle;
    return;
  }
  midiChar = ch;
  st = State::Connected;
  logLine("BLE MIDI ready");
}

}  // namespace

void begin() {
  NimBLEDevice::init("esp-midi");
  NimBLEDevice::setSecurityAuth(true, false, false);  // bonding, no MITM, legacy pairing
  NimBLEDevice::setSecurityIOCap(BLE_HS_IO_NO_INPUT_OUTPUT);
  logLinef("stored bonds: %d", NimBLEDevice::getNumBonds());
  NimBLEScan* scan = NimBLEDevice::getScan();
  scan->setScanCallbacks(&scanCB, false);
  scan->setActiveScan(true);
  // Wi-Fi and BLE share one radio: a near-100% scan window starves the access point
  // so phones cannot join it while the target is not found.
  scan->setInterval(100);
  scan->setWindow(30);
  startScan();
}

void loop() {
  if (st == State::Scanning) {
    if (found) {
      connectFound();
    } else if (scanDone && millis() - scanEndedAt >= kScanPauseMs) {
      startScan();  // keep looking until the target shows up
    }
  } else if (st == State::Idle) {
    startScan();
  }
}

void togglePairing() {
  pairing = !pairing;
  logLinef("pairing %s", pairing ? "ON" : "OFF");
}

void clearBonds() {
  // The bond store cannot be cleared while the scanner or a connection is active.
  NimBLEDevice::getScan()->stop();
  if (client && client->isConnected()) client->disconnect();
  delay(300);
  bool ok = NimBLEDevice::deleteAllBonds();
  logLinef("cleared bonds: %s, now %d", ok ? "ok" : "failed", NimBLEDevice::getNumBonds());
}

void rescan() {
  NimBLEDevice::getScan()->stop();
  if (client && client->isConnected()) client->disconnect();
  midiChar = nullptr;
  startScan();
}

State state() { return st; }

const char* stateName() {
  switch (st) {
    case State::Idle: return "idle";
    case State::Scanning: return "scanning";
    case State::Connecting: return "connecting";
    case State::Connected: return "connected";
    case State::NoMidiService: return "no_midi_service";
  }
  return "?";
}

String deviceName() { return devName; }

String serviceList() {
  std::lock_guard<std::mutex> lk(mtx);
  return services;
}

String scanList() {
  std::lock_guard<std::mutex> lk(mtx);
  return scanned;
}

bool send(const uint8_t* msg, size_t len) {
  if (st != State::Connected || !midiChar || len > 16) return false;
  // Header + timestamp fixed at 0x80 0x80, as Chocotone sends to the GP-5.
  uint8_t pkt[18];
  pkt[0] = 0x80;
  pkt[1] = 0x80;
  memcpy(pkt + 2, msg, len);
  // Prefer acknowledged writes so a rejected write shows up in the log.
  bool ok = midiChar->writeValue(pkt, len + 2, midiChar->canWrite());
  String hex;
  for (size_t i = 0; i < len; i++) {
    char b[4];
    snprintf(b, sizeof b, "%02X ", msg[i]);
    hex += b;
  }
  if (ok) {
    logLinef("-> %s", hex.c_str());
  } else {
    logLinef("-> %s(write failed, err %d)", hex.c_str(), client->getLastError());
  }
  return ok;
}

}  // namespace gp50
