#pragma once

#include <JuceHeader.h>

#include <functional>
#include <vector>

#include "Session.h"
#include "Theme.h"

// One pedal on the board: enclosure, knobs, display, LED and footswitch. Also used for the
// two end caps (input and master level), which have no footswitch.
class PedalView : public juce::Component {
public:
  // `kind` is a Block value. kEq is drawn as the wide MASTER panel (input, tone, master level, cuts).
  PedalView(Session& session, int kind);

  int kind() const { return kind_; }
  void setSelected(bool s);
  void refresh() { repaint(); }
  void setOrder(int step) { order_ = step; }          // position in the signal path (1..9)
  void setShowOrder(bool on) { showOrder_ = on; repaint(); }

  // Where the cable plug sits (local coordinates of the left/right edge, at jack height).
  float jackY() const { return 62.0f; }

  std::function<void(int)> onSelect;
  std::function<void(int)> onOpenLibrary;  // the display (or "Choose sound...") was clicked

  void paint(juce::Graphics&) override;
  void mouseMove(const juce::MouseEvent&) override;
  void resized() override;
  void mouseDown(const juce::MouseEvent&) override;
  void mouseDrag(const juce::MouseEvent&) override;
  void mouseUp(const juce::MouseEvent&) override;
  void mouseDoubleClick(const juce::MouseEvent&) override;
  void mouseWheelMove(const juce::MouseEvent&, const juce::MouseWheelDetails&) override;

private:
  struct Knob {
    juce::String label;
    float lo, hi, def;
    std::function<float()> get;
    std::function<void(float)> set;
    std::function<juce::String(float)> format;
    juce::Point<float> centre;
    float radius = 20.0f;
    bool vertical = false;  // EQ slider instead of a rotary knob
    bool logScale = false;  // frequency knobs turn evenly per octave
    juce::Rectangle<float> track;
  };

  bool isSlot() const { return isNamBlock(kind_) || kind_ == kCab; }  // positions that hold a NAM model or an IR
  void rebuildSlotKnobs();                                              // knobs follow the sound's knob set
  void layoutSlotKnobs();
  static float normOf(const Knob& k, float value);
  static float valueOf(const Knob& k, float norm01);
  int builtSet_ = -1;

  bool isOn() const;
  void setOn(bool on);
  int knobAt(juce::Point<float> p) const;
  void paintDisplay(juce::Graphics&, juce::Rectangle<float>);
  void applyKnobValue(Knob& k, float v);
  void showMenu();

  Session& session_;
  int kind_;
  bool selected_ = false;
  int order_ = 0;
  bool showOrder_ = false;
  std::vector<Knob> knobs_;
  juce::Rectangle<float> display_;
  juce::Point<float> fsCentre_, ledCentre_;
  float fsRadius_ = 28.0f;
  juce::Point<float> nameAt_;
  int dragging_ = -1;
  float dragStartValue_ = 0.0f;
  std::unique_ptr<juce::FileChooser> chooser_;
};
