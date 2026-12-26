#include "T3KConfig.h"

namespace t3k::config
{
    juce::File appDataDirectory()
    {
        return juce::File::getSpecialLocation (juce::File::userApplicationDataDirectory).getChildFile ("tone3000-custom");
    }

    juce::File settingsFile() { return appDataDirectory().getChildFile ("settings.json"); }

    juce::var readSettings()
    {
        auto f = settingsFile();
        if (f.existsAsFile())
        {
            auto v = juce::JSON::parse (f);
            if (v.getDynamicObject() != nullptr)
                return v;
        }
        return juce::var (new juce::DynamicObject());
    }

    bool writeSetting (const juce::String& name, const juce::var& value)
    {
        auto settings = readSettings();
        settings.getDynamicObject()->setProperty (name, value);
        appDataDirectory().createDirectory();
        return settingsFile().replaceWithText (juce::JSON::toString (settings));
    }

    juce::String publishableKey()
    {
        auto fromEnv = juce::SystemStats::getEnvironmentVariable ("T3K_PUBLISHABLE_KEY", {}).trim();
        if (fromEnv.startsWith ("t3k_pub_"))
            return fromEnv;

        auto key = readSettings().getProperty ("publishableKey", {}).toString().trim();
        return key.startsWith ("t3k_pub_") ? key : juce::String();
    }

    bool savePublishableKey (const juce::String& key)
    {
        if (! key.trim().startsWith ("t3k_pub_"))
            return false;
        return writeSetting ("publishableKey", key.trim());
    }
}
