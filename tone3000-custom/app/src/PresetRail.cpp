#include "PresetRail.h"

PresetRail::PresetRail(Session& session, bool demo) : session_(session), demo_(demo)
{
  setWantsKeyboardFocus(true);

  search_.setTextToShowWhenEmpty("Search presets...", theme::muted);
  search_.setFont(theme::ui(14.0f));
  search_.setIndents(14, 9);
  search_.setColour(juce::TextEditor::backgroundColourId, juce::Colour(0xff1d1a16));
  search_.setColour(juce::TextEditor::outlineColourId, theme::line);
  search_.onTextChange = [this] { applyFilter(); };

  list_.setRowHeight(42);
  list_.setColour(juce::ListBox::backgroundColourId, juce::Colour(0xff15130f));
  list_.setOutlineThickness(0);

  newButton_.onClick = [this] { if (onNew) onNew(); };
  dupButton_.onClick = [this] { if (onDuplicate) onDuplicate(); };
  delButton_.onClick = [this] { if (onDelete) onDelete(); };
  saveAsButton_.onClick = [this] { if (onSaveAs) onSaveAs(); };
  closeButton_.onClick = [this] { if (onClose) onClose(); };
  newButton_.setColour(juce::TextButton::buttonColourId, theme::accent);
  newButton_.setColour(juce::TextButton::textColourOffId, juce::Colour(0xff12100e));
  delButton_.setColour(juce::TextButton::textColourOffId, theme::danger);

  for (auto* c : std::initializer_list<juce::Component*>{&search_, &list_, &newButton_, &dupButton_, &saveAsButton_, &delButton_, &closeButton_}) addAndMakeVisible(*c);
  refresh();
}

void PresetRail::refresh()
{
  if (demo_) {
    const char* names[] = {"Clean Funk", "Edge of Breakup", "Crunch Rhythm", "Lead Sustain", "Ambient Pad", "Blues Drive", "Heavy Riff",
                           "Surf Reverb", "Jazz Warm", "Funk Wah", "Acoustic Sim", "Slow Burn"};
    const char* masks[] = {"100110001", "110110001", "101111001", "111111101", "100111111", "110110001", "111110011", "100110111", "100110001", "110111001", "100010001", "101111101"};
    all_.clear();
    for (int i = 0; i < 12; ++i) {
      PresetInfo p;
      p.name = names[i];
      for (size_t b = 0; b < 9; ++b) p.on[b] = masks[i][b] == '1';
      all_.add(p);
    }
  } else {
    all_ = session_.presetInfos();
  }
  applyFilter();
}

void PresetRail::applyFilter()
{
  const auto q = search_.getText().trim().toLowerCase();
  shown_.clear();
  for (int i = 0; i < all_.size(); ++i)
    if (q.isEmpty() || all_[i].name.toLowerCase().contains(q)) shown_.push_back(i);
  list_.updateContent();
  list_.repaint();
  const auto current = all_.size() > 0 ? session_.presetName() : juce::String();
  for (size_t r = 0; r < shown_.size(); ++r)
    if (all_[shown_[r]].name == current) list_.selectRow(static_cast<int>(r), false, true);
  dupButton_.setEnabled(true);
  delButton_.setEnabled(!shown_.empty());
}

void PresetRail::paintListBoxItem(int row, juce::Graphics& g, int w, int h, bool)
{
  if (row < 0 || row >= static_cast<int>(shown_.size())) return;
  const int idx = shown_[static_cast<size_t>(row)];
  const auto& info = all_[idx];
  const bool current = info.name == session_.presetName();
  if (current) {
    g.setColour(theme::accent.withAlpha(0.14f));
    g.fillRect(0, 0, w, h);
    g.setColour(theme::accent);
    g.fillRect(0, 0, 3, h);
  }
  g.setColour(theme::muted);
  g.setFont(theme::mono(13.0f));
  g.drawText(juce::String(idx + 1).paddedLeft('0', 2), 16, 0, 28, h, juce::Justification::centredLeft);
  g.setColour(theme::text);
  g.setFont(theme::ui(14.5f, current));
  g.drawFittedText(info.name + (current && session_.dirty() ? "  *" : ""), 50, 0, w - 50 - 110, h, juce::Justification::centredLeft, 1);

  // nine dots: filled in the block's own colour when that block is on and holds a sound
  float x = static_cast<float>(w) - 106.0f;
  for (size_t b = 0; b < 9; ++b) {
    const auto c = theme::styleFor(static_cast<int>(b)).body;
    const juce::Rectangle<float> d(x, h * 0.5f - 4.0f, 8.0f, 8.0f);
    if (info.on[b]) {
      g.setColour(c);
      g.fillEllipse(d);
    } else {
      g.setColour(c.withAlpha(0.7f));
      g.drawEllipse(d.reduced(0.75f), 1.5f);
    }
    x += 11.0f;
  }
  g.setColour(theme::line);
  g.drawHorizontalLine(h - 1, 12.0f, static_cast<float>(w) - 12.0f);
}

void PresetRail::listBoxItemClicked(int row, const juce::MouseEvent&)
{
  if (row < 0 || row >= static_cast<int>(shown_.size())) return;
  const auto name = all_[shown_[static_cast<size_t>(row)]].name;
  if (name != session_.presetName() && onLoad) onLoad(name);
}

void PresetRail::paint(juce::Graphics& g)
{
  g.fillAll(juce::Colour(0xff15130f));
  g.setColour(theme::line);
  g.drawVerticalLine(getWidth() - 1, 0.0f, static_cast<float>(getHeight()));
  g.setColour(theme::text);
  g.setFont(theme::ui(15.0f, true));
  g.drawText("PRESETS", 18, 14, 140, 28, juce::Justification::centredLeft);
  g.setColour(theme::muted);
  g.setFont(theme::ui(12.0f));
  g.drawText(juce::String(all_.size()) + " saved", 100, 14, 100, 28, juce::Justification::centredLeft);
  if (shown_.empty()) {
    g.setColour(theme::muted);
    g.setFont(theme::ui(13.0f));
    g.drawFittedText(all_.isEmpty() ? "No presets yet. Set up the board and press Save." : "Nothing matches", getLocalBounds().withTrimmedTop(140).reduced(24, 0).withHeight(60),
                     juce::Justification::centred, 2);
  }
}

void PresetRail::resized()
{
  auto r = getLocalBounds();
  r.removeFromTop(8);
  auto head = r.removeFromTop(36);
  closeButton_.setBounds(head.removeFromRight(70).reduced(0, 2).withTrimmedRight(0));
  r.removeFromTop(8);
  search_.setBounds(r.removeFromTop(38).reduced(14, 0));
  r.removeFromTop(8);
  auto bottom = r.removeFromBottom(96).reduced(14, 8);
  auto row1 = bottom.removeFromTop(36);
  newButton_.setBounds(row1.removeFromLeft(row1.getWidth() / 2 - 4));
  row1.removeFromLeft(8);
  dupButton_.setBounds(row1);
  bottom.removeFromTop(8);
  auto row2 = bottom.removeFromTop(36);
  saveAsButton_.setBounds(row2.removeFromLeft(row2.getWidth() / 2 - 4));
  row2.removeFromLeft(8);
  delButton_.setBounds(row2);
  list_.setBounds(r);
}

bool PresetRail::keyPressed(const juce::KeyPress& k)
{
  if (k == juce::KeyPress::escapeKey) {
    if (onClose) onClose();
    return true;
  }
  return false;
}
