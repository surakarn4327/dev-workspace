#include "PedalView.h"

#include <algorithm>
#include <cmath>

#include "t3k/Types.h"

namespace {
juce::String dbText(float v) { return juce::String(v, 1) + " dB"; }
// BASS / MIDDLE / TREBLE / MIX / VOL read 0..10 on the pedal; the stored value stays in dB or percent
template <typename K>
void showAsTen(K& k)
{
  const float lo = k.lo, hi = k.hi;
  k.format = [lo, hi](float v) { return juce::String((v - lo) / (hi - lo) * 10.0f, 1); };
}
}  // namespace

PedalView::PedalView(Session& session, int kind) : session_(session), kind_(kind)
{
  auto& s = session_;
  auto makeDb = [](const juce::String& label, float lo, float hi, std::function<float()> get, std::function<void(float)> set) {
    Knob k;
    k.label = label;
    k.lo = lo;
    k.hi = hi;
    k.def = 0.0f;
    k.get = std::move(get);
    k.set = std::move(set);
    k.format = dbText;
    return k;
  };

  if (kind_ == kGate) {
    Knob k = makeDb("THRESHOLD", -80.0f, -20.0f, [&s] { return s.params().gateThr; }, [&s](float v) { s.params().gateThr = v; });
    k.def = -60.0f;
    knobs_.push_back(std::move(k));
  } else if (isSlot()) {
    rebuildSlotKnobs();
  } else if (kind_ == kEq) {
    // the master panel: INPUT  BASS  MIDDLE  TREBLE  MASTER  |  LOW CUT  HIGH CUT
    knobs_.push_back(makeDb("INPUT", -12.0f, 24.0f, [&s] { return s.params().inputDb; }, [&s](float v) { s.params().inputDb = v; }));
    for (auto [label, band] : {std::pair<const char*, size_t>{"BASS", 0}, {"MIDDLE", 1}, {"TREBLE", 3}}) {
      Knob k = makeDb(label, -12.0f, 12.0f, [&s, band] { return s.params().eq[band]; }, [&s, band](float v) { s.params().eq[band] = v; });
      showAsTen(k);  // 5 = flat
      knobs_.push_back(std::move(k));
    }
    knobs_.push_back(makeDb("MASTER", -24.0f, 6.0f, [&s] { return s.params().masterDb; }, [&s](float v) { s.params().masterDb = v; }));
    Knob lo = makeDb("LOW CUT", 20.0f, 500.0f, [&s] { return s.params().masterLow; }, [&s](float v) { s.params().masterLow = v; });
    lo.def = 20.0f;
    lo.logScale = true;
    lo.format = [](float v) { return v <= 25.0f ? juce::String("off") : juce::String(juce::roundToInt(v)) + " Hz"; };
    Knob hi = makeDb("HIGH CUT", 2000.0f, 20000.0f, [&s] { return s.params().masterHigh; }, [&s](float v) { s.params().masterHigh = v; });
    hi.def = 20000.0f;
    hi.logScale = true;
    hi.format = [](float v) { return v >= 19000.0f ? juce::String("off") : juce::String(v / 1000.0f, 1) + " kHz"; };
    knobs_.push_back(std::move(lo));
    knobs_.push_back(std::move(hi));
  }
}

float PedalView::normOf(const Knob& k, float value)
{
  value = juce::jlimit(k.lo, k.hi, value);
  if (k.logScale) return std::log(value / k.lo) / std::log(k.hi / k.lo);
  return (value - k.lo) / (k.hi - k.lo);
}

float PedalView::valueOf(const Knob& k, float norm01)
{
  norm01 = juce::jlimit(0.0f, 1.0f, norm01);
  if (k.logScale) return k.lo * std::pow(k.hi / k.lo, norm01);
  return k.lo + norm01 * (k.hi - k.lo);
}

// The knobs of a pedal depend on the sound it holds (see KnobSet in Session.h).
void PedalView::rebuildSlotKnobs()
{
  auto& s = session_;
  const size_t pos = static_cast<size_t>(posOfBlock(kind_));
  builtSet_ = s.knobSet(kind_);
  knobs_.clear();

  auto knob = [](const juce::String& label, float lo, float hi, float def, std::function<float()> get, std::function<void(float)> set,
                 std::function<juce::String(float)> fmt) {
    Knob k;
    k.label = label;
    k.lo = lo;
    k.hi = hi;
    k.def = def;
    k.get = std::move(get);
    k.set = std::move(set);
    k.format = std::move(fmt);
    return k;
  };
  auto drive = [&] { return knob("DRIVE", -12.0f, 12.0f, 0.0f, [&s, pos] { return s.params().drive[pos]; }, [&s, pos](float v) { s.params().drive[pos] = v; }, dbText); };
  auto tone = [&] {
    return knob("TONE", -1.0f, 1.0f, 0.0f, [&s, pos] { return s.params().tone[pos]; }, [&s, pos](float v) { s.params().tone[pos] = v; },
                [](float v) { return juce::String(v >= 0 ? "+" : "") + juce::String(juce::roundToInt(v * 100.0f)) + "%"; });
  };
  auto vol = [&] {  // 0..10, 5 = 0 dB (unity)
    Knob k = knob("VOL", -18.0f, 18.0f, 0.0f, [&s, pos] { return s.params().vol[pos]; }, [&s, pos](float v) { s.params().vol[pos] = v; }, dbText);
    showAsTen(k);
    return k;
  };
  auto mix = [&] {  // 0..10, 10 = wet only
    Knob k = knob("MIX", 0.0f, 100.0f, 100.0f, [&s, pos] { return s.params().mix[pos]; }, [&s, pos](float v) { s.params().mix[pos] = v; }, dbText);
    showAsTen(k);
    return k;
  };
  auto lowCut = [&] {
    Knob k = knob("LOW CUT", 20.0f, 500.0f, 20.0f, [&s, pos] { return s.params().lowCut[pos]; }, [&s, pos](float v) { s.params().lowCut[pos] = v; },
                  [](float v) { return v <= 25.0f ? juce::String("off") : juce::String(juce::roundToInt(v)) + " Hz"; });
    k.logScale = true;
    return k;
  };
  auto highCut = [&] {
    Knob k = knob("HIGH CUT", 2000.0f, 20000.0f, 20000.0f, [&s, pos] { return s.params().highCut[pos]; }, [&s, pos](float v) { s.params().highCut[pos] = v; },
                  [](float v) { return v >= 19000.0f ? juce::String("off") : juce::String(v / 1000.0f, 1) + " kHz"; });
    k.logScale = true;
    return k;
  };

  // every pedal, the amp and the cab have just MIX and VOL (tone shaping lives on the MASTER panel)
  (void)drive; (void)tone; (void)lowCut; (void)highCut;
  knobs_ = {mix(), vol()};
  layoutSlotKnobs();
}

void PedalView::layoutSlotKnobs()
{
  const float w = static_cast<float>(getWidth());
  const size_t n = knobs_.size();
  if (n == 0 || w <= 0) return;
  const float r = n == 3 ? std::min(w * 0.105f, 19.0f) : (n == 2 ? std::min(w * 0.14f, 22.0f) : std::min(w * 0.14f, 24.0f));
  for (size_t i = 0; i < n; ++i) {
    const float x = n == 3 ? w * (0.2f + 0.3f * static_cast<float>(i)) : (n == 2 ? w * (0.29f + 0.42f * static_cast<float>(i)) : w * 0.5f);
    knobs_[i].centre = {x, 90.0f};
    knobs_[i].radius = r;
  }
}

void PedalView::setSelected(bool v)
{
  if (selected_ == v) return;
  selected_ = v;
  repaint();
}

bool PedalView::isOn() const
{
  auto& p = session_.params();
  if (kind_ == kGate) return p.gateOn;
  if (isNamBlock(kind_)) return p.slotOn[static_cast<size_t>(slotOfBlock(kind_))];
  if (kind_ == kCab) return p.cabOn;
  if (kind_ == kEq) return p.eqOn;
  return true;
}

void PedalView::setOn(bool on)
{
  auto& p = session_.params();
  if (kind_ == kGate) p.gateOn = on;
  else if (isNamBlock(kind_)) p.slotOn[static_cast<size_t>(slotOfBlock(kind_))] = on;
  else if (kind_ == kCab) p.cabOn = on;
  else if (kind_ == kEq) p.eqOn = on;
  session_.paramsChanged();
}

void PedalView::resized()
{
  const float w = static_cast<float>(getWidth()), h = static_cast<float>(getHeight());
  nameAt_ = {w * 0.5f, 22.0f};
  fsRadius_ = std::min(w * 0.2f, 30.0f);
  fsCentre_ = {w * 0.5f, h - 56.0f};
  ledCentre_ = {w * 0.5f, h - 112.0f};

  if (kind_ == kEq) {
    // top row: INPUT BASS MIDDLE TREBLE MASTER, second row: LOW CUT HIGH CUT
    const float r = std::min(w * 0.075f, 22.0f);
    for (size_t i = 0; i < knobs_.size(); ++i) {
      if (i < 5) knobs_[i].centre = {w * (0.1f + 0.2f * static_cast<float>(i)), 84.0f};
      else knobs_[i].centre = {w * (i == 5 ? 0.36f : 0.64f), 168.0f};
      knobs_[i].radius = r;
    }
    ledCentre_ = {w * 0.5f, std::max(h - 112.0f, 226.0f)};
    display_ = {};
    return;
  }

  if (kind_ == kGate) {
    knobs_[0].centre = {w * 0.5f, 90.0f};
    knobs_[0].radius = std::min(w * 0.2f, 28.0f);
    display_ = {12.0f, 150.0f, w - 24.0f, h - 150.0f - 132.0f};
    return;
  }

  // amp, pedals and cab: the knob row follows the sound's knob set, the display sits below it
  layoutSlotKnobs();
  display_ = {12.0f, 150.0f, w - 24.0f, h - 150.0f - 132.0f};
}

int PedalView::knobAt(juce::Point<float> p) const
{
  for (size_t i = 0; i < knobs_.size(); ++i) {
    const auto& k = knobs_[i];
    if (k.vertical) {
      if (k.track.expanded(14.0f, 10.0f).contains(p)) return static_cast<int>(i);
    } else if (p.getDistanceFrom(k.centre) <= k.radius * 1.5f) {
      return static_cast<int>(i);
    }
  }
  return -1;
}

void PedalView::applyKnobValue(Knob& k, float v)
{
  k.set(juce::jlimit(k.lo, k.hi, v));
  session_.paramsChanged();
  repaint();
}

void PedalView::paint(juce::Graphics& g)
{
  const float w = static_cast<float>(getWidth()), h = static_cast<float>(getHeight());
  if (isSlot() && builtSet_ != session_.knobSet(kind_)) rebuildSlotKnobs();  // a new sound brings its own knobs
  const auto style = theme::styleFor(kind_);
  const auto bounds = juce::Rectangle<float>(0.0f, 0.0f, w, h - 10.0f).reduced(0.0f);
  const float radius = 14.0f;
  theme::drawEnclosure(g, bounds.withTrimmedBottom(0), style, radius);

  // silkscreen name
  g.setColour(style.ink);
  g.setFont(theme::ui(15.0f, true));
  juce::String name = kind_ == kEq ? "MASTER" : juce::String(blockTitle(kind_)).toUpperCase();
  g.drawText(name, juce::Rectangle<float>(0, 8, w, 22), juce::Justification::centred);

  // step number (silkscreen), only when the board asks for it
  if (showOrder_ && order_ > 0) {
    g.setColour(style.ink.withAlpha(0.16f));
    g.fillEllipse(10.0f, 10.0f, 20.0f, 20.0f);
    g.setColour(style.ink.withAlpha(0.85f));
    g.setFont(theme::ui(12.0f, true));
    g.drawText(juce::String(order_), juce::Rectangle<float>(10.0f, 10.0f, 20.0f, 20.0f), juce::Justification::centred);
  }

  // knobs / sliders
  for (size_t i = 0; i < knobs_.size(); ++i) {
    auto& k = knobs_[i];
    const float v = k.get();
    const float norm = normOf(k, v);
    const bool active = dragging_ == static_cast<int>(i);
    if (k.vertical) {
      g.setColour(juce::Colours::black.withAlpha(0.75f));
      g.fillRoundedRectangle(k.track, 4.0f);
      g.setColour(juce::Colours::white.withAlpha(0.12f));
      g.drawRoundedRectangle(k.track, 4.0f, 1.0f);
      const float ty = k.track.getBottom() - norm * k.track.getHeight();
      const juce::Rectangle<float> thumb(k.centre.x - 14.0f, ty - 7.0f, 28.0f, 14.0f);
      juce::Path tp;
      tp.addRoundedRectangle(thumb, 2.5f);
      juce::DropShadow(juce::Colours::black.withAlpha(0.6f), 6, {0, 3}).drawForPath(g, tp);
      g.setGradientFill(juce::ColourGradient(juce::Colour(0xfff1f2f3), 0, thumb.getY(), juce::Colour(0xff9ea1a5), 0, thumb.getBottom(), false));
      g.fillRoundedRectangle(thumb, 2.5f);
      g.setColour(juce::Colour(0xff2b2d30));
      g.fillRect(thumb.getX() + 4.0f, thumb.getCentreY() - 1.0f, thumb.getWidth() - 8.0f, 2.0f);
      g.setColour(style.ink);
      g.setFont(theme::ui(11.0f, true));
      g.drawText(active ? k.format(v).upToFirstOccurrenceOf(" ", false, false) : k.label, juce::Rectangle<float>(k.centre.x - 24.0f, k.track.getBottom() + 12.0f, 48.0f, 16.0f), juce::Justification::centred);
    } else {
      theme::drawKnob(g, k.centre, k.radius, norm, style);
      g.setColour(style.ink);
      g.setFont(theme::ui(10.5f, true));
      g.drawText(active ? k.format(v) : k.label, juce::Rectangle<float>(k.centre.x - 40.0f, k.centre.y + k.radius * 1.65f, 80.0f, 14.0f), juce::Justification::centred);
    }
  }

  // display
  if (!display_.isEmpty()) paintDisplay(g, display_);

  // LED + footswitch
  const bool on = isOn();
  theme::drawLed(g, ledCentre_, 5.0f, on);
  theme::drawFootswitch(g, fsCentre_, fsRadius_);

  if (selected_) {
    g.setColour(theme::accent);
    g.drawRoundedRectangle(bounds.reduced(1.3f), radius, 2.6f);
  }
}

void PedalView::paintDisplay(juce::Graphics& g, juce::Rectangle<float> r)
{
  g.setColour(juce::Colour(0xff050607));
  g.fillRoundedRectangle(r, 5.0f);
  g.setColour(juce::Colours::white.withAlpha(0.18f));
  g.drawRoundedRectangle(r.expanded(1.0f), 6.0f, 1.0f);
  g.setColour(juce::Colours::black);
  g.drawRoundedRectangle(r, 5.0f, 1.5f);
  auto inner = r.reduced(9.0f, 7.0f);
  const float fade = isOn() ? 1.0f : 0.45f;

  if (kind_ == kGate) {
    g.setColour(juce::Colour(0xfff1efe8).withAlpha(fade));
    g.setFont(theme::mono(20.0f));
    g.drawText(dbText(session_.params().gateThr), inner.removeFromTop(inner.getHeight() * 0.55f), juce::Justification::centredLeft);
    g.setColour(juce::Colour(0xff8f8d86).withAlpha(fade));
    g.setFont(theme::mono(10.5f));
    g.drawText("NOISE GATE", inner, juce::Justification::topLeft);
    return;
  }

  const ToneRef& ref = session_.ref(kind_);
  if (session_.isLoading(kind_)) {
    g.setColour(theme::accent);
    g.setFont(theme::mono(12.0f));
    g.drawText("LOADING...", inner, juce::Justification::centred);
    return;
  }
  if (ref.empty()) {
    g.setColour(juce::Colour(0xff6f6d67));
    g.setFont(theme::mono(12.0f));
    g.drawText("EMPTY", inner.removeFromTop(18.0f), juce::Justification::centredLeft);
    g.setFont(theme::ui(10.5f));
    g.drawFittedText("Click here to choose a sound", inner.toNearestInt(), juce::Justification::topLeft, 3, 1.0f);
    return;
  }

  // the tone's name, then the file (model) that was picked from it; no creator, format or brand
  g.setColour(juce::Colour(0xfff1efe8).withAlpha(fade));
  g.setFont(theme::ui(12.5f, true));
  const bool hasFile = ref.modelName.isNotEmpty() && ref.modelName != ref.title;
  auto titleArea = inner.removeFromTop(hasFile ? inner.getHeight() * 0.5f : inner.getHeight());
  g.drawFittedText(ref.title, titleArea.toNearestInt(), juce::Justification::topLeft, 3, 0.9f);
  if (hasFile) {
    g.setColour(theme::accent.withAlpha(fade));
    g.setFont(theme::ui(11.5f));
    g.drawFittedText(ref.modelName, inner.toNearestInt(), juce::Justification::topLeft, 3, 0.9f);
  }
  if (session_.rateMismatch(kind_)) {
    g.setColour(theme::accent);
    g.drawText("RATE?", r.reduced(9.0f, 5.0f), juce::Justification::topRight);
  }
}

void PedalView::mouseDown(const juce::MouseEvent& e)
{
  if (e.mods.isPopupMenu()) {
    if (kind_ != kGate && kind_ != kEq) showMenu();
    return;
  }
  const auto p = e.position;
  if (onSelect) onSelect(kind_);

  // clicking the display of an amp / pedal / cab opens the sound browser for it
  if ((kind_ == kCab || isNamBlock(kind_)) && display_.contains(p)) {
    if (onOpenLibrary) onOpenLibrary(kind_);
    return;
  }

  if (p.getDistanceFrom(fsCentre_) <= fsRadius_ * 1.15f) {
    setOn(!isOn());
    repaint();
    return;
  }
  dragging_ = knobAt(p);
  if (dragging_ >= 0) {
    auto& k = knobs_[static_cast<size_t>(dragging_)];
    dragStartValue_ = k.get();
    if (k.vertical) {
      const float norm = 1.0f - juce::jlimit(0.0f, 1.0f, (p.y - k.track.getY()) / k.track.getHeight());
      applyKnobValue(k, valueOf(k, norm));
    }
    repaint();
  }
}

void PedalView::mouseMove(const juce::MouseEvent& e)
{
  const bool onDisplay = (kind_ == kCab || isNamBlock(kind_)) && display_.contains(e.position);
  const bool onFoot = e.position.getDistanceFrom(fsCentre_) <= fsRadius_ * 1.15f;
  setMouseCursor(onDisplay || onFoot || knobAt(e.position) >= 0 ? juce::MouseCursor::PointingHandCursor : juce::MouseCursor::NormalCursor);
}

void PedalView::mouseDrag(const juce::MouseEvent& e)
{
  if (dragging_ < 0) return;
  auto& k = knobs_[static_cast<size_t>(dragging_)];
  if (k.vertical) {
    const float norm = 1.0f - juce::jlimit(0.0f, 1.0f, (e.position.y - k.track.getY()) / k.track.getHeight());
    applyKnobValue(k, valueOf(k, norm));
    return;
  }
  const float speed = e.mods.isShiftDown() ? 0.15f : 1.0f;
  const float delta = -static_cast<float>(e.getDistanceFromDragStartY()) / 160.0f * speed;
  applyKnobValue(k, valueOf(k, normOf(k, dragStartValue_) + delta));
}

void PedalView::mouseUp(const juce::MouseEvent&)
{
  dragging_ = -1;
  repaint();
}

void PedalView::mouseDoubleClick(const juce::MouseEvent& e)
{
  const int i = knobAt(e.position);
  if (i >= 0) applyKnobValue(knobs_[static_cast<size_t>(i)], knobs_[static_cast<size_t>(i)].def);
}

void PedalView::mouseWheelMove(const juce::MouseEvent& e, const juce::MouseWheelDetails& d)
{
  const int i = knobAt(e.position);
  if (i < 0) return;
  auto& k = knobs_[static_cast<size_t>(i)];
  applyKnobValue(k, valueOf(k, normOf(k, k.get()) + d.deltaY * 0.25f));
}

void PedalView::showMenu()
{
  juce::PopupMenu m;
  m.addItem(3, "Choose sound...");
  m.addItem(1, "Load from file...");
  m.addItem(2, "Clear", !session_.ref(kind_).empty());
  juce::Component::SafePointer<PedalView> self(this);
  m.showMenuAsync(juce::PopupMenu::Options().withTargetComponent(this), [self](int result) {
    if (self == nullptr) return;
    if (result == 3) {
      if (self->onOpenLibrary) self->onOpenLibrary(self->kind_);
    } else if (result == 2) {
      self->session_.clearBlock(self->kind_);
    } else if (result == 1) {
      const juce::String wildcard = self->kind_ == kCab ? "*.wav" : "*.nam";
      self->chooser_ = std::make_unique<juce::FileChooser>("Choose a file", juce::File(), wildcard);
      self->chooser_->launchAsync(juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                                  [self](const juce::FileChooser& fc) {
                                    if (self != nullptr && fc.getResult().existsAsFile()) self->session_.assignFile(self->kind_, fc.getResult());
                                  });
    }
  });
}
