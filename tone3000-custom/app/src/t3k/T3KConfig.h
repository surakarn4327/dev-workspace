// Runtime configuration for the vendored TONE3000 client (replaces the CMake-generated header of
// the official example, so no key is baked into the binary).
#pragma once

#include <JuceHeader.h>

namespace t3k::config
{
    inline constexpr const char* apiOrigin = "https://www.tone3000.com";

    /// The app requests NAM A2 models: the architecture TONE3000 serves by default and that the
    /// NeuralAmpModelerCore build here runs on its fast path.
    inline constexpr int demoArchitecture = 2;

    /// %APPDATA%/tone3000-custom
    juce::File appDataDirectory();

    /// settings.json inside appDataDirectory(): {"publishableKey": "t3k_pub_...", "lastPreset": "..."}
    juce::File settingsFile();
    juce::var readSettings();                       // always an object
    bool writeSetting (const juce::String& name, const juce::var& value);  // merges into the file

    /// Publishable key (safe to ship, never the secret key): env T3K_PUBLISHABLE_KEY first, then
    /// settings.json. Empty when neither is set.
    juce::String publishableKey();

    /// Saves the key to settings.json. Only accepts keys that start with "t3k_pub_".
    bool savePublishableKey (const juce::String& key);
}
