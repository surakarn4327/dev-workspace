#pragma once

#include <array>
#include <atomic>
#include <cmath>

namespace t3k {

// Four-band EQ (RBJ biquads): low shelf 100 Hz, peak 500 Hz, peak 2.5 kHz, high shelf 8 kHz.
class Eq4 {
public:
  static constexpr int kBands = 4;

  void prepare(double sampleRate)
  {
    sr_ = sampleRate;
    for (auto& s : state_) s = {};
    dirty_ = true;
  }

  void setEnabled(bool e) { enabled_.store(e); }
  void setGainDb(int band, float db) { gains_[static_cast<size_t>(band)].store(db); }

  void process(double* x, int n)
  {
    if (!enabled_.load(std::memory_order_relaxed)) return;
    updateCoefficients();
    for (int b = 0; b < kBands; ++b) {
      if (!active_[static_cast<size_t>(b)]) continue;
      const Coef& c = coef_[static_cast<size_t>(b)];
      State& s = state_[static_cast<size_t>(b)];
      for (int i = 0; i < n; ++i) {
        const double in = x[i];
        const double out = c.b0 * in + s.z1;
        s.z1 = c.b1 * in - c.a1 * out + s.z2;
        s.z2 = c.b2 * in - c.a2 * out;
        x[i] = out;
      }
    }
  }

private:
  struct Coef { double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0; };
  struct State { double z1 = 0, z2 = 0; };

  void updateCoefficients()
  {
    static constexpr double freqs[kBands] = {100.0, 500.0, 2500.0, 8000.0};
    static constexpr double qs[kBands] = {0.707, 0.8, 0.8, 0.707};
    for (int b = 0; b < kBands; ++b) {
      const float g = gains_[static_cast<size_t>(b)].load(std::memory_order_relaxed);
      if (!dirty_ && g == applied_[static_cast<size_t>(b)]) continue;
      applied_[static_cast<size_t>(b)] = g;
      active_[static_cast<size_t>(b)] = std::fabs(g) > 0.05f;
      coef_[static_cast<size_t>(b)] = design(b, freqs[b], qs[b], g);
    }
    dirty_ = false;
  }

  Coef design(int band, double f0, double q, double gainDb) const
  {
    const double A = std::pow(10.0, gainDb / 40.0);
    const double w0 = 2.0 * 3.14159265358979323846 * f0 / sr_;
    const double cw = std::cos(w0), sw = std::sin(w0);
    const double alpha = sw / (2.0 * q);
    double b0, b1, b2, a0, a1, a2;
    if (band == 0) {  // low shelf
      const double t = 2.0 * std::sqrt(A) * alpha;
      b0 = A * ((A + 1) - (A - 1) * cw + t);
      b1 = 2 * A * ((A - 1) - (A + 1) * cw);
      b2 = A * ((A + 1) - (A - 1) * cw - t);
      a0 = (A + 1) + (A - 1) * cw + t;
      a1 = -2 * ((A - 1) + (A + 1) * cw);
      a2 = (A + 1) + (A - 1) * cw - t;
    } else if (band == kBands - 1) {  // high shelf
      const double t = 2.0 * std::sqrt(A) * alpha;
      b0 = A * ((A + 1) + (A - 1) * cw + t);
      b1 = -2 * A * ((A - 1) + (A + 1) * cw);
      b2 = A * ((A + 1) + (A - 1) * cw - t);
      a0 = (A + 1) - (A - 1) * cw + t;
      a1 = 2 * ((A - 1) - (A + 1) * cw);
      a2 = (A + 1) - (A - 1) * cw - t;
    } else {  // peaking
      b0 = 1 + alpha * A;
      b1 = -2 * cw;
      b2 = 1 - alpha * A;
      a0 = 1 + alpha / A;
      a1 = -2 * cw;
      a2 = 1 - alpha / A;
    }
    return {b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0};
  }

  double sr_ = 48000.0;
  bool dirty_ = true;
  std::atomic<bool> enabled_{true};
  std::array<std::atomic<float>, kBands> gains_{};
  std::array<float, kBands> applied_{};
  std::array<bool, kBands> active_{};
  std::array<Coef, kBands> coef_{};
  std::array<State, kBands> state_{};
};

}  // namespace t3k
