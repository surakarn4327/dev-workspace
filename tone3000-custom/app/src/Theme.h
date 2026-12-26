#pragma once

// Look of the app. Values mirror ../style.md (the approved Pedalboard direction):
// change a colour here and in style.md in the same edit.

#include <juce_gui_basics/juce_gui_basics.h>

#include <cmath>

namespace theme {

inline const juce::Colour app{0xff1a1715}, topbar{0xff12100e}, board{0xff2b2420}, text{0xfff3ead8},
    muted{0xff9a8f7d}, accent{0xffe8b84a}, ledOn{0xffff4a3a}, ledOff{0xff4a1d19}, card{0xff221e1a},
    line{0xff2f2923}, danger{0xffe0583d}, good{0xff74d99f};

// System fonts (Windows): Segoe UI falls back to a Thai font for Thai text; no font files are shipped.
inline juce::Font ui(float h, bool bold = false)
{
  return juce::Font(juce::FontOptions("Segoe UI", h, bold ? juce::Font::bold : juce::Font::plain));
}
inline juce::Font mono(float h)
{
  return juce::Font(juce::FontOptions("Consolas", h, juce::Font::plain));
}

struct PedalStyle {
  juce::Colour body, edge, ink, knobA, knobB, skirt, mark, plate, plateInk;
};

// Block ids: 0..8 follow the Block enum; 100/101 are the input and master end caps.
constexpr int kInputCap = 100, kMasterCap = 101;

inline PedalStyle styleFor(int block)
{
  auto c = [](juce::uint32 v) { return juce::Colour(0xff000000u | v); };
  switch (block) {
    case 0:  // gate
      return {c(0x3a3d42), c(0x1f2124), c(0xe8e6e0), c(0xe6e7e9), c(0x8f9296), c(0x17181a), c(0x17181a), c(0x1f2124), c(0xe8e6e0)};
    case 1:  // pedal 1
      return {c(0x2f7d5b), c(0x184b35), c(0xeafff3), c(0x143427), c(0x081a13), c(0x1f5a41), c(0xc8ffe0), c(0x0f2c20), c(0xeafff3)};
    case 2:  // pedal 2
      return {c(0x2b5aa8), c(0x16336a), c(0xe8f0ff), c(0x13294f), c(0x08142b), c(0x1f4585), c(0xcfe0ff), c(0x0d1d3b), c(0xe8f0ff)};
    case 3:  // amp
      return {c(0xc4402b), c(0x7a2314), c(0xfff1e0), c(0x43251f), c(0x1d0d09), c(0x8f2d1d), c(0xffd9b0), c(0xf1e8d6), c(0x4a1a10)};
    case 4:  // cab
      return {c(0x232325), c(0x0d0d0e), c(0xe3b24c), c(0x3a3a3c), c(0x111112), c(0x171718), c(0xe3b24c), c(0xe3b24c), c(0x232325)};
    case 5:  // pedal 3
      return {c(0x6b3a7a), c(0x3f1f4a), c(0xf5e8fb), c(0x2a1431), c(0x140a18), c(0x4a2757), c(0xecc8f7), c(0x241029), c(0xf5e8fb)};
    case 6:  // pedal 4
      return {c(0xd07a2d), c(0x8a4a14), c(0x2a1405), c(0x3b230f), c(0x1a0f06), c(0xa85a1b), c(0xffe0b8), c(0xf3e4cf), c(0x4a2606)};
    case 7:  // pedal 5
      return {c(0x2a7f86), c(0x154a50), c(0xe6fcfd), c(0x0f3135), c(0x061719), c(0x1c5a60), c(0xc9f4f7), c(0x0b2a2d), c(0xe6fcfd)};
    case 8:  // eq
      return {c(0xb5b8bc), c(0x82858a), c(0x1d1e20), c(0x3a3a3e), c(0x101012), c(0x9b9ea3), c(0xe8e8ea), c(0x1d1e20), c(0xe8e8ea)};
    default:  // end caps
      return {c(0x2a2c30), c(0x121315), c(0xd8d5cc), c(0xd6d7d9), c(0x7d8084), c(0x101112), c(0x1a1b1d), c(0x121315), c(0xd8d5cc)};
  }
}

inline void drawEnclosure(juce::Graphics& g, juce::Rectangle<float> r, const PedalStyle& s, float radius)
{
  juce::Path body;
  body.addRoundedRectangle(r, radius);
  juce::DropShadow(juce::Colours::black.withAlpha(0.65f), 26, {0, 16}).drawForPath(g, body);

  g.setColour(s.edge);  // visible lower edge of the enclosure
  g.fillRoundedRectangle(r.translated(0, 6.0f), radius);
  g.setColour(juce::Colours::black.withAlpha(0.35f));
  g.fillRoundedRectangle(r.translated(0, 8.0f), radius);

  g.setGradientFill(juce::ColourGradient(s.body.brighter(0.10f), r.getX(), r.getY(), s.body.darker(0.14f), r.getX(), r.getBottom(), false));
  g.fillRoundedRectangle(r, radius);

  // powder-coat speckle (fixed seed so it never shimmers)
  juce::Random rng(7);
  g.saveState();
  g.reduceClipRegion(body.createPathWithRoundedCorners(0).getBounds().toNearestInt());
  const int dots = static_cast<int>(r.getWidth() * r.getHeight() / 70.0f);
  for (int i = 0; i < dots; ++i) {
    g.setColour((i & 1 ? juce::Colours::black : juce::Colours::white).withAlpha(0.045f));
    g.fillRect(r.getX() + rng.nextFloat() * r.getWidth(), r.getY() + rng.nextFloat() * r.getHeight(), 1.4f, 1.4f);
  }
  g.restoreState();

  g.setColour(juce::Colours::white.withAlpha(0.22f));  // top highlight
  g.drawLine(r.getX() + radius, r.getY() + 1.0f, r.getRight() - radius, r.getY() + 1.0f, 1.2f);
}

inline void drawKnob(juce::Graphics& g, juce::Point<float> c, float r, float norm, const PedalStyle& s)
{
  const float pi = juce::MathConstants<float>::pi;
  auto dir = [](float deg) {
    const float a = deg * juce::MathConstants<float>::pi / 180.0f;
    return juce::Point<float>(std::sin(a), -std::cos(a));
  };

  // printed scale
  g.setColour(s.ink.withAlpha(0.75f));
  for (int i = 0; i <= 10; ++i) {
    const auto d = dir(-135.0f + 27.0f * static_cast<float>(i));
    g.drawLine(c.x + d.x * r * 1.32f, c.y + d.y * r * 1.32f, c.x + d.x * r * 1.5f, c.y + d.y * r * 1.5f, 1.3f);
  }

  juce::Path p;
  p.addEllipse(c.x - r, c.y - r, 2 * r, 2 * r);
  juce::DropShadow(juce::Colours::black.withAlpha(0.6f), static_cast<int>(r * 0.4f), {0, static_cast<int>(r * 0.18f)}).drawForPath(g, p);

  g.setColour(s.skirt);
  g.fillEllipse(c.x - r * 1.14f, c.y - r * 1.14f, r * 2.28f, r * 2.28f);
  g.setColour(juce::Colours::black.withAlpha(0.25f));
  g.drawEllipse(c.x - r * 1.14f, c.y - r * 1.14f, r * 2.28f, r * 2.28f, 1.0f);

  g.setGradientFill(juce::ColourGradient(s.knobA.brighter(0.25f), c.x - r * 0.45f, c.y - r * 0.6f, s.knobB, c.x + r * 0.6f, c.y + r * 0.8f, false));
  g.fillEllipse(c.x - r, c.y - r, 2 * r, 2 * r);
  g.setColour(juce::Colours::white.withAlpha(0.2f));
  g.drawEllipse(c.x - r + 0.5f, c.y - r + 0.5f, 2 * r - 1.0f, 2 * r - 1.0f, 1.0f);
  g.setColour(juce::Colours::black.withAlpha(0.18f));
  g.drawEllipse(c.x - r * 0.62f, c.y - r * 0.62f, r * 1.24f, r * 1.24f, 1.0f);

  const auto d = dir(-135.0f + 270.0f * juce::jlimit(0.0f, 1.0f, norm));
  g.setColour(s.mark);
  g.drawLine(c.x + d.x * r * 0.28f, c.y + d.y * r * 0.28f, c.x + d.x * r * 0.84f, c.y + d.y * r * 0.84f, r * 0.16f);
  (void)pi;
}

inline void drawFootswitch(juce::Graphics& g, juce::Point<float> c, float r)
{
  juce::Path p;
  p.addEllipse(c.x - r, c.y - r, 2 * r, 2 * r);
  juce::DropShadow(juce::Colours::black.withAlpha(0.65f), 12, {0, 7}).drawForPath(g, p);

  g.setGradientFill(juce::ColourGradient(juce::Colour(0xfff0f1f2), c.x - r * 0.7f, c.y - r * 0.8f, juce::Colour(0xff7c7e82), c.x + r * 0.8f, c.y + r * 0.9f, false));
  g.fillEllipse(c.x - r, c.y - r, 2 * r, 2 * r);
  g.setColour(juce::Colours::black.withAlpha(0.28f));
  g.drawEllipse(c.x - r + 0.5f, c.y - r + 0.5f, 2 * r - 1.0f, 2 * r - 1.0f, 1.2f);
  // brushed look
  g.setColour(juce::Colours::white.withAlpha(0.18f));
  for (int i = 0; i < 6; ++i) g.drawEllipse(c.x - r * (0.95f - 0.12f * i), c.y - r * (0.95f - 0.12f * i), 2 * r * (0.95f - 0.12f * i), 2 * r * (0.95f - 0.12f * i), 0.6f);

  const float ir = r * 0.62f;
  g.setGradientFill(juce::ColourGradient(juce::Colour(0xfff7f8f9), c.x - ir * 0.5f, c.y - ir * 0.7f, juce::Colour(0xffa0a3a8), c.x + ir * 0.6f, c.y + ir * 0.8f, false));
  g.fillEllipse(c.x - ir, c.y - ir, 2 * ir, 2 * ir);
  g.setColour(juce::Colours::black.withAlpha(0.2f));
  g.drawEllipse(c.x - ir + 0.5f, c.y - ir + 0.5f, 2 * ir - 1.0f, 2 * ir - 1.0f, 1.2f);
}

inline void drawLed(juce::Graphics& g, juce::Point<float> c, float r, bool on)
{
  if (on) {
    juce::Path p;
    p.addEllipse(c.x - r, c.y - r, 2 * r, 2 * r);
    juce::DropShadow(ledOn.withAlpha(0.75f), 14, {0, 0}).drawForPath(g, p);
  }
  g.setColour(juce::Colours::black.withAlpha(0.55f));
  g.fillEllipse(c.x - r - 2, c.y - r - 2, 2 * r + 4, 2 * r + 4);
  g.setColour(on ? ledOn : ledOff);
  g.fillEllipse(c.x - r, c.y - r, 2 * r, 2 * r);
  g.setColour(juce::Colours::white.withAlpha(on ? 0.5f : 0.15f));
  g.fillEllipse(c.x - r * 0.5f, c.y - r * 0.6f, r * 0.7f, r * 0.55f);
}

// A pancake plug (nickel). Drawn at jack height on the outside edge of a pedal.
inline void drawPlug(juce::Graphics& g, juce::Rectangle<float> r)
{
  juce::Path p;
  p.addRoundedRectangle(r, 3.0f);
  juce::DropShadow(juce::Colours::black.withAlpha(0.6f), 6, {0, 3}).drawForPath(g, p);
  g.setGradientFill(juce::ColourGradient(juce::Colour(0xfff1f2f3), r.getX(), r.getY(), juce::Colour(0xff8d9094), r.getRight(), r.getY(), false));
  g.fillRoundedRectangle(r, 3.0f);
  g.setColour(juce::Colour(0xff55575c));
  g.drawRoundedRectangle(r.reduced(0.5f), 3.0f, 1.0f);
  g.setColour(juce::Colours::white.withAlpha(0.35f));
  g.drawLine(r.getX() + 2, r.getY() + 2, r.getX() + 2, r.getBottom() - 2, 1.0f);
}

}  // namespace theme
