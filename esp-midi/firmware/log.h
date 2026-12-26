#pragma once

#include <Arduino.h>

// Small ring log shown on the web page and mirrored to Serial.
void logLine(const char* msg);
void logLinef(const char* fmt, ...);
String logJson();  // JSON array of the most recent lines, oldest first
