#pragma once

#include <JuceHeader.h>

#include <array>
#include <atomic>
#include <memory>
#include <vector>

#include "PedalboardComponent.h"
#include "PresetRail.h"
#include "SelectToneComponent.h"
#include "Session.h"
#include "engine/Chain.h"

// Audio callback: first active input channel (mono) -> chain -> every active output channel.
class AudioEngine : public juce::AudioIODeviceCallback {
public:
  explicit AudioEngine(t3k::Chain& chain) : chain_(chain) {}

  void audioDeviceAboutToStart(juce::AudioIODevice* device) override;
  void audioDeviceStopped() override {}
  void audioDeviceIOCallbackWithContext(const float* const* in, int numIn, float* const* out, int numOut,
                                        int numSamples, const juce::AudioIODeviceCallbackContext& ctx) override;

  std::function<void()> onPrepared;  // message thread
  std::atomic<float> inPeak{0.0f}, outPeak{0.0f};

private:
  t3k::Chain& chain_;
  std::vector<float> tmp_;
};

class MainComponent : public juce::Component, private juce::Timer, private juce::ChangeListener {
public:
  explicit MainComponent(const juce::StringArray& args);
  ~MainComponent() override;

  void resized() override;
  void paint(juce::Graphics& g) override;
  void mouseDown(const juce::MouseEvent& e) override;  // right-click a scene button to rename it

private:
  void timerCallback() override;
  void changeListenerCallback(juce::ChangeBroadcaster*) override;

  void startAudio();
  void saveDeviceState();
  void syncFromSession();
  void showPresetMenu();
  void askText(const juce::String& title, const juce::String& initial, std::function<void(const juce::String&)> onOk);
  void showAudioSettings();

  bool demo_ = false;
  juce::LookAndFeel_V4 laf_{juce::LookAndFeel_V4::getMidnightColourScheme()};
  t3k::Chain chain_;
  Session session_{chain_};
  AudioEngine engine_{chain_};
  juce::AudioDeviceManager deviceManager_;
  juce::File stateFile_;

  PedalboardComponent board_{session_};
  std::unique_ptr<SelectToneComponent> library_;  // full-screen "Select tone" page over the board

  void openLibrary(int block);
  void closeLibrary();

  std::unique_ptr<PresetRail> rail_;  // preset list over the left of the board
  void toggleRail();
  void guardedSwitch(std::function<void()> proceed);  // asks about unsaved changes first
  void confirmDelete();

  juce::TextButton prevButton_{"<"}, nextButton_{">"}, presetButton_, saveButton_{"Save"}, soundsButton_{"Sounds"}, audioButton_{"Audio"};
  std::array<std::unique_ptr<juce::TextButton>, 4> sceneButtons_;
  juce::Label statsLabel_;
  juce::Rectangle<int> meterIn_, meterOut_;
  juce::String statusText_;
};
