#pragma once

#include <JuceHeader.h>

#include <functional>
#include <memory>
#include <vector>

#include "PedalView.h"
#include "Session.h"

// The board: two rows of pedals (signal flows left to right, then continues on the second row)
// on a wood panel. There are no patch cables; how the signal order is shown is a FlowStyle.
class PedalboardComponent : public juce::Component {
public:
  // How the order of the signal path is hinted (none of these draw cables).
  enum class FlowStyle {
    none,      // pure layout: the order is just left to right, row by row
    numbers,   // small silkscreen step numbers 1..9 on each pedal
    hairline,  // one thin line with small arrows linking the pedals
    glow,      // the same line in accent colour, brightness follows the live output level
    rail       // pedals sit on a brushed-aluminium rail, tighter spacing
  };
  static FlowStyle flowStyleFromName(const juce::String& name);

  explicit PedalboardComponent(Session& session);

  void setFlowStyle(FlowStyle s);
  void setSignalLevel(float level01);  // 0..1, drives the glow
  void refresh();
  void setSelected(int block);
  int selected() const { return selected_; }
  std::function<void(int)> onSelect;
  std::function<void(int)> onOpenLibrary;  // a pedal display was clicked

  void paint(juce::Graphics&) override;
  void resized() override;

private:
  static constexpr size_t kRow1Count = 5;  // gate, pedal 1, pedal 2, amp, cab
  juce::Path flowPath() const;             // one path through all units, in signal order
  void drawArrows(juce::Graphics&, juce::Colour) const;

  Session& session_;
  std::vector<std::unique_ptr<PedalView>> views_;  // gate, p1, p2, amp, cab, p3, p4, p5, master panel
  int selected_ = kAmp;
  FlowStyle flow_ = FlowStyle::none;
  float level_ = 0.0f;
};
