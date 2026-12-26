#include "PedalboardComponent.h"

#include <algorithm>
#include <cmath>

PedalboardComponent::FlowStyle PedalboardComponent::flowStyleFromName(const juce::String& name)
{
  const auto n = name.trim().toLowerCase();
  if (n == "numbers") return FlowStyle::numbers;
  if (n == "hairline") return FlowStyle::hairline;
  if (n == "glow") return FlowStyle::glow;
  if (n == "rail") return FlowStyle::rail;
  return FlowStyle::none;
}

PedalboardComponent::PedalboardComponent(Session& session) : session_(session)
{
  const int order[] = {kGate, kPedal1, kPedal2, kAmp, kCab, kPedal3, kPedal4, kPedal5, kEq};
  int step = 0;
  for (int kind : order) {
    auto v = std::make_unique<PedalView>(session_, kind);
    v->setOrder(++step);
    v->onSelect = [this](int block) {
      setSelected(block);
      if (onSelect) onSelect(block);
    };
    v->onOpenLibrary = [this](int block) {
      if (onOpenLibrary) onOpenLibrary(block);
    };
    addAndMakeVisible(*v);
    views_.push_back(std::move(v));
  }
  setSelected(kAmp);
  setFlowStyle(FlowStyle::glow);  // the style the user chose (2026-11-28); --flow=<name> overrides it for comparisons
}

void PedalboardComponent::setFlowStyle(FlowStyle s)
{
  flow_ = s;
  for (auto& v : views_) v->setShowOrder(s == FlowStyle::numbers);
  resized();
  repaint();
}

void PedalboardComponent::setSignalLevel(float level01)
{
  const float l = juce::jlimit(0.0f, 1.0f, level01);
  if (std::fabs(l - level_) < 0.01f) return;
  level_ = l;
  if (flow_ == FlowStyle::glow) repaint();
}

void PedalboardComponent::refresh()
{
  for (auto& v : views_) v->refresh();
  repaint();
}

void PedalboardComponent::setSelected(int block)
{
  selected_ = block;
  for (auto& v : views_) v->setSelected(v->kind() == block);
}

void PedalboardComponent::resized()
{
  const float W = static_cast<float>(getWidth()), H = static_cast<float>(getHeight());
  const float margin = 30.0f, rowGap = 70.0f;
  const float gap = flow_ == FlowStyle::rail ? 22.0f : 34.0f;
  const float pw = juce::jmin(200.0f, (W - 2 * margin - 4 * gap) / 5.0f);
  const float ph = juce::jlimit(280.0f, 400.0f, (H - 2 * margin - rowGap) / 2.0f);
  const float totalH = 2 * ph + rowGap;
  const float y1 = std::max(margin, (H - totalH) * 0.5f);
  const float y2 = y1 + ph + rowGap;
  const float rowW = 5 * pw + 4 * gap;  // the board content is centred when the window is wide
  const float x0 = std::max(margin, (W - rowW) * 0.5f);

  // row 1: gate, p1, p2, amp, cab
  float x = x0;
  for (size_t i = 0; i < kRow1Count; ++i) {
    views_[i]->setBounds(juce::Rectangle<float>(x, y1, pw, ph).toNearestInt());
    x += pw + gap;
  }
  // row 2: p3, p4, p5, then the wide MASTER panel over the last two columns
  x = x0;
  for (size_t i = kRow1Count; i + 1 < views_.size(); ++i) {
    views_[i]->setBounds(juce::Rectangle<float>(x, y2, pw, ph).toNearestInt());
    x += pw + gap;
  }
  views_.back()->setBounds(juce::Rectangle<float>(x, y2, 2 * pw + gap, ph).toNearestInt());
}

// One path in signal order: board edge -> input -> ... -> cab -> (down, across) -> pedal 3 -> ... -> master -> board edge.
juce::Path PedalboardComponent::flowPath() const
{
  const float r = 14.0f;
  juce::Path p;
  const auto in = views_.front()->getBounds().toFloat();
  p.startNewSubPath(0.0f, in.getCentreY());  // the line runs through the vertical middle of each unit

  for (size_t i = 0; i + 1 < views_.size(); ++i) {
    const auto a = views_[i]->getBounds().toFloat();
    const auto b = views_[i + 1]->getBounds().toFloat();
    const float ya = a.getCentreY(), yb = b.getCentreY();
    if (i + 1 == kRow1Count) {
      // end of row 1 -> start of row 2: out of the last pedal, down between the rows, back to the left, in
      const float xo = a.getRight() + 16.0f, xi = b.getX() - 16.0f;
      const float yMid = a.getBottom() + (b.getY() - a.getBottom()) * 0.5f;
      p.lineTo(a.getRight(), ya);
      p.lineTo(xo - r, ya);
      p.quadraticTo(xo, ya, xo, ya + r);
      p.lineTo(xo, yMid - r);
      p.quadraticTo(xo, yMid, xo - r, yMid);
      p.lineTo(xi + r, yMid);
      p.quadraticTo(xi, yMid, xi, yMid + r);
      p.lineTo(xi, yb - r);
      p.quadraticTo(xi, yb, xi + r, yb);
      p.lineTo(b.getX(), yb);
    } else {
      p.lineTo(a.getRight(), ya);
      p.lineTo(b.getX(), yb);
    }
  }
  const auto out = views_.back()->getBounds().toFloat();
  p.lineTo(out.getRight(), out.getCentreY());
  p.lineTo(static_cast<float>(getWidth()), out.getCentreY());
  return p;
}

void PedalboardComponent::drawArrows(juce::Graphics& g, juce::Colour c) const
{
  // a small arrow in each gap between neighbouring units of a row, and at the entry of row 2
  g.setColour(c);
  auto arrow = [&g](float x, float y) {
    juce::Path t;
    t.addTriangle(x - 4.0f, y - 4.5f, x - 4.0f, y + 4.5f, x + 4.0f, y);
    g.fillPath(t);
  };
  for (size_t i = 0; i + 1 < views_.size(); ++i) {
    const auto a = views_[i]->getBounds().toFloat();
    const auto b = views_[i + 1]->getBounds().toFloat();
    if (i + 1 == kRow1Count) arrow(b.getX() - 5.0f, b.getCentreY());
    else arrow((a.getRight() + b.getX()) * 0.5f, a.getCentreY());
  }
  arrow(views_.front()->getX() - 12.0f, views_.front()->getBounds().toFloat().getCentreY());
  const auto out = views_.back()->getBounds().toFloat();
  arrow(out.getRight() + 16.0f, out.getCentreY());
}

void PedalboardComponent::paint(juce::Graphics& g)
{
  // wood panel
  g.fillAll(theme::board);
  g.setColour(juce::Colour(0xff2f2823));
  for (float x = 0; x < getWidth(); x += 54.0f) g.fillRect(x, 0.0f, 2.0f, static_cast<float>(getHeight()));
  g.setColour(juce::Colours::black.withAlpha(0.08f));
  for (float y = 0; y < getHeight(); y += 7.0f) g.drawHorizontalLine(static_cast<int>(y), 0.0f, static_cast<float>(getWidth()));
  g.setGradientFill(juce::ColourGradient(juce::Colours::black.withAlpha(0.45f), 0, 0, juce::Colours::transparentBlack, 0, 26.0f, false));
  g.fillRect(0, 0, getWidth(), 26);

  if (flow_ == FlowStyle::hairline) {
    g.setColour(theme::text.withAlpha(0.30f));
    g.strokePath(flowPath(), juce::PathStrokeType(1.3f, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
    drawArrows(g, theme::text.withAlpha(0.55f));
  } else if (flow_ == FlowStyle::glow) {
    const auto path = flowPath();
    const float a = 0.30f + 0.70f * level_;
    const juce::PathStrokeType round(1.0f, juce::PathStrokeType::curved, juce::PathStrokeType::rounded);
    for (float w : {9.0f, 5.0f}) {  // soft halo: wide faint strokes under the line
      g.setColour(theme::accent.withAlpha((w > 6.0f ? 0.07f : 0.12f) * (0.4f + a)));
      g.strokePath(path, juce::PathStrokeType(w, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
    }
    g.setColour(theme::accent.withAlpha(0.25f + 0.65f * a));
    g.strokePath(path, juce::PathStrokeType(1.8f, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
    (void)round;
    drawArrows(g, theme::accent.withAlpha(0.35f + 0.6f * a));
  } else if (flow_ == FlowStyle::rail) {
    auto rail = [&g](juce::Rectangle<float> r) {
      juce::Path rp;
      rp.addRoundedRectangle(r, 3.0f);
      juce::DropShadow(juce::Colours::black.withAlpha(0.55f), 10, {0, 5}).drawForPath(g, rp);
      g.setGradientFill(juce::ColourGradient(juce::Colour(0xffc9ccd0), 0, r.getY(), juce::Colour(0xff6c6f73), 0, r.getBottom(), false));
      g.fillRoundedRectangle(r, 3.0f);
      g.setColour(juce::Colours::white.withAlpha(0.35f));
      g.drawLine(r.getX() + 3, r.getY() + 1.5f, r.getRight() - 3, r.getY() + 1.5f, 1.0f);
      g.setColour(juce::Colour(0xff3a3c3f));
      for (float sx : {r.getX() + 10.0f, r.getRight() - 10.0f}) g.fillEllipse(sx - 2.5f, r.getCentreY() - 2.5f, 5.0f, 5.0f);
    };
    const auto first = views_[0]->getBounds().toFloat(), lastRow1 = views_[kRow1Count - 1]->getBounds().toFloat();
    const auto firstRow2 = views_[kRow1Count]->getBounds().toFloat();
    const auto master = views_.back()->getBounds().toFloat();
    rail({first.getX() - 12.0f, lastRow1.getBottom() - 6.0f, lastRow1.getRight() - first.getX() + 24.0f, 14.0f});
    rail({firstRow2.getX() - 12.0f, master.getBottom() - 6.0f, master.getRight() - firstRow2.getX() + 24.0f, 14.0f});
  }
}
