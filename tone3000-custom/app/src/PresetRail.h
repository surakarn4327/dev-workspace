#pragma once

#include <JuceHeader.h>

#include <functional>
#include <vector>

#include "Session.h"
#include "Theme.h"

// Preset list that slides over the left side of the board (multi-effect style): number, name, nine
// small dots showing which blocks are active, a search box and New / Duplicate / Delete.
class PresetRail : public juce::Component, private juce::ListBoxModel {
public:
  PresetRail(Session& session, bool demo);

  void refresh();  // re-read the preset files

  std::function<void()> onClose, onNew, onDuplicate, onDelete, onSaveAs;
  std::function<void(const juce::String&)> onLoad;

  void paint(juce::Graphics&) override;
  void resized() override;
  bool keyPressed(const juce::KeyPress&) override;

private:
  int getNumRows() override { return static_cast<int>(shown_.size()); }
  void paintListBoxItem(int row, juce::Graphics&, int w, int h, bool selected) override;
  void listBoxItemClicked(int row, const juce::MouseEvent&) override;
  void applyFilter();

  Session& session_;
  bool demo_;
  juce::Array<PresetInfo> all_;
  std::vector<int> shown_;  // indexes into all_ that match the search text

  juce::TextEditor search_;
  juce::ListBox list_{"presets", this};
  juce::TextButton newButton_{"+ New"}, dupButton_{"Duplicate"}, saveAsButton_{"Save as..."}, delButton_{"Delete"}, closeButton_{"Close"};
};
