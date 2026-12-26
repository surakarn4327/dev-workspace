#pragma once

// Line-based commands on the USB serial port (115200, '\n' terminated):
//   !<name> k=v ...   control API for bridge/bridge.py; replied with one line "@<json>"
//   b / c / w / r / p debug: buttons on/off, clear BLE bonds, Wi-Fi off, rescan, pairing on/off
// Every other line on the port is a log line (see log.cpp).
namespace serial_cmd {

void loop();

}  // namespace serial_cmd
