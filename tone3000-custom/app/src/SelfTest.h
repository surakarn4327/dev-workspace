#pragma once

#include <JuceHeader.h>

#include <functional>

// Headless check of the session logic (presets, scenes, model loading) and of the audio path.
// Runs on the message thread because loading is asynchronous. Writes a report to `logFile`.
//   tone3000-custom.exe --selftest <log.txt> <model.nam> <cab.wav>
void runSelfTest(const juce::File& logFile, const juce::File& model, const juce::File& cab, std::function<void(bool)> done);

// Knob audit: turns every knob on the board through the Session (the same path the UI uses), runs a
// test tone through the chain and reports whether the knob really changes the sound as labelled.
//   tone3000-custom.exe --knobaudit <log.txt> <model.nam> <cab.wav>
void runKnobAudit(const juce::File& logFile, const juce::File& model, const juce::File& cab, std::function<void(bool)> done);

// End-to-end check against the real TONE3000 API with the tokens the app stored when you pressed
// Connect: search, model lists, downloads (a few small files into the model cache), loading into
// the chain (amp, IR cab, pedal), presets that reload from the cache, and audio.
//   tone3000-custom.exe --apitest <log.txt>
void runApiTest(const juce::File& logFile, std::function<void(bool)> done);

// Diagnostic only: how does the search endpoint treat the `format` and `architecture` parameters
// (can NAM and IR be asked for together?). Writes what each query returned; never fails.
//   tone3000-custom.exe --formatprobe <log.txt>
void runFormatProbe(const juce::File& logFile, std::function<void(bool)> done);
