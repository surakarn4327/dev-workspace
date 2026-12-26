#pragma once

#include <JuceHeader.h>

#include <array>
#include <functional>
#include <memory>

#include "engine/Chain.h"
#include "t3k/Async.h"
#include "t3k/Types.h"

// Blocks in signal order (R15). Slots 0..5 of the chain map to the NAM blocks.
enum Block {
  kGate = 0, kPedal1, kPedal2, kAmp, kCab, kPedal3, kPedal4, kPedal5, kEq, kBlockCount
};

inline int slotOfBlock(int b)
{
  switch (b) {
    case kPedal1: return 0;
    case kPedal2: return 1;
    case kAmp: return 2;
    case kPedal3: return 3;
    case kPedal4: return 4;
    case kPedal5: return 5;
    default: return -1;
  }
}
inline bool isNamBlock(int b) { return slotOfBlock(b) >= 0; }
// Index into the per-position parameter arrays: pedal 1, pedal 2, amp, pedal 3, 4, 5 = 0..5, cab = 6.
inline int posOfBlock(int b) { return b == kCab ? 6 : slotOfBlock(b); }
const char* blockTitle(int b);

// Which knobs a pedal face shows. It follows the kind of sound in the position (and can be changed
// from the pedal's right-click menu):
//   Empty  : VOL
//   Dirt   : DRIVE  TONE  VOL     (NAM amps and drive pedals)
//   Effect : MIX  VOL             (NAM delay, reverb, modulation)
//   Cab    : LOW CUT  HIGH CUT  VOL   (IR cabinets)
//   Room   : MIX  VOL             (IR reverbs and rooms)
//   NamCut : LOW CUT  HIGH CUT  VOL   (a NAM rig in the cab position)
enum KnobSet { kKnobsEmpty = 0, kKnobsDirt, kKnobsEffect, kKnobsCab, kKnobsRoom, kKnobsNamCut };

// Which TONE3000 tone/model sits in a block (title/creator/license are kept for attribution).
struct ToneRef {
  int toneId = 0, modelId = 0;
  juce::String title, creator, license, format, gear, modelName;
  juce::String fileName;  // cached file name, or an absolute path when isLocalFile
  bool isLocalFile = false;
  int knobs = kKnobsEmpty;  // KnobSet

  bool empty() const { return fileName.isEmpty(); }
  // Picks the knob set from the sound's kind, gear type, title and tags (delay / reverb / modulation words).
  static int classify(const juce::String& format, const juce::String& gear, const juce::String& title, const juce::StringArray& tags, bool atCab);
  juce::var toVar() const;
  static ToneRef fromVar(const juce::var& v);
};

// Everything a scene stores: on/off states and levels. Models belong to the preset, not the scene.
struct Params {
  Params()
  {
    mix.fill(100.0f);
    lowCut.fill(20.0f);
    highCut.fill(20000.0f);
  }
  bool gateOn = true;
  float gateThr = -60.0f;
  std::array<bool, 6> slotOn{true, true, true, true, true, true};
  bool cabOn = true, eqOn = true;
  // one value per position (see posOfBlock): drive dB, vol dB, tone -1..+1, mix %, low cut Hz, high cut Hz
  std::array<float, 7> drive{}, vol{}, tone{}, mix{}, lowCut{}, highCut{};
  std::array<float, 4> eq{};
  float inputDb = 0.0f, masterDb = 0.0f;
  float masterLow = 20.0f, masterHigh = 20000.0f;  // master LOW CUT / HIGH CUT in Hz (20 / 20000 = off)
  // eq[0] = BASS, eq[1] = MIDDLE, eq[3] = TREBLE (dB); eq[2] is kept only so old presets still load

  juce::var toVar() const;
  static Params fromVar(const juce::var& v);
};

struct PresetData {
  juce::String name = "Init";
  std::array<ToneRef, 6> slots;  // chain slot order: pedal1, pedal2, amp, pedal3, pedal4, pedal5
  ToneRef cab;
  std::array<Params, 4> scenes;
  std::array<bool, 4> sceneTouched{true, false, false, false};
  std::array<juce::String, 4> sceneNames{"Scene 1", "Scene 2", "Scene 3", "Scene 4"};
  int activeScene = 0;

  juce::var toVar() const;
  static PresetData fromVar(const juce::var& v);
};

// One line of the preset list: its name and which of the 9 blocks are active (on and holding a sound,
// for the scene the preset was saved on): gate, pedal 1, pedal 2, amp, cab, pedal 3, 4, 5, EQ.
struct PresetInfo {
  juce::String name;
  std::array<bool, 9> on{};
};

// Owns the preset being edited and pushes it into the audio chain. Message thread only.
class Session : public juce::ChangeBroadcaster {
public:
  explicit Session(t3k::Chain& chain);
  ~Session() override;

  // --- parameters (the active scene) ---
  Params& params() { return preset_.scenes[static_cast<size_t>(preset_.activeScene)]; }
  void paramsChanged();  // call after editing params(): updates the chain, marks dirty
  void selectScene(int i);
  int activeScene() const { return preset_.activeScene; }
  const juce::String& sceneName(int i) const { return preset_.sceneNames[static_cast<size_t>(i)]; }
  void renameScene(int i, const juce::String& name);

  // --- models ---
  const ToneRef& ref(int block) const;
  int knobSet(int block) const { return ref(block).empty() ? kKnobsEmpty : ref(block).knobs; }
  void setKnobSet(int block, int set);  // user override of the automatic choice
  bool isLoading(int block) const { return loading_[static_cast<size_t>(block)]; }
  bool rateMismatch(int block) const;
  void assignModel(int block, const t3k::Tone& tone, const t3k::Model& model);  // downloads, then loads
  void assignFile(int block, const juce::File& file);                            // local file
  void clearBlock(int block);

  // --- presets ---
  const juce::String& presetName() const { return preset_.name; }
  bool dirty() const { return dirty_; }
  juce::StringArray presetNames() const;
  juce::Array<PresetInfo> presetInfos() const;  // reads every preset file (for the preset list)
  bool duplicateCurrent();                       // saves the current state as "<name> copy" and switches to it
  bool loadPreset(const juce::String& name);
  bool savePreset();
  bool savePresetAs(const juce::String& name);
  bool deleteCurrentPreset();
  void newPreset();
  void stepPreset(int delta);
  void restoreLast();
  void reloadModelsAfterDeviceChange();

  // --- status line ---
  const juce::String& status() const { return status_; }
  void setStatus(const juce::String& s);

  // demo mode for screenshots: fake model references, no audio files, no network
  void fillDemo();

  static juce::File presetsDirectory();

private:
  void pushToChain();
  void applyPosition(int block, const Params& p);
  // every position takes a NAM model or an IR: the two engine parts behind a block
  t3k::NamSlot& namOf(int block);
  t3k::CabIr& irOf(int block);
  void clearAllChain();
  void loadRefIntoChain(int block, const ToneRef& r);  // cached/local file or download
  void loadFileIntoChain(int block, const juce::File& file, const ToneRef& r, bool updateRef);
  static juce::File fileFor(const ToneRef& r);

  t3k::Chain& chain_;
  PresetData preset_;
  bool dirty_ = false;
  juce::String status_;
  std::array<bool, kBlockCount> loading_{};
  t3k::AsyncScope scope_;
  juce::ThreadPool pool_{1};
};
